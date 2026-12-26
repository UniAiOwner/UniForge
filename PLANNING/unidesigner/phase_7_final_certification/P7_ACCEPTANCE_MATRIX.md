# P7 Acceptance Matrix (P7-AC-01 to P7-AC-42)

| Group | Criteria | Status | Evidence |
| :--- | :--- | :---: | :--- |
| P7-AC-01..04 | Baseline `0b4e153` + P6 state verified; protected files preserved; Threat Model & Trust Map | **PASS** | `P7_BASELINE_INTEGRITY.md`, `P7_THREAT_MODEL.md`, `P7_TRUST_BOUNDARY_MAP.md` |
| P7-AC-05..07 | UDC adversarial validation, safe YAML, 512 KB resource bounds | **PASS** | `test_p7_udc_oversized_and_unsafe_yaml_rejected` |
| P7-AC-08..09 | P2 L01–L14 static rules & static/runtime separation | **PASS** | `tests/ui_designer/test_14_layers.py`, `test_layer_audit.py` |
| P7-AC-10..13 | P3 research trust, DTCG alias/cycle checks, SVG XXE/script hardening, Evolution approval | **PASS** | `test_p7_svg_xxe_doctype_and_script_rejected`, `test_dtcg_and_components.py` |
| P7-AC-14..17 | P4 compiler validation, `SafeSourceWriter` symlink/traversal protection, privacy policy review | **PASS** | `test_p7_compiler_validation_and_safe_writer_symlink_protection`, `test_android_security_and_pilots.py` |
| P7-AC-18..19 | P5 evidence integrity, `.approved.json` SHA-256 verification, no fabricated runtime PASS | **PASS** | `test_p7_visual_baseline_tampering_rejected`, `test_p5_visual_qa.py` |
| P7-AC-20..30 | P6 registry, UniGov fail-closed, UniSkill trust, UniMemory provenance, UniVerify, UniExec, UniBus recursive scrub, UniWatch, Triad/UniReview/Deliberation/ScreenStudio | **PASS** | `test_p7_unigov_*`, `test_p7_unibus_*`, `test_p6_contracts_and_registry.py`, `test_p6_adapters_and_workflows.py` |
| P7-AC-31..35 | Workflow recovery, concurrency, determinism, dependency boundaries, legacy API/CLI compatibility | **PASS** | `test_p7_determinism_concurrency_and_partial_failure_preservation`, `98 passed` combined |
| P7-AC-36..42 | Critical threats tested, regression classified, zero secrets, 0 DAG cycles, dossier complete | **PASS** | `P7_FINAL_CERTIFICATION_REPORT.md` |
