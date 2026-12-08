# UE11 Security Invariant Matrix

| Invariant ID | Security Invariant | Enforcement Point | Verification Test(s) | Gate |
| :--- | :--- | :--- | :--- | :--- |
| **`INV-11-01`** | RPC timeouts never hold `session._lock` or spawn unbounded host workers | `rpc.py`, `session.py` | `ADV-11-01`..`04` | `UE11-G2`, `UE11-G3` |
| **`INV-11-02`** | `CLOSING` denies all new dispatches immediately; `CLOSED` requires full revocation + audit | `session.py` | `ADV-11-05`..`07` | `UE11-G2`, `UE11-G3` |
| **`INV-11-03`** | Signing key creation is atomic (`flock` + temp + `fsync` + `os.replace`); symlinks/bad perms fail closed | `runtime.py` | `ADV-11-08`, `ADV-11-09` | `UE11-G2`, `UE11-G3` |
| **`INV-11-04`** | Workspace quota enforced across gateways and OS processes via `flock` | `io_gateway.py` | `ADV-11-10` | `UE11-G2`, `UE11-G3` |
| **`INV-11-05`** | `read_text()` requires `O_NONBLOCK` + `S_ISREG()`, rejecting FIFOs/sockets/devices | `io_gateway.py` | `ADV-11-11`, `ADV-11-12` | `UE11-G2`, `UE11-G3` |
| **`INV-11-06`** | Audit redaction normalizes casing/separators recursively; checkpoints detect tail truncation | `audit.py`, `runtime.py` | `ADV-11-13`, `ADV-11-14` | `UE11-G2`, `UE11-G3` |
| **`INV-11-07`** | Linux isolation & cgroup v2 limits hold under adversarial load without false skips | `platforms/linux.py`, `cgroups.py` | `ADV-11-15`, `ADV-11-16` | `UE11-G3`, `UE11-G5` |
