# UniExec v2.0 Verification Suite

The canonical `packages/uniexec` test suite verifies:
- Default-deny policy evaluation and actor/task identity binding (`test_policy.py`, `test_policy_configuration.py`)
- HMAC-SHA256 capability grant issuance, verification, expiry, and durable SQLite revocation (`test_capabilities.py`, `test_step_a_hardening.py`)
- Host capability broker argument freezing and audit-before-dispatch (`test_broker.py`)
- Execution session lifecycle (`CREATED -> ACTIVE -> CLOSED`) and grant revocation (`test_session.py`)
- Framed JSON RPC protocol validation, duplicate-key/non-finite rejection, replay protection, and handler deadlines (`test_rpc.py`, `test_step_a_hardening.py`)
- SQLite WAL hash-chain audit persistence, tamper detection, and external HMAC-signed checkpoints (`test_audit.py`, `test_step_a_hardening.py`)
- Scoped workspace I/O gateway traversal, symlink, atomic-write, and byte-quota enforcement (`test_step_a_hardening.py`)
- V1 prelude RPC adapters, compatibility engine wrapper, host runtime auto-wiring, and CLI (`test_adapters_and_compat.py`, `test_runtime_and_cli.py`)
- Live Linux Bubblewrap, cgroup v2 (`cpu`, `memory`, `pids`), seccomp denylist, RPC socket FD transfer, and adversarial escape/exhaustion tests (`tests/integration/test_linux_sandbox_live.py`, `tests/integration/test_adversarial_security.py`)

## Live Linux Verification

The 17 live Linux integration & adversarial tests require an explicitly delegated cgroup v2 parent with `cpu`, `memory`, and `pids` controllers enabled:

```bash
UNIEXEC_LIVE_CGROUP_PARENT="/sys/fs/cgroup/user.slice/user-1000.slice/user@1000.service" \
  python -m pytest -v
```

Residual platform/security limits:
- Current Linux seccomp profile uses a high-risk syscall denylist rather than a strict syscall allowlist.
- Block I/O bandwidth/IOPS limits are not enforced at the cgroup layer.
- Windows has no isolation backend and fails closed.
