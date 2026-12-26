# P4 `AndroidEngine` & P2 Static Audit Compliance (`WS-14`)

- `AndroidComposeCompiler.generate()` automatically invokes `AndroidEngine().check_compliance(out_root)` and `LayerAuditEngine().audit(bundle.contracts[0], out_root)`.
- Generated projects for `UniRetail`, `UniMed`, and `UniForge` pass `AndroidEngine.check_compliance()` (`android_compliance_passed=True`) and keep `p2_audit_runtime_status=LayerStatus.UNVERIFIED`.
