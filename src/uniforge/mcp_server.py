"""Native UniForge MCP Server & SEP-1865 MCP App backend for Antigravity App."""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

from uniforge.activator import activate_project
from uniforge.design_engine import DesignEngine
from uniforge.doctor import collect_diagnosis_checks
from uniforge.resume import analyze_and_resume
from uniforge.unireview import UniReviewEngine
from uniforge.web_audit import run_web_project_audit

APP_RESOURCE_URI = "ui://uniforge/dashboard"
APP_MIME_TYPE = "text/html;profile=mcp-app"
PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "uniforge-mcp", "version": "2.0.0"}
ASSETS_DIR = Path(__file__).resolve().parent / "mcp_app_assets"
DASHBOARD_HTML_PATH = ASSETS_DIR / "dashboard.html"

_DASHBOARD_META: dict[str, Any] = {
    "ui": {"resourceUri": APP_RESOURCE_URI},
    "com.google.antigravity/ui": {
        "entrypoints": [
            {"type": "aux_pane", "title": "UniForge"},
            {"type": "global", "title": "UniForge"},
        ]
    },
}
_APP_ONLY_META: dict[str, Any] = {"ui": {"visibility": ["app"]}}


def _resolve_ws(workspace: str | None) -> Path:
    if workspace and workspace.strip() and workspace.strip() != ".":
        return Path(workspace).expanduser().resolve()
    cwd = Path.cwd().resolve()
    if cwd != Path.home().resolve() and (cwd / ".unigov" / "state.db").exists():
        return cwd
    active_file = Path.home() / ".uniforge" / "active_workspace"
    if active_file.exists():
        try:
            candidate = Path(active_file.read_text(encoding="utf-8").strip()).expanduser().resolve()
            if candidate.is_dir():
                return candidate
        except OSError as exc:
            sys.stderr.write(f"[uniforge-mcp] active_workspace read warning: {exc}\n")
    return cwd


def _read_dag_summary(ws: Path) -> dict[str, Any]:
    db_path = ws / ".unigov" / "state.db"
    summary: dict[str, Any] = {
        "initialized": db_path.exists(),
        "completed": 0,
        "in_progress": 0,
        "ready": 0,
        "pending": 0,
        "blocked": 0,
        "constraints": [],
        "active_tasks": [],
        "recent_completed": [],
    }
    if not db_path.exists():
        return summary
    try:
        with sqlite3.connect(db_path) as conn:
            rows = conn.execute("SELECT status, COUNT(*) FROM tasks GROUP BY status").fetchall()
            for status_val, count in rows:
                key = str(status_val).lower()
                if key in summary:
                    summary[key] = int(count)
            c_rows = conn.execute(
                "SELECT statement FROM constraints WHERE locked = 1 LIMIT 5"
            ).fetchall()
            summary["constraints"] = [str(r[0]) for r in c_rows]
            active_rows = conn.execute(
                "SELECT task_id, title, status, level, COALESCE(subsystem, '') "
                "FROM tasks WHERE status != 'COMPLETED' "
                "ORDER BY CASE status "
                "WHEN 'IN_PROGRESS' THEN 0 WHEN 'READY' THEN 1 "
                "WHEN 'PENDING' THEN 2 ELSE 3 END, created_at ASC LIMIT 20"
            ).fetchall()
            summary["active_tasks"] = [
                {
                    "task_id": str(r[0]),
                    "title": str(r[1]),
                    "status": str(r[2]),
                    "level": str(r[3]),
                    "subsystem": str(r[4]),
                }
                for r in active_rows
            ]
            done_rows = conn.execute(
                "SELECT task_id, title, level FROM tasks "
                "WHERE status = 'COMPLETED' ORDER BY completed_at DESC LIMIT 5"
            ).fetchall()
            summary["recent_completed"] = [
                {"task_id": str(r[0]), "title": str(r[1]), "level": str(r[2])}
                for r in done_rows
            ]
    except sqlite3.Error as exc:
        summary["error"] = f"SQLite read error: {exc}"
    return summary


def _doctor_summary() -> dict[str, Any]:
    suite_root = Path(__file__).resolve().parents[2]
    orig_cwd = Path.cwd()
    try:
        if suite_root.is_dir():
            os.chdir(suite_root)
        checks = collect_diagnosis_checks(suite_root=suite_root)
    finally:
        os.chdir(orig_cwd)
    passed = sum(1 for c in checks if c.get("passed"))
    return {
        "passed": passed,
        "total": len(checks),
        "checks": [
            {"name": c.get("name", ""), "passed": bool(c.get("passed"))}
            for c in checks
        ],
    }


def _unireview_summary(ws: Path, target: str = ".") -> dict[str, Any]:
    engine = UniReviewEngine()
    target_path = (ws / target).resolve() if not Path(target).is_absolute() else Path(target).resolve()
    if target_path.is_file():
        rep = engine.review_file(target_path, repo_root=ws)
        crit = sum(1 for f in rep.findings if f.severity == "CRITICAL")
        high = sum(1 for f in rep.findings if f.severity == "HIGH")
        return {
            "repository_uqi": rep.overall_score,
            "files_reviewed": 1,
            "critical_count": crit,
            "high_count": high,
        }
    repo_rep = engine.review_repo(target_path)
    crit = sum(
        1 for fr in repo_rep.file_reports for f in fr.findings if f.severity == "CRITICAL"
    )
    high = sum(
        1 for fr in repo_rep.file_reports for f in fr.findings if f.severity == "HIGH"
    )
    return {
        "repository_uqi": repo_rep.repository_uqi,
        "files_reviewed": repo_rep.files_reviewed,
        "critical_count": crit,
        "high_count": high,
    }


def _git_status_summary(ws: Path) -> dict[str, Any]:
    try:
        proc = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=str(ws),
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode != 0:
            return {"clean": True, "changed": 0, "is_git": False}
        lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
        return {"clean": len(lines) == 0, "changed": len(lines), "is_git": True}
    except (subprocess.SubprocessError, OSError) as exc:
        return {"clean": True, "changed": 0, "is_git": False, "error": str(exc)}


def _checkpoint_summary(ws: Path) -> dict[str, Any]:
    try:
        res = analyze_and_resume(ws)
        cp = res.get("checkpoint") or {}
        return {
            "status": str(res.get("status") or "NONE"),
            "task_id": str(cp.get("task_id") or ""),
            "goal": str(cp.get("goal") or ""),
            "current_step": str(cp.get("current_step") or ""),
        }
    except (ValueError, KeyError, OSError, RuntimeError, sqlite3.Error) as exc:
        return {"status": "ERROR", "error": str(exc)}


def _tool_result(text: str, structured: dict[str, Any], *, is_error: bool = False) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": text}],
        "structuredContent": structured,
        "isError": is_error,
    }


def handle_dashboard(args: dict[str, Any]) -> dict[str, Any]:
    ws = _resolve_ws(args.get("workspace"))
    dag = _read_dag_summary(ws)
    payload: dict[str, Any] = {
        "workspace": str(ws),
        "project_name": ws.name,
        "initialized": bool(dag.pop("initialized", False)),
        "dag": dag,
        "git_status": _git_status_summary(ws),
        "checkpoint": _checkpoint_summary(ws),
    }
    text = (
        f"UniForge Dashboard for {ws.name} ({ws}): "
        f"initialized={payload['initialized']}, "
        f"completed={dag['completed']}, in_progress={dag['in_progress']}, "
        f"ready={dag['ready']}, pending={dag['pending']}."
    )
    return _tool_result(text, payload)


def _run_unigov_task_cmd(ws: Path, subcmd: list[str]) -> tuple[bool, str]:
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "unigov.cli", *subcmd],
            cwd=str(ws),
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        out = (proc.stdout or proc.stderr or "").strip()
        return proc.returncode == 0, out[:600]
    except (subprocess.SubprocessError, OSError) as exc:
        return False, str(exc)


def handle_start_task(args: dict[str, Any]) -> dict[str, Any]:
    ws = _resolve_ws(args.get("workspace"))
    task_id = str(args.get("task_id") or "").strip()
    if not task_id:
        raise ValueError("task_id is required")
    ok, msg = _run_unigov_task_cmd(ws, ["start", task_id])
    dag = _read_dag_summary(ws)
    payload = {
        "workspace": str(ws),
        "project_name": ws.name,
        "initialized": bool(dag.pop("initialized", False)),
        "dag": dag,
        "message": msg or f"Started task {task_id}.",
    }
    return _tool_result(f"start {task_id}: ok={ok}", payload, is_error=not ok)


def handle_verify_task(args: dict[str, Any]) -> dict[str, Any]:
    ws = _resolve_ws(args.get("workspace"))
    task_id = str(args.get("task_id") or "").strip()
    if not task_id:
        raise ValueError("task_id is required")
    ok, msg = _run_unigov_task_cmd(ws, ["verify", task_id])
    dag = _read_dag_summary(ws)
    next_rec = None
    if ok:
        try:
            from unigov.db import get_db, resolve_gov_dir
            from unigov.next_task_advisor import recommend_next_task

            db_path = resolve_gov_dir(ws) / "state.db"
            if db_path.exists():
                conn = get_db(db_path)
                try:
                    next_rec = recommend_next_task(conn, completed_task_id=task_id, workspace_root=ws)
                finally:
                    conn.close()
        except Exception:
            next_rec = None
    payload = {
        "workspace": str(ws),
        "project_name": ws.name,
        "initialized": bool(dag.pop("initialized", False)),
        "dag": dag,
        "next_task_recommendation": next_rec,
        "message": msg or f"Verified task {task_id}.",
    }
    return _tool_result(f"verify {task_id}: ok={ok}", payload, is_error=not ok)


def handle_start_next_task(args: dict[str, Any]) -> dict[str, Any]:
    ws = _resolve_ws(args.get("workspace"))
    dag = _read_dag_summary(ws)
    ready_tasks = [t for t in dag.get("active_tasks", []) if t.get("status") == "READY"]
    if not ready_tasks:
        payload = {
            "workspace": str(ws),
            "project_name": ws.name,
            "initialized": bool(dag.pop("initialized", False)),
            "dag": dag,
            "message": "No READY tasks available to start.",
        }
        return _tool_result("No READY tasks available.", payload)
    return handle_start_task({"workspace": str(ws), "task_id": ready_tasks[0]["task_id"]})


def handle_activate(args: dict[str, Any]) -> dict[str, Any]:
    ws = _resolve_ws(args.get("workspace"))
    res = activate_project(ws)
    dag = _read_dag_summary(ws)
    payload = {
        "workspace": str(ws),
        "project_name": ws.name,
        "initialized": True,
        "dag": dag,
        "activation": res,
        "message": f"Activated UniForge in {ws.name}.",
    }
    return _tool_result(f"UniForge activated in {ws}: {json.dumps(res, default=str)[:400]}", payload)


def handle_doctor(args: dict[str, Any]) -> dict[str, Any]:
    ws = _resolve_ws(args.get("workspace"))
    doc = _doctor_summary()
    dag = _read_dag_summary(ws)
    payload = {
        "workspace": str(ws),
        "project_name": ws.name,
        "initialized": bool(dag.pop("initialized", False)),
        "doctor": doc,
        "dag": dag,
        "message": f"Doctor: {doc['passed']}/{doc['total']} pillars healthy.",
    }
    return _tool_result(f"UniForge Doctor: {doc['passed']}/{doc['total']} pillars passed.", payload)


def handle_unireview(args: dict[str, Any]) -> dict[str, Any]:
    ws = _resolve_ws(args.get("workspace"))
    target = str(args.get("target") or ".")
    rev = _unireview_summary(ws, target)
    dag = _read_dag_summary(ws)
    payload = {
        "workspace": str(ws),
        "project_name": ws.name,
        "initialized": bool(dag.pop("initialized", False)),
        "dag": dag,
        "unireview": rev,
        "message": f"UniReview UQI: {rev['repository_uqi']}/10 ({rev['files_reviewed']} files).",
    }
    text = (
        f"UniReview ({target}): UQI={rev['repository_uqi']}/10, "
        f"files={rev['files_reviewed']}, critical={rev['critical_count']}, high={rev['high_count']}."
    )
    return _tool_result(text, payload)


def handle_unireview_details(args: dict[str, Any]) -> dict[str, Any]:
    ws = _resolve_ws(args.get("workspace"))
    offset = max(0, int(args.get("offset", 0)))
    limit = min(100, max(1, int(args.get("limit", 25))))
    only_issues = bool(args.get("only_issues", False))
    query = str(args.get("query") or "").strip().lower()

    repo_rep = UniReviewEngine().review_repo(ws)
    filtered = [
        fr
        for fr in repo_rep.file_reports
        if (not only_issues or len(fr.findings) > 0 or fr.overall_score < 9.5)
        and (not query or query in fr.file_path.lower())
    ]
    items = [
        {
            "file_path": fr.file_path,
            "abs_path": str((ws / fr.file_path).resolve()),
            "overall_score": fr.overall_score,
            "findings_count": len(fr.findings),
        }
        for fr in filtered[offset : offset + limit]
    ]
    payload = {
        "total": len(filtered),
        "offset": offset,
        "limit": limit,
        "items": items,
    }
    return _tool_result(f"Returned {len(items)} file reports (offset={offset}).", payload)


def handle_ingest_plan(args: dict[str, Any]) -> dict[str, Any]:
    ws = _resolve_ws(args.get("workspace"))
    doc_path = str(args.get("path") or "").strip()
    if not doc_path:
        raise ValueError("path is required")
    ok, msg = _run_unigov_task_cmd(ws, ["ingest", doc_path, "--auto-approve"])
    dag = _read_dag_summary(ws)
    payload = {
        "workspace": str(ws),
        "project_name": ws.name,
        "initialized": bool(dag.pop("initialized", False)),
        "dag": dag,
        "git_status": _git_status_summary(ws),
        "checkpoint": _checkpoint_summary(ws),
        "message": msg or f"Ingested {doc_path}.",
    }
    return _tool_result(f"ingest {doc_path}: ok={ok}", payload, is_error=not ok)


def handle_resume(args: dict[str, Any]) -> dict[str, Any]:
    ws = _resolve_ws(args.get("workspace"))
    res = analyze_and_resume(ws)
    milestone_id = str(args.get("milestone_id") or "").strip()
    if milestone_id:
        try:
            from unigov.checkpoints import resume_milestone_checkpoint
            from unigov.db import get_db

            conn = get_db(ws, require_init=False)
            try:
                res["milestone_checkpoint"] = resume_milestone_checkpoint(
                    conn=conn,
                    workspace_root=ws,
                    milestone_id=milestone_id,
                    project_scope=ws.name,
                )
            finally:
                conn.close()
        except Exception as exc:
            res["milestone_checkpoint_error"] = str(exc)
    return _tool_result(json.dumps(res, default=str), {"workspace": str(ws), "resume": res})


def handle_plan_gate(args: dict[str, Any]) -> dict[str, Any]:
    ws = _resolve_ws(args.get("workspace"))
    topic = str(args.get("topic") or "Plan Gate").strip()
    plan_text = str(args.get("plan_text") or "").strip()
    domain_context = str(args.get("domain_context") or "general").strip()
    if not plan_text:
        raise ValueError("plan_text is required")
    from councils.deliberation.frontal_lobe import UniCortexFrontalLobe

    gate = UniCortexFrontalLobe(ws).gate_plan_execution(
        topic=topic,
        plan_text=plan_text,
        domain_context=domain_context,
    )
    payload = gate.model_dump()
    return _tool_result(
        f"plan_gate {topic}: score={gate.final_score_10}/10, passed={gate.passed}",
        payload,
        is_error=not gate.passed,
    )


def handle_web_audit(args: dict[str, Any]) -> dict[str, Any]:
    ws = _resolve_ws(args.get("workspace"))
    res = run_web_project_audit(ws)
    return _tool_result(json.dumps(res, default=str)[:1500], {"workspace": str(ws), "web_audit": res})


def handle_design_audit(args: dict[str, Any]) -> dict[str, Any]:
    ws = _resolve_ws(args.get("workspace"))
    rep = DesignEngine(ws).audit_repo_ui()
    data = rep.to_dict() if hasattr(rep, "to_dict") else {"score": getattr(rep, "score", None)}
    return _tool_result(json.dumps(data, default=str)[:1500], {"workspace": str(ws), "design_audit": data})


_WS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"workspace": {"type": "string", "description": "Optional target workspace path."}},
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "uniforge_dashboard",
        "title": "UniForge Control Panel",
        "description": "Open the interactive UniForge workspace governance, 20-pillar doctor, and UniReview dashboard.",
        "inputSchema": _WS_SCHEMA,
        "_meta": _DASHBOARD_META,
    },
    {
        "name": "uniforge_activate",
        "title": "Activate UniForge",
        "description": "Bootstrap UniForge governance, UniMemory, UniVerify, and UniWatch in a workspace.",
        "inputSchema": _WS_SCHEMA,
    },
    {
        "name": "uniforge_doctor",
        "title": "Run UniForge Doctor",
        "description": "Run the 20-pillar UniForge diagnostic health suite.",
        "inputSchema": _WS_SCHEMA,
    },
    {
        "name": "uniforge_unireview",
        "title": "Run UniReview",
        "description": "Run 10-dimension UniReview UQI quality audit on a file or workspace.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target": {"type": "string", "description": "File or directory path relative to workspace."},
                "workspace": {"type": "string", "description": "Optional target workspace path."},
            },
        },
    },
    {
        "name": "uniforge_resume",
        "title": "Resume UniForge Checkpoint",
        "description": "Analyze the latest durable checkpoint and resume interrupted tasks safely.",
        "inputSchema": _WS_SCHEMA,
    },
    {
        "name": "uniforge_web_audit",
        "title": "Run Web Audit",
        "description": "Audit a Next.js / web workspace (tsc, lint, SSR HTML, multi-viewport).",
        "inputSchema": _WS_SCHEMA,
    },
    {
        "name": "uniforge_design_audit",
        "title": "Run Design Audit",
        "description": "Audit UI/UX design tokens and accessibility compliance in a workspace.",
        "inputSchema": _WS_SCHEMA,
    },
    {
        "name": "uniforge_plan_gate",
        "title": "Run Harsh 3-Lens Plan Gate",
        "description": "Rate a plan across Security, UX/Psychology, and Operator lenses (>= 9.5/10 gate).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "topic": {"type": "string"},
                "plan_text": {"type": "string"},
                "domain_context": {"type": "string"},
                "workspace": {"type": "string"},
            },
            "required": ["plan_text"],
        },
    },
    {
        "name": "app_activate_workspace",
        "title": "App: Activate Workspace",
        "description": "App-only action to activate UniForge in the active workspace.",
        "inputSchema": _WS_SCHEMA,
        "_meta": _APP_ONLY_META,
    },
    {
        "name": "app_run_doctor",
        "title": "App: Run Doctor",
        "description": "App-only action to run 20-pillar diagnostics.",
        "inputSchema": _WS_SCHEMA,
        "_meta": _APP_ONLY_META,
    },
    {
        "name": "app_run_unireview",
        "title": "App: Run UniReview",
        "description": "App-only action to run UniReview UQI summary.",
        "inputSchema": _WS_SCHEMA,
        "_meta": _APP_ONLY_META,
    },
    {
        "name": "app_get_unireview_details",
        "title": "App: Paginated UniReview Details",
        "description": "App-only paginated per-file UniReview details respecting the 1 MiB trajectory cap.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "workspace": {"type": "string"},
                "offset": {"type": "integer"},
                "limit": {"type": "integer"},
                "only_issues": {"type": "boolean"},
                "query": {"type": "string"},
            },
        },
        "_meta": _APP_ONLY_META,
    },
    {
        "name": "app_ingest_plan",
        "title": "App: Ingest Plan Document",
        "description": "App-only action to ingest a markdown plan/spec into UniGov Task DAG.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "workspace": {"type": "string"},
            },
            "required": ["path"],
        },
        "_meta": _APP_ONLY_META,
    },
    {
        "name": "app_start_task",
        "title": "App: Start Task",
        "description": "App-only action to start a READY UniGov task.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string"},
                "workspace": {"type": "string"},
            },
            "required": ["task_id"],
        },
        "_meta": _APP_ONLY_META,
    },
    {
        "name": "app_verify_task",
        "title": "App: Verify Task",
        "description": "App-only action to verify an IN_PROGRESS UniGov task.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {"type": "string"},
                "workspace": {"type": "string"},
            },
            "required": ["task_id"],
        },
        "_meta": _APP_ONLY_META,
    },
    {
        "name": "app_start_next_task",
        "title": "App: Start Next Ready Task",
        "description": "App-only action to start the next READY UniGov task.",
        "inputSchema": _WS_SCHEMA,
        "_meta": _APP_ONLY_META,
    },
]

_TOOL_HANDLERS: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
    "uniforge_dashboard": handle_dashboard,
    "uniforge_activate": handle_activate,
    "uniforge_doctor": handle_doctor,
    "uniforge_unireview": handle_unireview,
    "uniforge_resume": handle_resume,
    "uniforge_web_audit": handle_web_audit,
    "uniforge_design_audit": handle_design_audit,
    "uniforge_plan_gate": handle_plan_gate,
    "app_activate_workspace": handle_activate,
    "app_run_doctor": handle_doctor,
    "app_run_unireview": handle_unireview,
    "app_get_unireview_details": handle_unireview_details,
    "app_start_task": handle_start_task,
    "app_verify_task": handle_verify_task,
    "app_start_next_task": handle_start_next_task,
    "app_ingest_plan": handle_ingest_plan,
}


def _read_dashboard_html() -> str:
    if DASHBOARD_HTML_PATH.exists():
        return DASHBOARD_HTML_PATH.read_text(encoding="utf-8")
    return "<!doctype html><html><body><p>UniForge dashboard asset missing.</p></body></html>"


def dispatch_rpc(req: dict[str, Any]) -> dict[str, Any] | None:
    method = req.get("method", "")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "notifications/initialized":
        return None
    if req_id is None:
        return None

    handlers: dict[str, Callable[[], dict[str, Any]]] = {
        "initialize": lambda: {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}, "resources": {}},
            "serverInfo": SERVER_INFO,
        },
        "ping": lambda: {},
        "tools/list": lambda: {"tools": TOOLS},
        "resources/list": lambda: {
            "resources": [
                {
                    "uri": APP_RESOURCE_URI,
                    "name": "UniForge Control Panel",
                    "description": "Interactive UniForge governance, doctor, and UniReview dashboard.",
                    "mimeType": APP_MIME_TYPE,
                    "_meta": {"ui": {"prefersBorder": False}},
                }
            ]
        },
        "resources/read": lambda: _handle_resource_read(params),
        "tools/call": lambda: _handle_tool_call(params),
    }
    if method not in handlers:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
    try:
        result = handlers[method]()
        return {"jsonrpc": "2.0", "id": req_id, "result": result}
    except (ValueError, KeyError, OSError, RuntimeError, sqlite3.Error) as exc:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32603, "message": str(exc)}}


def _handle_resource_read(params: dict[str, Any]) -> dict[str, Any]:
    uri = params.get("uri")
    if uri != APP_RESOURCE_URI:
        raise ValueError(f"Unknown resource URI: {uri}")
    return {
        "contents": [
            {
                "uri": APP_RESOURCE_URI,
                "mimeType": APP_MIME_TYPE,
                "text": _read_dashboard_html(),
                "_meta": {"ui": {"prefersBorder": False}},
            }
        ]
    }


def _handle_tool_call(params: dict[str, Any]) -> dict[str, Any]:
    name = str(params.get("name") or "")
    args = params.get("arguments") or {}
    handler = _TOOL_HANDLERS.get(name)
    if handler is None:
        raise ValueError(f"Unknown tool: {name}")
    try:
        return handler(args)
    except (ValueError, KeyError, OSError, RuntimeError, sqlite3.Error) as exc:
        return _tool_result(f"Tool '{name}' failed: {exc}", {"error": str(exc)}, is_error=True)


def run_mcp_server() -> None:
    """Run the stdio JSON-RPC 2.0 MCP server loop."""
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            err = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}}
            sys.stdout.write(json.dumps(err) + "\n")
            sys.stdout.flush()
            continue
        resp = dispatch_rpc(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    run_mcp_server()
