# 📑 03_Split_Pricing_and_Revenue_Math.md — Split Pricing Model, Fee Mathematics & Law ACC-001 Invariants
**Project:** UniDesign  
**Dimension:** `02_DOMAIN_RULES_AND_FSM`  
**Architectural Layer:** `LAYER_1_DOMAIN`  
**Standard Version:** 2026 SOTA Modular Production Specification

---

## 🎯 1. Overview & Objective
Integer Paise accounting for government portal fees, operator convenience charges, taxes, discounts, and strict zero-float math.

---

## 🔒 2. Architectural Invariants (Machine-Executable Contracts)
The following invariant blocks are machine-compiled and enforced by `unigov` during build and commit phases:

<!-- UNIGOV_INVARIANT_START -->
{
  "id": "INV-FIN-001",
  "layer": "LAYER_1_DOMAIN",
  "title": "Law ACC-001 Zero Float Financial Math",
  "rule_type": "FORBIDDEN_TOKENS",
  "file_patterns": [
    "**/billing/**",
    "**/ledger/**",
    "**/domain/inventory/**",
    "**/pos/**"
  ],
  "params": {
    "forbidden_tokens": [
      "Float",
      "Double",
      "BigDecimal.toFloat",
      "0.18f"
    ]
  },
  "enforcement": "BLOCK_BUILD"
}
<!-- UNIGOV_INVARIANT_END -->


---

## 📝 3. Detailed Specification & Production Implementation Rules
*(Fill out specific project domain schemas, FSM state tables, or hardware contracts below)*

### Core Invariants:
1. All changes must pass verified CI/CD gates before merging.
2. Zero shortcut implementations (Law-000).
3. Zero silent error suppression.

---
*Created automatically by UniGov v0.6.0 Modular Scaffolder*
