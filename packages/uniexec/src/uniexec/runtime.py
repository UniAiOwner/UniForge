"""Host-side runtime wiring for UniExec 2.0 durable audit, revocation, and Linux isolation."""
from __future__ import annotations

import os
import secrets
import stat
import sys
from collections.abc import Mapping
from pathlib import Path

from uniexec.adapters import build_uniforge_host_actions
from uniexec.audit import SQLiteAuditSink
from uniexec.backend import ExecutionBackend
from uniexec.broker import ActionHandler, CapabilityBroker, HostAction
from uniexec.capabilities import CapabilityAuthority, SQLiteRevocationStore
from uniexec.compat import CompatUniExecEngine
from uniexec.io_gateway import WorkspaceIOGateway
from uniexec.platforms.linux import LinuxBubblewrapBackend, LinuxSandboxConfig
from uniexec.policy import ExecutionPolicy, PolicyBroker
from uniexec.session import ExecutionSessionManager

_REQUIRED_CGROUP_CONTROLLERS = frozenset({"cpu", "memory", "pids"})

DEFAULT_READ_CAPABILITIES = frozenset({
    "memory.read",
    "beacon.read",
    "verify.read",
    "research.read",
    "repo.read",
})


def discover_delegated_cgroup_parent() -> str | None:
    """Return an explicitly configured or user-slice delegated cgroup v2 parent, or None."""
    for env_var in ("UNIEXEC_CGROUP_PARENT", "UNIEXEC_LIVE_CGROUP_PARENT"):
        candidate = os.environ.get(env_var)
        if candidate and Path(candidate).is_dir():
            return candidate
    if sys.platform != "linux":
        return None
    uid = os.getuid()
    user_slice_parent = Path(
        f"/sys/fs/cgroup/user.slice/user-{uid}.slice/user@{uid}.service"
    )
    if not user_slice_parent.is_dir() or not os.access(user_slice_parent, os.W_OK | os.X_OK):
        return None
    try:
        enabled = set(
            (user_slice_parent / "cgroup.subtree_control")
            .read_text(encoding="ascii")
            .split()
        )
    except OSError:
        return None
    if not _REQUIRED_CGROUP_CONTROLLERS.issubset(enabled):
        return None
    return str(user_slice_parent)


def _load_or_create_signing_key(key_path: Path) -> bytes:
    key_path.parent.mkdir(parents=True, exist_ok=True)
    if key_path.is_symlink():
        raise ValueError("signing key path must not be a symlink")

    lock_path = key_path.with_name(f"{key_path.name}.lock")
    lock_fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        if sys.platform != "win32":
            import fcntl

            fcntl.flock(lock_fd, fcntl.LOCK_EX)
        if key_path.exists() or key_path.is_symlink():
            if key_path.is_symlink():
                raise ValueError("signing key path must not be a symlink")
            fd = os.open(key_path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
            try:
                st = os.fstat(fd)
                if not stat.S_ISREG(st.st_mode):
                    raise ValueError("signing key path must be a regular file")
                if sys.platform != "win32" and (st.st_mode & 0o077) != 0:
                    raise ValueError("signing key permissions must not allow group/other access")
                with os.fdopen(fd, "rb", closefd=False) as handle:
                    raw = handle.read()
            finally:
                os.close(fd)
            if len(raw) < 32:
                raise ValueError("existing signing key must contain at least 32 bytes")
            return raw

        key = secrets.token_bytes(32)
        tmp_path = key_path.with_name(f".{key_path.name}.{secrets.token_hex(8)}.tmp")
        tmp_flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(tmp_path, tmp_flags, 0o600)
        try:
            with os.fdopen(fd, "wb", closefd=False) as handle:
                handle.write(key)
                handle.flush()
                os.fsync(handle.fileno())
        finally:
            os.close(fd)
        os.replace(tmp_path, key_path)
        if hasattr(os, "O_DIRECTORY"):
            dir_fd = os.open(key_path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        return key
    finally:
        if sys.platform != "win32":
            import fcntl

            fcntl.flock(lock_fd, fcntl.LOCK_UN)
        os.close(lock_fd)


def _resolve_sandbox_python() -> str:
    exe = Path(sys.executable).resolve()
    if any(Path(root) == exe or Path(root) in exe.parents for root in ("/usr", "/lib", "/lib64")):
        return str(exe)
    for candidate in ("/usr/bin/python3", "/usr/local/bin/python3"):
        if Path(candidate).is_file():
            return candidate
    return sys.executable


def build_default_compat_engine(
    *,
    state_dir: Path | str | None = None,
    workspace_root: Path | str | None = None,
    allowed_capabilities: frozenset[str] | None = None,
    cgroup_parent: str | None = None,
    backend: ExecutionBackend | None = None,
    action_overrides: Mapping[str, ActionHandler] | None = None,
    allow_unverified_for_testing: bool = False,
    trust_mode: str = "FAIL_CLOSED",
    signing_key: bytes | None = None,
) -> CompatUniExecEngine:
    """Build a fail-closed CompatUniExecEngine wired to SQLite audit, revocation, and RPC."""
    if state_dir is None:
        unicortex_home = Path(
            os.environ.get("UNICORTEX_HOME", str(Path.home() / ".unicortex"))
        )
        resolved_state_dir = unicortex_home / "uniexec"
    else:
        resolved_state_dir = Path(state_dir)
    resolved_state_dir.mkdir(parents=True, exist_ok=True)

    key = signing_key or _load_or_create_signing_key(resolved_state_dir / "signing.key")
    checkpoint_path = resolved_state_dir / "audit.checkpoint"
    audit_sink = SQLiteAuditSink(
        str(resolved_state_dir / "audit.db"),
        signing_key=key,
        checkpoint_path=checkpoint_path,
    )
    if checkpoint_path.exists():
        expected_head = SQLiteAuditSink.load_checkpoint(checkpoint_path, key)
        audit_sink.verify_chain(expected_head=expected_head)
    else:
        audit_sink.save_checkpoint(checkpoint_path)
    revocation_store = SQLiteRevocationStore(resolved_state_dir / "revocations.db")
    authority = CapabilityAuthority(
        key,
        issuer_id="uniexec-host",
        revocation_store=revocation_store,
    )

    actions: list[HostAction] = list(
        build_uniforge_host_actions(overrides=action_overrides)
    )
    if workspace_root is not None:
        actions.extend(WorkspaceIOGateway(workspace_root).build_host_actions())

    broker = CapabilityBroker(authority, tuple(actions), audit_sink=audit_sink)
    session_manager = ExecutionSessionManager(
        authority=authority,
        broker=broker,
        audit_sink=audit_sink,
    )
    caps = (
        allowed_capabilities
        if allowed_capabilities is not None
        else DEFAULT_READ_CAPABILITIES
    )
    policy = ExecutionPolicy(allowed_capabilities=caps)

    resolved_backend = backend
    if resolved_backend is None and sys.platform == "linux":
        resolved_cgroup = cgroup_parent or discover_delegated_cgroup_parent()
        if resolved_cgroup is not None:
            resolved_backend = LinuxBubblewrapBackend(
                LinuxSandboxConfig(
                    cgroup_parent=resolved_cgroup,
                    allow_unverified_for_testing=allow_unverified_for_testing,
                    trust_mode=trust_mode,
                    python_executable=_resolve_sandbox_python(),
                )
            )

    return CompatUniExecEngine(
        policy_broker=PolicyBroker(policy),
        backend=resolved_backend,
        audit_sink=audit_sink,
        session_manager=session_manager,
    )
