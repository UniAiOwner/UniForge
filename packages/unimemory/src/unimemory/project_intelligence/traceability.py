"""
UPIS Phase 5: Deterministic Requirement-to-Architecture-to-Code-to-Test Traceability Engine (`UM-PIE`).

No LLMs, no network calls, zero persistent mutations during analysis.
Strict project isolation (`project_scope`) across `project_knowledge`, `project_sources`,
`_project_scoped_triplets`, `codebase_symbols_vfs`, and `entity_resolution_candidates`.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from unimemory.models import TraceabilityLinkItem, TraceabilityReport
from unimemory.project_intelligence.context_retriever import ProjectContextAssembler
from unimemory.project_intelligence.traceability_helpers import (
    CANONICAL_TRACEABILITY_STATES,
    ENGINE_VERSION,
    check_report_source_links,
    classify_traceability_state,
    collect_superseded_active_refs,
    detect_disk_drift,
    detect_orphans,
    is_test_path,
    norm_tokens,
    parse_iso_dt,
    traverse_requirement_graph,
)

__all__ = [
    "CANONICAL_TRACEABILITY_STATES",
    "ENGINE_VERSION",
    "RequirementTraceabilityEngine",
]


class RequirementTraceabilityEngine:
    """Builds verifiable requirement -> architecture -> code -> test traceability matrices."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn
        self.assembler = ProjectContextAssembler(conn)

    def analyze_requirement_traceability(
        self,
        *,
        project_scope: str,
        project_root: Path | str | None = None,
        stale_after_hours: float | None = None,
    ) -> TraceabilityReport:
        """
        Deterministically compute requirement traceability across architecture, modules,
        interfaces/symbols, implementation files, tests, and verification timestamps.
        Read-only and zero persistent DB mutations.
        """
        t0 = time.perf_counter()
        now_dt = datetime.now(UTC)
        now_iso = now_dt.isoformat()
        root_path = Path(project_root).resolve() if project_root else None

        seed = f"trace|{project_scope}|{stale_after_hours or ''}"
        report_id = f"trc-{hashlib.sha256(seed.encode()).hexdigest()[:14]}"

        all_rows = self.conn.execute(
            """
            SELECT * FROM project_knowledge
            WHERE project_scope = ?
            ORDER BY is_current DESC, revision DESC, canonical_name ASC
            """,
            (project_scope,),
        ).fetchall()

        current_rows = [r for r in all_rows if int(r["is_current"]) == 1]
        superseded_rows = [
            r for r in all_rows if str(r["plan_status"]) in ("SUPERSEDED", "DEPRECATED")
        ]

        sources = self.conn.execute(
            """
            SELECT * FROM project_sources
            WHERE project_scope = ? AND deleted_at IS NULL
            ORDER BY relative_path ASC
            """,
            (project_scope,),
        ).fetchall()

        if not all_rows and not sources:
            return TraceabilityReport(
                report_id=report_id,
                project_id=project_scope,
                analyzed_at=now_iso,
                engine_version=ENGINE_VERSION,
                warnings=[f"PROJECT_NOT_FOUND_OR_EMPTY:{project_scope}"],
            )

        by_lower: dict[str, list[sqlite3.Row]] = {}
        for r in current_rows:
            by_lower.setdefault(str(r["canonical_name"]).lower(), []).append(r)

        src_by_id = {str(s["source_id"]): s for s in sources}
        known_names = {str(r["canonical_name"]) for r in current_rows}
        triplets = self.assembler._project_scoped_triplets(project_scope, known_names)

        outgoing: dict[str, list[dict[str, Any]]] = {}
        incoming: dict[str, list[dict[str, Any]]] = {}
        for tr in triplets:
            outgoing.setdefault(str(tr["subject"]).lower(), []).append(tr)
            incoming.setdefault(str(tr["object"]).lower(), []).append(tr)

        vfs_symbols = self.conn.execute(
            "SELECT * FROM codebase_symbols_vfs WHERE project = ? ORDER BY file_path ASC, line_number ASC",
            (project_scope,),
        ).fetchall()
        symbols_by_file: dict[str, list[sqlite3.Row]] = {}
        for sym in vfs_symbols:
            symbols_by_file.setdefault(str(sym["file_path"]), []).append(sym)

        pending_candidates = self.conn.execute(
            "SELECT * FROM entity_resolution_candidates WHERE project_scope = ? AND status = 'PENDING'",
            (project_scope,),
        ).fetchall()
        open_conflicts = self.conn.execute(
            "SELECT * FROM project_conflicts WHERE project_scope = ? AND status = 'OPEN'",
            (project_scope,),
        ).fetchall()

        modified_disk_files = detect_disk_drift(root_path, sources)

        impl_source_files: list[sqlite3.Row] = []
        test_source_files: list[sqlite3.Row] = []
        report_sources: list[sqlite3.Row] = []
        for s in sources:
            rel = str(s["relative_path"])
            st = str(s["source_type"])
            if is_test_path(rel):
                test_source_files.append(s)
            elif st in ("SOURCE_CODE",):
                impl_source_files.append(s)
            elif st in ("TEST_REPORT", "VERIFICATION_REPORT", "AUDIT_REPORT", "IMPLEMENTATION_REPORT"):
                report_sources.append(s)

        superseded_names_lower = {
            str(r["canonical_name"]).lower(): r for r in superseded_rows
        }
        superseded_ids = {str(r["knowledge_id"]): r for r in superseded_rows}
        superseded_active_refs, seen_sup_refs = collect_superseded_active_refs(
            triplets, superseded_names_lower, by_lower
        )

        requirements: list[sqlite3.Row] = []
        for r in current_rows:
            meta = json.loads(r["metadata_json"] or "{}")
            if str(r["entity_type"]) == "Requirement" or str(meta.get("requirement_id") or "").strip():
                requirements.append(r)
        requirements.sort(
            key=lambda r: (
                str(json.loads(r["metadata_json"] or "{}").get("requirement_id") or r["knowledge_id"]).lower(),
                str(r["canonical_name"]).lower(),
                str(r["knowledge_id"]),
            )
        )

        linked_impl_files_global: set[str] = set()
        linked_test_files_global: set[str] = set()
        linked_test_entities_global: set[str] = set()

        state_counts: dict[str, int] = {s: 0 for s in CANONICAL_TRACEABILITY_STATES}
        items: list[TraceabilityLinkItem] = []
        warnings: list[str] = []

        for req in requirements:
            meta = json.loads(req["metadata_json"] or "{}")
            req_id = str(meta.get("requirement_id") or req["knowledge_id"]).strip()
            cname = str(req["canonical_name"]).strip()
            kid = str(req["knowledge_id"])
            req_low = cname.lower()
            req_id_low = req_id.lower()
            req_tokens = norm_tokens(f"{req_id} {cname} {req['description']}")

            plan_status = str(req["plan_status"])
            impl_status = str(req["implementation_status"])
            ver_status = str(req["verification_status"])

            arch_elements: set[str] = set()
            modules: set[str] = set()
            interfaces_and_symbols: set[str] = set()
            implementation_files: set[str] = set()
            verification_timestamps: list[str] = []
            impl_timestamps: list[str] = []
            failed_evidence = ver_status in ("FAILED", "VERIFICATION_BLOCKED")

            if meta.get("module"):
                modules.add(str(meta["module"]))
            if isinstance(meta.get("modules"), list):
                for m in meta["modules"]:
                    modules.add(str(m))
            if isinstance(meta.get("implementation_files"), list):
                for f in meta["implementation_files"]:
                    implementation_files.add(str(f))

            graph_entities, tests, item_superseded_refs, provenance_edges = traverse_requirement_graph(
                req_low,
                req_id_low,
                outgoing,
                incoming,
                superseded_names_lower,
                superseded_ids,
                by_lower,
            )

            for elow in sorted(graph_entities):
                for erow in by_lower.get(elow, []):
                    ekind = str(erow["entity_type"])
                    ename = str(erow["canonical_name"])
                    emeta = json.loads(erow["metadata_json"] or "{}")
                    if ekind == "Module":
                        modules.add(ename)
                        arch_elements.add(ename)
                    elif ekind in ("Component", "ArchitectureDecision", "Workflow", "Constraint", "DataModel"):
                        arch_elements.add(ename)
                    elif ekind in ("Interface", "API", "CodeSymbol"):
                        interfaces_and_symbols.add(ename)
                    elif ekind in ("Test", "TestReport", "VerificationEvidence"):
                        tests.add(ename)
                        if str(emeta.get("status", "")).upper() in ("FAILED", "FAIL") or int(emeta.get("failed", 0) or 0) > 0:
                            failed_evidence = True
                        ts = str(emeta.get("verified_at") or erow["tx_from"] or "")
                        if ts:
                            verification_timestamps.append(ts)
                        elif str(erow["verification_status"]) == "VERIFIED" and erow["tx_from"]:
                            verification_timestamps.append(str(erow["tx_from"]))
                    elif ekind == "ImplementationEvidence":
                        if emeta.get("relative_path"):
                            implementation_files.add(str(emeta["relative_path"]))

                    if emeta.get("file_path"):
                        fpath_meta = str(emeta["file_path"])
                        if is_test_path(fpath_meta):
                            tests.add(fpath_meta)
                        else:
                            implementation_files.add(fpath_meta)
                    src_row = src_by_id.get(str(erow["source_id"]))
                    if src_row and str(src_row["source_type"]) == "SOURCE_CODE":
                        s_rel = str(src_row["relative_path"])
                        if is_test_path(s_rel):
                            tests.add(s_rel)
                        else:
                            implementation_files.add(s_rel)

            entity_match_tokens = req_tokens | norm_tokens(" ".join(modules | arch_elements))
            for sym in vfs_symbols:
                sname = str(sym["symbol_name"])
                sfpath = str(sym["file_path"])
                sdoc = str(sym["doc_summary"] or "")
                sym_hay = f"{sname} {sfpath} {sdoc}".lower()
                explicit_sym_hit = (
                    sname.lower() in graph_entities
                    or (len(req_id_low) >= 4 and req_id_low in sym_hay)
                    or any(m.lower() == sname.lower() for m in modules | arch_elements)
                    or any(
                        len(tok) >= 5 and (tok in sname.lower() or tok in sdoc.lower())
                        for tok in entity_match_tokens
                    )
                )
                if explicit_sym_hit:
                    interfaces_and_symbols.add(sname)
                    if is_test_path(sfpath):
                        tests.add(sfpath)
                    else:
                        implementation_files.add(sfpath)

            for sf in impl_source_files:
                srel = str(sf["relative_path"])
                if srel in implementation_files:
                    if sf["last_processed_at"]:
                        impl_timestamps.append(str(sf["last_processed_at"]))
                    continue
                stem = srel.rsplit("/", 1)[-1].rsplit(".", 1)[0].lower()
                stem_norm = stem.replace("_", "")
                if any(
                    stem_norm == n.replace("_", "").lower()
                    or (len(stem) >= 4 and stem in n)
                    or (len(req_id_low) >= 4 and req_id_low in srel.lower())
                    for n in graph_entities
                ):
                    implementation_files.add(srel)
                    if sf["last_processed_at"]:
                        impl_timestamps.append(str(sf["last_processed_at"]))

            for tf in test_source_files:
                trel = str(tf["relative_path"])
                if trel in tests:
                    continue
                stem = trel.rsplit("/", 1)[-1].rsplit(".", 1)[0].lower()
                clean_stem = stem.removeprefix("test_").removesuffix("_test")
                clean_norm = clean_stem.replace("_", "")
                if any(
                    clean_norm == n.replace("_", "").lower()
                    or (len(clean_stem) >= 4 and clean_stem in n)
                    or (len(req_id_low) >= 4 and req_id_low in trel.lower())
                    for n in graph_entities
                ):
                    tests.add(trel)

            if check_report_source_links(
                report_sources,
                by_lower,
                current_rows,
                req_low,
                req_id_low,
                tests,
                verification_timestamps,
            ):
                failed_evidence = True

            if ver_status == "VERIFIED" and req["tx_from"]:
                verification_timestamps.append(str(req["tx_from"]))

            if meta.get("uses_superseded"):
                item_superseded_refs.append(str(meta["uses_superseded"]))
            req_desc_low = str(req["description"]).lower()
            for sname_low, srow in superseded_names_lower.items():
                if sname_low not in by_lower and len(sname_low) >= 4 and sname_low in req_desc_low:
                    s_name = str(srow["canonical_name"])
                    item_superseded_refs.append(s_name)
                    sig = (s_name, kid)
                    if sig not in seen_sup_refs:
                        seen_sup_refs.add(sig)
                        superseded_active_refs.append({
                            "superseded_entity": s_name,
                            "superseded_knowledge_id": str(srow["knowledge_id"]),
                            "superseded_by": str(srow["superseded_by"] or ""),
                            "active_relationship": f"{cname} references deprecated/superseded '{s_name}' in description",
                            "provenance": str(req["source_id"]),
                        })

            linked_impl_files_global.update(implementation_files)
            for t in tests:
                if is_test_path(t):
                    linked_test_files_global.add(t)
                else:
                    linked_test_entities_global.add(t.lower())

            matching_candidates = [
                c
                for c in pending_candidates
                if str(c["source_name"]).lower() in graph_entities
                or str(c["target_canonical_name"]).lower() in graph_entities
                or str(c["source_name"]).lower() == req_id_low
            ]
            matching_conflicts = [
                c
                for c in open_conflicts
                if str(c["entity_name"]).lower() in graph_entities
            ]
            has_mapping_ambiguity = bool(matching_candidates or matching_conflicts)
            is_underspecified = (
                float(req["confidence"]) < 0.75
                or bool(meta.get("ambiguous"))
                or str(meta.get("certainty", "")) == "UNRESOLVED"
            )

            ver_dts = [dt for ts in verification_timestamps if (dt := parse_iso_dt(ts)) is not None]
            impl_dts = [dt for ts in impl_timestamps if (dt := parse_iso_dt(ts)) is not None]
            latest_ver_dt = max(ver_dts) if ver_dts else None
            latest_impl_dt = max(impl_dts) if impl_dts else None

            is_stale = False
            stale_reasons: list[str] = []
            if latest_ver_dt is not None:
                if latest_impl_dt is not None and latest_impl_dt > latest_ver_dt:
                    is_stale = True
                    stale_reasons.append("IMPLEMENTATION_NEWER_THAN_VERIFICATION")
                if any(f in modified_disk_files for f in implementation_files | tests):
                    is_stale = True
                    stale_reasons.append("DISK_SOURCE_HASH_DRIFT_SINCE_VERIFICATION")
                if stale_after_hours is not None:
                    age_hours = (now_dt - latest_ver_dt).total_seconds() / 3600.0
                    if age_hours > stale_after_hours:
                        is_stale = True
                        stale_reasons.append(f"VERIFICATION_AGE_EXCEEDED:{round(age_hours, 2)}h>{stale_after_hours}h")

            has_impl = bool(implementation_files) or impl_status == "IMPLEMENTED"
            has_test = bool(tests)
            has_verified = ver_status == "VERIFIED" and not failed_evidence
            is_partial_impl = impl_status in ("IN_PROGRESS", "PARTIALLY_IMPLEMENTED") or bool(meta.get("partial"))

            missing_links: list[str] = []
            if not arch_elements and not modules:
                missing_links.append("ARCHITECTURE_OR_MODULE")
            if not has_impl:
                missing_links.append("IMPLEMENTATION")
            if not has_test:
                missing_links.append("TEST")
            if not has_verified:
                missing_links.append("VERIFICATION")

            tstate, evidence_quality, next_action = classify_traceability_state(
                has_mapping_ambiguity=has_mapping_ambiguity,
                failed_evidence=failed_evidence,
                is_stale=is_stale,
                stale_reasons=stale_reasons,
                is_underspecified=is_underspecified,
                arch_elements=arch_elements,
                modules=modules,
                implementation_files=implementation_files,
                tests=tests,
                impl_status=impl_status,
                ver_status=ver_status,
                is_partial_impl=is_partial_impl,
                has_impl=has_impl,
                has_test=has_test,
                has_verified=has_verified,
                plan_status=plan_status,
            )

            state_counts[tstate] = state_counts.get(tstate, 0) + 1
            items.append(
                TraceabilityLinkItem(
                    requirement_id=req_id,
                    canonical_name=cname,
                    revision=int(req["revision"]),
                    plan_status=plan_status,
                    implementation_status=impl_status,
                    verification_status=ver_status,
                    traceability_state=tstate,
                    architecture_elements=sorted(arch_elements),
                    modules=sorted(modules),
                    interfaces_and_symbols=sorted(interfaces_and_symbols),
                    implementation_files=sorted(implementation_files),
                    tests=sorted(tests),
                    verification_timestamps=sorted(set(verification_timestamps)),
                    missing_links=missing_links,
                    superseded_references=sorted(set(item_superseded_refs)),
                    provenance={
                        "knowledge_id": kid,
                        "source_id": str(req["source_id"]),
                        "edges": sorted(set(provenance_edges)),
                        "stale_reasons": stale_reasons,
                        "ambiguous_candidates": len(matching_candidates),
                        "open_conflicts": len(matching_conflicts),
                    },
                    evidence_quality=evidence_quality,
                    recommended_next_action=next_action,
                )
            )

        orphan_implementations, orphan_tests = detect_orphans(
            impl_source_files,
            test_source_files,
            current_rows,
            symbols_by_file,
            linked_impl_files_global,
            linked_test_files_global,
            linked_test_entities_global,
        )

        if superseded_active_refs:
            warnings.append(f"SUPERSEDED_ACTIVE_REFERENCES:{len(superseded_active_refs)}")

        _elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return TraceabilityReport(
            report_id=report_id,
            project_id=project_scope,
            analyzed_at=now_iso,
            engine_version=ENGINE_VERSION,
            total_requirements=len(items),
            state_counts=state_counts,
            items=items,
            orphan_implementations=orphan_implementations,
            orphan_tests=orphan_tests,
            superseded_active_references=superseded_active_refs,
            warnings=warnings,
        )
