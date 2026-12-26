#!/usr/bin/env python3
"""Check P6 closure and fail-closed P7 adoption/preview gates."""
from __future__ import annotations
import json
import sqlite3
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def require(ok: bool, message: str) -> None:
    if not ok:
        raise SystemExit(f"P7_GATE_MODEL_FAIL: {message}")

def main() -> None:
    source = ROOT / "docs/plan/P7_EXECUTION_PLAN.md"
    mirror = ROOT / "PLANNING/antigravity_plan/P7_EXECUTION_PLAN.md"
    plan = source.read_text(encoding="utf-8")
    require(source.read_bytes() == mirror.read_bytes(), "P7 plan mirror drift")
    dag = json.loads((ROOT / "PLANNING/unidesign_master_dag.json").read_text(encoding="utf-8"))
    nodes = {n["id"]: n for n in dag["subphase_nodes"]}
    required = {"P6.0", "P6.6", "P6-FU-01-02", "P6-FU-01-03", "P7.4", "P7.6", "P7.6-UX-01", "P7.6-UX-02"}
    require(required <= nodes.keys(), f"missing DAG nodes: {sorted(required - nodes.keys())}")
    require(all(nodes[f"P6.{i}"]["status"] == "completed" for i in range(7)), "P6.0-P6.6 must remain closed")
    require(nodes["P6-FU-01-02"]["status"] == "cancelled" and nodes["P6-FU-01-03"]["status"] == "cancelled", "superseded P6 follow-ups must not remain open")
    p74_auth_doc = ROOT / "docs/p7/P7.4-AUTH-UNICALCULATOR-V2.md"
    p74_record_doc = ROOT / "docs/p7/first-party-adoption-record.md"
    p74_authorized = p74_auth_doc.is_file() and "AUTHORIZED_FOR_P7_4_PILOT" in p74_auth_doc.read_text(encoding="utf-8")
    p74_evidenced = p74_authorized and p74_record_doc.is_file() and "Status:** `PASS" in p74_record_doc.read_text(encoding="utf-8")
    if p74_evidenced:
        require(nodes["P7.4"]["status"] == "completed", "authorized and evidenced P7.4 operator must be completed in DAG")
    else:
        require(nodes["P7.4"]["status"] == "blocked", "P7.4 must remain blocked until product authorization/technical gates")
    require(nodes["P7.6"]["status"] == "blocked", "P7.6 external preview must remain blocked")
    require("P6-FU-01-03" not in nodes["P7.4"]["depends_on"], "P6 study must not block P7.4")
    require("P7.6-UX-02" in nodes["P7.6"]["depends_on"], "P7.6 DAG must depend on signed UX evidence")
    require(nodes["P7.6-UX-01"]["status"] == "planned-evidence-stage" and nodes["P7.6-UX-02"]["status"] == "planned-evidence-stage", "UX stages must be explicitly planned, not falsely completed")
    for task_id in {"P7.4-AUTH-CANDIDATE", "P7.4-01", "P7.5-01", "P7.6-01", "P7.7-SPEC-01"}:
        require(task_id in plan, f"{task_id} missing from P7 plan")
    require("P6 phase is **CLOSED**" in plan and "human study is not a P7.4 prerequisite" in plan, "P6/P7.4 scope boundary missing")
    require("P7.6-UX-01/02" in plan and "external preview" in plan.lower(), "P7.6 UX gate missing")
    study = (ROOT / "docs/p6/human-operator-study-report.md").read_text(encoding="utf-8")
    auth = (ROOT / "docs/p7/product-authorization-template.md").read_text(encoding="utf-8")
    require("PENDING REAL OPERATOR SESSIONS" in study and "NOT SIGNED OFF" in study, "study must not be falsely completed")
    require("TEMPLATE ONLY — NOT AN AUTHORIZATION" in auth, "auth template must not imply product approval")
    with sqlite3.connect(f"file:{ROOT / '.unigov/state.db'}?mode=ro", uri=True) as db:
        status = dict(db.execute("SELECT task_id,status FROM tasks WHERE task_id IN ('P6-FU-01-02','P6-FU-01-03','P7.4-AUTH-CANDIDATE','P7.4-01','P7.5-01','P7.6-01','P7.7-SPEC-01')"))
        require(status.get("P6-FU-01-02") == "CANCELLED" and status.get("P6-FU-01-03") == "CANCELLED", "old P6 follow-up tasks must be cancelled")
        if p74_authorized:
            require(status.get("P7.4-AUTH-CANDIDATE") == "COMPLETED", "signed P7.4 authorization should be COMPLETED")
        else:
            require(status.get("P7.4-AUTH-CANDIDATE") == "BLOCKED", "unsigned P7.4 authorization gate must remain BLOCKED")
        if p74_evidenced:
            require(status.get("P7.4-01") == "COMPLETED", "verified P7.4 operator should be COMPLETED")
        else:
            require(status.get("P7.4-01") == "BLOCKED", "unverified P7.4 task must remain BLOCKED")
        require(status.get("P7.5-01") == "COMPLETED" and status.get("P7.7-SPEC-01") == "COMPLETED", "completed governance tasks missing")
        require(status.get("P7.6-01") == "BLOCKED", "external-preview task must remain blocked")
        p76_row = db.execute(
            "SELECT status, claimed_by, claimed_at, lease_expires_at, active_checkpoint_id, failure_reason "
            "FROM tasks WHERE task_id='P7.6-01'"
        ).fetchone()
        require(p76_row is not None, "P7.6-01 missing from UniGov tasks table")
        require(
            p76_row[1] in (None, "") and p76_row[2] is None and p76_row[3] is None and p76_row[4] in (None, ""),
            "blocked P7.6-01 must not retain stale claim, lease, or active checkpoint",
        )
        require(
            bool(p76_row[5]) and p76_row[5] != "TOPOLOGICAL_PHASE_LOCK",
            "blocked P7.6-01 must carry an explicit non-topological gate failure_reason",
        )
        deps = {r[0] for r in db.execute("SELECT depends_on_task_id FROM task_dependencies WHERE task_id='P7.4-01'")}
        require("P6-FU-01-03" not in deps and {"P7.2-01","P7.3-01","P7.4-AUTH-CANDIDATE"} <= deps, "UniGov P7.4 dependencies are stale or incomplete")
        p76_deps = {r[0] for r in db.execute("SELECT depends_on_task_id FROM task_dependencies WHERE task_id='P7.6-01'")}
        require("P6-FU-01-03" not in p76_deps and {"P7.4-01","P7.5-01"} <= p76_deps, "UniGov P7.6 dependency graph is stale")
        child_rows = db.execute("SELECT COUNT(*) FROM tasks WHERE task_id IN ('P7.6-UX-01','P7.6-UX-02')").fetchone()[0]
        require(child_rows == 0, "do not claim UX evidence stages are UniGov task rows; P7.6-01 owns the hard blocker")
    print("P7_GATE_MODEL_OK: P6 closed; P7.4 has no study dependency; P7.6 remains fail-closed on human-study/support evidence")
if __name__ == "__main__":
    main()
