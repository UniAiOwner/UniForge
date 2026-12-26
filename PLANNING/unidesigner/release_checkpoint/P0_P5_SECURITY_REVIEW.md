# UniUiDesigner P0–P5 Security & Quality Review

**Verdict:** **PASS WITH KNOWN LIMITATION** (Zero secrets, strict path/identifier safety, UniMed `CAMERA` permission gap explicitly documented)

---

## 1. Android Compiler Security (`src/uniforge/ui_designer/android/`)
- **Identifier & Package Validation (`validation.py`):**
  - `validate_package_name()` rejects traversal (`..`, `/`, `\`), single-segment packages, Kotlin keywords, and non-`[a-z][a-z0-9_]*` segments.
  - `to_pascal_identifier()` and `check_unique_normalized_names()` prevent path injection and fail closed on symbol collisions.
  - `enforce_compiler_bounds()` caps screen (`<= 64`) and component (`<= 256`) counts.
- **Output Safety (`source_writer.py`):**
  - `SafeSourceWriter.write_artifacts()` resolves `output_root`, blocks `..` / leading `/` / root escapes (`is_relative_to(root)`), refuses symlink overwrites (`is_symlink()`), refuses overwriting unmanaged files without `force=True`, and writes atomically via `NamedTemporaryFile` + `replace()`.
  - `escape_xml_text()` escapes XML special characters in `AndroidManifest.xml` / string resources.

## 2. Runtime Verification & Visual QA Security (`android/runtime/`, `visual_qa/`)
- **ADB Device Selection (`device.py`):** `select_target_device()` fails closed when zero devices are ready or when multiple ready devices are connected without explicit `--device`.
- **Build & Screenshot Execution (`build.py`, `screenshot.py`):** Subprocess calls use explicit argument lists (no `shell=True`), bounded timeouts (`300s` build, `20s` screencap), path-traversal guards (`..`), and PNG header verification (`\x89PNG\r\n\x1a\n`).
- **Visual Baseline Governance (`visual_qa/baseline.py`):**
  - `_safe_resolve()` blocks `/`, `\`, `..`, root escapes, and symlinks.
  - `approve_baseline()` requires non-empty `approved_by` and valid PNG bytes; captures never auto-promote to baselines.
  - `get_approved_baseline()` verifies SHA-256 hash against `.approved.json` metadata before trusting any baseline.

## 3. UniMed `CAMERA` Permission Finding (Retained Risk)
- **Observed Fact:** For L11-applicable apps such as UniMed (`android.permission.CAMERA` in `compiler.py:143`), `AndroidManifest.xml` declares `CAMERA` permission for intended GS1 DataMatrix scanning, while generated P4 Compose pilot screens do not yet wire CameraX or `shouldShowRequestPermissionRationale`.
- **Verification Behavior:** Both P2 static audit (`layer_audit.py:661-676`) and P5 `PrivacyVerifier` (`privacy.py:52-85`) actively detect and surface this as a `WARN` / least-privilege finding rather than hiding it.
- **Classification:** **Known Limitation / Retained P6+ Risk** — Permission rationale UX and CameraX wiring remain `UNVERIFIED` and out of scope for this stabilization checkpoint.

## 4. Data, Privacy & Secret Hygiene
- Secret signature scan (Google API, Private Key, OpenAI, GitHub, and AWS IAM key patterns) across `src/uniforge/ui_designer/`, `tests/ui_designer/`, and `PLANNING/unidesigner/` returned **0 matches**.
- `uniforge doctor` passed **17/17** diagnostic pillars including `Git Staged Drift & Secrets: Clean`.
- Zero screenshots, `.db` files, or `.pyc` binaries are included in the commit set.
