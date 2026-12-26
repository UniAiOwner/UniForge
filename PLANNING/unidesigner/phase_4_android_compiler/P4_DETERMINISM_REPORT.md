# P4 Determinism Report (`WS-19`)

- `test_compile_and_generate_android_new_mode_determinism_and_cli` compiles the identical `UniRetail` UDCBundle twice and asserts byte-for-byte identical `(rel_path, sha256)` tuples across all generated artifacts.
- Wall-clock timestamps are excluded from generated Kotlin and manifest files.
