"""Canonical path confinement and descriptor-relative filesystem boundary for UniGov (UG-004).

A path is not authorized because it looks relative. It is authorized only when its
resolved filesystem target and the actual operation remain inside the explicitly
authorized workspace.
"""

from __future__ import annotations
import logging
import os
import stat
from pathlib import Path, PurePosixPath

logger = logging.getLogger(__name__)

PROTECTED_PATH_SEGMENTS: frozenset[str] = frozenset({".git", ".unigov", ".antigravity"})


class PathConfinementError(ValueError):
    """Raised whenever a path or filesystem operation violates workspace confinement."""


def _validate_workspace_root(
    workspace_root: Path | str | None,
    *,
    expected_root_identity: tuple[int, int] | None = None,
) -> tuple[Path, tuple[int, int]]:
    """Canonicalizes workspace_root and verifies its directory status and inode identity."""
    if workspace_root is None:
        raise PathConfinementError("workspace_root is required (fail-closed)")
    if not isinstance(workspace_root, (str, Path)):
        raise PathConfinementError(f"Invalid workspace_root type: {type(workspace_root).__name__}")

    raw_root = str(workspace_root)
    if not raw_root or not raw_root.strip() or "\x00" in raw_root:
        raise PathConfinementError("workspace_root is empty or contains NUL bytes")

    try:
        canonical_root = Path(raw_root).resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise PathConfinementError(f"Failed to resolve workspace_root '{raw_root}': {exc}") from exc

    try:
        st = os.stat(canonical_root, follow_symlinks=False)
    except OSError as exc:
        raise PathConfinementError(f"Failed to stat workspace_root '{canonical_root}': {exc}") from exc

    if not stat.S_ISDIR(st.st_mode):
        raise PathConfinementError(f"workspace_root is not a directory: '{canonical_root}'")

    identity = (st.st_dev, st.st_ino)
    if expected_root_identity is not None and identity != expected_root_identity:
        raise PathConfinementError(
            f"Workspace root identity changed: expected {expected_root_identity}, got {identity}"
        )

    return canonical_root, identity


def get_root_identity(workspace_root: Path | str | None) -> tuple[int, int]:
    """Returns the canonical (st_dev, st_ino) identity of workspace_root."""
    _, identity = _validate_workspace_root(workspace_root)
    return identity


def _validate_raw_candidate(candidate: str | Path) -> str:
    """Validates raw candidate string for NUL bytes, emptiness, and '..' traversal."""
    if candidate is None or not isinstance(candidate, (str, Path)):
        raise PathConfinementError("Candidate path must be a non-empty str or Path")

    raw = os.fspath(candidate)
    if not raw or not raw.strip():
        raise PathConfinementError("Candidate path cannot be empty or whitespace")
    if "\x00" in raw:
        raise PathConfinementError("Candidate path contains NUL byte")

    posix_parts = PurePosixPath(raw.replace("\\", "/")).parts
    native_parts = Path(raw).parts
    if ".." in posix_parts or ".." in native_parts:
        raise PathConfinementError(f"Path traversal ('..') is forbidden: '{raw}'")

    return raw


def _check_protected_segments(parts: tuple[str, ...], *, allow_internal: bool, raw: str) -> None:
    if allow_internal:
        return
    for seg in parts:
        if seg in PROTECTED_PATH_SEGMENTS:
            raise PathConfinementError(
                f"Access to protected internal path segment '{seg}' is denied: '{raw}'"
            )


def _ensure_no_unresolved_symlink_loop(joined: Path) -> None:
    """Detects symlink loops or broken symlinks on any existing prefix of joined."""
    # Walk from root/anchor down through existing prefixes so ELOOP is caught
    # even when require_exists=False.
    parts = joined.parts
    if not parts:
        return
    cur = Path(parts[0])
    for part in parts[1:]:
        cur = cur / part
        try:
            st = os.lstat(cur)
        except FileNotFoundError:
            break
        except OSError as exc:
            raise PathConfinementError(f"Path stat failed (possible symlink loop) at '{cur}': {exc}") from exc

        if stat.S_ISLNK(st.st_mode):
            try:
                cur.resolve(strict=True)
            except (OSError, RuntimeError) as exc:
                raise PathConfinementError(
                    f"Symlink resolution failed (broken or loop) at '{cur}': {exc}"
                ) from exc


def resolve_confined_path(
    candidate: str | Path,
    workspace_root: Path | None,
    *,
    allow_internal: bool = False,
    require_exists: bool = False,
    reject_hardlinks: bool = True,
    expected_root_identity: tuple[int, int] | None = None,
) -> Path:
    """Resolves candidate and enforces strict confinement inside canonical workspace_root.

    Args:
        candidate: Relative or absolute target path.
        workspace_root: Explicit authorized workspace root directory (required).
        allow_internal: Trusted internal tooling flag to permit .git/.unigov access.
            NEVER pass LLM-controlled or untrusted user flags here.
        require_exists: If True, target must already exist on disk.
        reject_hardlinks: If True, existing regular files with st_nlink > 1 are rejected.
        expected_root_identity: Optional (st_dev, st_ino) to detect workspace root replacement.

    Returns:
        Canonical Path strictly inside canonical workspace_root.
    """
    canonical_root, _ = _validate_workspace_root(
        workspace_root, expected_root_identity=expected_root_identity
    )
    raw = _validate_raw_candidate(candidate)
    cand_path = Path(raw)

    if not cand_path.is_absolute():
        _check_protected_segments(cand_path.parts, allow_internal=allow_internal, raw=raw)
        joined = canonical_root / cand_path
    else:
        joined = cand_path
        try:
            pre_rel = joined.relative_to(canonical_root)
            _check_protected_segments(pre_rel.parts, allow_internal=allow_internal, raw=raw)
        except ValueError as exc:
            logger.debug("Skipping pre-resolve relative check for %s: %s", joined, exc)

    _ensure_no_unresolved_symlink_loop(joined)

    try:
        resolved = joined.resolve(strict=require_exists)
    except (OSError, RuntimeError) as exc:
        raise PathConfinementError(f"Failed to resolve path '{raw}': {exc}") from exc

    if not resolved.is_relative_to(canonical_root):
        raise PathConfinementError(
            f"Path escapes workspace_root '{canonical_root}': '{raw}' -> '{resolved}'"
        )

    if resolved == canonical_root:
        raise PathConfinementError(f"Target path cannot be the workspace root itself: '{raw}'")

    rel_parts = resolved.relative_to(canonical_root).parts
    _check_protected_segments(rel_parts, allow_internal=allow_internal, raw=raw)

    if reject_hardlinks:
        try:
            st = os.lstat(resolved)
        except FileNotFoundError:
            st = None
        except OSError as exc:
            raise PathConfinementError(f"Failed to inspect target '{resolved}': {exc}") from exc

        if st is not None and stat.S_ISREG(st.st_mode) and st.st_nlink > 1:
            raise PathConfinementError(
                f"Hard-linked file target rejected (st_nlink={st.st_nlink}): '{resolved}'"
            )

    return resolved


def canonical_relative_posix(
    candidate: str | Path,
    workspace_root: Path | None,
    *,
    allow_internal: bool = False,
    expected_root_identity: tuple[int, int] | None = None,
) -> str:
    """Returns canonical POSIX path relative to workspace_root after confinement validation."""
    canonical_root, _ = _validate_workspace_root(
        workspace_root, expected_root_identity=expected_root_identity
    )
    resolved = resolve_confined_path(
        candidate,
        canonical_root,
        allow_internal=allow_internal,
        require_exists=False,
        reject_hardlinks=False,
        expected_root_identity=expected_root_identity,
    )
    return resolved.relative_to(canonical_root).as_posix()


def _open_root_fd(
    workspace_root: Path | None,
    *,
    expected_root_identity: tuple[int, int] | None = None,
) -> tuple[int, Path, tuple[int, int]]:
    """Opens canonical workspace_root with O_DIRECTORY | O_NOFOLLOW and verifies identity."""
    canonical_root, identity = _validate_workspace_root(
        workspace_root, expected_root_identity=expected_root_identity
    )
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        root_fd = os.open(canonical_root, flags)
    except OSError as exc:
        raise PathConfinementError(f"Failed to open workspace_root descriptor: {exc}") from exc

    try:
        fd_st = os.fstat(root_fd)
    except OSError as exc:
        os.close(root_fd)
        raise PathConfinementError(f"Failed to fstat workspace_root descriptor: {exc}") from exc

    fd_identity = (fd_st.st_dev, fd_st.st_ino)
    if fd_identity != identity or (
        expected_root_identity is not None and fd_identity != expected_root_identity
    ):
        os.close(root_fd)
        raise PathConfinementError(
            f"Workspace root identity mismatch on open: expected {identity}, got {fd_identity}"
        )

    return root_fd, canonical_root, fd_identity


def _traverse_parent_dir_fd(
    root_fd: int,
    parent_parts: tuple[str, ...],
    *,
    create_parents: bool,
) -> int:
    """Safely walks parent directories from root_fd using O_DIRECTORY | O_NOFOLLOW."""
    dir_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    cur_fd = os.dup(root_fd)
    try:
        for part in parent_parts:
            try:
                next_fd = os.open(part, dir_flags, dir_fd=cur_fd)
            except FileNotFoundError:
                if not create_parents:
                    raise PathConfinementError(f"Parent directory does not exist: '{part}'")
                try:
                    os.mkdir(part, 0o755, dir_fd=cur_fd)
                except FileExistsError as exc:
                    logger.debug("Parent directory segment '%s' already exists: %s", part, exc)
                except OSError as exc:
                    raise PathConfinementError(
                        f"Failed to create parent directory '{part}': {exc}"
                    ) from exc
                try:
                    next_fd = os.open(part, dir_flags, dir_fd=cur_fd)
                except OSError as exc:
                    raise PathConfinementError(
                        f"Unsafe parent directory after mkdir '{part}': {exc}"
                    ) from exc
            except OSError as exc:
                raise PathConfinementError(
                    f"Unsafe parent directory traversal at '{part}' (possible symlink race): {exc}"
                ) from exc
            os.close(cur_fd)
            cur_fd = next_fd
        return cur_fd
    except Exception:
        os.close(cur_fd)
        raise


def _verify_dir_fd_under_root(dir_fd: int, root_identity: tuple[int, int]) -> None:
    """Walks '..' descriptors to verify dir_fd has not been renamed outside workspace_root.

    Note: This narrows the TOCTOU window before os.replace/open, though a concurrent
    hostile rename(2) racing inside the kernel syscall itself remains out of scope for
    userland confinement.
    """
    dir_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    cur_fd = os.dup(dir_fd)
    try:
        while True:
            st = os.fstat(cur_fd)
            if (st.st_dev, st.st_ino) == root_identity:
                return
            next_fd = os.open("..", dir_flags, dir_fd=cur_fd)
            next_st = os.fstat(next_fd)
            if (next_st.st_dev, next_st.st_ino) == (st.st_dev, st.st_ino):
                os.close(next_fd)
                raise PathConfinementError(
                    "Parent directory is no longer inside authorized workspace_root (directory rename detected)"
                )
            os.close(cur_fd)
            cur_fd = next_fd
    except OSError as exc:
        raise PathConfinementError(f"Failed to verify parent directory ancestry: {exc}") from exc
    finally:
        os.close(cur_fd)


def confined_read_text(
    candidate: str | Path,
    workspace_root: Path | None,
    *,
    allow_internal: bool = False,
    reject_hardlinks: bool = True,
    expected_root_identity: tuple[int, int] | None = None,
    encoding: str = "utf-8",
) -> str:
    """Reads a text file strictly via descriptor-relative O_NOFOLLOW traversal.

    Note: Uses O_NONBLOCK | O_NOCTTY so special files (e.g. FIFOs) fail immediately at
    fstat() rather than blocking. Concurrent hostile rename(2) racing inside the kernel
    openat syscall itself remains out of scope for userland confinement;
    _verify_dir_fd_under_root checks ancestry immediately prior to file open.
    """
    root_fd, canonical_root, root_identity = _open_root_fd(
        workspace_root, expected_root_identity=expected_root_identity
    )
    try:
        resolved = resolve_confined_path(
            candidate,
            canonical_root,
            allow_internal=allow_internal,
            require_exists=True,
            reject_hardlinks=reject_hardlinks,
            expected_root_identity=root_identity,
        )
        rel_parts = resolved.relative_to(canonical_root).parts
        parent_fd = _traverse_parent_dir_fd(root_fd, rel_parts[:-1], create_parents=False)
        try:
            _verify_dir_fd_under_root(parent_fd, root_identity)
            open_flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY
            file_fd = os.open(rel_parts[-1], open_flags, dir_fd=parent_fd)
            try:
                st = os.fstat(file_fd)
                if not stat.S_ISREG(st.st_mode):
                    raise PathConfinementError(f"Target is not a regular file: '{resolved}'")
                if reject_hardlinks and st.st_nlink > 1:
                    raise PathConfinementError(
                        f"Hard-linked file target rejected (st_nlink={st.st_nlink}): '{resolved}'"
                    )
                with os.fdopen(file_fd, "r", encoding=encoding, closefd=False) as fh:
                    return fh.read()
            finally:
                os.close(file_fd)
        except OSError as exc:
            raise PathConfinementError(
                f"Descriptor-relative read failed for '{resolved}': {exc}"
            ) from exc
        finally:
            os.close(parent_fd)
    finally:
        os.close(root_fd)


def confined_write_text(
    candidate: str | Path,
    content: str,
    workspace_root: Path | None,
    *,
    allow_internal: bool = False,
    create_parents: bool = True,
    reject_hardlinks: bool = True,
    expected_root_identity: tuple[int, int] | None = None,
    encoding: str = "utf-8",
) -> Path:
    """Atomically writes text via descriptor-relative O_NOFOLLOW traversal and os.replace.

    Atomic & durability semantics:
    - Temp file is created exclusively (O_CREAT | O_EXCL | O_NOFOLLOW) inside parent_fd.
    - Existing target must be a regular file (S_ISREG) with st_nlink <= 1 if reject_hardlinks.
    - Temp file is fsynced before os.replace(src_dir_fd=parent_fd, dst_dir_fd=parent_fd),
      which does not follow symlinks at destination.
    - Parent directory is best-effort fsynced after replace for crash durability.
    - On any failure before replace completes, the temp file is unlinked from parent_fd.
    - Concurrent hostile directory rename(2) racing with the kernel os.replace syscall
      is explicitly outside userland race-free guarantees; _verify_dir_fd_under_root
      checks ancestry immediately prior to os.replace.
    """
    root_fd, canonical_root, root_identity = _open_root_fd(
        workspace_root, expected_root_identity=expected_root_identity
    )
    try:
        resolved = resolve_confined_path(
            candidate,
            canonical_root,
            allow_internal=allow_internal,
            require_exists=False,
            reject_hardlinks=reject_hardlinks,
            expected_root_identity=root_identity,
        )
        rel_parts = resolved.relative_to(canonical_root).parts
        filename = rel_parts[-1]
        parent_fd = _traverse_parent_dir_fd(
            root_fd, rel_parts[:-1], create_parents=create_parents
        )
        try:
            target_mode = 0o644
            inspect_flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY
            try:
                existing_fd = os.open(filename, inspect_flags, dir_fd=parent_fd)
            except FileNotFoundError:
                existing_fd = None
            except OSError as exc:
                raise PathConfinementError(
                    f"Unsafe existing target '{resolved}' (possible symlink race): {exc}"
                ) from exc

            if existing_fd is not None:
                try:
                    st = os.fstat(existing_fd)
                    if not stat.S_ISREG(st.st_mode):
                        raise PathConfinementError(f"Target is not a regular file: '{resolved}'")
                    if reject_hardlinks and st.st_nlink > 1:
                        raise PathConfinementError(
                            f"Hard-linked file target rejected (st_nlink={st.st_nlink}): '{resolved}'"
                        )
                    target_mode = stat.S_IMODE(st.st_mode)
                finally:
                    os.close(existing_fd)

            tmp_name = f".unigov_tmp_{os.getpid()}_{os.urandom(6).hex()}"
            tmp_fd = os.open(
                tmp_name,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                target_mode,
                dir_fd=parent_fd,
            )
            try:
                data = content.encode(encoding)
                view = memoryview(data)
                written = 0
                while written < len(data):
                    n = os.write(tmp_fd, view[written:])
                    if n <= 0:
                        raise OSError("Short write while writing confined temp file")
                    written += n
                os.fsync(tmp_fd)
                os.close(tmp_fd)
                tmp_fd = -1
                _verify_dir_fd_under_root(parent_fd, root_identity)
                os.replace(tmp_name, filename, src_dir_fd=parent_fd, dst_dir_fd=parent_fd)
                try:
                    os.fsync(parent_fd)
                except OSError as exc:
                    logger.debug("Parent directory fsync unsupported or skipped: %s", exc)
            except Exception as exc:
                if tmp_fd >= 0:
                    os.close(tmp_fd)
                try:
                    os.unlink(tmp_name, dir_fd=parent_fd)
                except OSError as unlink_exc:
                    logger.warning("Failed to unlink temp file '%s': %s", tmp_name, unlink_exc)
                if isinstance(exc, PathConfinementError):
                    raise
                raise PathConfinementError(
                    f"Atomic confined write failed for '{resolved}': {exc}"
                ) from exc

            return resolved
        finally:
            os.close(parent_fd)
    finally:
        os.close(root_fd)


def confined_unlink(
    candidate: str | Path,
    workspace_root: Path | None,
    *,
    allow_internal: bool = False,
    reject_hardlinks: bool = True,
    expected_root_identity: tuple[int, int] | None = None,
) -> Path:
    """Safely unlinks a regular file via descriptor-relative O_NOFOLLOW traversal."""
    root_fd, canonical_root, root_identity = _open_root_fd(
        workspace_root, expected_root_identity=expected_root_identity
    )
    try:
        resolved = resolve_confined_path(
            candidate,
            canonical_root,
            allow_internal=allow_internal,
            require_exists=True,
            reject_hardlinks=reject_hardlinks,
            expected_root_identity=root_identity,
        )
        rel_parts = resolved.relative_to(canonical_root).parts
        filename = rel_parts[-1]
        parent_fd = _traverse_parent_dir_fd(root_fd, rel_parts[:-1], create_parents=False)
        try:
            _verify_dir_fd_under_root(parent_fd, root_identity)
            inspect_flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY
            file_fd = os.open(filename, inspect_flags, dir_fd=parent_fd)
            try:
                st = os.fstat(file_fd)
                if not stat.S_ISREG(st.st_mode):
                    raise PathConfinementError(f"Target is not a regular file: '{resolved}'")
                if reject_hardlinks and st.st_nlink > 1:
                    raise PathConfinementError(
                        f"Hard-linked file target rejected (st_nlink={st.st_nlink}): '{resolved}'"
                    )
            finally:
                os.close(file_fd)
            os.unlink(filename, dir_fd=parent_fd)
            return resolved
        except OSError as exc:
            raise PathConfinementError(
                f"Descriptor-relative unlink failed for '{resolved}': {exc}"
            ) from exc
        finally:
            os.close(parent_fd)
    finally:
        os.close(root_fd)
