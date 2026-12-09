# UV-C2 Test Evidence (`UV-C2.8`)

**Execution Environment:** `/home/uniai/.local/venv314/bin/pytest` with `UNICORTEX_BRAIN_MEMORY_DB=/tmp/uniforge_uvc2_disposable.db`

1. **Lint (`ruff check --select E,F,W --ignore E501` on all UV-C2 files):** `All checks passed!` (Exit 0)
2. **UV-C2 Integration & Adversarial Tests (`test_uv_c2_language_parsers.py` + `test_prc03_kotlin_parser.py`):** **21 passed in 11.28s**
3. **Full `UniVerify` Suite (`packages/univerify/tests`):** **125 passed in 26.43s** (`0` skipped)
4. **Full `UniExec` Suite (`packages/uniexec/tests`):** **188 passed, 18 skipped in 3.69s** (18 pre-existing `UNIEXEC_LIVE_CGROUP_PARENT` skips)
5. **Consumer Compatibility (`packages/uniwatch/tests/test_sentinel.py` + `packages/uniskill/tests/contracts/test_phase6_to_8_lifecycle.py`):** **8 passed in 2.54s**
6. **`uniforge doctor`:** **17/17 diagnostic pillars passed**
7. **Protected DB `sha256sum`:**
   - `/home/uniai/.unicortex/brain_memory.db`: `d61a04016e8ba68fe44370e196edf70b376dafcd8d40b3868adabd5f516acc7a` (unchanged)
   - `.unigov/state.db`: `60cce227d7f363cb55deb14e00f31afa290be219114ff22d69873702cdeb6f52` (unchanged)
