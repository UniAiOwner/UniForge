"""UPIS Phase 5 Change Impact Constants, Graph Loader & Severity Helpers."""

from __future__ import annotations

import hashlib
import sqlite3
from typing import Any

from unimemory.project_intelligence.context_retriever import ProjectContextAssembler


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


class _ImpactGraphMixin:
    """Graph snapshot and node/edge loading helpers for ChangeImpactEngine."""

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

