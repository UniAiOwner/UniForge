# P5 L01–L14 Static vs Runtime Layer Evidence Mapping

- Every canonical layer (`L01..L14`) emits a `LayerEvidence` record keeping `static_status`, `runtime_status`, `visual_status`, `accessibility_status`, and `performance_status` separate (`verification/orchestrator.py`).
- Excluded layers (`NOT_APPLICABLE` in UDC) preserve `NOT_APPLICABLE` across all dimensions; applicable layers preserve P2 `static_status` while keeping unexecuted runtime checks `UNVERIFIED`.
