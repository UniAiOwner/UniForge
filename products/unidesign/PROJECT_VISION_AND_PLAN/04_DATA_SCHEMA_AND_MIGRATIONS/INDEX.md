# 04_DATA_SCHEMA_AND_MIGRATIONS — Data Schema, Indexes & Zero-Downtime Migrations
**Project:** UniDesign  
**Architectural Layer:** `LAYER_2_DATA`  
**Dimension Overview:** Normalized SQL/Room tables, foreign keys, compound indexes, and tested schema migration plans.

---

### Live Tasks in this Dimension
- [x] **P2.0-DB-01** (`COMPLETED`): Reconcile Test Inventory
- [x] **P2.1-TK-01** (`COMPLETED`): Validate Token Registry
- [x] **P7-MODULE-01** (`COMPLETED`): Domain Mapping and Compatibility
- [x] **P7.1-01** (`COMPLETED`): Author Consumer-Domain Fit Mapping
- [x] **P7.3-01** (`COMPLETED`): Define Versioning and Compatibility Policy

### Modular Specifications in this Dimension
- [01_Room_Database_Schema_and_DDL.md](./01_Room_Database_Schema_and_DDL.md): Room Database Relational Schema & SQL DDL Specification
- [02_SQLCipher_256Bit_Encryption_Spec.md](./02_SQLCipher_256Bit_Encryption_Spec.md): SQLCipher 256-Bit AES Database Encryption Specification
- [03_Entity_Relationships_and_Indexes.md](./03_Entity_Relationships_and_Indexes.md): Entity Relationships, Foreign Key Cascades & Query Indexes
- [04_Zero_Downtime_Migrations_and_Testing.md](./04_Zero_Downtime_Migrations_and_Testing.md): Zero-Downtime Schema Migrations & Room MigrationTestHelper
