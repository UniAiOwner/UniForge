# UV-C2 Security Validation Report (`UV-C2.7`)

**Status:** **VERIFIED (`15 / 15` Adversarial Scenarios Passing)**

| ID | Scenario | Expected Result | Verified Status |
|---|---|---|---|
| `C2-ADV-01` | Kotlin deeply nested syntax | Bounded execution (`SUCCESS`) | **PASS** |
| `C2-ADV-02` | TypeScript deeply nested syntax | Bounded execution (`SUCCESS`) | **PASS** |
| `C2-ADV-03` | Oversized source (>2 MiB) | `INVALID_RESULT` / `INVALID` | **PASS** |
| `C2-ADV-04` | Malformed Kotlin/TS source | `SYNTAX_ERROR` / `FAIL` | **PASS** |
| `C2-ADV-05` | Invalid UTF-8 surrogate | `INVALID_RESULT` / `INVALID` | **PASS** |
| `C2-ADV-06` | Runtime path traversal (`..`) | `INVALID` | **PASS** |
| `C2-ADV-07` | Runtime symlink escape | `INVALID` | **PASS** |
| `C2-ADV-08` | Parser timeout | `TIMEOUT` / `INCOMPLETE` | **PASS** |
| `C2-ADV-09` | Parser crash | `CRASHED` / `INCOMPLETE` | **PASS** |
| `C2-ADV-10` | Missing runtime | `UNAVAILABLE` / `INCOMPLETE` | **PASS** |
| `C2-ADV-11` | Runtime hash tampering | `RUNTIME_HASH_MISMATCH` / `INVALID` | **PASS** |
| `C2-ADV-12` | Source digest mismatch during parse | `INVALID_RESULT` / `INVALID` | **PASS** |
| `C2-ADV-13` | Oversized parser output | `OVERSIZED_PARSER_OUTPUT` / `INVALID_RESULT` | **PASS** |
| `C2-ADV-14` | Malicious `tsconfig.json` | Ignored in `PARSE_ONLY` | **PASS** |
| `C2-ADV-15` | `bwrap` unavailable / host env | `UNAVAILABLE` / `INCOMPLETE`, zero host fallback | **PASS** |
