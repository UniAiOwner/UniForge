# TypeScript Parser Runtime Report (`UV-C2.4`)

**Runtime ID:** `uniexec-typescript-ast`  
**Parser ID:** `typescript-compiler-api`  
**Parser Version:** TypeScript `5.8.3` (`PARSE_ONLY`)  
**Node.js Version:** `v22.22.0`  
**Status:** **PROVISIONED & VERIFIED**

## 1. Provisioned Runtime Layout (POSIX `ext4`)
- Runtime root: `/home/uniai/.local/share/uniexec/runtimes/typescript-ast/`
- Lockfiles: `package.json`, `package-lock.json` (mirrored at `packages/uniexec/runtimes/typescript-ast/`)
- Adapter: `ts_ast_adapter.mjs` (mirrored at `packages/uniexec/runtimes/typescript-ast/ts_ast_adapter.mjs`)
- Manifest: `manifest.json` (SHA-256 tracked files, `node_modules/.bin` symlinks removed for zero-symlink invariant)

## 2. Genuine AST Verification (`PARSE_ONLY`)
`ts_ast_adapter.mjs` invokes `ts.createSourceFile(fileName, sourceText, ts.ScriptTarget.Latest, true, scriptKind)` across `.ts`, `.tsx`, `.d.ts`, `.mts`, `.cts`, extracts `sourceFile.parseDiagnostics` with 1-based line/column spans, and traverses `ts.forEachChild` to count `interfaces`, `type_aliases`, `enums`, `classes`, `functions`, `async_functions`, `imports`, `exports`, `namespaces`, `decorators`, `type_parameters`, and `jsx_elements`. `tsconfig.json` is intentionally ignored in `PARSE_ONLY` mode to prevent host/workspace escape.
