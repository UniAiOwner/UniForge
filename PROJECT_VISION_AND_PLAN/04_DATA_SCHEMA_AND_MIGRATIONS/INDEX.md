# 04_DATA_SCHEMA_AND_MIGRATIONS — Data Schema, Indexes & Zero-Downtime Migrations
**Project:** UniForge  
**Architectural Layer:** `LAYER_2_DATA`  
**Dimension Overview:** Normalized SQL/Room tables, foreign keys, compound indexes, and tested schema migration plans.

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
- [01_Room_Database_Schema_and_DDL.md](./01_Room_Database_Schema_and_DDL.md): Room Database Relational Schema & SQL DDL Specification
- [02_SQLCipher_256Bit_Encryption_Spec.md](./02_SQLCipher_256Bit_Encryption_Spec.md): SQLCipher 256-Bit AES Database Encryption Specification
- [03_Entity_Relationships_and_Indexes.md](./03_Entity_Relationships_and_Indexes.md): Entity Relationships, Foreign Key Cascades & Query Indexes
- [04_Zero_Downtime_Migrations_and_Testing.md](./04_Zero_Downtime_Migrations_and_Testing.md): Zero-Downtime Schema Migrations & Room MigrationTestHelper
