# Kotlin PSI Runtime Report (`UV-C2.3`)

**Runtime ID:** `uniexec-kotlin-psi`  
**Parser ID:** `kotlin-psi`  
**Parser Version:** `2.3.10`  
**JVM Version:** OpenJDK `21.0.12.1` (`/usr/bin/java`)  
**Status:** **PROVISIONED & VERIFIED**

## 1. Provisioned Runtime Layout (POSIX `ext4`)
- Runtime root: `/home/uniai/.local/share/uniexec/runtimes/kotlin-psi/`
- JAR dependencies (`lib/`):
  - `kotlin-compiler.jar` (`2.3.10`)
  - `kotlin-stdlib.jar` (`2.3.10`)
  - `kotlinx-coroutines-core-jvm.jar`
  - `annotations-13.0.jar`
- Adapter (`adapter/`):
  - `kotlin_psi_adapter.jar` compiled from `packages/uniexec/runtimes/kotlin-psi/KotlinPsiAdapter.java`
- Lockfile & Manifest:
  - `runtime.lock` (mirrored at `packages/uniexec/runtimes/kotlin-psi/runtime.lock`)
  - `manifest.json` (`6` SHA-256 tracked files, verified by `verify_trusted_parser_runtime`)

## 2. Genuine PSI Verification
`KotlinPsiAdapter` initializes `KotlinCoreEnvironment.createForProduction(...)` + `KtPsiFactory` and walks `KtFile` via `PsiRecursiveElementWalkingVisitor`, extracting `KtPackageDirective`, `KtImportDirective`, `KtClass`, `KtObjectDeclaration`, `KtNamedFunction`, `KtProperty`, `KtPrimaryConstructor`, `KtSecondaryConstructor`, `KtTypeParameter`, `KtAnnotationEntry`, `KtLambdaExpression`, `KtIfExpression`/`KtWhenExpression`/`KtForExpression`/`KtWhileExpression`, and `PsiErrorElement` syntax diagnostics with 1-based line/column spans.
