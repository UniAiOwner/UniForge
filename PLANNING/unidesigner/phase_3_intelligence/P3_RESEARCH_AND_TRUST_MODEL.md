# E02 Research & Trust Model Specification

- **Module:** `src/uniforge/ui_designer/intelligence/research.py`
- **Trust Tiers:** `T0_UNTRUSTED` < `T1_QUARANTINED` < `T2_CURATED` < `T3_VERIFIED`.
- **URL Policy (`validate_research_source_url`):** HTTPS only + curated host allowlist (`m3.material.io`, `developer.android.com`, `tailwindcss.com`, `w3.org`, `www.w3.org`); rejects `file://` and arbitrary hosts.
- **Injection Defense (`sanitize_retrieved_text`):** Strips comments, `<script>/<style>`, hidden CSS elements, and quarantines prompt-injection payloads to `T1_QUARANTINED` (excluded from default `query()`).
