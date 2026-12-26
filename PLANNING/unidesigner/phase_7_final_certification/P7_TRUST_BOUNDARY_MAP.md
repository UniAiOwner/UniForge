# P7 Trust Boundary Map

```
External UDC/YAML/JSON ─(T-01: 512KB + safe_load + Pydantic extra=forbid)─> UniDesignContract
External SVG/PNG/JPEG  ─(T-02: DOCTYPE/script/pixel-limit checks)─────────> VisualReferenceProfile
UDC + IR               ─(P4 validation.py: pkg/ident/bounds)──────────────> SafeSourceWriter ─(T-03: root+symlink)─> Android Project
ADB Screencap PNG      ─(PNG header + device serial + SHA-256)────────────> VisualBaselineManager ─(T-04: .approved.json)─> VisualDiff
Workflow Request       ─(T-07: payload-bound idempotency)─────────────────> IntegrationOrchestrator
  ├─> UniGovAdapter    ─(T-05: fail-closed + proposal/scope binding)──────> unigov.auditor / sentinel
  ├─> UniSkillAdapter  ─(T-08: manifest + trusted=True)───────────────────> uniskill.router
  ├─> UniMemoryAdapter ─(T-09: APPROVED + source_ref provenance)──────────> unimemory.engine.get_engine()
  ├─> UniVerifyAdapter ─(is_passed + artifact bounds)─────────────────────> univerify.Gatekeeper
  ├─> UniExecAdapter   ─(T-10: no raw shell fallback)─────────────────────> uniexec.runtime
  ├─> UniBusAdapter    ─(T-06: recursive secret scrub + 16KB + ui.*)──────> unibus.UniBus
  ├─> UniWatchAdapter  ─(read-only SHA-256 drift)─────────────────────────> uniwatch.audit_file
  └─> Triad/Delib/Review/ScreenStudio ─(independent attribution; no self-approval)
```
