# 📑 04_System_Boundaries_and_Non_Goals.md — System Boundaries, Scope Limits & Explicit Non-Goals
**Project:** UniForge
**Dimension:** `01_VISION_AND_CONSTRAINTS`
**Architectural Layer:** `LAYER_1_DOMAIN`

---

## 🎯 1. Explicit System Boundaries
- **Antigravity Executes. AiForge Engineers/Assures. UniForge Governs & Verifies. Human Decides.**
- **UniForge Owns:** Local workspace governance (`unigov`), skill routing/execution (`uniskill`), persistent memory (`unimemory`), deterministic verification (`univerify`), sandboxed execution (`uniexec`), IPC/watchdogs (`unibus`, `uniwatch`), code quality (`unireview`), and app UI generation (`ui_designer`).
- **Frozen Scopes:**
  - `UniVerify 2.0` engineering scope is frozen at `UV-C5` (`C4-AC-03` production signing key provisioning requires separate explicit Founder authorization; no `UniVerify 2.1/3.0` expansion without a P0/P1 defect).
  - External KMS remains unprovisioned unless explicitly authorized.

---

## 🚫 2. Strict Non-Goals (Anti-Bloat Invariants)
1. **No Endless Over-Engineering:** Never invent new abstraction layers, duplicate pillars, or speculative frameworks just to raise vanity scores.
2. **No Zombie Duplicates (Anti-Khichdi):** When a superior module or skill replaces a legacy one, delete the legacy duplicate immediately.
3. **No Fake Passes (`Law-000`):** Never use `@Suppress`, silent `except: pass`, weakened assertions, or host-side fallbacks to mask sandbox/test failures.
4. **No Hardcoded Machine Paths:** Zero `/media/uniai` or machine-specific paths in `src/` or `packages/*/src/` (enforced by portability gate).
5. **No Unapproved High-Impact Mutations:** Production keys, DB migrations, and `master` merges require explicit Founder confirmation.
