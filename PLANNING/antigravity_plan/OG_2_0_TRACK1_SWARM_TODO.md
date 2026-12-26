# OG-2.0 Track 1 — Detailed Swarm Todo List & Execution Plan

**Target Repo:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge`  
**Mode:** Strictly scoped Track 1 (`OG-201..OG-205`), zero speculative R&D, zero DAG cycles (`unigov <-> uniskill = 0`).

## Detailed Swarm Todo Checklist

### Lane 1 — `og-compiler-eng` (`packages/unimemory/src/unimemory/objectgraph/`)
- [ ] **T1.1 (`OG-201`)**: Add small-doc bypass threshold helper (`should_bypass_og(node_count, total_tokens, min_tokens=250, min_sections=2)`) so tiny 1–3 node docs avoid 3-pass header framing overhead.
- [ ] **T1.2 (`OG-205`)**: Preserve raw YAML frontmatter in `OGMeta.extra["frontmatter_raw"]` in `compiler.py`, serialize `schema_spec.extra` in `exporter.py`, include sorted `metadata`/`extra`/`schema_spec.extra` in canonical SHA-256 helpers in `models.py` (`v1.1` determinism), and normalize Unicode headings (`unicodedata.normalize("NFKC", ...)`) in `_slugify`.
- [ ] **T1.3 (`OG-202`)**: In `validator.py`, cross-check `OGIndexEntry.roles == OGNode.roles` and `entry.sha256` prefix parity against `node.sha256` when `::index` is present.
- [ ] **T1.4**: Add unit tests in `packages/unimemory/tests/test_objectgraph_parser.py` for frontmatter round-trip, Unicode slugs, and index/node role-parity mismatch detection; run `pytest` + `ruff check`.

### Lane 2 — `og-runtime-sec` (`unibus`, `unigov`, `uniskill`)
- [ ] **T2.1 (`OG-202`)**: Expose canonical `redact_secrets(text: str)` in `packages/unibus/src/unibus/contracts.py` (including `Bearer ` parity) and wire both `unigov` and `uniskill/objectgraph_skill_adapter.py` to it (`0` DAG cycles).
- [ ] **T2.2 (`OG-202`)**: Add `redact_excluded_metadata: bool = True` in `objectgraph_adapter.py` so `OUT_OF_SCOPE` excluded admin items mask hidden node IDs/roles and zero `estimated_tokens`.
- [ ] **T2.3 (`OG-201`)**: Wire small-doc threshold bypass in `objectgraph_adapter.py` (`load_and_select`) so `<= 3`-node / `<= 250`-token docs never suffer negative token overhead.
- [ ] **T2.4 (`OG-203`)**: Add thread-safe `OGSessionCache` keyed by `(resolved_path, st_mtime_ns, st_size)` + Pass-1 cache keyed by `(content_sha256, active_role, query_digest)`, and surface `objectgraph_telemetry` (`cache_hit`, `tokens_saved`, `stale_fallback_count`) in `ProgressiveContextPackage.diagnostics`.
- [ ] **T2.5 (`OG-204`)**: Add budget-aware Pass-2/Pass-3 adaptive `top_k` packing in `objectgraph_adapter.py` using `category_budgets` + `OGIndexEntry.dense_tokens`/`full_tokens` with a 20% closure reserve.
- [ ] **T2.6**: Add regression tests for secret redaction parity, admin metadata masking, session cache hits, and small-doc zero-overhead in `packages/unigov/tests/` & `packages/uniskill/tests/`.

### Lane 3 — `og-qa-gate` (Independent Verification & Benchmark Refresh)
- [ ] **T3.1**: Wait for `og-compiler-eng` and `og-runtime-sec` completion signals.
- [ ] **T3.2**: Run full pytest verification across `packages/unimemory/tests/`, `packages/unigov/tests/`, `packages/uniskill/tests/`, `packages/unibus/tests/` + `ruff check` + `/home/uniai/.local/bin/uniforge doctor`.
- [ ] **T3.3**: Verify updated `test_objectgraph_benchmark_and_security.py` metrics (confirming small-doc overhead `<= 0%`, warm cache hit `< 5ms`, `0` DAG cycles) and refresh `PLANNING/UF_OG_ADAPT_01_BENCHMARK_AND_ASSURANCE_REPORT.md` if numbers improved.
