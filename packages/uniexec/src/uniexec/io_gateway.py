"""Scoped, symlink-safe workspace I/O gateway for capability-gated host actions."""
from __future__ import annotations
import logging
import os
import secrets
import stat
import sys
import tempfile
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from uniexec.broker import Arguments, HostAction

logger = logging.getLogger(__name__)

_QUOTA_LOCK_NAME = ".uniexec-quota.lock"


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
        self._write_lock = threading.Lock()

    @contextmanager
    def _quota_lock(self) -> Iterator[None]:
        with self._write_lock:
            lock_path = self.workspace_root / _QUOTA_LOCK_NAME
            lock_fd = os.open(lock_path, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
            try:
                if sys.platform != "win32":
                    import fcntl

                    fcntl.flock(lock_fd, fcntl.LOCK_EX)
                yield
            finally:
                if sys.platform != "win32":
                    import fcntl

                    fcntl.flock(lock_fd, fcntl.LOCK_UN)
                os.close(lock_fd)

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

        if current == self.workspace_root:
            if not allow_dot:
                raise WorkspaceIOError("cannot target workspace root as a file")
            return current

        resolved_parent = current.parent.resolve(strict=False)
        try:
            resolved_parent.relative_to(self.workspace_root)
        except ValueError as exc:
            raise WorkspaceIOError("resolved parent escapes workspace_root") from exc
        return current

    def _current_total_bytes(self) -> int:
        total = 0
        for dirpath, _dirnames, filenames in os.walk(self.workspace_root, followlinks=False):
            for filename in filenames:
                if filename.startswith(".uniexec-io-") or filename == _QUOTA_LOCK_NAME:
                    continue
                file_path = Path(dirpath) / filename
                try:
                    if file_path.is_symlink():
                        continue
                    total += file_path.stat(follow_symlinks=False).st_size
                except FileNotFoundError:
                    continue
        return total

    def read_text(self, relative_path: str) -> str:
        target = self._resolve_scoped_path(relative_path)
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        if hasattr(os, "O_DIRECTORY"):
            parent_fd, filename = self._open_pinned_parent_dir_fd(relative_path, create_missing=False)
            try:
                try:
                    fd = os.open(filename, flags, dir_fd=parent_fd)
                except FileNotFoundError as exc:
                    raise WorkspaceIOError(f"file does not exist: {relative_path}") from exc
                except IsADirectoryError as exc:
                    raise WorkspaceIOError(f"target is a directory: {relative_path}") from exc
                except OSError as exc:
                    raise WorkspaceIOError(f"unable to open file safely: {relative_path}") from exc
            finally:
                os.close(parent_fd)
        else:
            if not target.exists():
                raise WorkspaceIOError(f"file does not exist: {relative_path}")
            if target.is_dir():
                raise WorkspaceIOError(f"target is a directory: {relative_path}")
            try:
                fd = os.open(target, flags)
            except OSError as exc:
                raise WorkspaceIOError(f"unable to open file safely: {relative_path}") from exc
        try:
            stat_info = os.fstat(fd)
            if stat.S_ISDIR(stat_info.st_mode):
                raise WorkspaceIOError(f"target is a directory: {relative_path}")
            if not stat.S_ISREG(stat_info.st_mode):
                raise WorkspaceIOError(f"only regular files are supported: {relative_path}")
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

    def _open_pinned_parent_dir_fd(self, relative_path: str, *, create_missing: bool) -> tuple[int, str]:
        """Walk parent segments from workspace_root using O_DIRECTORY | O_NOFOLLOW."""
        clean_parts = [p for p in Path(relative_path).parts if p not in ("", ".")]
        if not clean_parts:
            raise WorkspaceIOError("a file path inside the workspace is required")
        filename = clean_parts[-1]
        parent_parts = clean_parts[:-1]

        dir_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        try:
            cur_fd = os.open(self.workspace_root, dir_flags)
        except OSError as exc:
            raise WorkspaceIOError("unable to pin workspace_root directory descriptor") from exc

        try:
            for seg in parent_parts:
                if create_missing:
                    try:
                        os.mkdir(seg, 0o755, dir_fd=cur_fd)
                    except FileExistsError as exc:
                        logger.debug("Directory segment '%s' already exists: %s", seg, exc)
                    except OSError as exc:
                        raise WorkspaceIOError(f"cannot create directory '{seg}': {exc}") from exc
                try:
                    next_fd = os.open(seg, dir_flags, dir_fd=cur_fd)
                except OSError as exc:
                    raise WorkspaceIOError(f"unsafe or missing parent directory '{seg}': {exc}") from exc
                os.close(cur_fd)
                cur_fd = next_fd
            return cur_fd, filename
        except BaseException:
            os.close(cur_fd)
            raise

    def write_text(self, relative_path: str, content: str) -> dict[str, Any]:
        if not isinstance(content, str):
            raise WorkspaceIOError("content must be a string")
        payload = content.encode("utf-8")
        if len(payload) > self.max_file_bytes:
            raise WorkspaceIOError("content exceeds max_file_bytes limit")

        target = self._resolve_scoped_path(relative_path)
        if target.exists() and target.is_dir():
            raise WorkspaceIOError("cannot overwrite a directory")

        with self._quota_lock():
            return self._write_text_locked(relative_path, target, payload)

    def _write_text_locked(self, relative_path: str, target: Path, payload: bytes) -> dict[str, Any]:
        existing_size = (
            target.stat(follow_symlinks=False).st_size if target.exists() else 0
        )
        projected_total = self._current_total_bytes() - existing_size + len(payload)
        if projected_total > self.max_total_bytes:
            raise WorkspaceIOError("write exceeds workspace max_total_bytes quota")

        if hasattr(os, "O_DIRECTORY"):
            parent_fd, filename = self._open_pinned_parent_dir_fd(relative_path, create_missing=True)
            tmp_name = f".uniexec-io-{secrets.token_hex(8)}"
            try:
                try:
                    st = os.stat(filename, dir_fd=parent_fd, follow_symlinks=False)
                    if stat.S_ISLNK(st.st_mode):
                        raise WorkspaceIOError("cannot overwrite a symlink")
                    if stat.S_ISDIR(st.st_mode):
                        raise WorkspaceIOError("cannot overwrite a directory")
                except FileNotFoundError as exc:
                    logger.debug("Target file '%s' does not exist yet: %s", filename, exc)

                tmp_flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
                fd = os.open(tmp_name, tmp_flags, 0o600, dir_fd=parent_fd)
                try:
                    with os.fdopen(fd, "wb") as handle:
                        handle.write(payload)
                        handle.flush()
                        os.fsync(handle.fileno())
                    os.replace(tmp_name, filename, src_dir_fd=parent_fd, dst_dir_fd=parent_fd)
                except BaseException:
                    try:
                        os.unlink(tmp_name, dir_fd=parent_fd)
                    except OSError as unlink_exc:
                        logger.warning("Failed to unlink temp file '%s': %s", tmp_name, unlink_exc)
                    raise
            finally:
                os.close(parent_fd)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            self._resolve_scoped_path(relative_path)
            fd, tmp_path_str = tempfile.mkstemp(prefix=".uniexec-io-", dir=str(target.parent))
            tmp_path = Path(tmp_path_str)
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
        if hasattr(os, "O_DIRECTORY"):
            parent_fd, filename = self._open_pinned_parent_dir_fd(relative_path, create_missing=False)
            try:
                try:
                    st = os.stat(filename, dir_fd=parent_fd, follow_symlinks=False)
                except FileNotFoundError as exc:
                    raise WorkspaceIOError(f"file does not exist: {relative_path}") from exc
                if stat.S_ISLNK(st.st_mode):
                    raise WorkspaceIOError("symlink deletion is forbidden")
                if stat.S_ISDIR(st.st_mode):
                    raise WorkspaceIOError("directory deletion is not allowed")
                os.unlink(filename, dir_fd=parent_fd)
            finally:
                os.close(parent_fd)
        else:
            if not target.exists():
                raise WorkspaceIOError(f"file does not exist: {relative_path}")
            if target.is_dir():
                raise WorkspaceIOError("directory deletion is not allowed")
            target.unlink()
        return {"path": str(target.relative_to(self.workspace_root)), "deleted": True}

    def list_dir(self, relative_path: str = ".") -> list[dict[str, Any]]:
        target = self._resolve_scoped_path(relative_path, allow_dot=True)
        if hasattr(os, "O_DIRECTORY"):
            dir_flags = os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW", 0)
            try:
                cur_fd = os.open(self.workspace_root, dir_flags)
            except OSError as exc:
                raise WorkspaceIOError("unable to pin workspace_root directory descriptor") from exc
            try:
                for seg in [p for p in Path(relative_path).parts if p not in ("", ".")]:
                    try:
                        next_fd = os.open(seg, dir_flags, dir_fd=cur_fd)
                    except OSError as exc:
                        raise WorkspaceIOError(f"directory does not exist: {relative_path}") from exc
                    os.close(cur_fd)
                    cur_fd = next_fd
                entries: list[dict[str, Any]] = []
                for name in sorted(os.listdir(cur_fd)):
                    if name == _QUOTA_LOCK_NAME:
                        continue
                    stat_info = os.stat(name, dir_fd=cur_fd, follow_symlinks=False)
                    if stat.S_ISLNK(stat_info.st_mode):
                        continue
                    is_dir = stat.S_ISDIR(stat_info.st_mode)
                    is_reg = stat.S_ISREG(stat_info.st_mode)
                    entries.append({
                        "name": name,
                        "type": "dir" if is_dir else "file",
                        "size": stat_info.st_size if is_reg else 0,
                    })
                return entries
            finally:
                os.close(cur_fd)
        if not target.exists() or not target.is_dir():
            raise WorkspaceIOError(f"directory does not exist: {relative_path}")
        entries = []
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

        def _require_str(args: Arguments, key: str) -> str:
            val = args.get(key)
            if not isinstance(val, str):
                raise WorkspaceIOError(f"argument '{key}' must be a string")
            return val

        def _read(args: Arguments) -> str:
            return self.read_text(_require_str(args, "path"))

        def _list(args: Arguments) -> list[dict[str, Any]]:
            val = args.get("path", ".")
            if not isinstance(val, str):
                raise WorkspaceIOError("argument 'path' must be a string")
            return self.list_dir(val)

        def _write(args: Arguments) -> dict[str, Any]:
            return self.write_text(_require_str(args, "path"), _require_str(args, "content"))

        def _delete(args: Arguments) -> dict[str, Any]:
            return self.delete_file(_require_str(args, "path"))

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
