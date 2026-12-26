"""Extended architectural dimension metadata (Dimensions 9-15) for UniGov scaffolder."""

DIMENSIONS_EXT: list[dict] = [
    {
        "index": 9,
        "folder_name": "09_SECURITY_RBAC_AND_KEYSTORE",
        "filename": "09_SECURITY_RBAC_AND_KEYSTORE.md",
        "title": "Security, RBAC & Android Keystore Encryption",
        "layer": "LAYER_4_SECURITY",
        "description": "Hardware-backed Keystore AES-256-GCM, salted password hashing (Argon2id/PBKDF2), and strict least-privilege RBAC roles.",
        "invariants": [
            {
                "id": "INV-SEC-001",
                "layer": "LAYER_4_SECURITY",
                "title": "Zero Hardcoded Secret Tokens",
                "rule_type": "FORBIDDEN_TOKENS",
                "file_patterns": ["**/*.kt", "**/*.ts", "**/*.py"],
                "params": {"forbidden_patterns": ["AIza[0-9A-Za-z-_]{35}", "ghp_[0-9A-Za-z]{36}"]},
                "enforcement": "BLOCK_BUILD",
            }
        ],
        "sub_documents": [
            {
                "filename": "01_Android_Keystore_Hardware_TEE_Security.md",
                "title": "Android Keystore Hardware TEE/StrongBox Cryptographic Engine",
                "description": "Master key generation in hardware-backed TEE, AES-256-GCM IV prefixing, key attestation, and streaming file vault encryption.",
                "invariants": []
            },
            {
                "filename": "02_UIDAI_and_Aadhaar_Act_Compliance_Spec.md",
                "title": "UIDAI Regulations & Aadhaar Act 2016 Statutory Compliance",
                "description": "Absolute prohibition of raw 12-digit Aadhaar storage; mandatory 8-digit client-side masking (XXXX-XXXX-1234), and salted SHA-256 deduplication.",
                "invariants": []
            },
            {
                "filename": "03_DPDP_Act_2023_and_RAM_Memory_Scrubbing.md",
                "title": "Digital Personal Data Protection (DPDP) Act 2023 & RAM Scrubbing",
                "description": "Explicit purpose limitation, citizen intake consent, immediate memory scrubbing of OCR buffers via Arrays.fill('\\\\0'), and right to erasure.",
                "invariants": [
                    {
                        "id": "INV-SEC-001",
                        "layer": "LAYER_4_SECURITY",
                        "title": "Zero Hardcoded Secret Tokens",
                        "rule_type": "FORBIDDEN_TOKENS",
                        "file_patterns": ["**/*.kt", "**/*.ts", "**/*.py"],
                        "params": {"forbidden_patterns": ["AIza[0-9A-Za-z-_]{35}", "ghp_[0-9A-Za-z]{36}"]},
                        "enforcement": "BLOCK_BUILD",
                    }
                ]
            },
            {
                "filename": "04_Role_Based_Access_Control_RBAC.md",
                "title": "Role-Based Access Control (RBAC) & Sensitive Action Gates",
                "description": "Owner, Operator, and Auditor roles; elevated re-authentication for sensitive document reveal, payment adjustments, and data export.",
                "invariants": []
            }
        ]
    },
    {
        "index": 10,
        "folder_name": "10_TEST_PYRAMID_AND_SLAS",
        "filename": "10_TEST_PYRAMID_AND_SLAS.md",
        "title": "Test Strategy, Performance Budgets & SLAs",
        "layer": "LAYER_4_SECURITY",
        "description": "Cold start SLAs (< 800ms), 60/120fps UI render budgets, Room migration tests, and E2E verification test suites.",
        "invariants": [],
        "sub_documents": [
            {
                "filename": "01_Test_Strategy_and_Pyramid.md",
                "title": "Automated Test Strategy & Test Pyramid Architecture",
                "description": "Testing distribution: 70% Unit tests (domain & state machines), 20% Integration tests (Room DAOs, hardware mocks), and 10% E2E UI tests.",
                "invariants": []
            },
            {
                "filename": "02_Unit_and_Turbine_StateFlow_Test_Specs.md",
                "title": "JUnit 5, MockK Repositories & Turbine StateFlow Test Specs",
                "description": "Unit test specifications for domain interactors, mock repository testing, and Turbine coroutine StateFlow event assertions.",
                "invariants": []
            },
            {
                "filename": "03_Performance_Budgets_and_SLAs.md",
                "title": "Frontline Performance Budgets & Non-Functional SLAs",
                "description": "Deterministic SLAs: sub-50ms customer search latency, sub-800ms CameraX OCR processing, 60fps UI rendering, cold start <= 800ms.",
                "invariants": []
            }
        ]
    },
    {
        "index": 11,
        "folder_name": "11_OBSERVABILITY_AND_ROLLOUT",
        "filename": "11_OBSERVABILITY_AND_ROLLOUT.md",
        "title": "Observability, Telemetry & Staged Rollout",
        "layer": "LAYER_4_SECURITY",
        "description": "Structured breadcrumb crash logging (zero PII leaks), local diagnostic log bundles, and staged feature rollout flags.",
        "invariants": [
            {
                "id": "INV-OBS-001",
                "layer": "LAYER_4_SECURITY",
                "title": "Universal Error Capture, PII Scrubbing & Shareable Telemetry",
                "rule_type": "FORBIDDEN_TOKENS",
                "file_patterns": ["**/telemetry/**", "**/logging/**", "**/error_logs/**"],
                "params": {"forbidden_tokens": ["printStackTrace()"]},
                "enforcement": "WARN",
            }
        ],
        "sub_documents": [
            {
                "filename": "01_Structured_Local_Logging_and_Audit.md",
                "title": "Structured Local Diagnostic Logging & PII Leak Defense",
                "description": "Logback Android integration, contextual breadcrumbs, error severity categories, and absolute prohibition of PII in application logs.",
                "invariants": []
            },
            {
                "filename": "02_Inotify_Filesystem_Sentinel_Spec.md",
                "title": "UniGov Inotify Filesystem Sentinel & Runtime Watchdog",
                "description": "Real-time file mutation tracking, continuous architectural drift monitoring, staged secret detection, and automated backup hooks.",
                "invariants": []
            },
            {
                "filename": "03_Safe_Staged_Rollout_and_Feature_Flags.md",
                "title": "Safe Staged Rollout, Local Feature Flags & Version Compatibility",
                "description": "Local feature flags, dark launching new service workflows, backward-compatible API contracts, and graceful rollback procedures.",
                "invariants": []
            }
        ]
    },
    {
        "index": 12,
        "folder_name": "12_ON_DEVICE_AI_AND_SLM_LIMITS",
        "filename": "12_ON_DEVICE_AI_AND_SLM_LIMITS.md",
        "title": "On-Device SLM Intelligence & Memory Ceilings",
        "layer": "LAYER_5_INTELLIGENCE",
        "description": "Quantized SLM models, maximum RAM ceiling (<= 350MB), inference latency SLAs (< 400ms), and low-battery safety switches.",
        "invariants": [
            {
                "id": "INV-AI-001",
                "layer": "LAYER_5_INTELLIGENCE",
                "title": "On-Device AI Memory & Battery Guardrail",
                "rule_type": "LATENCY_BUDGET",
                "file_patterns": ["**/cortex/**", "**/ai/**", "**/slm/**"],
                "params": {"max_ram_mb": 350, "max_latency_ms": 400},
                "enforcement": "WARN",
            }
        ],
        "sub_documents": [
            {
                "filename": "01_Frame_Quality_Pre_Flight_Gate.md",
                "title": "Frame Quality Pre-Flight Gate (Laplacian Blur & Glare)",
                "description": "Laplacian variance blur evaluation, luminance clipping (glare detection), perspective skew estimation, and operator guidance prompts.",
                "invariants": []
            },
            {
                "filename": "02_Document_Taxonomy_Classifier.md",
                "title": "Heuristic Document Taxonomy Classifier",
                "description": "Multi-taxonomy document classification: Aadhaar (front/back), PAN card, Voter ID (EPIC), Ration Card, Domicile, and Income certificates.",
                "invariants": []
            },
            {
                "filename": "03_Geometric_Entity_Parsers.md",
                "title": "Geometric Entity Extractors & Regex Parsers",
                "description": "Deterministic entity extraction: full name, date of birth, gender, care-of, document ID number, address, and bounding box scoring.",
                "invariants": []
            },
            {
                "filename": "04_Memory_and_Compute_Ceilings.md",
                "title": "On-Device Memory Limits, Bitmap Recycling & Compute Ceilings",
                "description": "Strict RAM ceiling (<= 120MB for image pipelines), automatic Bitmap recycling, non-blocking coroutine dispatching, and low-battery pauses.",
                "invariants": [
                    {
                        "id": "INV-AI-001",
                        "layer": "LAYER_5_INTELLIGENCE",
                        "title": "On-Device AI Memory & Battery Guardrail",
                        "rule_type": "LATENCY_BUDGET",
                        "file_patterns": ["**/cortex/**", "**/ai/**", "**/slm/**"],
                        "params": {"max_ram_mb": 350, "max_latency_ms": 400},
                        "enforcement": "WARN",
                    }
                ]
            }
        ]
    },
    {
        "index": 13,
        "folder_name": "13_TAMPER_PROOF_AUDIT_LEDGER",
        "filename": "13_TAMPER_PROOF_AUDIT_LEDGER.md",
        "title": "Cryptographic Audit Ledger & Fraud Prevention",
        "layer": "LAYER_5_INTELLIGENCE",
        "description": "Merkle-tree hash chained audit entries for every transaction, discount, or cancellation to detect employee theft.",
        "invariants": [],
        "sub_documents": [
            {
                "filename": "01_Merkle_Hash_Chaining_Architecture.md",
                "title": "Merkle Hash-Chained Audit Ledger Architecture",
                "description": "Immutable cryptographic chaining: current_hash = SHA256(prev_hash + actor_id + timestamp + payload_json), tamper-evident validation.",
                "invariants": []
            },
            {
                "filename": "02_Audit_Event_Taxonomy_and_Triggers.md",
                "title": "Audit Event Taxonomy & Operational Mutation Triggers",
                "description": "Audit event catalog: record creation, fee adjustments, service status transitions, document reveal events, and data export attempts.",
                "invariants": []
            },
            {
                "filename": "03_Cryptographic_Integrity_Verification.md",
                "title": "Cryptographic Ledger Integrity Verification & Fraud Detection",
                "description": "Deterministic audit ledger verification algorithm, broken chain detection, unauthorized database mutation alerts, and compliance reports.",
                "invariants": []
            }
        ]
    },
    {
        "index": 14,
        "folder_name": "14_DISASTER_RECOVERY_60S_SWAP",
        "filename": "14_DISASTER_RECOVERY_60S_SWAP.md",
        "title": "60-Second Disaster Recovery & Hardware Swap Protocol",
        "layer": "LAYER_5_INTELLIGENCE",
        "description": "Encrypted P2P local Wi-Fi / BLE hot-standby sync, allowing instant replacement and recovery if a phone breaks.",
        "invariants": [],
        "sub_documents": [
            {
                "filename": "01_SQLite_WAL_Encrypted_Snapshot_Backup.md",
                "title": "SQLite WAL Encrypted Snapshot & Backup Strategy",
                "description": "Atomic online database snapshots via VACUUM INTO, WAL checkpointing, client-side AES-256 backup encryption, and local storage targets.",
                "invariants": []
            },
            {
                "filename": "02_Sixty_Second_Hardware_Swap_Protocol.md",
                "title": "Sixty-Second Hardware Device Replacement Protocol",
                "description": "Shopfront emergency device replacement: quick app install, QR key restore, encrypted backup ingestion, and zero data loss resumption.",
                "invariants": []
            }
        ]
    },
    {
        "index": 15,
        "folder_name": "15_SELF_HEALING_AND_RESILIENCE",
        "filename": "15_SELF_HEALING_AND_RESILIENCE.md",
        "title": "Self-Healing App Architecture & Safe Mode",
        "layer": "LAYER_5_INTELLIGENCE",
        "description": "Automatic migration rollback, corrupted transaction isolation (quarantine), and non-fatal fallback recovery.",
        "invariants": [],
        "sub_documents": [
            {
                "filename": "01_Database_Corruption_Auto_Recovery.md",
                "title": "Database Corruption Detection & Automated Recovery",
                "description": "Automatic PRAGMA integrity_check on boot, corrupted page quarantine, salvage JSON dumps, and safe database rebuilding.",
                "invariants": []
            },
            {
                "filename": "02_Safe_Mode_Boot_and_Rollback.md",
                "title": "Safe Mode Boot Loop Protection & Config Rollback",
                "description": "Crash loop detection (> 3 crashes in 60s), Safe Mode boot with diagnostic HUD, feature flag disabling, and config rollback.",
                "invariants": []
            },
            {
                "filename": "03_Peripheral_Circuit_Breakers.md",
                "title": "Peripheral Circuit Breakers & Hardware Degradation Handlers",
                "description": "Circuit breakers for Bluetooth thermal printer (timeout backoff, queue buffering) and camera sensors (manual file upload fallback).",
                "invariants": []
            }
        ]
    }
]

__all__ = ["DIMENSIONS_EXT"]
