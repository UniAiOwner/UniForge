# P7 Threat Model

| Threat ID | Component | Attack Vector / Precondition | Impact | Mitigation | Severity |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **T-01** | `core/contracts.py` | Oversized JSON/YAML or YAML anchor bomb in `from_yaml`/`load_contract_file` | DoS / memory exhaustion | Enforce `512 KB` byte limit + `yaml.safe_load` + dict root check | **MEDIUM** |
| **T-02** | `intelligence/visual_reference.py` | SVG `<!DOCTYPE`/`<!ENTITY` XML bomb or `<script>` / external `href` | XML entity DoS / XSS/SSRF | Reject `<!DOCTYPE`, `<!ENTITY`, `<script>`, event handlers, external refs | **MEDIUM** |
| **T-03** | `android/source_writer.py` | Path traversal (`..`), symlink overwrite, unmanaged file overwrite | Arbitrary file write / corruption | `SafeSourceWriter` resolves root, checks `is_relative_to`, rejects symlinks & unmanaged files | **HIGH** |
| **T-04** | `visual_qa/baseline.py` | Tampered `.approved.json`, non-PNG spoofing, symlink escape | False `VISUAL_PASS` | SHA-256 verification against `.approved.json`, PNG magic bytes, symlink guard | **HIGH** |
| **T-05** | `integrations/adapters/unigov.py` | Replayed `APPROVED` status across different proposal/scope or expired/revoked flag | Governance bypass | Fail-closed proposal/scope binding + explicit `expired`/`revoked` rejection | **CRITICAL** |
| **T-06** | `integrations/adapters/unibus.py` | Nested secret keys (`{"meta": {"token": "..."}}`) in event payload | Secret leakage on event bus | Recursive key inspection across nested dicts/lists + 16 KB bound | **HIGH** |
| **T-07** | `integrations/orchestrator.py` | Idempotency-key replay with mutated payload or symlink escape in `load_report` | Integrity violation / path escape | Payload SHA-256 verification on idempotency cache + `is_relative_to` & symlink guard | **HIGH** |
| **T-08** | `integrations/adapters/uniskill.py` | Untrusted skill manifest promoted via routing/fallback | Untrusted code execution | Explicit `trusted=True` + non-empty `source` gate (`POLICY_REJECTED`) | **HIGH** |
| **T-09** | `integrations/adapters/unimemory.py` | Unapproved/draft write or missing provenance `source_ref` | Knowledge poisoning | `APPROVAL_REQUIRED` + `POLICY_REJECTED` gates; zero direct SQLite writes | **HIGH** |
| **T-10** | `integrations/adapters/uniexec.py` | Fallback to raw subprocess when `bwrap`/sandbox unavailable | Sandbox escape / false isolation claim | Policy check + `CompatUniExecEngine` only; never falls back to raw shell | **CRITICAL** |
