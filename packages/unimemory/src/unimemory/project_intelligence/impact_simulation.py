"""UPIS Phase 5 10-Dimension Impact Scoring & Dry-Run Architecture Simulator Mixin."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from typing import Any

from unimemory.models import (
    ImpactDimensionAssessment,
    ImpactRelationship,
    SimulationCycleFinding,
    SimulationReport,
)
from unimemory.project_intelligence.impact_models import (
    _DEPENDENCY_PREDICATES,
    _max_sev,
)


class _ImpactSimulationMixin:
    """Dimension evaluation and dry-run simulation methods for ChangeImpactEngine."""

    def _evaluate_dimensions_and_severity(
        self,
        *,
        visited_nodes: set[str],
        by_lower: dict[str, list[sqlite3.Row]],
        direct_impacts: list[ImpactRelationship],
        indirect_impacts: list[ImpactRelationship],
        impacted_reqs: set[str],
        impacted_mods: set[str],
        impacted_ifaces: set[str],
        impacted_invs: set[str],
        impacted_tests: set[str],
        impacted_files: set[str],
        relevant_conflicts: list[dict[str, Any]],
        impact_cycles: list[list[str]],
        blocking_inv_hit: bool,
        missing_rels: list[dict[str, Any]],
        unresolved_items: list[dict[str, Any]],
        completeness: str,
    ) -> tuple[list[ImpactDimensionAssessment], str, list[str]]:
        visited_text = " ".join(
            f"{r['entity_type']} {r['canonical_name']} {r['description']}"
            for n in visited_nodes
            for r in by_lower.get(n, [])
        ).lower()

        dim_results: list[ImpactDimensionAssessment] = []
        severity = "I0"
        reasons: list[str] = []

        def _reg(name: str, status: str, entities: list[str], sev: str, note: str) -> None:
            nonlocal severity
            severity = _max_sev(severity, sev)
            dim_results.append(
                ImpactDimensionAssessment(
                    dimension=name,
                    status=status,
                    evidence_count=len(entities),
                    affected_entities=sorted(set(entities)),
                    severity_contribution=sev,
                    notes=note,
                )
            )

        # 1. Functional
        _reg(
            "Functional",
            "AFFECTED" if impacted_reqs else ("INCOMPLETE" if completeness == "INCOMPLETE" else "NOT_AFFECTED"),
            list(impacted_reqs),
            "I2" if impacted_reqs else "I0",
            "Affected functional requirements",
        )
        # 2. Architectural
        arch_ents = list(impacted_mods)
        _reg(
            "Architectural",
            "AFFECTED" if len(arch_ents) >= 2 else ("AFFECTED" if arch_ents else "NOT_AFFECTED"),
            arch_ents,
            "I3" if len(arch_ents) >= 2 else ("I2" if arch_ents else "I0"),
            "Impacted architectural modules/components",
        )
        # 3. Interface
        _reg(
            "Interface",
            "AFFECTED" if impacted_ifaces else "NOT_AFFECTED",
            list(impacted_ifaces),
            "I3" if impacted_ifaces else "I0",
            "Interfaces or RPC contracts affected",
        )
        # 4. Dependency
        dep_ents = [d.target_entity for d in direct_impacts] + [d.target_entity for d in indirect_impacts]
        dep_sev = "I4" if impact_cycles else ("I3" if indirect_impacts else ("I2" if direct_impacts else "I0"))
        _reg(
            "Dependency",
            "INCOMPLETE" if completeness == "INCOMPLETE" else ("AFFECTED" if dep_ents else "NOT_AFFECTED"),
            dep_ents,
            dep_sev,
            f"Direct={len(direct_impacts)}, Indirect={len(indirect_impacts)}, Cycles={len(impact_cycles)}",
        )
        # 5. Data
        data_hits = [n for n in visited_nodes if any(k in n for k in ("data", "db", "sqlite", "schema", "ledger", "state"))] or (["schema/data"] if any(k in visited_text for k in ("sqlite", "schema", "database", "paise", "persistence")) else [])
        _reg("Data", "AFFECTED" if data_hits else "NOT_AFFECTED", data_hits, "I4" if len(impacted_mods) >= 2 and data_hits else ("I2" if data_hits else "I0"), "Data model or persistence references")
        # 6. Security
        sec_hits = ["security/trust"] if any(k in visited_text for k in ("security", "auth", "symlink", "sandbox", "permission", "secret", "trust")) else []
        _reg("Security", "AFFECTED" if sec_hits else "NOT_AFFECTED", sec_hits, "I4" if sec_hits else "I0", "Security/trust/isolation boundary")
        # 7. Execution
        exec_hits = [r["canonical_name"] for n in visited_nodes for r in by_lower.get(n, []) if r["entity_type"] in ("Task", "Milestone", "Workflow")]
        _reg("Execution", "AFFECTED" if exec_hits else "NOT_AFFECTED", exec_hits, "I2" if exec_hits else "I0", "Task/workflow execution scope")
        # 8. Verification
        ver_ents = list(impacted_tests | impacted_invs)
        ver_status = "INCOMPLETE" if any(m["kind"] == "REQUIREMENT_WITHOUT_VERIFICATION" for m in missing_rels) else ("AFFECTED" if ver_ents else "UNKNOWN")
        ver_sev = "I5" if blocking_inv_hit else ("I3" if impacted_invs else ("I2" if impacted_tests else "I1"))
        _reg("Verification", ver_status, ver_ents, ver_sev, "Tests, invariants, and verification gaps")
        # 9. Migration
        mig_hits = ["migration/supersession"] if any(k in visited_text for k in ("migrat", "supersed", "deprecat", "upgrade")) else []
        _reg("Migration", "AFFECTED" if mig_hits else "NOT_AFFECTED", mig_hits, "I4" if mig_hits and len(impacted_mods) >= 2 else ("I2" if mig_hits else "I0"), "Schema migration or supersession impact")
        # 10. Operational
        ops_hits = ["operational"] if any(k in visited_text for k in ("deploy", "backup", "restore", "doctor", "recovery", "monitor")) else []
        _reg("Operational", "AFFECTED" if ops_hits else "NOT_AFFECTED", ops_hits, "I2" if ops_hits else "I0", "Operational diagnostics/backup/recovery")

        # Global severity overrides (unknown != I0, invariants, conflicts, incomplete bounds)
        if direct_impacts or indirect_impacts or impacted_mods or impacted_reqs or impacted_files:
            severity = _max_sev(severity, "I1")
        if relevant_conflicts:
            severity = _max_sev(severity, "I4")
            reasons.append(f"{len(relevant_conflicts)} open conflict(s) on impacted entities")
        if impact_cycles:
            severity = _max_sev(severity, "I4")
            reasons.append(f"{len(impact_cycles)} dependency cycle(s) detected")
        if blocking_inv_hit:
            severity = "I5"
            reasons.append("BLOCK_BUILD invariant impacted")
        if completeness == "INCOMPLETE":
            severity = "I5"
            reasons.append("Traversal incomplete (bound reached); unknown impact cannot be downgraded")
        if unresolved_items:
            severity = _max_sev(severity, "I5")
            reasons.append(f"{len(unresolved_items)} unresolved/ambiguous item(s) present")
        if not reasons:
            if severity == "I0":
                reasons.append("Complete analysis found zero dependents, zero conflicts, and zero invariant violations")
            else:
                reasons.append(f"Deterministic rule classification across 10 dimensions -> {severity}")

        return dim_results, severity, reasons

    def simulate_architecture_change(
        self,
        *,
        project_scope: str,
        proposed_changes: dict[str, Any],
    ) -> SimulationReport:
        """
        Purely dry-run non-mutating simulation over an in-memory copy of the project graph.
        Guarantees: `simulation_mode = 'DRY_RUN'`, `persistent_mutation = False`.
        """
        sim_seed = f"{project_scope}:{json.dumps(proposed_changes, sort_keys=True)}"
        sim_id = f"sim-{hashlib.sha256(sim_seed.encode()).hexdigest()[:14]}"
        snap_id = self._graph_snapshot_id(project_scope)

        by_id, by_lower, triplets, _, _, _, _ = self._load_project_graph(project_scope)

        proposed_mods = list(proposed_changes.get("proposed_modules") or [])
        proposed_deps = list(proposed_changes.get("proposed_dependencies") or [])
        proposed_ownership = list(proposed_changes.get("proposed_ownership") or [])
        proposed_invariants = list(proposed_changes.get("proposed_invariants") or [])
        proposed_ifaces = list(proposed_changes.get("proposed_interfaces") or [])

        boundary_violations: list[dict[str, Any]] = []
        invariant_violations: list[dict[str, Any]] = []
        missing_evidence: list[dict[str, Any]] = []
        warnings: list[str] = []
        downstream_impacts: list[ImpactRelationship] = []

        # Build pure in-memory adjacency graph from project-scoped triplets
        existing_adj: dict[str, list[str]] = {}
        for tr in triplets:
            s = str(tr["subject"])
            o = str(tr["object"])
            existing_adj.setdefault(s, []).append(o)

        def _find_all_cycles(adj: dict[str, list[str]]) -> list[list[str]]:
            """Return one deterministic cycle witness per cyclic SCC in O(V + E).

            Iterative Kosaraju traversal avoids Python recursion limits. Enumerating
            every simple cycle is exponential on dense graphs and is unnecessary
            for compatibility classification; one witness per cyclic SCC retains
            the incompatibility signal with bounded work.
            """
            nodes = sorted(set(adj) | {v for targets in adj.values() for v in targets})
            graph = {node: sorted(set(adj.get(node, []))) for node in nodes}
            reverse: dict[str, list[str]] = {node: [] for node in nodes}
            for source, targets in graph.items():
                for target in targets:
                    reverse[target].append(source)
            for targets in reverse.values():
                targets.sort()

            visited: set[str] = set()
            finish_order: list[str] = []
            for root in nodes:
                if root in visited:
                    continue
                visited.add(root)
                stack: list[tuple[str, int]] = [(root, 0)]
                while stack:
                    node, offset = stack[-1]
                    neighbors = graph.get(node, [])
                    if offset < len(neighbors):
                        nxt = neighbors[offset]
                        stack[-1] = (node, offset + 1)
                        if nxt not in visited:
                            visited.add(nxt)
                            stack.append((nxt, 0))
                    else:
                        finish_order.append(node)
                        stack.pop()

            components: list[list[str]] = []
            assigned: set[str] = set()
            for root in reversed(finish_order):
                if root in assigned:
                    continue
                component: list[str] = []
                pending = [root]
                assigned.add(root)
                while pending:
                    node = pending.pop()
                    component.append(node)
                    for nxt in reverse.get(node, []):
                        if nxt not in assigned:
                            assigned.add(nxt)
                            pending.append(nxt)
                components.append(sorted(component))

            witnesses: list[list[str]] = []
            for component in components:
                members = set(component)
                if len(component) == 1:
                    only = component[0]
                    if only in graph.get(only, []):
                        witnesses.append([only, only])
                    continue

                state: dict[str, int] = {}
                parent: dict[str, str] = {}
                witness: list[str] | None = None
                for root in component:
                    if state.get(root, 0):
                        continue
                    state[root] = 1
                    walk: list[tuple[str, Any]] = [(root, iter(n for n in graph.get(root, []) if n in members))]
                    while walk and witness is None:
                        node, neighbors = walk[-1]
                        try:
                            nxt = next(neighbors)
                        except StopIteration:
                            state[node] = 2
                            walk.pop()
                            continue

                        nxt_state = state.get(nxt, 0)
                        if nxt_state == 0:
                            parent[nxt] = node
                            state[nxt] = 1
                            walk.append((nxt, iter(n for n in graph.get(nxt, []) if n in members)))
                        elif nxt_state == 1:
                            chain = [node]
                            while chain[-1] != nxt:
                                chain.append(parent[chain[-1]])
                            chain.reverse()
                            witness = [*chain, nxt]
                    if witness is not None:
                        break
                if witness:
                    witnesses.append(witness)

            return sorted(witnesses, key=lambda cycle: tuple(part.lower() for part in cycle))

        pre_cycles = _find_all_cycles(existing_adj)
        pre_cycle_sigs = {tuple(x.lower() for x in c) for c in pre_cycles}

        # Apply hypothetical changes to an IN-MEMORY copy ONLY
        sim_adj: dict[str, list[str]] = {k: list(v) for k, v in existing_adj.items()}
        known_lower = {k for k in by_lower} | {m.get("name", "").lower() for m in proposed_mods if m.get("name")}

        for m in proposed_mods:
            mname = str(m.get("name", "")).strip()
            target_scope = str(m.get("project_scope", project_scope)).strip()
            if not mname:
                missing_evidence.append({"kind": "EMPTY_PROPOSED_MODULE"})
                continue
            if target_scope != project_scope:
                boundary_violations.append({
                    "kind": "CROSS_PROJECT_MODULE_BOUNDARY_VIOLATION",
                    "module": mname,
                    "target_scope": target_scope,
                    "expected_scope": project_scope,
                })
            # Check existing ownership collision
            seen_own_mod: set[tuple[str, str]] = set()
            for row in by_lower.get(mname.lower(), []):
                meta = json.loads(row["metadata_json"] or "{}")
                if m.get("owner_module") and meta.get("owner_module") and m["owner_module"] != meta["owner_module"]:
                    key = (mname.lower(), str(meta["owner_module"]))
                    if key not in seen_own_mod:
                        seen_own_mod.add(key)
                        boundary_violations.append({
                            "kind": "OWNERSHIP_BOUNDARY_CONFLICT",
                            "entity": mname,
                            "existing_owner": meta["owner_module"],
                            "proposed_owner": m["owner_module"],
                        })

        seen_reassign: set[tuple[str, str]] = set()
        for own in proposed_ownership:
            ent = str(own.get("entity", "")).strip()
            new_owner = str(own.get("new_owner", "")).strip()
            for row in by_lower.get(ent.lower(), []):
                meta = json.loads(row["metadata_json"] or "{}")
                if meta.get("owner_module") and meta["owner_module"] != new_owner:
                    key = (ent.lower(), str(meta["owner_module"]))
                    if key not in seen_reassign:
                        seen_reassign.add(key)
                        boundary_violations.append({
                            "kind": "OWNERSHIP_REASSIGNMENT_CONFLICT",
                            "entity": ent,
                            "existing_owner": meta["owner_module"],
                            "proposed_owner": new_owner,
                        })

        for dep in proposed_deps:
            src = str(dep.get("source", "")).strip()
            tgt = str(dep.get("target", "")).strip()
            pred = str(dep.get("predicate", "DEPENDS_ON")).strip().upper()
            tgt_proj = str(dep.get("target_project", project_scope)).strip()

            if not src or not tgt:
                missing_evidence.append({"kind": "INVALID_PROPOSED_DEPENDENCY", "dep": dep})
                continue
            if pred not in _DEPENDENCY_PREDICATES:
                missing_evidence.append({"kind": "UNSUPPORTED_RELATIONSHIP_TYPE", "predicate": pred})
                continue
            if tgt_proj != project_scope:
                boundary_violations.append({
                    "kind": "CROSS_PROJECT_DEPENDENCY_BOUNDARY_VIOLATION",
                    "source": src,
                    "target": tgt,
                    "target_project": tgt_proj,
                })
                continue
            if src.lower() not in known_lower or tgt.lower() not in known_lower:
                missing_evidence.append({
                    "kind": "UNGROUNDED_HYPOTHETICAL_NODE",
                    "source": src,
                    "target": tgt,
                    "reason": "One or both dependency endpoints do not exist in project graph or proposed modules",
                })

            sim_adj.setdefault(src, []).append(tgt)
            downstream_impacts.append(
                ImpactRelationship(
                    source_entity=src,
                    target_entity=tgt,
                    relationship_type=pred,
                    classification="DIRECT",
                    direction="DOWNSTREAM",
                    dependency_path=[src, tgt],
                    depth=1,
                    provenance="dry_run_simulation",
                    evidence_source="SIMULATION",
                    certainty="INFERRED",
                    explanation=f"Hypothetical {src} --[{pred}]--> {tgt}",
                )
            )

        # Detect cycles after hypothetical changes
        post_cycles = _find_all_cycles(sim_adj)
        cycle_findings: list[SimulationCycleFinding] = []
        for idx, c in enumerate(post_cycles):
            sig = tuple(x.lower() for x in c)
            status = "PRE_EXISTING" if sig in pre_cycle_sigs else "NEWLY_INTRODUCED"
            cycle_findings.append(
                SimulationCycleFinding(
                    cycle_id=f"cyc-{idx + 1}",
                    status=status,
                    cycle_path=c,
                    explanation=f"{status} circular dependency: {' -> '.join(c)}",
                )
            )

        # Invariant checks against existing Constraint rows + proposed invariants
        all_constraints = [r for r in by_id.values() if r["entity_type"] == "Constraint"]
        for c_row in all_constraints:
            c_name = str(c_row["canonical_name"])
            c_desc = str(c_row["description"]).lower()
            meta = json.loads(c_row["metadata_json"] or "{}")
            enf = str(meta.get("enforcement") or (meta.get("invariant") or {}).get("enforcement") or "WARN").upper()

            # Check if any proposed dependency breaks explicit forbidden target ("forbidden", "no <x> dependency", or target match)
            for dep in proposed_deps:
                tgt = str(dep.get("target", "")).lower()
                src = str(dep.get("source", "")).lower()
                if (tgt and tgt in c_desc and any(w in c_desc for w in ("no ", "forbid", "never", "must not", "prohibit"))) or (
                    src and tgt and src == str(meta.get("source", "")).lower() and tgt == str(meta.get("forbidden_target", "")).lower()
                ):
                    invariant_violations.append({
                        "invariant": c_name,
                        "enforcement": enf,
                        "details": f"Proposed edge {dep.get('source')} -> {dep.get('target')} conflicts with '{c_row['description']}'",
                    })
                elif any(n in visited for n in (src, tgt) for visited in [{tgt, src}]) and "cycle" in c_desc and any(cf.status == "NEWLY_INTRODUCED" for cf in cycle_findings):
                    invariant_violations.append({
                        "invariant": c_name,
                        "enforcement": enf,
                        "details": "Newly introduced cycle violates acyclic invariant",
                    })

        for pinv in proposed_invariants:
            if pinv.get("violated"):
                invariant_violations.append({
                    "invariant": str(pinv.get("invariant_id", "PROPOSED_INV")),
                    "enforcement": str(pinv.get("enforcement", "BLOCK_BUILD")),
                    "details": str(pinv.get("details", "Explicit proposed invariant violation")),
                })

        if proposed_ifaces and not any(by_lower.get(str(i.get("module", "")).lower()) or any(m.get("name", "").lower() == str(i.get("module", "")).lower() for m in proposed_mods) for i in proposed_ifaces):
            missing_evidence.append({"kind": "INTERFACE_WITHOUT_KNOWN_MODULE", "interfaces": proposed_ifaces})

        # Result classification: never classify incomplete evidence as COMPATIBLE
        new_cycles = [cf for cf in cycle_findings if cf.status == "NEWLY_INTRODUCED"]
        if boundary_violations or invariant_violations or new_cycles:
            classification = "INCOMPATIBLE"
            explanation = (
                f"Incompatible: {len(boundary_violations)} boundary violation(s), "
                f"{len(invariant_violations)} invariant violation(s), "
                f"{len(new_cycles)} newly introduced cycle(s)."
            )
        elif missing_evidence or not self._project_exists(project_scope):
            classification = "INDETERMINATE"
            explanation = f"Indeterminate due to {len(missing_evidence)} missing evidence/grounding item(s)."
        elif cycle_findings or warnings:
            classification = "COMPATIBLE_WITH_WARNINGS"
            explanation = f"No new incompatibilities introduced; {len(cycle_findings)} pre-existing cycle(s) noted."
        else:
            classification = "COMPATIBLE"
            explanation = "Proposed architecture changes are compatible with existing graph, boundaries, and invariants."

        return SimulationReport(
            simulation_id=sim_id,
            project_id=project_scope,
            simulation_mode="DRY_RUN",
            persistent_mutation=False,
            proposed_changes=proposed_changes,
            graph_snapshot_id=snap_id,
            boundary_violations=boundary_violations,
            detected_cycles=cycle_findings,
            invariant_violations=invariant_violations,
            downstream_impacts=downstream_impacts,
            missing_evidence=missing_evidence,
            warnings=warnings,
            result_classification=classification,
            explanation=explanation,
        )
