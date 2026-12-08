"""
UPIS Phase 5: Deterministic Change Impact Engine & Dry-Run Architecture Simulator (`UM-PIE`).

No LLMs, no vector DBs, no network calls, zero persistent mutations during analysis/simulation.
Canonical 10 dimensions from `UPIS_MASTER_ARCHITECTURE_V1.md` §14 + formalized I0-I5 rules.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from collections import deque
from datetime import UTC, datetime
from typing import Any

from unimemory.models import (
    ChangeImpactReport,
    DependencyPath,
    ImpactDimensionAssessment,
    ImpactRelationship,
    SimulationCycleFinding,
    SimulationReport,
)
from unimemory.project_intelligence.context_retriever import ProjectContextAssembler
from unimemory.project_intelligence.extractor import (
    extract_from_json,
    extract_from_markdown,
    parse_frontmatter,
)

ENGINE_VERSION = "upis-impact-v1.0"

CANONICAL_10_DIMENSIONS: tuple[str, ...] = (
    "Functional",
    "Architectural",
    "Interface",
    "Dependency",
    "Data",
    "Security",
    "Execution",
    "Verification",
    "Migration",
    "Operational",
)

SUPPORTED_INPUT_TYPES = frozenset({
    "entity",
    "requirement",
    "proposal_id",
    "plan_text",
    "document",
    "interface_change",
})

_DEPENDENCY_PREDICATES = frozenset({
    "DEPENDS_ON",
    "COMPONENT_DEPENDS_ON_COMPONENT",
    "TASK_DEPENDS_ON_TASK",
    "REQUIRES",
    "USES",
    "IMPLEMENTS",
    "TASK_IMPLEMENTS_FEATURE",
    "MODULE_CONTAINS_COMPONENT",
    "FEATURE_BELONGS_TO_MODULE",
    "PROJECT_CONTAINS_MODULE",
    "INTERFACE_EXPOSED_BY_MODULE",
    "TEST_VERIFIES_REQUIREMENT",
    "DECISION_SUPERSEDES_DECISION",
    "OWNED_BY",
})

_SEVERITY_ORDER = {"I0": 0, "I1": 1, "I2": 2, "I3": 3, "I4": 4, "I5": 5}


def _max_sev(a: str, b: str) -> str:
    return a if _SEVERITY_ORDER.get(a, 5) >= _SEVERITY_ORDER.get(b, 5) else b


class ChangeImpactEngine:
    """Deterministic bounded graph impact analyzer and dry-run architecture simulator."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn
        self.assembler = ProjectContextAssembler(conn)

    def _graph_snapshot_id(self, project_scope: str) -> str:
        row = self.conn.execute(
            """
            SELECT count(*) AS cnt, COALESCE(max(tx_from), '') AS latest_tx
            FROM project_knowledge WHERE project_scope = ?
            """,
            (project_scope,),
        ).fetchone()
        raw = f"{project_scope}:{row['cnt']}:{row['latest_tx']}"
        return f"snap-{hashlib.sha256(raw.encode()).hexdigest()[:12]}"

    def _project_exists(self, project_scope: str) -> bool:
        cnt = self.conn.execute(
            "SELECT count(*) FROM project_knowledge WHERE project_scope = ?",
            (project_scope,),
        ).fetchone()[0]
        if cnt > 0:
            return True
        src_cnt = self.conn.execute(
            "SELECT count(*) FROM project_sources WHERE project_scope = ?",
            (project_scope,),
        ).fetchone()[0]
        return src_cnt > 0

    def _load_project_graph(
        self,
        project_scope: str,
    ) -> tuple[
        dict[str, sqlite3.Row],
        dict[str, list[sqlite3.Row]],
        list[dict[str, Any]],
        dict[str, list[dict[str, Any]]],
        dict[str, list[dict[str, Any]]],
        list[sqlite3.Row],
        list[dict[str, Any]],
    ]:
        current_rows = self.conn.execute(
            "SELECT * FROM project_knowledge WHERE project_scope = ? AND is_current = 1 ORDER BY canonical_name ASC",
            (project_scope,),
        ).fetchall()
        by_id = {str(r["knowledge_id"]): r for r in current_rows}
        by_lower: dict[str, list[sqlite3.Row]] = {}
        for r in current_rows:
            by_lower.setdefault(str(r["canonical_name"]).lower(), []).append(r)

        known_names = {str(r["canonical_name"]) for r in current_rows}
        triplets = self.assembler._project_scoped_triplets(project_scope, known_names)

        outgoing: dict[str, list[dict[str, Any]]] = {}
        incoming: dict[str, list[dict[str, Any]]] = {}
        missing_prov_edges: list[dict[str, Any]] = []
        for tr in triplets:
            if not str(tr.get("provenance") or "").strip():
                missing_prov_edges.append({
                    "kind": "MISSING_RELATIONSHIP_PROVENANCE",
                    "fact_id": tr["fact_id"],
                    "edge": f"{tr['subject']} --[{tr['predicate']}]--> {tr['object']}",
                })
                continue
            outgoing.setdefault(str(tr["subject"]).lower(), []).append(tr)
            incoming.setdefault(str(tr["object"]).lower(), []).append(tr)

        for k in outgoing:
            outgoing[k].sort(key=lambda x: (str(x["predicate"]), str(x["object"]), str(x["fact_id"])))
        for k in incoming:
            incoming[k].sort(key=lambda x: (str(x["predicate"]), str(x["subject"]), str(x["fact_id"])))

        conflicts = self.conn.execute(
            "SELECT * FROM project_conflicts WHERE project_scope = ? AND status = 'OPEN'",
            (project_scope,),
        ).fetchall()

        return by_id, by_lower, triplets, outgoing, incoming, conflicts, missing_prov_edges

    def analyze_change_impact(
        self,
        *,
        project_scope: str,
        input_type: str,
        input_reference: str,
        raw_content: str | None = None,
        max_depth: int = 4,
        max_nodes: int = 250,
        max_edges: int = 500,
        max_paths: int = 100,
    ) -> ChangeImpactReport:
        """Deterministically compute direct/indirect change impact, 10 dimensions, and I0-I5 severity."""
        t0 = time.perf_counter()
        now = datetime.now(UTC).isoformat()
        report_seed = f"{project_scope}|{input_type}|{input_reference}|{max_depth}|{max_nodes}|{max_edges}"
        report_id = f"imp-{hashlib.sha256(report_seed.encode()).hexdigest()[:14]}"

        if input_type not in SUPPORTED_INPUT_TYPES or not input_reference.strip():
            return ChangeImpactReport(
                report_id=report_id,
                project_id=project_scope,
                analysis_id=report_id,
                input_type=input_type,
                input_reference=input_reference,
                analyzed_at=now,
                severity="I5",
                severity_reasons=["INVALID_OR_UNSUPPORTED_INPUT"],
                limitations=[f"Unsupported input_type='{input_type}' or empty input_reference."],
                analysis_completeness="INVALID_INPUT",
                evidence_quality="UNRESOLVED",
            )

        if not self._project_exists(project_scope):
            return ChangeImpactReport(
                report_id=report_id,
                project_id=project_scope,
                analysis_id=report_id,
                input_type=input_type,
                input_reference=input_reference,
                analyzed_at=now,
                severity="I5",
                severity_reasons=["PROJECT_NOT_FOUND_OR_EMPTY"],
                limitations=[f"Project '{project_scope}' has no registered knowledge or sources."],
                analysis_completeness="INCOMPLETE",
                evidence_quality="UNRESOLVED",
            )

        by_id, by_lower, triplets, outgoing, incoming, open_conflicts, missing_rels = self._load_project_graph(
            project_scope
        )
        snap_id = self._graph_snapshot_id(project_scope)

        # Resolve seeds from input_type
        seeds: list[str] = []
        input_revision = ""
        unresolved_items: list[dict[str, Any]] = []
        provenance_list: list[dict[str, Any]] = []

        if input_type in ("entity", "requirement", "interface_change"):
            matched = by_lower.get(input_reference.strip().lower(), [])
            if not matched:
                for r in by_id.values():
                    meta = json.loads(r["metadata_json"] or "{}")
                    if str(meta.get("requirement_id", "")).lower() == input_reference.strip().lower():
                        matched.append(r)
            if not matched:
                res = self.assembler.resolver.resolve_entity_name(project_scope, input_reference)
                if res["resolved"]:
                    matched = by_lower.get(res["resolved"]["canonical_name"].lower(), [])
                elif res["ambiguous"]:
                    unresolved_items.append({"kind": "AMBIGUOUS_INPUT_ENTITY", "candidates": res["candidates"]})
            for m in matched:
                seeds.append(str(m["canonical_name"]))
                input_revision = str(m["revision"])
                provenance_list.append({"knowledge_id": m["knowledge_id"], "source_id": m["source_id"], "canonical_name": m["canonical_name"]})
        elif input_type == "proposal_id":
            prop = self.conn.execute(
                "SELECT * FROM knowledge_proposals WHERE proposal_id = ? AND project_scope = ?",
                (input_reference, project_scope),
            ).fetchone()
            if prop:
                input_revision = str(prop["proposal_revision"])
                comp = json.loads(prop["comparison_json"] or "{}")
                for it in comp.get("items", []):
                    seeds.append(str(it["canonical_name"]))
                    if it.get("existing_canonical_name"):
                        seeds.append(str(it["existing_canonical_name"]))
                provenance_list.append({"proposal_id": prop["proposal_id"], "source_path": prop["source_path"]})
        elif input_type in ("plan_text", "document"):
            text_body = raw_content or ""
            if text_body.strip():
                fm, body = parse_frontmatter(text_body) if input_reference.lower().endswith(".md") else ({}, text_body)
                if input_reference.lower().endswith(".json"):
                    ext_items, _ = extract_from_json(relative_path=input_reference, text=text_body, source_category="TECHNICAL_SPEC")
                else:
                    ext_items, _ = extract_from_markdown(relative_path=input_reference, text=body, frontmatter=fm, source_category="MASTER_PLAN")
                for ei in ext_items:
                    if ei.canonical_name.lower() in by_lower:
                        seeds.append(ei.canonical_name)
                input_revision = str(fm.get("version", ""))
                provenance_list.append({"document": input_reference})

        # Deduplicate seeds stably
        seen_seed_low: set[str] = set()
        unique_seeds: list[str] = []
        for s in seeds:
            if s.lower() not in seen_seed_low:
                seen_seed_low.add(s.lower())
                unique_seeds.append(s)

        if not unique_seeds:
            unresolved_items.append({"kind": "UNKNOWN_TARGET_OR_NO_GRAPH_SEED", "input_reference": input_reference})
            return ChangeImpactReport(
                report_id=report_id,
                project_id=project_scope,
                analysis_id=report_id,
                input_type=input_type,
                input_reference=input_reference,
                input_revision=input_revision,
                analyzed_at=now,
                graph_snapshot_id=snap_id,
                severity="I5",
                severity_reasons=["UNKNOWN_IMPACT_MISSING_SEED_IN_PROJECT_GRAPH"],
                missing_relationships=missing_rels + [{"kind": "TARGET_NOT_FOUND_IN_GRAPH", "entity": input_reference}],
                unresolved_items=unresolved_items,
                evidence_quality="UNRESOLVED",
                provenance=provenance_list,
                limitations=["Target entity/plan could not be grounded in existing project graph; unknown impact cannot be reported as I0."],
                analysis_completeness="INCOMPLETE",
            )

        # Bounded deterministic BFS in both DOWNSTREAM and UPSTREAM directions
        direct_impacts: list[ImpactRelationship] = []
        indirect_impacts: list[ImpactRelationship] = []
        dep_paths: list[DependencyPath] = []
        limitations: list[str] = []
        completeness = "COMPLETE"

        visited_nodes: set[str] = {s.lower() for s in unique_seeds}
        visited_by_dir: dict[str, set[str]] = {
            "DOWNSTREAM": set(visited_nodes),
            "UPSTREAM": set(visited_nodes),
        }
        edges_examined = 0
        nodes_visited_count = len(visited_nodes)
        seen_rel_sigs: set[tuple[str, str, str, str]] = set()
        impact_cycles: list[list[str]] = []

        # Queue entries: (node_lower, depth, path_nodes, direction, seed_origin)
        q: deque[tuple[str, int, list[str], str]] = deque()
        for s in unique_seeds:
            q.append((s.lower(), 0, [s], "DOWNSTREAM"))
            q.append((s.lower(), 0, [s], "UPSTREAM"))

        while q:
            if nodes_visited_count >= max_nodes:
                completeness = "INCOMPLETE"
                limitations.append(f"TRAVERSAL_NODE_LIMIT_REACHED:{max_nodes}")
                break
            if edges_examined >= max_edges:
                completeness = "INCOMPLETE"
                limitations.append(f"TRAVERSAL_EDGE_LIMIT_REACHED:{max_edges}")
                break

            curr_low, depth, path, direction = q.popleft()
            if depth >= max_depth:
                # Check if unexpanded outgoing/incoming edges exist beyond max_depth
                more = outgoing.get(curr_low, []) if direction == "DOWNSTREAM" else incoming.get(curr_low, [])
                if more:
                    completeness = "INCOMPLETE"
                    if f"MAX_DEPTH_REACHED:{max_depth}" not in limitations:
                        limitations.append(f"MAX_DEPTH_REACHED:{max_depth}")
                continue

            edge_list = outgoing.get(curr_low, []) if direction == "DOWNSTREAM" else incoming.get(curr_low, [])
            for tr in edge_list:
                edges_examined += 1
                if edges_examined > max_edges:
                    completeness = "INCOMPLETE"
                    limitations.append(f"TRAVERSAL_EDGE_LIMIT_REACHED:{max_edges}")
                    break

                nxt = str(tr["object"]) if direction == "DOWNSTREAM" else str(tr["subject"])
                nxt_low = nxt.lower()
                new_path = [*path, nxt] if direction == "DOWNSTREAM" else [nxt, *path]

                # Detect cycle without infinite loop
                if nxt_low in {p.lower() for p in path}:
                    impact_cycles.append(new_path)
                    continue

                sig = (str(tr["subject"]), str(tr["predicate"]), str(tr["object"]), direction)
                if sig in seen_rel_sigs:
                    continue
                seen_rel_sigs.add(sig)

                klass = "DIRECT" if depth == 0 else "INDIRECT"
                inv_or_req = None
                for row_match in by_lower.get(nxt_low, []):
                    if row_match["entity_type"] in ("Constraint", "Requirement"):
                        inv_or_req = str(row_match["canonical_name"])
                        break

                rel_obj = ImpactRelationship(
                    source_entity=str(tr["subject"]),
                    target_entity=str(tr["object"]),
                    relationship_type=str(tr["predicate"]),
                    classification=klass,
                    direction=direction,
                    dependency_path=new_path,
                    depth=depth + 1,
                    provenance=str(tr["provenance"]),
                    evidence_source=str(tr["authority"]),
                    certainty="EXPLICIT",
                    relevant_invariant_or_req=inv_or_req,
                    explanation=(
                        f"{direction} {klass.lower()} link at depth {depth + 1}: "
                        f"{' -> '.join(new_path)} via {tr['predicate']}"
                    ),
                )
                if klass == "DIRECT":
                    direct_impacts.append(rel_obj)
                else:
                    indirect_impacts.append(rel_obj)

                if len(dep_paths) < max_paths and str(tr["predicate"]).upper() in _DEPENDENCY_PREDICATES:
                    dep_paths.append(
                        DependencyPath(
                            direction=direction,
                            source=str(tr["subject"]),
                            predicate=str(tr["predicate"]),
                            target=str(tr["object"]),
                            hop_distance=depth + 1,
                            path_nodes=new_path,
                            provenance=str(tr["provenance"]),
                        )
                    )

                if nxt_low not in visited_by_dir[direction]:
                    visited_by_dir[direction].add(nxt_low)
                    if nxt_low not in visited_nodes:
                        visited_nodes.add(nxt_low)
                        nodes_visited_count += 1
                    q.append((nxt_low, depth + 1, new_path, direction))

        # Collect typed impacted buckets across all visited nodes
        impacted_reqs: set[str] = set()
        impacted_mods: set[str] = set()
        impacted_ifaces: set[str] = set()
        impacted_invs: set[str] = set()
        impacted_files: set[str] = set()
        impacted_symbols: set[str] = set()
        impacted_tests: set[str] = set()
        impacted_ver_evidence: set[str] = set()
        blocking_inv_hit = False

        # Scan source files & codebase symbols associated with visited entities
        for nlow in sorted(visited_nodes):
            for r in by_lower.get(nlow, []):
                etype = str(r["entity_type"])
                cname = str(r["canonical_name"])
                meta = json.loads(r["metadata_json"] or "{}")
                provenance_list.append({"knowledge_id": r["knowledge_id"], "source_id": r["source_id"], "canonical_name": cname})

                if etype == "Requirement":
                    impacted_reqs.add(cname)
                elif etype in ("Module", "Component"):
                    impacted_mods.add(cname)
                elif etype in ("Interface", "API"):
                    impacted_ifaces.add(cname)
                elif etype == "Constraint":
                    impacted_invs.add(cname)
                    inv_meta = meta.get("invariant") or {}
                    if str(meta.get("enforcement") or inv_meta.get("enforcement") or "").upper() == "BLOCK_BUILD":
                        blocking_inv_hit = True
                elif etype in ("Test", "TestReport"):
                    impacted_tests.add(cname)
                elif etype == "CodeSymbol":
                    impacted_symbols.add(cname)

                if r["verification_status"] == "VERIFIED":
                    impacted_ver_evidence.add(f"{cname}:{r['verification_status']}")
                if meta.get("ambiguous") or meta.get("certainty") == "UNRESOLVED":
                    unresolved_items.append({"kind": "AMBIGUOUS_ENTITY", "canonical_name": cname})

        # Also check VFS codebase symbols inside this project DB matching visited entity names
        for sym in self.conn.execute(
            "SELECT symbol_name, file_path FROM codebase_symbols_vfs WHERE project = ?",
            (project_scope,),
        ).fetchall():
            if str(sym["symbol_name"]).lower() in visited_nodes:
                impacted_symbols.add(str(sym["symbol_name"]))
                impacted_files.add(str(sym["file_path"]))

        # Check project_sources matching source code files
        for sr in self.conn.execute(
            "SELECT relative_path, source_type FROM project_sources WHERE project_scope = ? AND deleted_at IS NULL",
            (project_scope,),
        ).fetchall():
            if sr["source_type"] == "SOURCE_CODE":
                fname = str(sr["relative_path"])
                stem = fname.rsplit("/", 1)[-1].rsplit(".", 1)[0].lower()
                stem_norm = stem.replace("_", "")
                if any(stem_norm == n.replace("_", "").lower() or (len(stem) >= 4 and stem in n) or n in stem for n in visited_nodes):
                    impacted_files.add(fname)
                    if "test_" in fname.lower() or "/tests/" in fname.lower():
                        impacted_tests.add(fname)

        # Missing relationship checks (§4.6)
        for req in impacted_reqs:
            req_rows = by_lower.get(req.lower(), [])
            for rr in req_rows:
                if rr["implementation_status"] == "NOT_STARTED":
                    missing_rels.append({"kind": "REQUIREMENT_WITHOUT_IMPLEMENTATION", "entity": req})
                if rr["verification_status"] == "NOT_VERIFIED":
                    missing_rels.append({"kind": "REQUIREMENT_WITHOUT_VERIFICATION", "entity": req})
            has_test_edge = any(
                str(t["predicate"]).upper() == "TEST_VERIFIES_REQUIREMENT" and str(t["object"]).lower() == req.lower()
                for t in triplets
            )
            if not has_test_edge and not impacted_tests:
                missing_rels.append({"kind": "REQUIREMENT_WITHOUT_TEST_LINKAGE", "entity": req})

        for mod in impacted_mods:
            has_iface = any(
                (str(t["subject"]).lower() == mod.lower() or str(t["object"]).lower() == mod.lower())
                and str(t["predicate"]).upper() in ("INTERFACE_EXPOSED_BY_MODULE", "MODULE_CONTAINS_COMPONENT")
                for t in triplets
            )
            if not has_iface:
                missing_rels.append({"kind": "MODULE_WITHOUT_INTERFACE_EVIDENCE", "entity": mod})

        # Open conflicts touching visited entities
        relevant_conflicts = [
            dict(c)
            for c in open_conflicts
            if str(c["entity_name"]).lower() in visited_nodes
        ]

        # Compute 10 impact dimensions deterministically
        dimensions, severity, severity_reasons = self._evaluate_dimensions_and_severity(
            visited_nodes=visited_nodes,
            by_lower=by_lower,
            direct_impacts=direct_impacts,
            indirect_impacts=indirect_impacts,
            impacted_reqs=impacted_reqs,
            impacted_mods=impacted_mods,
            impacted_ifaces=impacted_ifaces,
            impacted_invs=impacted_invs,
            impacted_tests=impacted_tests,
            impacted_files=impacted_files,
            relevant_conflicts=relevant_conflicts,
            impact_cycles=impact_cycles,
            blocking_inv_hit=blocking_inv_hit,
            missing_rels=missing_rels,
            unresolved_items=unresolved_items,
            completeness=completeness,
        )

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return ChangeImpactReport(
            report_id=report_id,
            project_id=project_scope,
            analysis_id=report_id,
            input_type=input_type,
            input_reference=input_reference,
            input_revision=input_revision,
            analyzed_at=now,
            engine_version=ENGINE_VERSION,
            graph_snapshot_id=snap_id,
            direct_impacts=direct_impacts,
            indirect_impacts=indirect_impacts,
            impacted_requirements=sorted(impacted_reqs),
            impacted_modules=sorted(impacted_mods),
            impacted_interfaces=sorted(impacted_ifaces),
            impacted_invariants=sorted(impacted_invs),
            impacted_implementation_files=sorted(impacted_files),
            impacted_symbols=sorted(impacted_symbols),
            impacted_tests=sorted(impacted_tests),
            impacted_verification_evidence=sorted(impacted_ver_evidence),
            dependency_paths=dep_paths,
            severity=severity,
            severity_reasons=severity_reasons,
            impact_dimensions=dimensions,
            missing_relationships=missing_rels,
            unresolved_items=unresolved_items,
            evidence_quality="INCOMPLETE" if completeness == "INCOMPLETE" or unresolved_items else "EXPLICIT",
            provenance=provenance_list,
            limitations=limitations,
            analysis_completeness=completeness,
            metrics={
                "nodes_visited": nodes_visited_count,
                "edges_examined": edges_examined,
                "cycles_encountered": len(impact_cycles),
                "runtime_ms": elapsed_ms,
                "bounds": {"max_depth": max_depth, "max_nodes": max_nodes, "max_edges": max_edges},
            },
        )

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
            cycles: list[list[str]] = []
            seen_cycles: set[tuple[str, ...]] = set()
            nodes = sorted(set(adj.keys()) | {v for vs in adj.values() for v in vs})

            def _dfs(start: str, curr: str, path: list[str], on_stack: set[str]) -> None:
                for nxt in sorted(adj.get(curr, [])):
                    if nxt.lower() == start.lower() and len(path) >= 2:
                        cyc = [*path, nxt]
                        norm_cyc = tuple(x.lower() for x in cyc)
                        if norm_cyc not in seen_cycles:
                            seen_cycles.add(norm_cyc)
                            cycles.append(cyc)
                    elif nxt.lower() not in on_stack and len(path) < 12:
                        on_stack.add(nxt.lower())
                        _dfs(start, nxt, [*path, nxt], on_stack)
                        on_stack.remove(nxt.lower())

            for n in nodes:
                _dfs(n, n, [n], {n.lower()})
            return cycles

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
