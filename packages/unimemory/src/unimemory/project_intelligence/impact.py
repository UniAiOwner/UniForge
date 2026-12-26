"""
UPIS Phase 5: Deterministic Change Impact Engine & Dry-Run Architecture Simulator (`UM-PIE`).

No LLMs, no vector DBs, no network calls, zero persistent mutations during analysis/simulation.
Canonical 10 dimensions from `UPIS_MASTER_ARCHITECTURE_V1.md` §14 + formalized I0-I5 rules.
"""

from __future__ import annotations

import hashlib
import json
import time
from collections import deque
from datetime import UTC, datetime
from typing import Any

from unimemory.models import (
    ChangeImpactReport,
    DependencyPath,
    ImpactRelationship,
)
from unimemory.project_intelligence.extractor import (
    extract_from_json,
    extract_from_markdown,
    parse_frontmatter,
)
from unimemory.project_intelligence.impact_models import (
    _DEPENDENCY_PREDICATES,
    _SEVERITY_ORDER,
    CANONICAL_10_DIMENSIONS,
    ENGINE_VERSION,
    SUPPORTED_INPUT_TYPES,
    _ImpactGraphMixin,
    _max_sev,
)
from unimemory.project_intelligence.impact_simulation import _ImpactSimulationMixin

__all__ = [
    "CANONICAL_10_DIMENSIONS",
    "ENGINE_VERSION",
    "SUPPORTED_INPUT_TYPES",
    "ChangeImpactEngine",
    "_DEPENDENCY_PREDICATES",
    "_SEVERITY_ORDER",
    "_max_sev",
]


class ChangeImpactEngine(_ImpactGraphMixin, _ImpactSimulationMixin):
    """Deterministic bounded graph impact analyzer and dry-run architecture simulator."""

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

