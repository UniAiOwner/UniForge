# UPIS Phase 6 Performance & Reliability Report

**Date:** 2026-12-08  
**Environment:** Linux x86_64, Python 3.14.10, SQLite WAL, in-memory/temp DBs

---

## 1. Event Authentication, Validation & Deduplication Latency
| Workload | Volume | Total Elapsed (ms) | Mean Latency (ms/item) | Outcome |
| :--- | ---: | ---: | ---: | :--- |
| HMAC-SHA256 Signed Events | 100 events | 24.34 ms | 0.24 ms | `PROCESSED` |
| Idempotent Duplicate Replay | 100 events | 2.28 ms | 0.023 ms | `DUPLICATE` |
| Ed25519 Signed Events | 50 events | 34.76 ms | 0.70 ms | `PROCESSED` |
| Invalid/Forged Signature Reject | 50 events | 7.46 ms | 0.15 ms | `INVALID_SIGNATURE` |

## 2. Global Intelligence Layer Latency
| Operation | Dataset Size | Total Elapsed (ms) | Notes |
| :--- | :--- | ---: | :--- |
| Opt-in candidate sanitize + approve + aggregate | 30 contributions (3 projects x 10 patterns) | 163.16 ms | Enforced `min_contributors >= 3` |
| Privacy-safe global pattern query | 10 indexed global patterns | 0.32 ms | Zero contributor IDs returned |

## 3. Bounded Resource Guarantees
- Retry exhaustion strictly bounded (`max_retries=3` default) transitioning `RETRY_PENDING -> PROCESSING_FAILED`.
- No unbounded event queues or background threads introduced.
- Zero LLM or network calls in core verification/ingestion paths.
