# P3 Cross-Domain Conformance & Integration Guide

**Document version:** 0.1.0  
**Scope:** Adopting UniDesign P3 Contracts (`P3.7.7`, P4 Consumer Handoff)  

## 1. Domain Neutrality Contract
UniDesign P3 schemas and `p3_validator.py` contain **zero** product-specific business rules (`UniRetail`, `UniMed`, etc.). Consuming applications supply:
1. A product-neutral `Intent` with an opaque `task_reference.task_ref_id`.
2. A privacy-minimized `UXM` with explicit preferences and bounded `inferred_signals`.
3. A declarative `ExperienceProposal` referencing only components in `p2_component_catalogue.json` (or a signed trusted catalogue).
4. `platform_context` (`platform`, `window_class`: `compact` | `medium` | `expanded`).

## 2. Running the Conformance Suite Locally
```bash
/home/uniai/.local/venv314/bin/python tools/validate_p3_schemas.py
/home/uniai/.local/venv314/bin/pytest tools/test_p3_conformance.py -v --tb=short
```

## 3. Adding a New Component or Synthetic Domain Fixture
- Register the component in `specs/catalogue/p2_component_catalogue.json` with explicit `allowed_dimensions`, `allowed_variants`, `allowed_properties`, `protected_properties`, and `shared_conformance_evidenced: true`.
- Add synthetic fixtures under `specs/fixtures/valid/`, `specs/fixtures/invalid/`, or `specs/fixtures/adversarial/` without any real customer/patient data or product imports.
- Verify golden normalized outputs and adversarial fail-closed behavior in `tools/test_p3_conformance.py`.
