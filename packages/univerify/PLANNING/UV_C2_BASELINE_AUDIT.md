# UV-C2 Baseline Audit Report (`UV-C2.1`)

**Campaign:** `UV-C2 — Language Parser Completion`  
**Phase:** `Phase 1 — Forensic Baseline Audit`  
**Date:** `2026-12-09`  
**Status:** **BASELINE RECORDED (Implementation Gated on Founder Review)**

---

## 1. Repository & Git State (`VERIFIED`)

| Field | Value |
|---|---|
| **Repository Root** | `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge` |
| **Active Branch** | `feature/univerify-2.0` |
| **HEAD SHA** | `b0c6880c5ee291ebe4d780863a3635d4d6a6a7c2` |
| **`master` SHA** | `69afa94f1d4b22d1d81840ff334a9d6893af7791` (untouched) |
| **Working Tree** | Contains uncommitted UV-C1, PRC-03, and PRC-06 changes (`dev_logs.txt`, `packages/uniexec/...`, `packages/unigov/...`, `packages/univerify/...`) |

---

## 2. Existing Scanner Architecture & Capability Inventory (`VERIFIED`)

Inspected files:
- `packages/univerify/src/univerify/analysis/orchestrator.py`
- `packages/univerify/src/univerify/analysis/parsers.py`
- `packages/univerify/src/univerify/analysis/models.py`
- `packages/univerify/src/univerify/analysis/lexical.py`
- `packages/uniexec/src/uniexec/platforms/linux.py`
- `packages/uniexec/src/uniexec/trusted_runtime.py`

### Current Language Support Matrix

| Language | File Extensions | Current Mechanism | Actual Capability | Isolation Boundary |
|---|---|---|---|---|
| **Python** | `.py` | `ast.parse` + `tokenize` (`parse_python_ast`) | **AST** | In-process Python stdlib |
| **JavaScript** | `.js`, `.mjs`, `.cjs` | `node --check` (`parse_javascript_syntax`) | **SYNTAX** | **Host subprocess** (`subprocess.run`) — NOT sandboxed |
| **Kotlin** | `.kt`, `.kts` | `kotlinc -d <tmp>` (`parse_kotlin_syntax`, PRC-03) + lexical rules | **SYNTAX + LEXICAL** (PSI **NOT** implemented) | **Host subprocess** (`subprocess.run`) — NOT sandboxed |
| **TypeScript** | `.ts`, `.tsx` | Generic lexical rules only (`orchestrator.py:407-430`) | **LEXICAL** (AST **NOT** implemented; `require_parser=True` -> `INCOMPLETE`) | N/A |
| **Unsupported** | Other extensions | `UNSUPPORTED-LANGUAGE` finding (`orchestrator.py:432-465`) | Fail-closed (`INCOMPLETE` when `require_parser=True`) | N/A |

---

## 3. Kotlin PSI & JVM Forensic Investigation (`VERIFIED`)

| Check | Command / Inspection | Verified Output |
|---|---|---|
| **JVM Availability** | `java -version` | `openjdk version "21.0.12.1"` (`/usr/bin/java`) |
| **Kotlin Compiler** | `/opt/android-studio/plugins/Kotlin/kotlinc/bin/kotlinc -version` | `kotlinc-jvm 2.3.10 (JRE 21.0.12.1+1-1-24.04.4-Ubuntu)` |
| **Kotlin PSI JAR** | `ls -lh /opt/android-studio/plugins/Kotlin/kotlinc/lib/` | `kotlin-compiler.jar` (`57M`), `kotlin-stdlib.jar`, `annotations-13.0.jar`, `kotlin-reflect.jar` (`3.4M`) |
| **PSI Classes Inside JAR** | `zipfile.ZipFile(.../kotlin-compiler.jar)` | `org/jetbrains/kotlin/psi/KtPsiFactory.class` **PRESENT**, `org/jetbrains/kotlin/psi/KtFile.class` **PRESENT**, `org/jetbrains/kotlin/cli/jvm/compiler/KotlinCoreEnvironment.class` **PRESENT**, `com/intellij/openapi/util/Disposer.class` **PRESENT** |
| **Current PSI Usage** | `parsers.py` & `orchestrator.py` | **NONE** — `kotlinc` is only invoked as a host CLI compiler for `SYNTAX-ERROR-KOTLIN`; no PSI nodes (`KtClass`, `KtNamedFunction`, `KtProperty`, etc.) are extracted. |

---

## 4. Node.js & TypeScript Forensic Investigation (`VERIFIED`)

| Check | Command / Inspection | Verified Output |
|---|---|---|
| **Node.js Runtime** | `which node && node --version` | `/home/uniai/.local/bin/node`, `v22.22.0` |
| **npm** | `which npm && npm --version` | `/home/uniai/.local/bin/npm`, `11.21.1` |
| **Global TypeScript** | `which tsc; npm list -g --depth=0` | `tsc` **MISSING**; `typescript` package **NOT installed** globally |
| **Repo TypeScript** | `find . -maxdepth 4 -name "package.json" -o -name "typescript"` | No `package.json` or `typescript` package in `UniForge` |
| **Current TS Parser** | `orchestrator.py:407-430` | **NONE** — falls through to lexical-only (`parser_available=False`, `INCOMPLETE` under `require_parser=True`). |

---

## 5. UniExec Sandbox & Trust-Boundary Forensic Findings (`VERIFIED`)

1. **Python-Only Bootstrap in `LinuxBubblewrapBackend` (`packages/uniexec/src/uniexec/platforms/linux.py`):**
   - `LinuxBubblewrapBackend._build_command()` invokes `<python_executable> -I -c <bootstrap>` with a `seccomp` syscall allowlist (`linux.py:379-396`) that **excludes `execve`** and only mounts `/usr`, `/lib`, `/lib64`, `workspace_ro_dir`, and optional `trusted_runtime_dir`.
   - Therefore, Python inside `bwrap` **cannot** spawn `java` or `node` via `execve`, and the UV-C1 `python-pytest` runtime does **not** provide JVM or Node execution.
2. **Host-Side Subprocess Gap in `parsers.py`:**
   - Currently `parse_javascript_syntax` (`node --check`) and `parse_kotlin_syntax` (`kotlinc`) execute directly on the **host** via `subprocess.run(...)`.
   - Per UV-C2 Section 3.2, untrusted source code **must not** be parsed by unrestricted host processes; JVM and Node parser runtimes require explicitly scoped `UniExec` runtime enablement (read-only `--ro-bind` runtime mount, `--unshare-all` network-off, bounded memory/CPU/timeout, no host `$HOME`).
3. **Path, Symlink & Digest Protections:**
   - `UniVerify`'s `scan_project` and `UniExecAdapter` already enforce workspace path confinement, symlink rejection, and SHA-256 workspace digests, but `parsers.py` does not yet bind parser results to `source_digest` in a unified `ParserResult` contract.

---

## 6. Answers to Forensic Questions (`UV-C2.1`)

1. **Kotlin lexical vs PSI:** Currently uses lexical rules + `kotlinc` CLI syntax check (`PRC-03`); **no PSI parsing**.
2. **Repo Kotlin/PSI deps:** None in `UniForge` repo; present on host at `/opt/android-studio/plugins/Kotlin/kotlinc/lib/kotlin-compiler.jar`.
3. **`kotlinc` & PSI availability:** `kotlinc-jvm 2.3.10` and PSI classes (`KtPsiFactory`, `KtFile`, `KotlinCoreEnvironment`, `Disposer`) are **VERIFIED PRESENT** in `kotlin-compiler.jar`.
4. **Required JVM version:** OpenJDK `21.0.12.1` (`/usr/bin/java`) is installed and verified compatible with `kotlinc-jvm 2.3.10`.
5. **Can existing UniExec execute JVM?** **NO** — `LinuxBubblewrapBackend` currently only runs Python `-I -c` without `execve` or JVM/Node runtime bindings (`BLOCKER / GAP` requiring scoped `UniExec` runtime support).
6. **TypeScript package installed?** **NO** — `typescript` is not installed globally or in the repo.
7. **Node & TS versions:** Node `v22.22.0` (`npm 11.21.1`) installed; TypeScript `N/A (not installed)`.
8. **TS parser API vs Node `--check`:** Neither is used for `.ts`/`.tsx`; TypeScript currently hits lexical fallback only.
9. **Finding normalization:** `StaticFinding` (`univerify/analysis/models.py`) normalizes `rule_id`, `severity`, `file_path`, `line_start`, `line_end`, `language`, `evidence`, `confidence`, `analysis_layer`, `status`.
10. **Error handling:** `parse_python_ast` and `parse_javascript_syntax` return `SYNTAX_ERROR` findings; `parse_kotlin_syntax` returns `SYNTAX-ERROR-KOTLIN` or `PARSER-TIMEOUT-KOTLIN`.
11. **Encoding / BOM / line endings:** Handled via `read_text(encoding="utf-8", errors=...)` in scanner; needs explicit malformed-encoding handling in unified `ParserResult`.
12. **Symlink/path traversal protections:** Enforced in `scan_project` and `UniExecAdapter` prior to analysis; must be preserved in unified parser routing.

---

## 7. Summary of Gaps & Recommended Next Steps (Pre-Implementation Gate)

1. **UniExec Runtime Enablement (Scoped Prerequisite):** Add version-pinned, manifest-verified `kotlin-psi` (JVM + `kotlin-compiler.jar` + minimal Java PSI adapter JAR) and `typescript-ast` (Node `v22.22.0` + pinned `typescript` npm package + JS AST adapter) runtimes on POSIX `ext4` (`~/.local/share/uniexec/runtimes/`), plus scoped `UniExec` Bubblewrap invocation for non-Python trusted parser runtimes (preserving `seccomp`, `--ro-bind`, `--unshare-all`, `RLIMIT_*`, and zero host fallback).
2. **TypeScript Package Provisioning:** Install pinned `typescript` into the isolated `~/.local/share/uniexec/runtimes/typescript-ast/` runtime (`npm install --prefix ...`).
3. **Gate Status:** Phase 1 complete. Ready for Founder review before proceeding to **Phase 2 (`UV_C2_PARSER_CONTRACTS.md`)** and **Phase 3A/3B** runtime implementation.
