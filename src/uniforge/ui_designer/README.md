# `src/uniforge/ui_designer` — Compatibility Forwarding Shim

Minimal `__init__.py` shim that forwards legacy imports from `uniforge.ui_designer` to the standalone pillar package under [`packages/ui_designer`](../../../packages/ui_designer/README.md).

## Why This Exists

- Preserves backward compatibility for older scripts or tests importing `uniforge.ui_designer` while keeping all `UiDesigner` source, tokens, Android compilers, and verification gates cleanly isolated in `packages/ui_designer/src/ui_designer/`.
- Zero domain logic lives in this directory.
