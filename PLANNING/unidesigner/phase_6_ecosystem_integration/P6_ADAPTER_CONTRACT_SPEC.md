# P6 Adapter Contract & Capability Registry Specification

- **Registry (`src/uniforge/ui_designer/integrations/registry.py`):**
  - `register(adapter, replace=False)` prevents accidental duplicate pillar collisions.
  - `inspect(pillar_id)` returns `UNAVAILABLE` for unregistered pillars without throwing.
  - `health_summary()` reports `total_registered`, `live_operational`, and `available_targets`.
- **Base Helper (`src/uniforge/ui_designer/integrations/adapters/_base.py`):**
  - Centralizes `target_pillar`, `contract_version`, and `supported_operations` validation, plus `_ok()`, `_error()`, and `_make_capability()`.
- **Registered Adapters (`build_default_integration_registry()`):** `unigov`, `uniskill`, `unimemory`, `univerify`, `uniexec`, `unibus`, `uniwatch`, `sovereign_triad`, `deliberation`, `unireview`, `screen_studio` (`11` total).
