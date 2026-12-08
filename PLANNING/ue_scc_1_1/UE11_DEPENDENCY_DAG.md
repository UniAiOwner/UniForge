# UE11 Dependency DAG

```mermaid
flowchart TD
A["T01 Baseline"] --> B["T02 ADR-01 RPC"]
A --> C["T03 ADR-02 Cgroup IO"]
A --> D["T06 Atomic Key"]
A --> E["T07 Quota & S_ISREG"]
B --> F["T04 Session CLOSING"]
F --> G["T05 Bounded RPC"]
D --> H["T08 Audit & Ckpt"]
D --> K["T11 Test Key/WS"]
C --> I["T09 Docs & Contract"]
G --> J["T10 Test RPC/Sess"]
E --> K
H --> L["T12 Test Audit/IO"]
I --> L
J --> M["T13 Adversarial"]
K --> M
L --> M
J --> N["T14 Integration"]
K --> N
L --> N
M --> O["T15 Indep Review"]
N --> O
O --> P["T16 UniVerify Cert"]
P --> Q["T17 Governance"]
Q --> R["T18 Human Approval"]
```

## Critical Path & Parallel Workstreams
- **Critical Path (`10` hops):** `T01 -> T02 -> T04 -> T05 -> T10 -> T13 -> T15 -> T16 -> T17 -> T18`.
- **Parallel Track 1 (RPC & Session):** `T02 -> T04 -> T05 -> T10`.
- **Parallel Track 2 (Key & Audit):** `T06 -> T08 -> T12`.
- **Parallel Track 3 (Workspace I/O):** `T07 -> T11`.
- **Parallel Track 4 (Docs & Contract):** `T03 -> T09 -> T12`.
- **Blocked-Task Propagation Rule:** If `T02` or `T03` is unresolved, downstream `T04`/`T05`/`T09` remain `BLOCKED`; if `T15` (Independent Review) rejects a fix, the target implementation task re-enters remediation before `T16`.
