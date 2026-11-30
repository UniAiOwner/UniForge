"""Live 15-Dimension PROJECT_VISION_AND_PLAN Mirror Synchronizer for UniGov."""

import json
from pathlib import Path
from typing import Any, Dict, List

from .scaffolder import DIMENSION_METADATA, scaffold_documentation_suite

VISION_PLAN_DIR_NAME = "PROJECT_VISION_AND_PLAN"


def _progress_bar(completed: int, total: int, width: int = 20) -> str:
    if total <= 0:
        return "[" + ("░" * width) + "] 0% (0/0)"
    ratio = completed / total
    filled = int(round(ratio * width))
    bar = ("█" * filled) + ("░" * (width - filled))
    pct = int(round(ratio * 100))
    return f"[{bar}] {pct}% ({completed}/{total})"


def sync_vision_and_plan(conn: Any, project_root: Path = Path(".")) -> Path:
    """Syncs state.db vision, constraints, and task DAG into <project_root>/PROJECT_VISION_AND_PLAN/."""
    root = Path(project_root).resolve()
    target_dir = root / VISION_PLAN_DIR_NAME

    vision = conn.execute("SELECT * FROM project_vision WHERE id = 1").fetchone()
    project_name = vision["project_name"] if vision else root.name
    objective = vision["core_objective"] if vision else "No objective locked yet."
    constraints: List[str] = json.loads(vision["hard_constraints_json"]) if vision else []

    tasks = conn.execute("SELECT * FROM tasks ORDER BY rowid ASC").fetchall()
    ingested_docs = conn.execute("SELECT file_path, last_ingested_at FROM ingested_docs ORDER BY file_path ASC").fetchall()

    # Ensure all 15 dimension folders exist without overwriting existing sub-docs
    scaffold_documentation_suite(target_dir, project_name=project_name, overwrite=False, modular=True)

    leaf_tasks = [t for t in tasks if t["level"] == "TASK"]
    completed_tasks = [t for t in leaf_tasks if t["status"] == "COMPLETED"]
    ready_tasks = [t for t in leaf_tasks if t["status"] == "READY"]

    # 1. Write root 00_MASTER_ROADMAP.md
    lines: List[str] = [
        f"# {project_name} — Master Vision & Live Roadmap",
        "",
        f"> **Auto-synced from `.unigov/state.db`** (Single Source of Truth)",
        "",
        "## Core Objective",
        objective,
        "",
        f"## Progress",
        f"`{_progress_bar(len(completed_tasks), len(leaf_tasks))}`",
        "",
        "## Locked Hard Constraints",
    ]
    if constraints:
        lines.extend(f"- {c}" for c in constraints)
    else:
        lines.append("- None locked yet.")

    lines.extend(["", "## Ready Next (`TASK`)"])
    if ready_tasks:
        for t in ready_tasks[:10]:
            lines.append(f"- [ ] **{t['task_id']}**: {t['title']} (`{t['layer']}`)")
    else:
        lines.append("- No READY tasks right now.")

    lines.extend(["", "## Hierarchical Plan (`MILESTONE -> MODULE -> TASK`)"])
    if tasks:
        for t in tasks:
            mark = "x" if t["status"] == "COMPLETED" else " "
            indent = "" if t["level"] == "MILESTONE" else ("  " if t["level"] == "MODULE" else "    ")
            lines.append(f"{indent}- [{mark}] **{t['task_id']}** ({t['level']} · `{t['status']}`): {t['title']}")
    else:
        lines.append("- No tasks ingested yet. Run `unigov ingest <docs>` to populate.")

    lines.extend(["", "## 15-Dimension Architecture Index"])
    for meta in DIMENSION_METADATA:
        folder = meta["folder_name"]
        lines.append(f"- [{folder}](./{folder}/INDEX.md) — {meta['title']} (`{meta['layer']}`)")

    if ingested_docs:
        lines.extend(["", "## Ingested Source Documents"])
        for d in ingested_docs:
            lines.append(f"- `{d['file_path']}` (last synced: {d['last_ingested_at']})")

    (target_dir / "00_MASTER_ROADMAP.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 2. Update each dimension's INDEX.md with live state.db tasks & constraints
    tasks_by_layer: Dict[str, List[Any]] = {}
    for t in tasks:
        tasks_by_layer.setdefault(t["layer"], []).append(t)

    for meta in DIMENSION_METADATA:
        folder_name = meta["folder_name"]
        folder_path = target_dir / folder_name
        folder_path.mkdir(parents=True, exist_ok=True)
        layer = meta["layer"]
        dim_tasks = tasks_by_layer.get(layer, [])
        sub_docs_list = "\n".join(
            f"- [{sd['filename']}](./{sd['filename']}): {sd['title']}"
            for sd in meta.get("sub_documents", [])
        )

        dim_lines: List[str] = [
            f"# {folder_name} — {meta['title']}",
            f"**Project:** {project_name}  ",
            f"**Architectural Layer:** `{layer}`  ",
            f"**Dimension Overview:** {meta['description']}",
            "",
            "---",
            "",
            "### Live Tasks in this Dimension",
        ]
        if dim_tasks:
            for t in dim_tasks:
                mark = "x" if t["status"] == "COMPLETED" else " "
                dim_lines.append(f"- [{mark}] **{t['task_id']}** (`{t['status']}`): {t['title']}")
        else:
            dim_lines.append("- No tasks mapped to this layer yet.")

        if folder_name == "01_VISION_AND_CONSTRAINTS":
            dim_lines.extend(["", "### Locked Project Constraints"])
            if constraints:
                dim_lines.extend(f"- {c}" for c in constraints)
            else:
                dim_lines.append("- None locked yet.")

        if folder_name == "11_OBSERVABILITY_AND_ROLLOUT":
            dim_lines.extend(
                [
                    "",
                    "### Universal Error Telemetry & Share Contract (`INV-OBS-001`)",
                    "- **Offline-First Local Auto-Save**: Capture uncaught crashes & non-fatal errors to local ring buffer (`<2ms` sync write).",
                    "- **20-Step Breadcrumbs + Fingerprint Deduplication**: `sha256(error_type + top_frame + module)` prevents log flooding.",
                    "- **Mandatory PII/Secret Scrubbing**: Redact tokens, keys, emails, and phone numbers before local save or remote sync.",
                    "- **1-Tap / 1-Command Share Bundle**: Export redacted diagnostic bundle (`unigov bug-bundle`).",
                    "- **Optional Firebase Live Sync**: Sync queued events to Firestore (`telemetry_errors/{projectId}/events/{fingerprint}`) when online & configured.",
                ]
            )

        dim_lines.extend(["", "### Modular Specifications in this Dimension", sub_docs_list, ""])
        (folder_path / "INDEX.md").write_text("\n".join(dim_lines), encoding="utf-8")

    return target_dir
