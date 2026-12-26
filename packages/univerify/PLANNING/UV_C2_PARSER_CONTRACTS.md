# UV-C2 Parser Capability Contracts (`UV-C2.2`)

**Campaign:** `UV-C2 — Language Parser Completion`  
**Phase:** `Phase 2 — Language & Parser Capability Contracts`  
**Status:** **DEFINED**

---

## 1. Capability Taxonomy (Non-Interchangeable)

| Capability | Definition | What It Does **NOT** Mean |
|---|---|---|
| `LEXICAL` | Token/text/regex pattern inspection | Not grammar parsing, not AST, not PSI |
| `SYNTAX` | Grammar-level validity check (e.g. `node --check`) | Not full AST extraction or TypeScript parsing |
| `AST` | Structured Abstract Syntax Tree traversal (`ast.parse`, TypeScript Compiler API `createSourceFile`) | Not full type-checking or cross-module semantic resolution |
| `PSI` | JetBrains/Kotlin Program Structure Interface (`KtFile`, `KtClass`, `KtNamedFunction`, etc.) | Not full Kotlin JVM bytecode/type resolution (`SEMANTIC`) |
| `SEMANTIC` | Full type checking, symbol resolution, and cross-file binding | Out of minimum scope for UV-C2 (`PARSE_ONLY` / `PSI` structural) |

---

## 2. Language Contracts Matrix

| Field | Python | JavaScript | Kotlin | TypeScript |
|---|---|---|---|---|
| **Language ID** | `python` | `javascript` | `kotlin` | `typescript` |
| **Extensions** | `.py` | `.js`, `.mjs`, `.cjs` | `.kt`, `.kts` | `.ts`, `.tsx`, `.d.ts` |
| **Parser Implementation** | Python stdlib `ast` + `tokenize` | Node.js `--check` (`parse_javascript_syntax`) | `KotlinPsiAdapter` (`KtPsiFactory` + `KotlinCoreEnvironment` via `kotlin-compiler.jar`) | Official TypeScript Compiler API (`ts.createSourceFile`, `PARSE_ONLY`) |
| **Parser Version** | Python `3.14.10` / `3.12.3` | Node `v22.22.0` | Kotlin PSI `2.3.10` | TypeScript `5.x` (pinned in `package-lock.json`) |
| **Runtime Type & Version** | Host/Sandbox Python `3.12+` | Node `v22.22.0` | OpenJDK `21.0.12.1` + `kotlin-psi` trusted runtime | Node `v22.22.0` + `typescript-ast` trusted runtime |
| **Capability Level** | `AST` | `SYNTAX` | `PSI` | `AST` (`PARSE_ONLY`) |
| **Input Contract** | UTF-8 text <= 2 MiB, `source_digest` SHA-256 | UTF-8 text <= 2 MiB, `source_digest` SHA-256 | UTF-8 text <= 2 MiB, `source_digest` SHA-256 | UTF-8 text <= 2 MiB, `source_digest` SHA-256 |
| **Output Schema** | `ParserResult` v1.0 | `ParserResult` v1.0 | `ParserResult` v1.0 | `ParserResult` v1.0 |
| **Timeout Policy** | 5s | 5s | 15s (JVM cold start + parse inside `bwrap`) | 10s (`bwrap`) |
| **Resource Limits** | Bounded AST depth/size | `RLIMIT_AS`, `bwrap` | `RLIMIT_AS` (2 GiB JVM virtual), `-Xmx512m`, `RLIMIT_CPU=15s`, `RLIMIT_NOFILE=128`, `--unshare-all` | `RLIMIT_AS` (1 GiB), `--max-old-space-size=256`, `RLIMIT_CPU=10s`, `--unshare-all` |
| **Isolation & Integrity** | In-process `ast.parse` (no code execution) | Isolated `bwrap` (`node --check`) | Read-only `--ro-bind` `kotlin-psi` runtime + SHA-256 `manifest.json` verification before `bwrap` | Read-only `--ro-bind` `typescript-ast` runtime + SHA-256 `manifest.json` verification before `bwrap` |
| **Unsupported / Missing** | `INCOMPLETE` if `require_parser` | `INCOMPLETE` if missing & `require_parser` | `INCOMPLETE` if `kotlin-psi` runtime missing; `INVALID` if tampered | `INCOMPLETE` if `typescript-ast` runtime missing; `INVALID` if tampered |

---

## 3. Unified `ParserResult` & Status Mapping

`ParserResult.status` values:
- `SUCCESS` -> Maps to `PASS` (unless lexical/AST security findings fail)
- `SYNTAX_ERROR` -> Maps to `FAIL` (`SYNTAX-ERROR-*` `CRITICAL` finding)
- `UNAVAILABLE` / `TIMEOUT` / `CRASHED` -> Maps to `INCOMPLETE` (fail-closed)
- `UNSUPPORTED` -> Maps to `INCOMPLETE` when `require_parser=True`, else explicit `UNSUPPORTED-LANGUAGE`
- `INVALID_RESULT` -> Maps to `INVALID` (tampered runtime, malformed JSON, oversized output, or `source_digest` mismatch)

Decision precedence remains strictly unchanged: `INVALID > FAIL > INCOMPLETE > PASS`.
