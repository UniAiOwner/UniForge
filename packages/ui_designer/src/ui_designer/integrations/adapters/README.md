# `ui_designer.integrations.adapters`

Concrete P6 cross-pillar adapters bridging `ui_designer` to the UniForge ecosystem. All adapters inherit [`BasePillarAdapter`](_base.py) for shared version, operation, and error normalization.

## Adapters & Key Symbols

- [`_base.py`](_base.py): `BasePillarAdapter`, `module_available()`, `resolve_pillar_symbol()` — dynamic `importlib` resolution and uniform `CONTRACT_INVALID` / `CAPABILITY_UNSUPPORTED` handling.
- [`unigov.py`](unigov.py): `UniGovAdapter` — governance, invariant checks, and fail-closed approval gates.
- [`uniskill.py`](uniskill.py): `UniSkillAdapter` — skill discovery and trust-validated routing.
- [`unimemory.py`](unimemory.py): `UniMemoryAdapter` — provenance-gated knowledge integration (zero direct SQLite writes).
- [`univerify.py`](univerify.py): `UniVerifyAdapter` — formal/static invariant verification.
- [`uniexec.py`](uniexec.py): `UniExecAdapter` — isolated sandbox execution adapter (never fakes sandbox execution).
- [`unibus.py`](unibus.py): `UniBusAdapter` — bounded, secret-free, idempotent event publishing (`_has_forbidden_key()`).
- [`uniwatch.py`](uniwatch.py): `UniWatchAdapter` — read-only drift and invariant monitoring.
- [`sovereign_triad.py`](sovereign_triad.py): `SovereignTriadAdapter` — independent security and code review.
- [`deliberation.py`](deliberation.py): `DeliberationAdapter` — trade-off and council decision adapter.
- [`unireview.py`](unireview.py): `UniReviewAdapter` — independent engineering quality review.
- [`screen_studio.py`](screen_studio.py): `ScreenStudioAdapter` — static preview adapter kept strictly separate from live Android device screenshots.

## Invariants & Limitations

- **Dynamic Availability**: Adapters probe external pillar modules via `module_available()` / `resolve_pillar_symbol()` and return `ADAPTER_UNAVAILABLE` or `TARGET_UNAVAILABLE` when running standalone without the full UniForge monorepo installed.
- **No Secret Leakage**: `UniBusAdapter` rejects payloads containing forbidden secret keys before dispatch.
