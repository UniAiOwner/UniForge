# Phase 2 — Task 2 Assurance (`ProgressiveContextBuilder`)

- **Target:** `packages/unigov/src/unigov/progressive_context.py`
- **Classification:** `source_type.lower() == "skill" or item_id.startswith("skill:")` restricted to `trusted_skill_roots` (`~/.agents/skills`, `~/.gemini/skills`) and doc extensions (`.md`, `.txt`, `.json`, `.yaml`, `.yml`).
- **Adversarial Path Matrix (10/10 verified):**
  - `1_valid_skill`: `SELECTED`
  - `2_nonskill_in_trusted`: `SECURITY_REJECTED`
  - `3_outside_proj`: `SECURITY_REJECTED`
  - `4_dotdot`: `SECURITY_REJECTED`
  - `5_sym_trusted_escape`: `SECURITY_REJECTED`
  - `6_sym_ws_escape`: `SECURITY_REJECTED`
  - `7_abs_inject`: `SECURITY_REJECTED`
  - `8_similar_untrusted`: `SECURITY_REJECTED`
  - `10_py_in_trusted`: `SECURITY_REJECTED`
- **Confidence:** `VERIFIED`
