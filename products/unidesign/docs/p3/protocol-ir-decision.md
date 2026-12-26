# P3.4 — Protocol & Experience IR Decision Record

**Phase:** P3.4 (Experience Proposal Contract / IR Decision)  
**Date:** 2026-12-23  
**Decision:** **Use versioned JSON Schema v0.1 (`experience-proposal.schema.json` + `operation.schema.json`); DO NOT introduce a bespoke Experience IR programming language.**

## Gap Analysis Summary

1. **Candidate Formats Evaluated:**
   - **Option A — Declarative JSON Schema Proposal (`specs/proposal/*.schema.json`):** Bounded enum of 7 operations (`prioritize`, `group`, `expand`, `collapse`, `annotate`, `density`, `variant`), strict `additionalProperties: false`, stable IDs, explicit confirmation & host-outcome handoff envelopes.
   - **Option B — Bespoke Experience IR / DSL:** Custom AST/expression language with control flow or layout scripts.
2. **Evidence & Rationale:**
   - Every P3 requirement (`P3.4.1`–`P3.4.10`) is satisfied by Option A with zero executable-payload surface (`TM-P3-01`).
   - Introducing a bespoke IR in P3 would violate `P3-INV-02` (no executable payloads) and `P3_EXECUTION_PLAN.md §3.4.7` ("Create a bespoke Experience IR only if a written gap analysis demonstrates a necessary missing semantic or governance capability").
   - Revisit condition: Only if P4 runtime or P5 multi-platform adapters demonstrate a concrete multi-step composition gap that declarative operations cannot express.
