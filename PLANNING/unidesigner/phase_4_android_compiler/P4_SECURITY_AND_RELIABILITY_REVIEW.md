# P4 Security & Reliability Review (`WS-20`)

- Verified in `test_validation_and_source_writer_security`:
  - Kotlin keyword package segments (`com.class.app`) rejected.
  - Path traversal (`../escape.kt`, `com.example/../evil`) rejected.
  - Symlink overwrite targets rejected (`is_symlink()`).
  - Unmanaged files preserved (`FileExistsError` without `force=True`).
  - Sensitive screens (`UniMed` pharmacy) emit `FLAG_SECURE` + `AlertDialog` destructive confirmation; zero embedded credentials.
