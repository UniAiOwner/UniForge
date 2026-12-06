"""Scoped, symlink-safe workspace I/O gateway for capability-gated host actions."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any

from uniexec2.broker import Arguments, HostAction


class WorkspaceIOError(ValueError):
    """Raised when a workspace file operation violates path, symlink, or quota policy."""


class WorkspaceIOGateway:
    """Enforces root confinement, symlink rejection, atomic writes, and byte quotas."""

    def __init__(
        self,
        workspace_root: Path | str,
        *,
        max_file_bytes: int = 1_048_576,
        max_total_bytes: int = 16_777_216,
    ) -> None:
        root = Path(workspace_root)
        if not root.exists() or not root.is_dir() or root.is_symlink():
            raise WorkspaceIOError("workspace_root must be an existing non-symlink directory")
        if type(max_file_bytes) is not int or max_file_bytes <= 0:
            raise ValueError("max_file_bytes must be a positive integer")
        if type(max_total_bytes) is not int or max_total_bytes < max_file_bytes:
            raise ValueError("max_total_bytes must be >= max_file_bytes")
        self.workspace_root = root.resolve(strict=True)
        self.max_file_bytes = max_file_bytes
        self.max_total_bytes = max_total_bytes

    def _resolve_scoped_path(self, relative_path: str, *, allow_dot: bool = False) -> Path:
        if not isinstance(relative_path, str) or not relative_path.strip():
            raise WorkspaceIOError("path must be a non-empty relative string")
        if "\x00" in relative_path:
            raise WorkspaceIOError("path contains null byte")
        candidate = Path(relative_path)
        if candidate.is_absolute():
            raise WorkspaceIOError("absolute paths are forbidden in workspace I/O")
        parts = candidate.parts
        if any(part == ".." for part in parts):
            raise WorkspaceIOError("parent traversal ('..') is forbidden")
        if not allow_dot and (relative_path.strip() == "." or not parts):
            raise WorkspaceIOError("a file path inside the workspace is required")

        current = self.workspace_root
        for part in parts:
            if part in ("", "."):
                continue
            current = current / part
            if current.is_symlink():
                raise WorkspaceIOError(f"symlink component is forbidden: {part}")

        resolved_parent = current.parent.resolve(strict=False)
        try:
            resolved_parent.relative_to(self.workspace_root)
        except ValueError as exc:
            raise WorkspaceIOError("resolved parent escapes workspace_root") from exc
        if current == self.workspace_root and not allow_dot:
            raise WorkspaceIOError("cannot target workspace root as a file")
        return current

    def _current_total_bytes(self) -> int:
        total = 0
        for dirpath, _dirnames, filenames in os.walk(self.workspace_root, followlinks=False):
            for filename in filenames:
                file_path = Path(dirpath) / filename
                if file_path.is_symlink():
                    continue
                total += file_path.stat(follow_symlinks=False).st_size
        return total

    def read_text(self, relative_path: str) -> str:
        target = self._resolve_scoped_path(relative_path)
        if not target.exists():
            raise WorkspaceIOError(f"file does not exist: {relative_path}")
        if target.is_dir():
            raise WorkspaceIOError(f"target is a directory: {relative_path}")
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        try:
            fd = os.open(target, flags)
        except OSError as exc:
            raise WorkspaceIOError(f"unable to open file safely: {relative_path}") from exc
        try:
            stat_info = os.fstat(fd)
            if stat_info.st_size > self.max_file_bytes:
                raise WorkspaceIOError("file exceeds max_file_bytes limit")
            with os.fdopen(fd, "rb", closefd=False) as handle:
                raw = handle.read(self.max_file_bytes + 1)
        finally:
            os.close(fd)
        if len(raw) > self.max_file_bytes:
            raise WorkspaceIOError("file exceeds max_file_bytes limit")
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise WorkspaceIOError("file is not valid UTF-8 text") from exc

    def write_text(self, relative_path: str, content: str) -> dict[str, Any]:
        if not isinstance(content, str):
            raise WorkspaceIOError("content must be a string")
        payload = content.encode("utf-8")
        if len(payload) > self.max_file_bytes:
            raise WorkspaceIOError("content exceeds max_file_bytes limit")

        target = self._resolve_scoped_path(relative_path)
        if target.exists() and target.is_dir():
            raise WorkspaceIOError("cannot overwrite a directory")

        existing_size = (
            target.stat(follow_symlinks=False).st_size if target.exists() else 0
        )
        projected_total = self._current_total_bytes() - existing_size + len(payload)
        if projected_total > self.max_total_bytes:
            raise WorkspaceIOError("write exceeds workspace max_total_bytes quota")

        target.parent.mkdir(parents=True, exist_ok=True)
        # Re-verify parent chain after mkdir in case of race.
        self._resolve_scoped_path(relative_path)

        fd, tmp_name = tempfile.mkstemp(prefix=".uniexec-io-", dir=str(target.parent))
        tmp_path = Path(tmp_name)
        try:
            os.chmod(tmp_path, 0o600)
            with os.fdopen(fd, "wb") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_path, target)
        except BaseException:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            raise

        rel = str(target.relative_to(self.workspace_root))
        return {"path": rel, "bytes_written": len(payload)}

    def delete_file(self, relative_path: str) -> dict[str, Any]:
        target = self._resolve_scoped_path(relative_path)
        if not target.exists():
            raise WorkspaceIOError(f"file does not exist: {relative_path}")
        if target.is_dir():
            raise WorkspaceIOError("directory deletion is not allowed")
        target.unlink()
        return {"path": str(target.relative_to(self.workspace_root)), "deleted": True}

    def list_dir(self, relative_path: str = ".") -> list[dict[str, Any]]:
        target = self._resolve_scoped_path(relative_path, allow_dot=True)
        if not target.exists() or not target.is_dir():
            raise WorkspaceIOError(f"directory does not exist: {relative_path}")
        entries: list[dict[str, Any]] = []
        for child in sorted(target.iterdir(), key=lambda p: p.name):
            if child.is_symlink():
                continue
            stat_info = child.stat(follow_symlinks=False)
            entries.append({
                "name": child.name,
                "type": "dir" if child.is_dir() else "file",
                "size": stat_info.st_size if child.is_file() else 0,
            })
        return entries

    def build_host_actions(self, *, scope: str = "workspace") -> tuple[HostAction, ...]:
        """Expose workspace operations as capability-gated HostAction handlers."""
        if not isinstance(scope, str) or not scope.strip():
            raise ValueError("scope must be a non-empty string")
        resolved_scope = scope.strip()

        def _scope(_args: Arguments) -> str:
            return resolved_scope

        def _read(args: Arguments) -> str:
            return self.read_text(str(args["path"]))

        def _list(args: Arguments) -> list[dict[str, Any]]:
            return self.list_dir(str(args.get("path", ".")))

        def _write(args: Arguments) -> dict[str, Any]:
            return self.write_text(str(args["path"]), str(args["content"]))

        def _delete(args: Arguments) -> dict[str, Any]:
            return self.delete_file(str(args["path"]))

        return (
            HostAction(
                action_id="workspace.read",
                capability="workspace.read",
                resolve_scope=_scope,
                handler=_read,
            ),
            HostAction(
                action_id="workspace.list",
                capability="workspace.read",
                resolve_scope=_scope,
                handler=_list,
            ),
            HostAction(
                action_id="workspace.write",
                capability="workspace.write",
                resolve_scope=_scope,
                handler=_write,
            ),
            HostAction(
                action_id="workspace.delete",
                capability="workspace.write",
                resolve_scope=_scope,
                handler=_delete,
            ),
        )
