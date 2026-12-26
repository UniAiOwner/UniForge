# UV-C3 UniExec, UniBus & UniWatch Integration Reports (`UV-C3.5`–`UV-C3.7`)

## 1. UniExec End-to-End Integration (`UV-C3.5`)
- `UniGovVerificationAdapter` -> `TestRunner.run_command` -> `UniExecAdapter` (`run_pytest`, `run_unittest`, `run_python_inline`, `run_python_script`) executes all verification inside Bubblewrap (`--ro-bind`, `--unshare-all`, `seccomp`, `cgroup v2`), with `post_workspace_digest == pre_workspace_digest` TOCTOU enforcement (`C3-ADV-20`).

## 2. UniBus Lifecycle Integration (`UV-C3.6`)
- `UniBusLifecyclePublisher` (`unibus_publisher.py`) emits HMAC-signed `univerify.gate.started`, `univerify.gate.completed`, and `univerify.gate.{passed,failed,incomplete}` events verified via `unibus.uds.verify_ipc_payload` (`C3-ADV-12`, `C3-ADV-13`). If UniBus is offline, `UniGovVerificationAdapter` preserves the authoritative decision and records the delivery error in `provenance["bus_errors"]` (`C3-ADV-14`).

## 3. UniWatch Stale-Evidence Invalidation (`UV-C3.7`)
- `UniWatchReverificationAdapter` (`uniwatch_adapter.py`) tracks artifact SHA-256 digests and seen nonces, invalidating prior `PASS` evidence whenever source content changes (`C3-ADV-08`, `C3-ADV-15`) and rejecting stale `artifact_digest` requests (`C3-ADV-07`).
