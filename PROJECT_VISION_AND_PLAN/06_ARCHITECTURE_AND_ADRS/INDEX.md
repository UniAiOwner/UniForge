# 06_ARCHITECTURE_AND_ADRS — Clean Architecture Boundaries & ADR Ledger
**Project:** UniForge  
**Architectural Layer:** `LAYER_2_DATA`  
**Dimension Overview:** Strict module boundaries (:core:domain, :core:data, :feature:*), DI graph, and Architecture Decision Records.

---

### Live Tasks in this Dimension
- [x] **M0-BASE-SYNC** (`COMPLETED`): Data Repositories, Outbox & Cloud Sync
- [x] **M0-BASE-MIGRATIONS** (`COMPLETED`): Database Schema Migration Chains
- [x] **UM2-02** (`COMPLETED`): 02. DB exception taxonomy
- [x] **UM2-03** (`COMPLETED`): 03. Connection manager and explicit modes
- [x] **UM2-04** (`COMPLETED`): 04. Schema migration framework
- [x] **UM2-05** (`COMPLETED`): 05. Transaction and FTS integrity
- [x] **UM2-06** (`COMPLETED`): 06. VFS scan generation and safe pruning
- [x] **UM2-11** (`COMPLETED`): 11. Graph neighborhood retrieval
- [x] **UM2-13** (`COMPLETED`): 13. Temporal schema and migration
- [x] **UM2-14** (`COMPLETED`): 14. Historical fact and FTS synchronization
- [x] **UM2-15** (`COMPLETED`): 15. Atomic JSONL sync
- [x] **UM2-22** (`COMPLETED`): 22. Working-memory lifecycle
- [x] **UM2-25** (`COMPLETED`): 25. Idempotent legacy migration
- [x] **UM2-26** (`COMPLETED`): 26. Backup and restore
- [x] **ISC-P2** (`COMPLETED`): P2. UniMemory 2.0 Certification
- [x] **UF-MA-02** (`COMPLETED`): UF-MA-02: Unified Learning Lifecycle (P1)
- [x] **UF-MA-03** (`COMPLETED`): UF-MA-03: Durable Reflection Persistence (P1)
- [x] **UF-MA-04** (`COMPLETED`): UF-MA-04: Artifact-Bound Verification (P1)
- [x] **UF-MA-05** (`COMPLETED`): UF-MA-05: Progressive Context Contract (P2)
- [x] **UF-MA-06** (`COMPLETED`): UF-MA-06: Agent Turn Ledger (P2)

### Modular Specifications in this Dimension
- [01_Clean_Architecture_Multi_Module_DAG.md](./01_Clean_Architecture_Multi_Module_DAG.md): Multi-Module Clean Architecture Directed Acyclic Graph (DAG)
- [02_Dependency_Injection_Hilt_Contracts.md](./02_Dependency_Injection_Hilt_Contracts.md): Dagger-Hilt Dependency Injection Scopes & Lifetime Contracts
- [03_Architecture_Decision_Records_ADR_Ledger.md](./03_Architecture_Decision_Records_ADR_Ledger.md): Architecture Decision Records (ADR) Ledger
