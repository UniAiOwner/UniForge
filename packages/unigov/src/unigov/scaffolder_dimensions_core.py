"""Core architectural dimension metadata (Dimensions 1-8) for UniGov scaffolder."""

DIMENSIONS_CORE: list[dict] = [
    {
        "index": 1,
        "folder_name": "01_VISION_AND_CONSTRAINTS",
        "filename": "01_VISION_AND_CONSTRAINTS.md",
        "title": "Vision, Personas & Constitutional Hard Constraints",
        "layer": "LAYER_1_DOMAIN",
        "description": "Core problem statement, target personas, non-goals, and non-negotiable architectural laws.",
        "invariants": [
            {
                "id": "INV-LAW-000",
                "layer": "LAYER_1_DOMAIN",
                "title": "Constitutional Zero-Shortcut Rule",
                "rule_type": "FORBIDDEN_TOKENS",
                "file_patterns": ["**/*.kt", "**/*.ts", "**/*.py"],
                "params": {"forbidden_tokens": ["@Suppress(\"ALL\")", "@Suppress(\"UNCHECKED_CAST\")"]},
                "enforcement": "BLOCK_BUILD",
            }
        ],
        "sub_documents": [
            {
                "filename": "01_Core_Vision_and_Product_Philosophy.md",
                "title": "Core Vision, Operating Philosophy & Continuity Layer",
                "description": "Fundamental product purpose: converting fragmented operational memory into an enduring digital customer lifecycle where the customer is the continuity layer.",
                "invariants": []
            },
            {
                "filename": "02_User_Personas_and_Shopfront_Reality.md",
                "title": "User Personas, Shopfront Realities & Ground Constraints",
                "description": "Comprehensive persona mapping: rural/semi-urban frontline operators, citizens, elderly, and rural customers with high operational speed constraints.",
                "invariants": []
            },
            {
                "filename": "03_Constitutional_Invariants_and_Laws.md",
                "title": "Constitutional Laws, Strict Engineering Rules & Invariants",
                "description": "Constitutional laws: Law-000 zero-shortcut rule, zero @Suppress annotations, and statutory compliance bounds.",
                "invariants": [
                    {
                        "id": "INV-LAW-000",
                        "layer": "LAYER_1_DOMAIN",
                        "title": "Constitutional Zero-Shortcut Rule",
                        "rule_type": "FORBIDDEN_TOKENS",
                        "file_patterns": ["**/*.kt", "**/*.ts", "**/*.py"],
                        "params": {"forbidden_tokens": ["@Suppress(\"ALL\")", "@Suppress(\"UNCHECKED_CAST\")"]},
                        "enforcement": "BLOCK_BUILD",
                    }
                ]
            },
            {
                "filename": "04_System_Boundaries_and_Non_Goals.md",
                "title": "System Boundaries, Scope Limits & Explicit Non-Goals",
                "description": "Explicit product boundaries: what the software does, what is deferred to subsequent milestones, and strict non-goals.",
                "invariants": []
            }
        ]
    },
    {
        "index": 2,
        "folder_name": "02_DOMAIN_RULES_AND_FSM",
        "filename": "02_DOMAIN_RULES_AND_FSM.md",
        "title": "Domain Rules, Financial Math & Finite State Machines",
        "layer": "LAYER_1_DOMAIN",
        "description": "Strict business logic, tax calculation invariants, integer math, and entity FSM transitions.",
        "invariants": [
            {
                "id": "INV-FIN-001",
                "layer": "LAYER_1_DOMAIN",
                "title": "Law ACC-001 Zero Float Financial Math",
                "rule_type": "FORBIDDEN_TOKENS",
                "file_patterns": ["**/billing/**", "**/ledger/**", "**/domain/inventory/**", "**/pos/**"],
                "params": {"forbidden_tokens": ["Float", "Double", "BigDecimal.toFloat", "0.18f"]},
                "enforcement": "BLOCK_BUILD",
            }
        ],
        "sub_documents": [
            {
                "filename": "01_Service_Catalog_and_Taxonomy.md",
                "title": "Service Catalog, Taxonomy & Category Hierarchy",
                "description": "Catalog categorization, government vs commercial service distinctions, prerequisite document rules, and delivery turnaround targets.",
                "invariants": []
            },
            {
                "filename": "02_Service_Lifecycle_FSM_State_Machine.md",
                "title": "Multi-Stage Service Lifecycle Finite State Machine (FSM)",
                "description": "Deterministic state transitions (Intake, Processing, Ready, Delivered, Completed, Cancelled, Rejected) with strict validation guards.",
                "invariants": []
            },
            {
                "filename": "03_Split_Pricing_and_Revenue_Math.md",
                "title": "Split Pricing Model, Fee Mathematics & Law ACC-001 Invariants",
                "description": "Integer Paise accounting for government portal fees, operator convenience charges, taxes, discounts, and strict zero-float math.",
                "invariants": [
                    {
                        "id": "INV-FIN-001",
                        "layer": "LAYER_1_DOMAIN",
                        "title": "Law ACC-001 Zero Float Financial Math",
                        "rule_type": "FORBIDDEN_TOKENS",
                        "file_patterns": ["**/billing/**", "**/ledger/**", "**/domain/inventory/**", "**/pos/**"],
                        "params": {"forbidden_tokens": ["Float", "Double", "BigDecimal.toFloat", "0.18f"]},
                        "enforcement": "BLOCK_BUILD",
                    }
                ]
            },
            {
                "filename": "04_Khata_Ledger_and_FIFO_Debt_Settlement.md",
                "title": "Customer Khata Ledger, Outstanding Dues & FIFO Debt Settlement",
                "description": "Customer balance management, partial advance payments, credit limits, and First-In-First-Out due debt allocation.",
                "invariants": []
            }
        ]
    },
    {
        "index": 3,
        "folder_name": "03_USER_WORKFLOWS_AND_CHAOS",
        "filename": "03_USER_WORKFLOWS_AND_CHAOS.md",
        "title": "User Workflows, Sad Paths & Chaos Recovery",
        "layer": "LAYER_1_DOMAIN",
        "description": "Happy user journeys mapped alongside mid-transaction app kills, rapid double-taps, and low battery.",
        "invariants": [],
        "sub_documents": [
            {
                "filename": "01_Frontline_Happy_Paths.md",
                "title": "Frontline Operator Happy Path Workflows",
                "description": "End-to-end customer journeys: new citizen intake, returning citizen instant retrieval, and multi-service order creation.",
                "invariants": []
            },
            {
                "filename": "02_Document_Verification_Intake_Flow.md",
                "title": "Document Verification & Human-in-the-Loop Review Gate",
                "description": "Camera capture, automated quality evaluation, OCR candidate presentation, side-by-side verification, and explicit confirmation.",
                "invariants": []
            },
            {
                "filename": "03_Chaos_Engineering_and_Sad_Paths.md",
                "title": "Sad Paths, Chaos Engineering & Mid-Transaction Recovery",
                "description": "Handling unexpected real-world faults: mid-payment crash, camera hardware disconnection, network dropout, low battery, and rapid double-taps.",
                "invariants": []
            }
        ]
    },
    {
        "index": 4,
        "folder_name": "04_DATA_SCHEMA_AND_MIGRATIONS",
        "filename": "04_DATA_SCHEMA_AND_MIGRATIONS.md",
        "title": "Data Schema, Indexes & Zero-Downtime Migrations",
        "layer": "LAYER_2_DATA",
        "description": "Normalized SQL/Room tables, foreign keys, compound indexes, and tested schema migration plans.",
        "invariants": [],
        "sub_documents": [
            {
                "filename": "01_Room_Database_Schema_and_DDL.md",
                "title": "Room Database Relational Schema & SQL DDL Specification",
                "description": "Complete schema definitions for all core entities: customers, documents, catalog, transactions, ledger, reminders, reconciliation, and audit.",
                "invariants": []
            },
            {
                "filename": "02_SQLCipher_256Bit_Encryption_Spec.md",
                "title": "SQLCipher 256-Bit AES Database Encryption Specification",
                "description": "Page-level database encryption, passphrase derivation via Android Keystore, SQLCipher SupportFactory binding, and memory scrubbing.",
                "invariants": []
            },
            {
                "filename": "03_Entity_Relationships_and_Indexes.md",
                "title": "Entity Relationships, Foreign Key Cascades & Query Indexes",
                "description": "Entity ER relationships, foreign key constraints, composite query indexes for sub-50ms search, and soft-deletion flags.",
                "invariants": []
            },
            {
                "filename": "04_Zero_Downtime_Migrations_and_Testing.md",
                "title": "Zero-Downtime Schema Migrations & Room MigrationTestHelper",
                "description": "Automated schema migration strategy (MIGRATION_1_2, MIGRATION_2_3), schema JSON export, and MigrationTestHelper test harnesses.",
                "invariants": []
            }
        ]
    },
    {
        "index": 5,
        "folder_name": "05_OFFLINE_SYNC_AND_IDEMPOTENCY",
        "filename": "05_OFFLINE_SYNC_AND_IDEMPOTENCY.md",
        "title": "Offline Sync, Idempotency & Conflict Resolution",
        "layer": "LAYER_2_DATA",
        "description": "Client-generated UUID idempotency keys, append-only event ledgers, and background sync workers.",
        "invariants": [
            {
                "id": "INV-SYNC-001",
                "layer": "LAYER_2_DATA",
                "title": "Mandatory Client Idempotency Key",
                "rule_type": "REQUIRED_COLUMNS",
                "file_patterns": ["**/data/local/entity/**", "**/models/**"],
                "params": {"required_columns": ["idempotency_key", "sync_status"]},
                "enforcement": "BLOCK_BUILD",
            }
        ],
        "sub_documents": [
            {
                "filename": "01_Local_Master_Persistence_Model.md",
                "title": "Local-First Master Persistence Model",
                "description": "Local Room database as the primary source of truth, guaranteeing zero latency and complete front-desk operational autonomy without internet.",
                "invariants": []
            },
            {
                "filename": "02_Outbox_Pattern_and_Sync_Queue.md",
                "title": "Transactional Outbox Pattern & Background Sync Engine",
                "description": "Transactional mutation outbox, exponential backoff retries, network change broadcast receivers, and background synchronization workers.",
                "invariants": [
                    {
                        "id": "INV-SYNC-001",
                        "layer": "LAYER_2_DATA",
                        "title": "Mandatory Client Idempotency Key",
                        "rule_type": "REQUIRED_COLUMNS",
                        "file_patterns": ["**/data/local/entity/**", "**/models/**"],
                        "params": {"required_columns": ["idempotency_key", "sync_status"]},
                        "enforcement": "BLOCK_BUILD",
                    }
                ]
            },
            {
                "filename": "03_Idempotency_Keys_and_Conflict_Resolution.md",
                "title": "Client Idempotency Keys, Vector Clocks & Conflict Policies",
                "description": "Client-side UUIDv7 key generation, deduplication guarantees, Last-Write-Wins timestamps, and manual operator reconciliation queues.",
                "invariants": []
            }
        ]
    },
    {
        "index": 6,
        "folder_name": "06_ARCHITECTURE_AND_ADRS",
        "filename": "06_ARCHITECTURE_AND_ADRS.md",
        "title": "Clean Architecture Boundaries & ADR Ledger",
        "layer": "LAYER_2_DATA",
        "description": "Strict module boundaries (:core:domain, :core:data, :feature:*), DI graph, and Architecture Decision Records.",
        "invariants": [],
        "sub_documents": [
            {
                "filename": "01_Clean_Architecture_Multi_Module_DAG.md",
                "title": "Multi-Module Clean Architecture Directed Acyclic Graph (DAG)",
                "description": "Module boundary contracts: :core:security, :data:local, :domain, :engine:ai, :engine:hardware, :presentation, and dependency rules.",
                "invariants": []
            },
            {
                "filename": "02_Dependency_Injection_Hilt_Contracts.md",
                "title": "Dagger-Hilt Dependency Injection Scopes & Lifetime Contracts",
                "description": "SingletonComponent, ViewModelComponent scopes, CoroutineDispatcher qualifiers (@IoDispatcher, @DefaultDispatcher), and interface bindings.",
                "invariants": []
            },
            {
                "filename": "03_Architecture_Decision_Records_ADR_Ledger.md",
                "title": "Architecture Decision Records (ADR) Ledger",
                "description": "Immutable architectural records: ADR-001 (Integer Paise), ADR-002 (SQLCipher), ADR-003 (Salted Hash), ADR-004 (ESC/POS SPP), ADR-005 (CameraX ML Kit).",
                "invariants": []
            }
        ]
    },
    {
        "index": 7,
        "folder_name": "07_DESIGN_SYSTEM_AND_5_STATES",
        "filename": "07_DESIGN_SYSTEM_AND_5_STATES.md",
        "title": "Design System Tokens & 5 Mandatory UI States",
        "layer": "LAYER_3_SURFACES",
        "description": "Color/typography tokens and strict enforcement of 5 UI states: Loading, Empty, Error, Offline, Populated.",
        "invariants": [
            {
                "id": "INV-UI-001",
                "layer": "LAYER_3_SURFACES",
                "title": "Mandatory 5-State Screen Handling",
                "rule_type": "MANDATORY_UI_STATES",
                "file_patterns": ["**/ui/**/*.kt", "**/components/**/*.kt", "**/screens/**/*.tsx"],
                "params": {"required_states": ["Loading", "Empty", "Error", "Offline", "Populated"]},
                "enforcement": "WARN",
            }
        ],
        "sub_documents": [
            {
                "filename": "01_Material3_Design_Tokens_and_Theme.md",
                "title": "Material 3 Design Tokens, Color Palettes & Typography",
                "description": "Design Tokens Format (DTCG), light/dark luminance surfaces, high-contrast text ratios (WCAG AAA), and custom typography scales.",
                "invariants": []
            },
            {
                "filename": "02_Five_Mandatory_UI_States_Specification.md",
                "title": "Five Mandatory UI States Specification across All Screens",
                "description": "Enforcement of 5 explicit states (Loading, Empty, Content, Error, Offline) across every screen composable to eliminate blank/frozen UI states.",
                "invariants": [
                    {
                        "id": "INV-UI-001",
                        "layer": "LAYER_3_SURFACES",
                        "title": "Mandatory 5-State Screen Handling",
                        "rule_type": "MANDATORY_UI_STATES",
                        "file_patterns": ["**/ui/**/*.kt", "**/components/**/*.kt", "**/screens/**/*.tsx"],
                        "params": {"required_states": ["Loading", "Empty", "Error", "Offline", "Populated"]},
                        "enforcement": "WARN",
                    }
                ]
            },
            {
                "filename": "03_Ergonomics_and_Adaptive_Layouts.md",
                "title": "Frontline Thumb-Zone Ergonomics & Multi-Device Adaptive Layouts",
                "description": "Touch target minimums (48x48dp), bottom navigation thumb-zone placement, tablet dual-pane master-detail, and foldable screen support.",
                "invariants": []
            }
        ]
    },
    {
        "index": 8,
        "folder_name": "08_HARDWARE_PERIPHERALS_AND_OS",
        "filename": "08_HARDWARE_PERIPHERALS_AND_OS.md",
        "title": "Hardware Peripherals, Drivers & OS Contracts",
        "layer": "LAYER_3_SURFACES",
        "description": "CameraX scanner latency, raw ESC/POS thermal printer byte protocols, Bluetooth queues, and OS permissions.",
        "invariants": [],
        "sub_documents": [
            {
                "filename": "01_CameraX_Vision_Pipeline_Spec.md",
                "title": "CameraX ImageAnalysis Pipeline & Hardware Scanner Spec",
                "description": "CameraX lifecycle-aware preview, 1080p ImageAnalysis stream, dynamic reticle UI overlay, torch toggle, and auto-focus locks.",
                "invariants": []
            },
            {
                "filename": "02_Bluetooth_ESC_POS_Thermal_Printer_Driver.md",
                "title": "Native Bluetooth ESC/POS 58mm/80mm Thermal Printer Driver",
                "description": "RFCOMM SPP Bluetooth socket streaming, ESC/POS byte protocol builder, line wrapping, alignment codes, and printer auto-reconnection.",
                "invariants": []
            },
            {
                "filename": "03_Vector_PDF_and_Dynamic_UPI_QR_Engine.md",
                "title": "Android Vector PdfDocument Receipt Engine & Dynamic UPI QR",
                "description": "Standard A4 / slip vector PDF generation, customer digital receipt sharing, and high-contrast NPCI dynamic UPI QR code generator.",
                "invariants": []
            }
        ]
    },
]

__all__ = ["DIMENSIONS_CORE"]
