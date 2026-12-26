# P4 Kotlin Code Generation Standards (`WS-12`)

- **Identifier & Package Safety (`android/validation.py`):** Validates dot-separated lowercase packages, rejects Kotlin keywords (`class`, `object`, `fun`, etc.), detects PascalCase normalization collisions (`check_unique_normalized_names`), and escapes XML values.
- **Atomic Ownership-Verified Output (`android/source_writer.py`):** Tracks generated hashes in `generated/compiler_manifest.json`; refuses to overwrite unmanaged files without `force=True`.
