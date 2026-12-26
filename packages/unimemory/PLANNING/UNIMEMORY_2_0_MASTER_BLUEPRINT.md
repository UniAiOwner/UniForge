> **Repository reconciliation notice (2026-12-18):** This blueprint is the historical UniMemory 2.0 design baseline. Its original phase inventory and implementation-status statements predate the current UM-PIE/UPIS implementation and must not be treated as a live source inventory. For the current repository fit, graph-intelligence placement and revised execution sequence, consult [UM-GIF Repository Fit Audit](UM_GIF_REPOSITORY_FIT_AUDIT.md) and [UM-GIF Master Plan](UM_GIF_MASTER_PLAN.md).

# **UniMemory 2.0 — Master Engineering Blueprint & Execution Plan**

**Design objective:** UniMemory ko ek reliable, deterministic, offline-first Cognitive Memory Engine mein evolve karna — jo information ko sirf store aur search na kare, balki uski provenance, validity, history, relevance aur future usefulness ko bhi manage kare.

Meri recommendation hai ki hum existing UniMemory ko rewrite nahi karenge. Current SQLite + WAL + FTS5 + structured graph + Python AST foundation preserve karenge. Uske upar integrity, security, retrieval intelligence aur memory lifecycle capabilities systematically build karenge.

**Target architecture**

# **UniMemory 2.0**

Deterministic · Offline-first · SQLite-native · Auditable

**Memory Integrity**

DB · schema · transactions · recovery

**Memory Security**

Beacon · path boundaries · access policy

**Cognitive Retrieval**

FTS5 · graph · ranking · context fusion

**Memory Intelligence**

Procedural · episodic · consolidation

**Temporal Knowledge**

Valid-time · transaction-time · provenance

**Reliability & Evaluation**

Migration · recovery · benchmarks · CI

UniMemory Engine API

Working · Episodic · Semantic · Procedural · Codebase VFS · Beacon

SQLite / WAL / FTS5 / Structured Graph / Deterministic Ranking

## **1. Starting point: verified baseline**

Antigravity ke Phase 0 report ke mutabik:

- Branch: `master`
- Commit: `09a4fbe0978aebe292f646ed1fdda73d57a6ee2e`
- UniMemory package working tree clean.
- Existing tests: 23 passed.
- Ruff: 19 errors.
- Existing package: Python 3.11+, SQLite-based architecture.&#x20;

  Pasted text(6).txt



Forensic report ne VFS pruning, Beacon path confinement, DB read-only fallback, semantic graph retrieval, temporal history, JSONL import, hybrid ranking, procedural memory gap aur migration reliability ko key issues identify kiya hai.&#x20;

Pasted text(6).txt



**Important:** 23 passing tests current baseline hain, future correctness ka proof nahi. Har phase mein naye regression, integration aur failure tests add honge.

## **2. Phase dependency map**

1. **Phase 0 — Forensic baseline & design freeze**

   Reported complete

   Source reconciliation, defect register, branch baseline, architecture decisions.
2. **Phase 1 — Integrity & Security**

   P0 · Must precede feature expansion

   Database integrity, Beacon security, VFS correctness, schema migrations.
3. **Phase 2 — Cognitive Retrieval & Temporal Knowledge**

   P1

   Graph scaling, bitemporal history, retrieval fusion, deterministic relevance.
4. **Phase 3 — Memory Intelligence**

   P1–P2

   Procedural memory, episodic recurrence, working-memory policies, consolidation.
5. **Phase 4 — Reliability & Certification**

   P2 · Release gate

   Migration recovery, stress tests, benchmarks, CI, documentation and certification.

Dependency rule: Phase 2 ko Phase 1 ke database and schema contracts par build karna hai. Phase 3 ko Phase 2 ke provenance, retrieval and temporal contracts use karne hain. Phase 4 sabhi phases ke behavior ko verify karega.

# **Phase 0 — Forensic Baseline & Design Freeze**

Reported complete · No code changes

Is phase ka purpose hai ensure karna ki implementation ke dauran koi important existing behavior accidentally break na ho.

### **0.1 Baseline freeze**

Record karne wali cheezein:

| Item            | Frozen value |
| --------------- | ------------ |
| Repository      | UniForge     |
| Baseline branch | master       |
| Baseline SHA    | `09a4fbe...` |
| Package version | `2026.1.0`   |
| Existing tests  | 23 passed    |
| Existing lint   | 19 errors    |
| Python baseline | 3.11+        |

Phase 0 report ke mutabik working tree mein doosri planning files modified/untracked thi, lekin UniMemory package clean tha. Isliye future branch creation se pehle complete repository status dobara check karna hoga.&#x20;

Pasted text(6).txt



### **0.2 Design freeze documents**

`packages/unimemory/PLANNING/` ke andar ye documents create hone chahiye:

| Document                    | Purpose                                        |
| --------------------------- | ---------------------------------------------- |
| `00_MASTER_VISION.md`       | UniMemory 2.0 purpose and boundaries           |
| `01_ARCHITECTURE.md`        | Component architecture                         |
| `02_DATABASE_DESIGN.md`     | Tables, indexes, transactions                  |
| `03_MEMORY_MODEL.md`        | Six memory domains and lifecycle               |
| `04_RETRIEVAL_ENGINE.md`    | Retrieval and scoring specification            |
| `05_SECURITY_MODEL.md`      | Beacon and filesystem security                 |
| `06_TEMPORAL_MODEL.md`      | Valid-time and transaction-time                |
| `07_MIGRATION_STRATEGY.md`  | Schema and legacy migrations                   |
| `08_TEST_STRATEGY.md`       | Unit, integration, adversarial and scale tests |
| `09_PHASE_ROADMAP.md`       | Execution dependencies and gates               |
| `10_ACCEPTANCE_CRITERIA.md` | Objective completion rules                     |
| `11_DECISION_LOG.md`        | Architecture decisions and rationale           |

**Phase 0 exit criteria:** Existing forensic findings mapped to design decisions, all unresolved assumptions listed, baseline reproducible. Reported Phase 0 ko complete maana ja sakta hai, lekin implementation se pehle repository state recheck mandatory hai.

# **Phase 1 — Integrity & Security Foundation**

P0 · Highest priority

**Goal:** UniMemory kabhi silently corrupted state accept na kare, incomplete scan ko deletion na samjhe, aur mission boundaries ko bypass na kiya ja sake.

Phase 1 mein chaar major engineering workstreams honge.

## **1A. Database Integrity Engine**

**Current problem:** `db.py` write-open failure par silent read-only fallback karta hai; read-only connection mein `immutable=1` active WAL database ke liye stale snapshot risk create karta hai. PRAGMA errors bhi swallow ho sakte hain. Schema migration versioning absent hai.&#x20;

Pasted text(6).txt



### **Proposed architecture**

`db.py` ko gradually separate responsibilities mein divide karna:

```
unimemory/
  db.py
  database/
    connection.py
    pragmas.py
    transactions.py
    migrations.py
    integrity.py
    exceptions.py
```

Existing public API ko compatibility adapter ke through preserve karna. Internal code ko direct connection creation se gradually central connection manager par move karna.

### **A. Connection lifecycle**

Ek central `DatabaseManager`:

- Connection creation and closure.
- Explicit read/write mode.
- WAL configuration.
- Busy timeout.
- Foreign-key enforcement.
- Transaction boundaries.
- Connection health.
- Error classification.

Suggested connection modes:

| Mode          | Behavior                             |
| ------------- | ------------------------------------ |
| `READ_WRITE`  | Normal application operation         |
| `READ_ONLY`   | Explicit read-only connection        |
| `MAINTENANCE` | Migrations, repair, integrity checks |

**Critical rule:** Write access fail ho to system automatically read-only mode mein downgrade nahi hoga. Caller ko explicit `DatabaseUnavailableError` ya `DatabasePermissionError` milega.

Read-only operation allowed ho sakta hai, lekin sirf jab caller ne explicitly read-only mode request kiya ho.

### **B. Error taxonomy**

Generic exceptions ke badle:

```
UniMemoryError├── DatabaseError│   ├── DatabaseUnavailableError│   ├── DatabasePermissionError│   ├── DatabaseLockedError│   ├── DatabaseCorruptionError│   └── SchemaVersionError├── MemoryValidationError├── MemoryNotFoundError├── MigrationError└── RetrievalError
```

Exception handling policy:

- Expected errors: classify and return structured result.
- Unexpected errors: preserve original exception and traceback.
- Recovery failures: surface both original and recovery errors.
- No `except Exception: pass` in critical paths.

### **C. Schema versioning**

New internal table:

```
CREATE TABLE schema_migrations (
    version INTEGER PRIMARY KEY,
    migration_id TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL,
    checksum TEXT NOT NULL,
    applied_at TEXT NOT NULL,
    execution_duration_ms INTEGER,
    status TEXT NOT NULL
);
```

Design rules:

1. Migration version strictly increasing.
2. Every migration has stable ID and checksum.
3. Applied migration silently repeat nahi hogi.
4. Schema checksum mismatch detect hoga.
5. Migration failure par transaction rollback where SQLite supports transactional DDL.
6. Non-transactional or multi-step operations ke liye explicit recovery procedure.
7. Existing database ko fresh installation jaisa treat nahi karna.

### **D. Integrity diagnostics**

`doctor()` ko real health checker banana:

| Check                      | Expected                |
| -------------------------- | ----------------------- |
| SQLite `integrity_check`   | `ok`                    |
| Foreign key check          | No violations           |
| Schema version             | Supported               |
| Required tables            | Present                 |
| Required indexes           | Present                 |
| FTS5 integrity             | Valid                   |
| FTS source synchronization | No unexplained mismatch |
| WAL state                  | Valid/readable          |
| Read test                  | Successful              |
| Write test                 | Controlled and isolated |
| Migration ledger           | Consistent              |

Diagnostic command ko database modify nahi karna chahiye. Write capability test ke liye isolated temporary transaction/table ya disposable database use karna.

### **E. Transaction API**

Critical operations ke liye atomic transaction wrapper:

```
with db.transaction(write=True):    ...
```

Nested transaction support ke liye SQLite savepoints use karna. Transaction ownership aur connection threading policy documented honi chahiye.

**Acceptance criteria**

- Write failure silent downgrade nahi karta.
- Explicit read-only connection active WAL changes ko incorrectly ignore nahi karta.
- Migration version recorded and verified.
- Injected transaction failure par partial memory records nahi bante.
- Database lock handling bounded timeout aur clear error deta hai.
- `doctor()` FTS, schema, integrity aur permissions accurately report karta hai.

## **1B. Beacon Security Engine**

**Current problem:** Path matching substring aur filename matching par depend karta hai; canonical path resolution aur root confinement absent hai. Active Beacon absent hone par `check_drift()` permissive `allowed=True` return karta hai.&#x20;

Pasted text(6).txt



Beacon ko sirf mission note nahi, balki **scoped execution-boundary policy** ke roop mein define karna hoga.

### **A. Beacon security model**

Proposed structure:

```
Beacon
├── Identity
│   ├── beacon_id
│   ├── project_id
│   └── owner_id
├── Mission
│   ├── objective
│   ├── constraints
│   └── success_criteria
├── Scope
│   ├── allowed_roots
│   ├── allowed_paths
│   └── forbidden_paths
├── Policy
│   ├── require_active
│   ├── fail_closed
│   └── allowed_operations
├── Lifecycle
│   ├── ACTIVE
│   ├── PAUSED
│   ├── COMPLETED
│   └── REVOKED
└── Audit
    ├── created_at
    ├── activated_at
    ├── updated_at
    └── transition_history
```

### **B. Canonical path algorithm**

Path check ke liye:

1. Input path normalize karo.
2. Relative path ko declared project root ke against resolve karo.
3. Existing filesystem paths par symlink resolution perform karo.
4. Resolved path ko canonical allowed root ke against verify karo.
5. `..` traversal reject karo.
6. Absolute path tabhi accept ho jab explicitly configured root ke andar ho.
7. Path separators aur platform-specific behavior handle karo.
8. Non-existent targets ke liye existing parent directories resolve karke remaining components safely validate karo.

Core invariant:

\\[ \operatorname{ResolvedPath} \in \operatorname{AllowedRoot} \\]

Sirf string prefix check sufficient nahi hai. For example, `/project-safe-evil` ko `/project-safe` ke andar accept nahi karna.

**TOCTOU consideration:** Path validation ke baad filesystem entry change ho sakti hai. High-risk operations mein validation aur actual file operation ke beech race prevent karne ke liye platform-appropriate directory-relative operations and no-follow semantics use karne honge. Python-level `resolve()` alone har adversarial race solve nahi karta.

### **C. Fail-closed behavior**

Do operating modes:

- `STRICT`: active Beacon required; missing/invalid Beacon means deny.
- `OPTIONAL`: Beacon absent hone par policy explicitly says unrestricted or caller-defined behavior.

Default execution-sensitive mode `STRICT` hona chahiye.

`check_drift()` result ko boolean se structured result mein evolve karna:

```
DriftResult(    allowed=False,    reason="ACTIVE_BEACON_REQUIRED",    beacon_id=None,    matched_rule=None,)
```

### **D. Policy separation**

Beacon mission context aur security enforcement ko conceptually separate rakhna:

- Beacon Manager: mission state and milestones.
- Scope Validator: filesystem path validation.
- Policy Evaluator: allow/deny decisions.
- Audit Logger: decisions and transitions.

### **E. Adversarial test suite**

| Scenario                           | Expected                       |
| ---------------------------------- | ------------------------------ |
| `../outside.txt`                   | Deny                           |
| Absolute path outside root         | Deny                           |
| Symlink pointing outside           | Deny                           |
| Prefix-confusion directory         | Deny                           |
| Empty Beacon in strict mode        | Deny                           |
| Revoked Beacon                     | Deny                           |
| Paused Beacon                      | Policy-dependent explicit deny |
| Valid in-root file                 | Allow                          |
| Race between validation and access | No unauthorized access         |

**Acceptance criteria:** Path validation bypass ke reproducible cases zero; all policy outcomes explicit; Beacon state transitions audited.

## **1C. Codebase VFS Integrity**

**Current problem:** `max_files` hit hone par scan incomplete ho sakta hai, lekin pruning unscanned existing files ko deleted maan sakti hai.&#x20;

Pasted text(6).txt



Yeh sirf performance limitation nahi; memory index integrity issue hai.

### **A. Indexing ko generation-based banana**

Proposed tables:

```
CREATE TABLE vfs_index_runs (
    run_id TEXT PRIMARY KEY,
    root_path TEXT NOT NULL,
    started_at TEXT NOT NULL,
    completed_at TEXT,
    scan_status TEXT NOT NULL,
    scanned_count INTEGER NOT NULL DEFAULT 0,
    skipped_count INTEGER NOT NULL DEFAULT 0,
    truncated INTEGER NOT NULL DEFAULT 0,
    error_count INTEGER NOT NULL DEFAULT 0
);
```

`codebase_symbols_vfs` mein `last_seen_run_id` add karna.

### **B. New indexing workflow**

```
START INDEX RUN
      |
      v
SCAN FILES
      |
      v
HASH + EXTRACT SYMBOLS
      |
      v
UPSERT INDEXED RECORDS
      |
      v
SCAN COMPLETE?
   /       \
 NO         YES
 |           |
SKIP       PRUNE ONLY
PRUNING    AFTER VERIFIED
 |           |
REPORT     COMMIT
TRUNCATED
```

### **C. Safe pruning rule**

Deletion tabhi consider hogi jab:

- Scan complete ho.
- Correct project root scan hua ho.
- No global scan error.
- No file-limit truncation.
- File exclusions known hon.
- Root identity unchanged ho.

**Incomplete scan = no pruning.**

Agar scan incomplete hai to old index preserve rahega, aur result mein explicit `truncated=True` report hoga.

### **D. File indexing policy**

Configurable:

- `max_files`
- `max_file_size_bytes`
- `excluded_directories`
- `excluded_extensions`
- `follow_symlinks`
- `max_scan_duration`
- `max_symbols_per_file`

Har skipped file ka reason record hona chahiye. Quietly ignore karna avoid karna.

### **E. Future language support**

Abhi Python AST reliable extraction ka foundation hai; Kotlin, TypeScript, Rust, SQL regex-based extraction ki limitations hain.

Recommended evolution:

1. Existing Python AST parser preserve.
2. Non-Python extractors ko independent adapters banana.
3. Parser capability metadata add karna.
4. Future mein Tree-sitter optional adapter evaluate karna.
5. Parser failure par source file ko deleted ya empty-indexed mark nahi karna.

**Acceptance criteria**

- 2,500-file test with `max_files=100` existing records delete nahi karta.
- Rename/delete detection only complete scans par.
- Repeated indexing idempotent.
- Interrupted indexing ke baad index usable.
- Symlink and root-boundary tests pass.
- Parser failure existing valid index ko destroy nahi karta.

## **1D. Phase 1 Integration Gate**

Phase 1 tab complete hoga jab teen workstreams separately pass karein aur combined engine tests bhi pass hon.

| Gate        | Minimum evidence                                             |
| ----------- | ------------------------------------------------------------ |
| DB          | Transaction rollback, WAL, read-only, migration tests        |
| Beacon      | Traversal, symlink, missing Beacon tests                     |
| VFS         | Truncation, delete, rename, interruption tests               |
| Integration | Beacon + VFS + DB combined workflow                          |
| Regression  | Existing 23 tests pass                                       |
| Lint        | New and changed files Ruff clean; ideally full package clean |

**Phase 1 deliverable:** UniMemory Integrity & Security Foundation v2.0.

# **Phase 2 — Cognitive Retrieval & Temporal Knowledge**

P1 · Core intelligence upgrade

**Goal:** UniMemory ko lexical search plus graph traversal se deterministic, explainable, multi-tier retrieval engine banana.

Is phase mein two major engines honge:

1. Temporal Knowledge Engine
2. Retrieval Fusion Engine

## **2A. Semantic Graph Engine v2**

Current issues include full semantic graph RAM loading, substring seed matching, unknown seed par uniform PageRank fallback aur retired facts ke stale FTS records.&#x20;

Pasted text(6).txt



### **A. Graph data model**

Existing `semantic_triplets` ko replace karne ke bajaye carefully evolve karna.

Suggested logical model:

```
SemanticFact
├── fact_id
├── subject_id
├── predicate_id
├── object_id
├── fact_text
├── confidence
├── source_id
├── valid_from
├── valid_to
├── tx_from
├── tx_to
├── is_current
└── created_at
```

Entities ko normalized IDs se represent karna. Display names and aliases separate maintain kar sakte hain.

Potential supporting tables:

- `semantic_entities`
- `semantic_entity_aliases`
- `semantic_predicates`
- `semantic_fact_sources`
- `semantic_fact_history`

### **B. Entity resolution**

Substring matching jaise `"ai" in "detail"` false positive produce kar sakte hain.

New deterministic entity resolution pipeline:

1. Exact canonical entity match.
2. Exact alias match.
3. Normalized case-insensitive match.
4. Token-boundary match.
5. Optional controlled abbreviation dictionary.
6. Ambiguous match → candidate list.
7. No match → empty seed set.

Unknown entity par uniform graph distribution nahi honi chahiye.

Example:

```
Query: "UniForge memory architecture"

Candidates:
- UniForge
- UniMemory
- Memory Architecture

Ambiguous alias:
- memory → no automatic entity selection
```

Entity resolution confidence aur match method retrieval evidence mein include honge.

### **C. Local graph traversal**

Full graph har query par memory mein load nahi hoga.

Proposed workflow:

```
QUERY
  |
ENTITY RESOLUTION
  |
SEED ENTITY IDS
  |
SQLITE 1-HOP NEIGHBORHOOD
  |
OPTIONAL 2-HOP EXPANSION
  |
LOCAL GRAPH CONSTRUCTION
  |
PPR / GRAPH SCORING
  |
TOP-K RESULTS
```

SQLite indexes:

```
CREATE INDEX idx_semantic_subject
ON semantic_triplets(subject);

CREATE INDEX idx_semantic_object
ON semantic_triplets(object);

CREATE INDEX idx_semantic_current
ON semantic_triplets(is_current, valid_from);
```

Actual index design existing schema aur query plans ke basis par finalize karna.

### **D. PPR algorithm**

PPR ko local subgraph par run karna. Algorithm configuration:

- Damping factor.
- Maximum iterations.
- Convergence threshold.
- Seed weights.
- Edge confidence.
- Edge recency.
- Maximum neighborhood size.
- Maximum expansion depth.

Proposed score:

\\[ PPR(v) = (1-d)s(v) + d\sum\_{u \rightarrow v}PPR(u)w(u,v) \\]

Jahan `s(v)` seed distribution hai aur `w(u,v)` normalized edge weight.

**Important:** Confidence, recency aur edge direction weighting ka exact formula benchmark se tune hoga. Arbitrary multipliers hardcode nahi karne.

### **E. Graph cache**

Cache key:

```
(project_id, graph_generation, seed_entity_ids, depth, config_hash)
```

Cache invalidation semantic graph mutation ke saath tied honi chahiye.

- Fact add → generation increment.
- Fact retire → generation increment.
- Alias update → entity resolution cache invalidate.
- Project isolation → cross-project graph reuse prohibited unless explicitly shared.

### **F. Scale acceptance**

Proposed benchmark datasets:

| Dataset       | Purpose                       |
| ------------- | ----------------------------- |
| 1,000 facts   | Baseline                      |
| 10,000 facts  | Expected operating scale      |
| 50,000 facts  | Stress behavior               |
| 100,000 facts | Optional future capacity test |

Measure:

- Query latency.
- Peak memory.
- Candidate count.
- Graph expansion count.
- PPR iterations.
- Cache hit rate.
- Ranking stability.

Exact latency target hardware baseline capture ke baad set hoga. Pehle benchmark, phir SLA.

## **2B. Temporal Knowledge Engine**

### **A. Two independent timelines**

**Valid time:** Fact real world mein kab valid tha.

**Transaction time:** UniMemory ko fact kab pata tha aur database mein kab record hua.

Example:

- Fact: Shop ownership changed on 1 March.
- System ko information 15 March ko mili.
- Valid time begins 1 March.
- Transaction time begins 15 March.

Is distinction ke bina historical queries galat answers de sakti hain.

### **B. Proposed schema**

```
ALTER TABLE semantic_triplets ADD COLUMN
    tx_from TEXT;

ALTER TABLE semantic_triplets ADD COLUMN
    tx_to TEXT;
```

Conceptual fact validity:

```
valid_from <= requested_valid_time < valid_to
```

Transaction visibility:

```
tx_from <= requested_transaction_time < tx_to
```

`NULL` end timestamp ka meaning open-ended interval hoga.

Production schema mein interval constraints, UTC timestamp normalization aur index strategy define karna zaroori hai.

### **C. Query capabilities**

Engine ko support karna chahiye:

- Current known fact.
- Fact valid at historical date.
- System ko kisi past date par kya pata tha?
- Fact kab superseded hua?
- Kis source ne fact introduce kiya?
- Kya fact correction tha ya new event?

### **D. Fact retirement vs deletion**

Historical facts physically delete nahi karne.

Retirement ka matlab:

- Current state se inactive.
- Historical query mein available.
- Provenance preserved.
- Current retrieval mein normally excluded.
- Explicit history retrieval mein visible.

### **E. FTS synchronization**

FTS5 ko active facts ke saath consistent rakhna.

Recommended strategy:

- Active fact insert → FTS insert.
- Fact retirement → active FTS entry remove.
- Historical query → history-aware indexed search or bounded SQL fallback.
- Fact correction → old fact retire + new fact insert.
- Transaction rollback → FTS and source records rollback together.

FTS synchronization triggers ya explicit transactional repository logic mein se ek consistent strategy choose karni hogi; duplicate synchronization paths avoid karna.

### **F. JSONL sync v2**

Current import behavior historical timestamps preserve nahi karta aur import atomic nahi hai.&#x20;

Pasted text(6).txt



New sync record format:

```
{
  "format_version": 2,
  "fact_id": "stable-id",
  "subject": "UniMemory",
  "predicate": "supports",
  "object": "SQLite",
  "confidence": 0.95,
  "valid_from": "2026-01-01T00:00:00Z",
  "valid_to": null,
  "tx_from": "2026-01-02T00:00:00Z",
  "tx_to": null,
  "source_id": "source-id",
  "is_current": true
}
```

This is a proposed format, not a claim about the current export format.

Rules:

1. Validate complete import before applying.
2. Preserve IDs and timestamps.
3. Validate schema version.
4. Detect duplicate fact IDs.
5. Detect contradictory current facts.
6. Use transaction or staged import strategy.
7. Failed import must not leave partial state.
8. Re-import same data must be idempotent.

## **2C. Unified Retrieval Fusion Engine**

Core Phase 2 deliverable

Current retriever FTS errors swallow karta hai, query token limit 5 hai, `BM25_THRESHOLD` unused hai, aur PPR/BM25 scores final ranking mein properly fuse nahi hote.&#x20;

Pasted text(6).txt



### **A. Retrieval architecture**

```
                 USER QUERY
                     |
              QUERY ANALYZER
                     |
        +------------+------------+
        |            |            |
     WORKING      EPISODIC      SEMANTIC
      SEARCH       SEARCH        SEARCH
        |            |            |
        +------------+------------+
                     |
              CODEBASE VFS
                     |
              PROCEDURAL
              (Phase 3)
                     |
              CANDIDATE POOL
                     |
             NORMALIZATION
                     |
            DEDUPLICATION
                     |
             SCORE FUSION
                     |
             POLICY FILTER
                     |
               TOP-K
                     |
          EXPLAINABLE RESULTS
```

### **B. Query Analyzer**

Query ko multiple representations mein convert karna:

- Original text.
- Normalized text.
- Exact phrases.
- Tokens.
- Detected entities.
- Project scope.
- Requested time range.
- Memory-type preference.
- Query intent.

Query token limit ko hard-coded five-token truncation se replace karna. Resource limits configurable honge, aur query truncate hone par metadata mein report hoga.

### **C. Retrieval adapters**

Har memory type independent adapter implement kare:

```
class RetrievalAdapter:    def retrieve(self, query, context, limit):        ...
```

Adapters:

- WorkingAdapter
- EpisodicAdapter
- SemanticAdapter
- CodebaseAdapter
- ProceduralAdapter (Phase 3)

Every adapter returns common candidate structure:

```
RetrievalCandidate(    memory_id="...",    memory_type="semantic",    content="...",    source_id="...",    raw_score=0.0,    score_type="bm25",    confidence=0.0,    timestamp="...",    project_id="...",    provenance={},)
```

### **D. Score normalization**

Different score types directly compare nahi ho sakte. BM25, PPR, confidence, recency aur priority ko common scale par normalize karna hoga.

Suggested components:

\\[ S = w_lL + w_gG + w_cC + w_rR + w_pP \\]

Where:

- \\(L\\): lexical relevance
- \\(G\\): graph relevance
- \\(C\\): confidence
- \\(R\\): recency
- \\(P\\): priority

All normalized components bounded 0–1.

Weights configurable honge, versioned honge, aur project-level customization future feature hoga.

**Do not** assume every memory type has every score component. Missing values ko explicit policy ke through handle karna hai, arbitrary zero ya one se nahi.

### **E. Deterministic tie-breaking**

Same database, same query, same config → same result order.

Tie-breaking:

1. Combined score descending.
2. Evidence strength descending.
3. Source recency according to query policy.
4. Stable memory ID ascending.

### **F. Deduplication**

Same fact working memory, episodic memory aur semantic graph mein duplicate ho sakta hai.

Deduplication stages:

- Exact content hash.
- Normalized content hash.
- Same source/event ID.
- Equivalent semantic fact identity.
- Same project and scope.

Deduplication ke baad multiple sources ko discard nahi karna. Ek canonical candidate ke saath all evidence references retain honge.

### **G. Retrieval result explainability**

Result mein sirf text aur score nahi:

```
MemoryResult
├── memory_id
├── memory_type
├── content
├── final_score
├── score_breakdown
├── matched_terms
├── matched_entities
├── source_ids
├── valid_time
├── transaction_time
├── confidence
└── explanation
```

Example explanation:

```
Selected because:
- Exact entity match: UniMemory
- Strong lexical relevance
- Supported by two semantic relations
- Current fact
- Source confidence: 0.94
```

### **H. Retrieval evaluation dataset**

Human-curated query-answer relevance pairs maintain karna:

- Exact recall.
- Historical recall.
- Ambiguous entity queries.
- Similar but unrelated terms.
- Cross-project isolation.
- Contradictory facts.
- Multi-tier duplicates.
- Empty results.

Metrics:

- Precision\@K
- Recall\@K
- MRR
- nDCG\@K
- Duplicate rate
- Unknown-entity false positive rate
- p50/p95 latency

**Acceptance criteria**

- Unknown seed → irrelevant graph-wide results nahi.
- BM25 threshold actually enforced.
- Retrieval exceptions hidden nahi.
- Score breakdown reproducible.
- Same query deterministic.
- 10k-edge test bounded latency and memory.
- Historical retrieval correct time-slice return kare.
- Cross-project leakage zero.

# **Phase 3 — Memory Intelligence**

P1–P2 · Cognitive capability expansion

**Goal:** UniMemory ko passive storage se experience-based knowledge management system banana.

Phase 3 mein memory domains ko clearly separate karna hai. Har memory ka purpose, lifecycle aur retrieval policy alag hogi.

## **3A. Procedural Memory — Missing Tier 5**

Current README procedural invariants claim karta hai, lekin independent procedural memory manager/table present nahi hai.&#x20;

Pasted text(6).txt



Ye Phase 3 ka sabse important new feature hoga.

### **A. Procedural memory kya hogi?**

Procedural memory answer karegi:

- Kisi task ko kaise execute karna hai?
- Kaunse steps repeatable hain?
- Kaunse invariants kabhi violate nahi hone chahiye?
- Kis condition mein action allowed hai?
- Failure hone par next time kya avoid karna hai?

Examples:

- UniForge changes se pehle repository branch and status verify karo.
- Destructive Git rollback bina explicit approval execute mat karo.
- UniMemory database migration ke baad migration ledger verify karo.
- Human approval ko programmatic inference se substitute mat karo.

Procedural memory ko user instructions, project policy aur learned workflow observations se distinguish karna hoga.

### **B. Proposed data model**

```
CREATE TABLE procedural_invariants (
    invariant_id TEXT PRIMARY KEY,
    project_id TEXT,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    invariant_type TEXT NOT NULL,
    rule_expression TEXT,
    severity TEXT NOT NULL,
    confidence REAL NOT NULL,
    source_id TEXT,
    status TEXT NOT NULL,
    valid_from TEXT,
    valid_to TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
```

Supporting tables:

- `procedural_steps`
- `procedural_conditions`
- `procedural_evidence`
- `procedural_versions`
- `procedural_execution_log`

### **C. Invariant categories**

| Type          | Meaning                       |
| ------------- | ----------------------------- |
| SAFETY        | Unsafe action prevent         |
| SECURITY      | Boundary and permission       |
| WORKFLOW      | Required sequence             |
| QUALITY       | Quality requirements          |
| PREFERENCE    | Stable user preference        |
| RECOVERY      | Failure recovery instructions |
| ARCHITECTURAL | System design invariant       |

### **D. Procedural memory lifecycle**

```
OBSERVATION
    |
EVIDENCE COLLECTION
    |
CANDIDATE PROCEDURE
    |
VALIDATION
    |
AUTHORIZATION
    |
ACTIVE PROCEDURE
    |
EVALUATION
    |
REVISE / RETIRE
```

**Important:** Observation alone automatically authoritative rule nahi ban sakti.

- Explicitly supplied instruction → source-authorized rule.
- Repeated successful workflow → candidate procedure.
- System inference → suggestion only.
- High-impact safety/security invariant → authorized approval required.

Human Always Decides principle preserve karna.

### **E. Procedure execution contract**

Procedural memory ka role guidance and validation hai. Ye khud se external actions execute nahi karegi.

```
ProcedureMatch(    invariant_id="...",    applicability="APPLICABLE",    required_steps=[],    constraints=[],    evidence=[],    authority_level="PROJECT_POLICY",)
```

Execution engine ko policy separately enforce karni hogi.

### **F. Acceptance criteria**

- Project-scoped invariants.
- Versioned procedures.
- Source and authorization provenance.
- Conflicting rules detected.
- Inactive procedures excluded from default retrieval.
- High-impact procedures never silently promoted from observations.
- Human approval recorded and verifiable.

## **3B. Episodic Memory v2**

Existing episodic memory ka STARK/Law-style failure reflection concept valuable hai. Lekin repeated identical errors duplicate episodes create kar sakte hain; exception handling and status semantics improve karne honge.

### **A. Episode data model**

```
Episode
├── episode_id
├── goal
├── context
├── action_sequence
├── outcome
├── status
├── error_signature
├── root_cause
├── recovery_action
├── recurrence_group_id
├── source_id
├── created_at
└── completed_at
```

### **B. Status enum**

```
class EpisodeStatus(str, Enum):    SUCCESS = "SUCCESS"    FAILED = "FAILED"    PARTIAL = "PARTIAL"    ABORTED = "ABORTED"
```

Arbitrary status strings accept nahi honge.

### **C. Recurrence grouping**

Same error multiple times aaye to:

- Exact normalized error signature.
- Same project and operation.
- Similar root cause.
- Same failed stage.

Recurrence group maintain kare:

```
Error Group
├── recurrence_group_id
├── signature
├── occurrence_count
├── first_seen
├── last_seen
├── root_cause
├── effective_countermeasure
└── confidence
```

Similar-looking errors ko blindly merge nahi karna. Grouping evidence-based aur reversible honi chahiye.

### **D. Countermeasure effectiveness**

Countermeasure retrieve hone ke baad outcome record hoga:

- Applied successfully.
- Applied but failed.
- Not applicable.
- Not tested.

Isse future ranking effectiveness evidence use kar sakti hai.

### **E. Acceptance criteria**

- Duplicate recurrence handling.
- Episode status validation.
- Failure reflection persists atomically.
- Countermeasure effectiveness tracked.
- Retrieval failure surfaced.
- Episode history preserved.

## **3C. Working Memory v2**

Working memory transient context store hai. Iska objective infinite permanent storage nahi, balki active task ke liye useful information maintain karna hai.

Current working-memory design mein project-scoped key uniqueness aur item-cap enforcement improve karne ki zaroorat identify hui hai.&#x20;

Pasted text(6).txt



### **A. Composite identity**

Current global `key` uniqueness ko:

```
(project_id, key)
```

se replace karna.

Same key different projects mein independently exist kar sake.

### **B. Memory classes**

| Class       | Lifetime            | Example                                             |
| ----------- | ------------------- | --------------------------------------------------- |
| ACTIVE_TASK | Short               | Current task state                                  |
| SESSION     | Session duration    | Temporary context                                   |
| PROJECT     | Project duration    | Current project decision                            |
| PINNED      | Explicitly retained | Critical invariant                                  |
| EXPIRING    | TTL-based           | Temporary credentials metadata, never secret values |

Secrets and credentials working memory mein store nahi hone chahiye.

### **C. Eviction policy**

Eviction ke liye combination:

- Expired TTL.
- Priority.
- Last access.
- Project activity.
- Explicit pinning.
- Memory class.

Pinned items normal automatic eviction se protected honge, but hard database capacity policy separately define hogi.

### **D. Capacity controls**

- Max items per project.
- Max bytes per project.
- Max individual payload.
- TTL bounds.
- Maximum pinned items.
- Expiry cleanup schedule.

### **E. Acceptance criteria**

- Composite key works.
- TTL expiry deterministic.
- Capacity enforced.
- Pinned item behavior correct.
- Project isolation verified.
- FTS entries cleaned on eviction.

## **3D. Memory Consolidation Engine**

Ye working, episodic aur semantic memories ke beech controlled transformation layer hoga.

### **A. Purpose**

Example:

```
Working Memory:
"VFS indexing failed because of max_files truncation."

Episode:
"Indexing 100 of 2500 files caused stale records to be pruned."

Semantic Knowledge:
"Incomplete VFS scans must never trigger deletion pruning."

Procedural Invariant:
"Only a verified complete scan may initiate VFS pruning."
```

Ye pipeline memory intelligence ka heart hoga.

### **B. Consolidation workflow**

```
SOURCE MEMORIES
      |
ELIGIBILITY CHECK
      |
DUPLICATE DETECTION
      |
PATTERN IDENTIFICATION
      |
CANDIDATE KNOWLEDGE
      |
PROVENANCE ATTACHMENT
      |
VALIDATION
      |
HUMAN / POLICY APPROVAL
      |
PROMOTION
      |
SOURCE LINKING
```

### **C. Promotion rules**

- Working → Episode: task completes or fails.
- Episode → Semantic: reusable fact or relationship is identified.
- Episode → Procedural candidate: repeatable action or countermeasure identified.
- Semantic → Procedural candidate: stable invariant supported by evidence.
- Procedural → Retired: invalidated, superseded or explicitly revoked.

Automatic promotion of high-impact rules prohibited.

### **D. Consolidation scheduling**

Initially on-demand/manual. Baad mein deterministic periodic maintenance.

No LLM dependency required.

### **E. Acceptance criteria**

- Source evidence always retained.
- No unapproved policy promotion.
- Duplicate facts controlled.
- Consolidation idempotent.
- Retired source does not silently erase derived history.
- Every promotion has audit record.

## **3E. Memory Decay & Forgetting**

Memory ka matlab sab kuch forever retain karna nahi.

### **A. Memory lifecycle**

```
ACTIVE
  |
  +--> STALE
  |
  +--> EXPIRED
  |
  +--> SUPERSEDED
  |
  +--> ARCHIVED
  |
  +--> DELETED (policy-controlled)
```

### **B. Decay model**

Recency relevance ko influence kar sakti hai, lekin truth ko nahi.

For example, an old permanent fact should not become false merely because it is old.

Isliye:

- Recency = retrieval preference.
- Validity = factual status.
- Confidence = evidence strength.
- Expiry = lifecycle policy.
- Deletion = explicit data lifecycle operation.

In sab ko separate rakhna.

### **C. Forgetting policies**

- Working context: TTL and eviction.
- Episodic: retention and archival.
- Semantic: valid-time retirement, not blind deletion.
- Procedural: supersession and revocation.
- VFS: removed source files.
- Beacon: completion/revocation and audit retention.

### **D. Acceptance criteria**

- Expiry does not destroy historical provenance unexpectedly.
- Superseded fact excluded from current retrieval.
- Archived data retrievable under explicit history mode.
- Deletion policy auditable.
- No silent deletion of protected records.

# **Phase 4 — Reliability, Recovery & Certification**

P2 · Release gate

**Goal:** UniMemory 2.0 ko code-complete nahi, evidence-backed release-ready system banana.

## **4A. Migration Engine v2**

Current migrator mein hardcoded limits, migration ledger absence, zero-confidence handling issue aur connection cleanup concerns identify hue hain.&#x20;

Pasted text(6).txt



### **A. Migration architecture**

```
Legacy Sources
      |
SOURCE DISCOVERY
      |
SOURCE VALIDATION
      |
MIGRATION PLAN
      |
STAGING / NORMALIZATION
      |
IDEMPOTENCY CHECK
      |
TRANSACTIONAL IMPORT
      |
VERIFICATION
      |
CHECKPOINT
      |
COMPLETE
```

### **B. Migration ledger**

```
CREATE TABLE migration_ledger (
    migration_id TEXT PRIMARY KEY,
    source_db_id TEXT NOT NULL,
    source_table TEXT NOT NULL,
    source_record_id TEXT NOT NULL,
    source_hash TEXT NOT NULL,
    target_memory_id TEXT,
    status TEXT NOT NULL,
    migrated_at TEXT,
    error_code TEXT
);
```

Composite uniqueness source identity par enforce honi chahiye.

### **C. Idempotency**

Same source record dobara migrate karne par duplicate target record create nahi hona chahiye.

- Source ID preferred.
- Otherwise stable content hash plus source identity.
- `confidence=0.0` legitimate value preserve hogi.
- `None` ka default explicitly handle hoga.
- Timestamps preserve honge where source provides them.
- Source DB connections guaranteed close honge.

### **D. Recovery**

Migration interrupted ho:

- Last successful checkpoint available.
- Already migrated records skip.
- Failed records isolated.
- Resume supported.
- Final counts reconcile hon.

### **E. Acceptance criteria**

- Same migration 2–3 times run karne par no duplicates.
- Interrupted migration safely resumes.
- Zero confidence preserved.
- Source database remains untouched.
- All migrated records have provenance.
- Source and target counts reconcile.

## **4B. Backup & Recovery Engine**

Offline-first system mein backup optional convenience nahi, reliability requirement hai.

### **Backup design**

- SQLite-aware backup API.
- WAL-aware consistent snapshot.
- Backup metadata.
- Schema version.
- Creation timestamp.
- File size and checksum.
- Project identity.
- Verification status.

Raw database file copy during active WAL operation ko safe backup strategy assume nahi karna.

### **Recovery workflow**

1. Backup manifest verify.
2. Checksum verify.
3. Restore to isolated temporary path.
4. Integrity check.
5. Schema migration compatibility check.
6. FTS integrity verification.
7. Application-level record counts.
8. User/operator approval.
9. Controlled activation.

### **Acceptance criteria**

- Restore from clean backup.
- Restore after simulated interrupted write.
- Corrupt backup rejected.
- Schema mismatch detected.
- Original active DB preserved until restore validated.

## **4C. Concurrency & Crash Recovery**

Test cases:

- Two simultaneous writers.
- Writer plus reader.
- Database locked.
- Process termination during transaction.
- Process termination during migration.
- Process termination during JSONL import.
- WAL checkpoint under load.
- Repeated engine open/close.
- Corrupt or missing FTS index.

Use deterministic fault injection where possible.

**Invariant:** An interrupted operation should leave either the complete committed state or the previous committed state, never an unverified partial state.

## **4D. Performance & Scale Harness**

Benchmark harness independent package ke andar maintain karna:

```
tests/
  benchmarks/
    test_retrieval_latency.py
    test_graph_scaling.py
    test_vfs_scaling.py
    test_memory_capacity.py
    test_migration_throughput.py
```

Benchmark dimensions:

| Domain                 | Test scale           |
| ---------------------- | -------------------- |
| Semantic facts         | 1k / 10k / 50k       |
| VFS files              | 100 / 2.5k / 10k     |
| Episodic records       | 1k / 10k             |
| Working items          | Per-project capacity |
| Concurrent connections | 1 / 2 / 5 / 10       |
| JSONL import           | 1k / 10k / 50k       |

Measure p50, p95, p99 latency where relevant, peak memory, database growth, and error rates.

Exact performance targets benchmark hardware and deployment profile ke basis par set honge.

## **4E. CI & Release Certification**

Antigravity ke report mein full monorepo CI gate roadmap ka part hai.&#x20;

Pasted text(6).txt



Proposed CI layers:

| Gate              | What it proves             |
| ----------------- | -------------------------- |
| Ruff              | Static quality             |
| Type checks       | Interface consistency      |
| Unit tests        | Individual module behavior |
| Integration tests | Cross-module correctness   |
| Security tests    | Beacon and path boundaries |
| Migration tests   | Safe schema/data evolution |
| Stress tests      | Resource behavior          |
| Monorepo CI       | UniForge integration       |
| Release audit     | Evidence and documentation |

**No release based only on&#x20;**`23 passed`**.**

Certification requires:

- All required tests pass.
- No unresolved critical defects.
- High-severity risks explicitly accepted or fixed.
- No unexplained exception swallowing in critical paths.
- Migration and backup recovery verified.
- Architecture docs match implementation.
- CI evidence linked to the exact release commit.

# **3. Final target architecture — UniMemory 2.0**

Ab tak ke phases ko combine karne par final system ka logical structure kuchh is tarah hoga.

```
packages/unimemory/
│
├── src/unimemory/
│   │
│   ├── core/
│   │   ├── exceptions.py
│   │   ├── contracts.py
│   │   ├── identifiers.py
│   │   └── clock.py
│   │
│   ├── database/
│   │   ├── connection.py
│   │   ├── pragmas.py
│   │   ├── transactions.py
│   │   ├── migrations.py
│   │   └── integrity.py
│   │
│   ├── memory/
│   │   ├── working.py
│   │   ├── episodic.py
│   │   ├── semantic.py
│   │   ├── procedural.py
│   │   └── consolidation.py
│   │
│   ├── retrieval/
│   │   ├── analyzer.py
│   │   ├── adapters.py
│   │   ├── entity_resolution.py
│   │   ├── graph_retrieval.py
│   │   ├── ranking.py
│   │   ├── deduplication.py
│   │   └── fusion.py
│   │
│   ├── temporal/
│   │   ├── intervals.py
│   │   ├── provenance.py
│   │   └── history.py
│   │
│   ├── codebase/
│   │   ├── vfs.py
│   │   ├── scanners.py
│   │   ├── extractors.py
│   │   └── index_runs.py
│   │
│   ├── governance/
│   │   ├── beacon.py
│   │   ├── path_policy.py
│   │   ├── policy.py
│   │   └── audit.py
│   │
│   ├── lifecycle/
│   │   ├── expiry.py
│   │   ├── decay.py
│   │   └── archival.py
│   │
│   ├── migration/
│   │   ├── legacy.py
│   │   ├── ledger.py
│   │   └── recovery.py
│   │
│   ├── backup/
│   │   ├── create.py
│   │   ├── verify.py
│   │   └── restore.py
│   │
│   ├── engine.py
│   ├── config.py
│   ├── models.py
│   └── cli.py
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── security/
│   ├── migration/
│   ├── recovery/
│   ├── benchmarks/
│   └── fixtures/
│
├── PLANNING/
├── README.md
└── pyproject.toml
```

**Important architectural decision:** Yeh logical target structure hai, mandatory immediate directory restructuring nahi. Existing `db.py`, `semantic.py`, `beacon.py` jaise modules ko ek hi baar mein move karne ke bajaye phase-wise refactor karna chahiye. Compatibility aur test stability first.

## **4. Cross-cutting engineering rules**

Ye rules har phase mein mandatory rahenge.

### **Rule 1 — Deterministic first**

Same input, same database state aur same configuration par same result.

No hidden random scoring, no non-deterministic fallback.

### **Rule 2 — Human Always Decides**

Memory system knowledge suggest kar sakta hai, procedures propose kar sakta hai, but high-impact policies ko silently authorize nahi karega.

### **Rule 3 — Provenance is mandatory**

Har important memory ke saath ye traceable hona chahiye:

- Kis source se aayi?
- Kab record hui?
- Kis project se related hai?
- Kis process ne create/update ki?
- Kya confidence hai?
- Kya historical version hai?

### **Rule 4 — No silent data loss**

Incomplete scan, failed migration, failed transaction, stale index ya missing source ko successful operation ke roop mein report nahi karna.

### **Rule 5 — Offline-first**

Core functionality local SQLite par chalegi. Network optional adapter ho sakta hai, mandatory dependency nahi.

### **Rule 6 — LLM-independent core**

No mandatory LLM, embeddings, external vector database or cloud inference dependency. Future adapters possible, but deterministic engine independently useful rehna chahiye.

### **Rule 7 — Explainable retrieval**

Har returned memory ka score aur selection reason inspectable hona chahiye.

### **Rule 8 — Backward compatibility**

Existing database, existing CLI workflows aur existing public imports ko migration period mein unnecessarily break nahi karna.

### **Rule 9 — Fail closed for security, fail visibly for reliability**

- Security boundary uncertainty → deny.
- Database error → explicit error.
- Retrieval subsystem failure → structured degraded result or explicit failure according to policy.
- Data corruption → stop unsafe writes and report.

### **Rule 10 — No artificial completion**

Documentation, test count ya rating ko implementation evidence ka substitute nahi banana.

# **5. Execution breakdown — actual engineering task order**

Yeh implementation dependency order hai. Antigravity ko tasks isi order mein execute karne chahiye.

| Sequence | Work package                              | Phase | Dependency |
| -------- | ----------------------------------------- | ----- | ---------- |
| 01       | Branch and baseline capture               | 0     | None       |
| 02       | DB exception taxonomy                     | 1     | 01         |
| 03       | Connection manager and explicit modes     | 1     | 02         |
| 04       | Schema migration framework                | 1     | 03         |
| 05       | Transaction and FTS integrity             | 1     | 03–04      |
| 06       | VFS scan generation and safe pruning      | 1     | 01         |
| 07       | Beacon path policy engine                 | 1     | 01         |
| 08       | Beacon fail-closed policy                 | 1     | 07         |
| 09       | Phase 1 integration and adversarial tests | 1     | 02–08      |
| 10       | Entity resolution                         | 2     | 09         |
| 11       | Graph neighborhood retrieval              | 2     | 10         |
| 12       | Graph caching and PPR                     | 2     | 11         |
| 13       | Temporal schema and migration             | 2     | 04         |
| 14       | Historical fact and FTS synchronization   | 2     | 13         |
| 15       | Atomic JSONL sync                         | 2     | 13–14      |
| 16       | Retrieval candidate contracts             | 2     | 02, 10     |
| 17       | Ranking and score normalization           | 2     | 16         |
| 18       | Cross-tier deduplication                  | 2     | 17         |
| 19       | Retrieval evaluation harness              | 2     | 10–18      |
| 20       | Procedural memory schema and manager      | 3     | 13, 16     |
| 21       | Episodic recurrence engine                | 3     | 16         |
| 22       | Working-memory lifecycle                  | 3     | 04         |
| 23       | Consolidation engine                      | 3     | 20–22      |
| 24       | Forgetting and archival policies          | 3     | 13, 20–23  |
| 25       | Idempotent legacy migration               | 4     | 04, 13, 20 |
| 26       | Backup and restore                        | 4     | 04, 25     |
| 27       | Crash and concurrency tests               | 4     | 02–26      |
| 28       | Performance benchmark suite               | 4     | 11–19, 27  |
| 29       | Full monorepo CI                          | 4     | 27–28      |
| 30       | Final forensic audit and certification    | 4     | 01–29      |

**One important implementation detail:** Phase 2 ke temporal schema changes ko Phase 1 ke migration framework ke through implement karna hai. Phase 3 ke new tables bhi isi versioned migration mechanism ka use karenge. Parallel developers ko independent modules par kaam diya ja sakta hai, lekin schema contracts central architecture owner approve karega.

# **6. Quality gates and measurable completion criteria**

Har phase ka apna completion gate hoga. Sirf files create hone par phase complete nahi hoga.

**Phase 1 — Integrity & Security**

P0 gate

- Silent DB fallback eliminated.
- Explicit read-only behavior tested.
- Schema migration framework works.
- VFS incomplete-scan pruning impossible.
- Beacon canonical path confinement verified.
- Missing Beacon strict mode denies.
- Adversarial security suite passes.\

  **Phase 2 — Retrieval & Temporal**

P1 gate

- No full graph load for normal local retrieval.
- Exact and alias entity resolution.
- Unknown entity produces no graph-wide fallback.
- Valid-time and transaction-time queries work.
- Historical JSONL round-trip preserves data.
- FTS5 excludes retired current facts.
- Ranking is deterministic and explainable.
- 10k-edge benchmark recorded.\

  **Phase 3 — Memory Intelligence**

P1–P2 gate

- Procedural memory independently implemented.
- Invariant provenance and authority tracked.
- Episodic recurrence grouping works.
- Working memory scoped by project and key.
- Consolidation is idempotent.
- High-impact promotion requires approval.
- Expiry, archival and retirement semantics verified.\

  **Phase 4 — Reliability & Certification**

Release gate

- Legacy migrations resumable and idempotent.
- Backup restore verified.
- Crash and concurrency tests pass.
- Performance benchmarks documented.
- Ruff package baseline reaches zero errors.
- Monorepo CI passes on target commit.
- Final forensic review has no unresolved critical defects.

## **7. Proposed release strategy**

Ek hi giant PR mat banana. Small, reviewable, independently testable PRs mein deliver karna better rahega.

| Milestone | Proposed release | Deliverable                          |
| --------- | ---------------- | ------------------------------------ |
| M0        | `2.0-plan`       | Approved blueprint                   |
| M1        | `2.0-alpha.1`    | DB + VFS integrity                   |
| M2        | `2.0-alpha.2`    | Beacon security                      |
| M3        | `2.0-beta.1`     | Temporal graph                       |
| M4        | `2.0-beta.2`     | Retrieval fusion                     |
| M5        | `2.0-beta.3`     | Procedural and episodic intelligence |
| M6        | `2.0-rc.1`       | Migration, backup, recovery          |
| M7        | `2.0.0`          | Certified release                    |

Branch strategy:

```
master
  |
  +-- feature/unimemory-hardening
          |
          +-- feature/unimemory-db-integrity
          +-- feature/unimemory-vfs-integrity
          +-- feature/unimemory-beacon-security
          +-- feature/unimemory-temporal-graph
          +-- feature/unimemory-retrieval-v2
          +-- feature/unimemory-procedural-memory
          +-- feature/unimemory-reliability
```

Yeh suggested branch layout hai, existing repository state inspect kiye bina branch create karne ka instruction nahi.

Har PR ke saath:

1. Exact problem statement.
2. Source files changed.
3. Tests added.
4. Test output.
5. Ruff output.
6. Regression risk.
7. Rollback instructions.
8. Evidence of acceptance criteria.

# **8. Revised target module scorecard**

Current scores Antigravity ke reconciled Phase 0 assessment se liye gaye hain. Target scores design aspirations hain, guarantees nahi.&#x20;

Pasted text(6).txt



| Module                  | Current coding  | Target coding |
| ----------------------- | --------------- | ------------- |
| db.py / Database Engine | 6.5             | 9.5           |
| beacon.py / Security    | 6.0             | 9.5           |
| codebase_vfs.py         | 6.5             | 9.5           |
| semantic.py             | 6.5             | 9.5           |
| retriever.py            | 6.0             | 9.5           |
| episodic.py             | 7.0             | 9.0           |
| working.py              | 7.5             | 9.0           |
| migrator.py             | 5.0             | 9.0           |
| engine.py               | 7.5             | 9.0           |
| cli.py                  | 7.0             | 9.0           |
| procedural.py           | Not implemented | 9.0           |
| consolidation.py        | Not implemented | 9.0           |
| temporal engine         | Partial         | 9.0           |
| backup/recovery         | Partial         | 9.0           |

Ye scores tabhi award honge jab tests, code inspection aur operational evidence unhe support kare.

## **9. Scope control — kya nahi banana hai**

UniMemory 2.0 mein abhi ye cheezein add nahi karni:

- Mandatory vector database.
- Mandatory embedding model.
- LLM-based memory generation.
- Automatic high-impact policy authorization.
- Unrestricted cross-project memory sharing.
- Unbounded graph traversal.
- Silent data repair.
- Automatic destructive cleanup.
- Premature cloud synchronization.

Future mein optional embedding adapter, multi-device sync, advanced memory compression aur local model integration consider kiya ja sakta hai. Lekin core deterministic memory engine independently complete hona chahiye.

# **10. Final architectural decision**

# **UniMemory 2.0**

**A Deterministic Cognitive Memory System**

Its responsibility is to preserve, organize, validate, retrieve, learn from and safely evolve knowledge.

**Six memory capabilities**

1. Working Memory — active context.
2. Episodic Memory — experiences and outcomes.
3. Semantic Memory — facts and relationships.
4. Procedural Memory — methods and invariants.
5. Codebase Memory — source structure and symbols.
6. Mission Memory — Beacon, scope and task boundaries.

   **Four system guarantees**

- Integrity
- Provenance
- Determinism
- Human authority

Mera final recommendation: **Is blueprint ko UniMemory 2.0 ka master design baseline banao. Phase 1 ko first implementation milestone rakho.** Phase 1 complete hone tak Phase 3 ke new cognitive features par coding start na karo. Phase 2 ke temporal and retrieval contracts approve hone ke baad hi consolidation and procedural promotion design freeze karna.

## **11. Antigravity ke liye execution directive**

Is complete plan ko Antigravity ko dene ke liye ye instruction use karo:

# UniMemory 2.0 — Master Engineering Directive

## Mission

Evolve the existing UniMemory package into a reliable, deterministic, offline-first Cognitive Memory Engine.

Preserve the existing SQLite + WAL + FTS5 foundation. Do not rewrite the system unnecessarily. Do not introduce mandatory LLMs, embeddings or external vector databases.

## Required phases

**Phase 0 — Forensic Baseline & Design Freeze**

- Preserve the verified baseline and reconcile all findings.
- Create the complete architecture and planning documents.
- Record all architecture decisions and unresolved assumptions.

**Phase 1 — Integrity & Security**

- Database connection manager, explicit read/write modes, exception taxonomy, schema migration framework, transaction integrity and diagnostics.
- VFS generation-based indexing, truncation detection and safe pruning.
- Beacon canonical path confinement, symlink/traversal defense and strict fail-closed policy.
- Complete adversarial and regression tests.

**Phase 2 — Cognitive Retrieval & Temporal Knowledge**

- Entity resolution and bounded SQLite neighborhood graph retrieval.
- Cached local graph traversal and deterministic PPR.
- Complete valid-time and transaction-time knowledge history.
- Historical, atomic, idempotent JSONL synchronization.
- Unified hybrid retrieval, score normalization, cross-tier deduplication and explainable results.
- Retrieval evaluation and 10k-edge benchmarks.

**Phase 3 — Memory Intelligence**

- Independent Procedural Memory subsystem.
- Episodic status validation and recurrence tracking.
- Project-scoped Working Memory and bounded eviction.
- Evidence-based memory consolidation.
- Controlled forgetting, expiry, archival and supersession.
- Human approval for high-impact procedure promotion.

**Phase 4 — Reliability & Certification**

- Resumable, idempotent legacy migration.
- SQLite-consistent backup and verified restore.
- Crash recovery, concurrency and stress testing.
- Performance benchmarks.
- Ruff zero errors.
- Full monorepo CI.
- Final forensic audit and release certification.

## Architecture constraints

1. Deterministic and explainable behavior.
2. Offline-first core.
3. Human Always Decides.
4. Provenance for important memories and transformations.
5. No silent failures or silent data loss.
6. Security boundaries fail closed.
7. Database and retrieval failures remain observable.
8. Backward-compatible migrations.
9. Every schema change is versioned.
10. Every critical behavior has regression tests.

## Execution protocol

1. Reinspect repository, branch, commit SHA and working-tree status before any changes.
2. Preserve all pre-existing unrelated user changes.
3. Work on a dedicated feature branch after explicit approval.
4. Create one independently testable implementation unit at a time.
5. Before coding each unit, confirm its interfaces and acceptance criteria.
6. Run focused tests after every implementation unit.
7. Run the full package suite at each phase gate.
8. Never weaken tests to obtain a green result.
9. Never modify UniGov, UniExec or other packages unless an explicit integration dependency is approved.
10. Never commit, push or merge without explicit authorization.
11. Report exact files, changes, commands, test evidence and remaining risks.
12. Do not award target scores without verified evidence.

## Required deliverables

- Master Architecture and Planning Documents
- Reconciled Defect Register
- Schema and Migration Specifications
- Module-level Implementation Plans
- API and Data Contracts
- Regression, Security and Recovery Tests
- Performance Benchmark Reports
- Phase Completion Reports
- Final Release Certification

## Immediate instruction

Treat the supplied UniMemory 2.0 Master Engineering Blueprint as the design baseline. First reconcile it with the current repository and convert it into a dependency-aware, traceable implementation backlog.

Do not start Phase 1 implementation, create branches or modify code until the blueprint and implementation backlog have been reviewed and explicitly approved.

**Ek strategic point:** UniMemory ko sirf UniForge ka internal package mat samajhna. Agar iska data model, provenance, temporal reasoning aur retrieval contracts achhe se design hue, to future mein UniRetail, UniMed, UniCortex aur UniAI ke liye ek common memory infrastructure ban sakta hai. Lekin is interoperability ko abhi abstraction boundaries mein design karna hai — har product ka data automatically ek doosre ko expose nahi karna.

Yahi long-term architecture decision sabse zyada important hai.
</USER_REQUEST>
<ADDITIONAL_METADATA>
The current local time is: 2026-12-07T22:26:43+05:30.
</ADDITIONAL_METADATA>