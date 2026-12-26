# UE-SCC 1.1 — Master Specification: UniExec 2.0 Post-Merge Security Remediation & Re-Certification

**Mission ID:** `UE-SCC-1.1`  
**Repository:** `UniAiOwner/UniForge-2.0`  
**Baseline Branch / SHA:** `master` @ `1402730ca36311162aa9c159283d3905a148ffa0`  
**Target Package:** `packages/uniexec/` (`version = "2.0.0"`)  
**Operating Mode:** Specification-Only (Zero Source/Test/CI/Git Mutations)

---

## 1. Mission Constitution & Scope
- **In-Scope:** Host-side RPC execution containment (`UE11-001`), session `CLOSING`/`FAILED` lifecycle (`UE11-002`), atomic signing-key publication (`UE11-003`), cross-instance/cross-process workspace quota enforcement (`UE11-004`), recursive normalized audit redaction (`UE11-005`), strict regular-file & `O_NONBLOCK` I/O policy (`UE11-006`), external audit checkpoint integration (`UE11-007`), `io.max` wiring contract (`UE11-008`), certification evidence provenance (`UE11-009`), and release governance (`UE11-010`).
- **Non-Goals:** Reopening `UE-SCC 1.0` `GAP-01..08` (already merged in `99ce11e`), adding non-Linux sandboxes, or modifying `UniGov`/`UniMemory`/`UniSkill` core architectures outside `UniExec` integration contracts.
- **Non-Self-Certification Invariant:** Implementation agents never certify their own changes; separate `Adversarial Test Engineer`, `Security Reviewer`, `Independent UniVerify Agent`, and `Final Human Approver` gates are mandatory.
- **Execution Constraints:** Feature branch only; no weakening of fail-closed controls; skipped tests in portable CI are never counted as passed; all `P1`/`P2` review threads must be resolved prior to merge.

## 2. Technical Strategy
1. Resolve 2 architectural decisions (`UE11-T02`: killable host-action worker boundary; `UE11-T03`: `io.max` wiring vs explicit unsupported) before code changes.
2. Serialize shared-file mutations via strict single-owner file assignments (`UE11_FILE_OWNERSHIP_MATRIX.md`).
3. Gate final certification on reproducible portable + privileged Linux CI runs with exact commit provenance.
