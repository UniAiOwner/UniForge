# P2 Security Review

- **Zero Code Execution:** Scanned `.kt`, `.xml`, `.json`, `.yaml` files are read strictly as UTF-8 bytes; never imported, `eval()`ed, or passed to Gradle/shell.
- **Path & Symlink Containment:** `target_path.resolve(strict=True)` establishes the root; symlinks resolving outside `root` are excluded (`test_determinism_and_security_controls`).
- **XML & File-Size Safety:** `AndroidManifest.xml` is parsed with `xml.etree.ElementTree.fromstring` on bounded (`<= 1 MiB`) files; oversized or invalid UTF-8 files are safely recorded in `unreadable_files`.
- **Word-Boundary Precision:** Fixed false positive in `UD-L12-002` where `"reset"` substring matched `"fontFeatureSettings"` by switching to `\b(?:delete|wipe|reset)\b`.
