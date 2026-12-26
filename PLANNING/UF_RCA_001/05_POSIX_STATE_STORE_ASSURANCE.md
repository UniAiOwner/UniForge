# Phase 5 — Task 5 Assurance & `RISK-02` Determination

- **Target:** `packages/unigov/src/unigov/db.py`
- **Synthetic Migration Probe:** `PRAGMA integrity_check = ok`, `dir_mode = 0o700`, `db_mode = 0o600`, `preserved_project_name = SynthProj`. Live production DBs untouched.
- **`RISK-02` Explicit Answers:**
  1. `ext4` relocation does NOT prevent same-UID reads/writes.
  2. `0o600` does NOT block same-UID processes.
  3. `0o700` dir does NOT block same-UID processes.
  4. Required boundary: dedicated OS service UID / `DynamicUser=` + socket peer-cred auth.
  5. No dedicated service UID boundary exists yet.
- **Determination:** `RISK_02_PARTIALLY_MITIGATED` (`fuseblk` `0o777` & cross-UID exposure mitigated via helper; same-UID exposure remains `OPEN`).
