"""Deterministic helper functions for UPIS Phase 5 Requirement Traceability Engine."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ENGINE_VERSION = "upis-trace-v1.0"

CANONICAL_TRACEABILITY_STATES: tuple[str, ...] = (
    "COMPLETE",
    "PARTIAL",
    "MISSING_IMPLEMENTATION",
    "MISSING_TEST",
    "MISSING_VERIFICATION",
    "VERIFICATION_FAILED",
    "STALE_EVIDENCE",
    "AMBIGUOUS_MAPPING",
    "INSUFFICIENT_EVIDENCE",
)

_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")
_STOP_TOKENS = frozenset({"the", "and", "for", "with", "from", "req", "test", "spec"})


def norm_tokens(text: str) -> set[str]:
    """Extract normalized alphanumeric tokens of length >= 3 excluding stop words."""
    return {
        t.lower()
        for t in _TOKEN_RE.findall(text)
        if len(t) >= 3 and t.lower() not in _STOP_TOKENS
    }


def is_test_path(rel_path: str) -> bool:
    """Return True if a relative file path represents a test module or file."""
    low = rel_path.lower().replace("\\", "/")
    fname = low.rsplit("/", 1)[-1]
    in_test_dir = (
        "/tests/" in low
        or low.startswith("tests/")
        or "/test/" in low
        or low.startswith("test/")
    )
    in_src_dir = "/src/" in low or low.startswith("src/")
    return (
        in_test_dir
        or fname.startswith("test_")
        or ".test." in fname
        or ".spec." in fname
        or ("_test." in fname and not in_src_dir)
    )


def parse_iso_dt(value: str | None) -> datetime | None:
    """Parse an ISO-8601 timestamp string into a UTC-aware datetime, or None."""
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt
    except ValueError:
        return None


def detect_disk_drift(root_path: Path | None, sources: list[sqlite3.Row]) -> set[str]:
    """Check live on-disk SHA-256 drift against registered project_sources (read-only)."""
    modified_disk_files: set[str] = set()
    if not root_path or not root_path.is_dir():
        return modified_disk_files
    for src in sources:
        rel = str(src["relative_path"])
        fpath = root_path / rel
        try:
            resolved = fpath.resolve(strict=True)
            if (root_path in resolved.parents or resolved == root_path) and resolved.is_file():
                disk_hash = hashlib.sha256(resolved.read_bytes()).hexdigest()
                if disk_hash != str(src["content_hash"]):
                    modified_disk_files.add(rel)
        except OSError:
            modified_disk_files.add(rel)
    return modified_disk_files


def collect_superseded_active_refs(
    triplets: list[dict[str, Any]],
    superseded_names_lower: dict[str, sqlite3.Row],
    by_lower: dict[str, list[sqlite3.Row]],
) -> tuple[list[dict[str, Any]], set[tuple[str, str]]]:
    """Identify active triplets referencing superseded or deprecated entities."""
    superseded_active_refs: list[dict[str, Any]] = []
    seen_sup_refs: set[tuple[str, str]] = set()
    for tr in triplets:
        for side in (str(tr["subject"]), str(tr["object"])):
            sl = side.lower()
            if sl in superseded_names_lower and sl not in by_lower:
                sig = (side, str(tr["fact_id"]))
                if sig not in seen_sup_refs:
                    seen_sup_refs.add(sig)
                    sup_row = superseded_names_lower[sl]
                    superseded_active_refs.append({
                        "superseded_entity": side,
                        "superseded_knowledge_id": str(sup_row["knowledge_id"]),
                        "superseded_by": str(sup_row["superseded_by"] or ""),
                        "active_relationship": f"{tr['subject']} --[{tr['predicate']}]--> {tr['object']}",
                        "provenance": str(tr["provenance"] or ""),
                    })
    return superseded_active_refs, seen_sup_refs


def traverse_requirement_graph(
    req_low: str,
    req_id_low: str,
    outgoing: dict[str, list[dict[str, Any]]],
    incoming: dict[str, list[dict[str, Any]]],
    superseded_names_lower: dict[str, sqlite3.Row],
    superseded_ids: dict[str, sqlite3.Row],
    by_lower: dict[str, list[sqlite3.Row]],
) -> tuple[set[str], set[str], list[str], list[str]]:
    """Run 2-hop BFS around a requirement node, collecting entities, tests, and provenance."""
    graph_entities: set[str] = {req_low}
    if req_id_low:
        graph_entities.add(req_id_low)

    tests: set[str] = set()
    item_superseded_refs: list[str] = []
    provenance_edges: list[str] = []

    frontier = [req_low] + ([req_id_low] if req_id_low != req_low else [])
    for _ in range(2):
        next_frontier: list[str] = []
        for node in frontier:
            for tr in outgoing.get(node, []) + incoming.get(node, []):
                pred = str(tr["predicate"]).upper()
                subj = str(tr["subject"])
                obj = str(tr["object"])
                provenance_edges.append(f"{subj} --[{pred}]--> {obj}")

                for endpoint in (subj, obj):
                    ep_low = endpoint.lower()
                    if ep_low in superseded_names_lower and ep_low not in by_lower:
                        item_superseded_refs.append(endpoint)
                    if endpoint in superseded_ids:
                        item_superseded_refs.append(endpoint)
                    if ep_low not in graph_entities:
                        graph_entities.add(ep_low)
                        next_frontier.append(ep_low)

                if (
                    pred in ("TEST_VERIFIES_REQUIREMENT", "REPORTS_VERIFICATION_OF", "VERIFIES")
                    and subj.lower() not in (req_low, req_id_low)
                ):
                    tests.add(subj)
        frontier = next_frontier

    return graph_entities, tests, item_superseded_refs, provenance_edges


def classify_traceability_state(
    *,
    has_mapping_ambiguity: bool,
    failed_evidence: bool,
    is_stale: bool,
    stale_reasons: list[str],
    is_underspecified: bool,
    arch_elements: set[str],
    modules: set[str],
    implementation_files: set[str],
    tests: set[str],
    impl_status: str,
    ver_status: str,
    is_partial_impl: bool,
    has_impl: bool,
    has_test: bool,
    has_verified: bool,
    plan_status: str,
) -> tuple[str, str, str]:
    """Classify traceability state, evidence quality, and recommended next action."""
    evidence_quality = "EXPLICIT"
    if has_mapping_ambiguity:
        return (
            "AMBIGUOUS_MAPPING",
            "AMBIGUOUS",
            "Resolve pending entity candidates or open conflicts before trusting linkage.",
        )
    if failed_evidence:
        return (
            "VERIFICATION_FAILED",
            evidence_quality,
            "Fix failing test/verification defects and re-run verification.",
        )
    if is_stale:
        return (
            "STALE_EVIDENCE",
            "STALE",
            f"Re-run verification ({', '.join(stale_reasons)}).",
        )
    if (
        is_underspecified
        and not arch_elements
        and not modules
        and not implementation_files
        and not tests
        and impl_status == "NOT_STARTED"
        and ver_status == "NOT_VERIFIED"
    ):
        return (
            "INSUFFICIENT_EVIDENCE",
            "INCOMPLETE",
            "Refine vague requirement specification and map target module/tests.",
        )
    if is_partial_impl:
        return (
            "PARTIAL",
            evidence_quality,
            "Complete remaining implementation scope, tests, and verification.",
        )
    if not has_impl:
        return (
            "MISSING_IMPLEMENTATION",
            evidence_quality,
            "Implement requirement in module source files and link code evidence.",
        )
    if not has_test:
        return (
            "MISSING_TEST",
            evidence_quality,
            "Add deterministic unit/integration tests linked via TEST_VERIFIES_REQUIREMENT.",
        )
    if not has_verified:
        return (
            "MISSING_VERIFICATION",
            evidence_quality,
            "Execute linked test suite and record verified test report.",
        )
    if plan_status == "DRAFT":
        return (
            "PARTIAL",
            evidence_quality,
            "Promote approved plan status from DRAFT with formal review.",
        )
    return (
        "COMPLETE",
        evidence_quality,
        "All requirement, implementation, test, and verification links current.",
    )


def detect_orphans(
    impl_source_files: list[sqlite3.Row],
    test_source_files: list[sqlite3.Row],
    current_rows: list[sqlite3.Row],
    symbols_by_file: dict[str, list[sqlite3.Row]],
    linked_impl_files_global: set[str],
    linked_test_files_global: set[str],
    linked_test_entities_global: set[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Detect orphan implementation source files and unlinked test files/entities."""
    orphan_implementations: list[dict[str, Any]] = []
    for sf in impl_source_files:
        srel = str(sf["relative_path"])
        if srel not in linked_impl_files_global:
            orphan_implementations.append({
                "file_path": srel,
                "source_id": str(sf["source_id"]),
                "symbols": [str(sym["symbol_name"]) for sym in symbols_by_file.get(srel, [])],
                "reason": "NO_MAPPED_REQUIREMENT",
            })

    orphan_tests: list[dict[str, Any]] = []
    seen_orphan_tests: set[str] = set()
    for tf in test_source_files:
        trel = str(tf["relative_path"])
        if trel not in linked_test_files_global and trel.lower() not in linked_test_entities_global:
            seen_orphan_tests.add(trel.lower())
            orphan_tests.append({
                "test": trel,
                "source_id": str(tf["source_id"]),
                "reason": "TEST_WITHOUT_REQUIREMENT_LINKAGE",
            })
    for row in current_rows:
        if str(row["entity_type"]) in ("Test", "TestReport"):
            tname = str(row["canonical_name"])
            if tname.lower() not in linked_test_entities_global and tname.lower() not in seen_orphan_tests:
                orphan_tests.append({
                    "test": tname,
                    "knowledge_id": str(row["knowledge_id"]),
                    "reason": "TEST_ENTITY_WITHOUT_REQUIREMENT_LINKAGE",
                })
    return orphan_implementations, orphan_tests


def check_report_source_links(
    report_sources: list[sqlite3.Row],
    by_lower: dict[str, list[sqlite3.Row]],
    current_rows: list[sqlite3.Row],
    req_low: str,
    req_id_low: str,
    tests: set[str],
    verification_timestamps: list[str],
) -> bool:
    """Link verification/test reports to a requirement and return True if failed evidence is seen."""
    failed_evidence = False
    for rf in report_sources:
        rrel = str(rf["relative_path"])
        if str(rf["source_type"]) not in ("TEST_REPORT", "VERIFICATION_REPORT", "AUDIT_REPORT"):
            continue
        for erow in by_lower.get(req_low, []):
            if str(erow["source_id"]) == str(rf["source_id"]):
                tests.add(rrel)
                if rf["last_processed_at"]:
                    verification_timestamps.append(str(rf["last_processed_at"]))
        for row in current_rows:
            if str(row["source_id"]) != str(rf["source_id"]):
                continue
            rmeta = json.loads(row["metadata_json"] or "{}")
            target_v = str(rmeta.get("verifies") or rmeta.get("target") or "").lower()
            if target_v and target_v in (req_low, req_id_low):
                tests.add(rrel)
                if rmeta.get("verified_at"):
                    verification_timestamps.append(str(rmeta["verified_at"]))
                elif rf["last_processed_at"]:
                    verification_timestamps.append(str(rf["last_processed_at"]))
                if str(rmeta.get("status", "")).upper() in ("FAILED", "FAIL") or int(rmeta.get("failed", 0) or 0) > 0:
                    failed_evidence = True
    return failed_evidence
