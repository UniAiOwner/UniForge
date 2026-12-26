"""
UPIS Phase 9 Stage 5: Deterministic Daily Operational Soak Observer.

Runs one bounded daily health + event + backup + DAG + checkpoint check
inside an isolated `.uniforge/phase9_soak/` directory without spawning
uncontrolled background daemons or touching protected databases.
"""

from __future__ import annotations

import json
import os
import platform
import secrets
import stat
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, List, Tuple

from typer.testing import CliRunner

from unibus import UniBus
from uniforge.doctor import check_dependency_dag
from uniforge.resume import analyze_and_resume, save_checkpoint
from unimemory.db import backup_database
from unimemory.project_intelligence.adapters import UniBusAdapter
from unimemory.project_intelligence.cli import upis_app
from unimemory.project_intelligence.event_security import LocalFileKeyProvider, sign_event_envelope
from unimemory.project_intelligence.registry import ProjectRegistry


def _prepare_soak_key(resolved_keys_dir: Path) -> Tuple[LocalFileKeyProvider, Any]:
    """Ensure POSIX-protected key directory and HMAC key exist, returning provider and key."""
    resolved_keys_dir.mkdir(parents=True, mode=0o700, exist_ok=True)
    os.chmod(resolved_keys_dir, 0o700)
    kfile = resolved_keys_dir / "soak_watch.key"
    if not kfile.exists():
        kfile.write_bytes(secrets.token_bytes(32))
        os.chmod(kfile, stat.S_IRUSR | stat.S_IWUSR)
    lfp = LocalFileKeyProvider(resolved_keys_dir)
    watch_key = lfp.load_hmac_key_file(key_id="soak-watch-k1", source_module="uniwatch", filename="soak_watch.key")
    return lfp, watch_key


def _execute_soak_bus_cycle(
    reg: ProjectRegistry, bus_db: Path, lfp: LocalFileKeyProvider, repo_dir: Path, watch_key: Any, day_index: int
) -> Tuple[List[Any], dict[str, Any]]:
    """Publish and drain one signed watch event through UniBusAdapter."""
    bus = UniBus(db_path=bus_db)
    eng = reg.open_project_engine("soak_pilot")
    try:
        adapter = UniBusAdapter(
            eng.conn,
            bus=bus,
            key_provider=lfp,
            project_root=repo_dir,
            authorized_projects={"soak_pilot"},
            project_scope="soak_pilot",
            expected_database_path=eng.db_path,
        )
        env = sign_event_envelope(
            event_type="watch.source_changed",
            source_module="uniwatch",
            source_instance="soak-observer",
            project_id="soak_pilot",
            payload={"file_path": "SPEC.md", "content_hash": f"soak-day-{day_index}"},
            key_record=watch_key,
        )
        adapter.publish_signed_envelope(env)
        drained = adapter.drain_topic(limit=5)
        dlq = adapter.processor.dead_letter_stats(project_id="soak_pilot")
        return drained, dlq
    finally:
        eng.close()


def run_daily_soak_check(
    soak_root: Path | str,
    *,
    day_index: int,
    keys_dir: Path | str | None = None,
) -> dict[str, Any]:
    """Execute one bounded daily observation cycle and append JSONL evidence."""
    root = Path(soak_root).resolve()
    storage = root / "storage"
    repo_dir = root / "synthetic_repo"
    resolved_keys_dir = (
        Path(keys_dir).resolve()
        if keys_dir is not None
        else (Path.home() / ".local" / "share" / "uniforge" / "phase9_soak_keys")
    )
    bkp_dir, bus_db, log_path = storage / "backups", storage / "bus.db", root / "soak_observations.jsonl"

    repo_dir.mkdir(parents=True, exist_ok=True)
    spec = repo_dir / "SPEC.md"
    if not spec.exists():
        spec.write_text("---\ntitle: Soak operator\nstatus: APPROVED\n---\n# Synthetic Soak Project\n", encoding="utf-8")

    lfp, watch_key = _prepare_soak_key(resolved_keys_dir)
    reg = ProjectRegistry(storage)
    if not reg.get_project("soak_pilot"):
        reg.register_project("soak_pilot", repo_dir, project_name="Phase 9 Soak operator")

    drained, dlq = _execute_soak_bus_cycle(reg, bus_db, lfp, repo_dir, watch_key, day_index)
    r_doc = CliRunner().invoke(
        upis_app,
        ["doctor", "soak_pilot", "--storage", str(storage), "--bus-db", str(bus_db), "--verbose", "--json"],
    )
    doc_payload = json.loads(r_doc.output)
    proj_db = Path(reg.get_project("soak_pilot")["intelligence_db_path"])
    bkp = backup_database(proj_db, bkp_dir / f"soak_day_{day_index}.db.bak")
    dag = check_dependency_dag()
    total_bytes = sum(p.stat().st_size for p in storage.rglob("*") if p.is_file())

    completed = [f"day_{i}_observation" for i in range(day_index + 1)]
    pending = [f"day_{i}_observation" for i in range(day_index + 1, 7)]
    save_checkpoint(
        root,
        task_id="UPIS-P9-7DAY-SOAK",
        goal="Complete 7-calendar-day controlled single-host observation",
        phase="Phase 9 Stage 5",
        current_step=pending[0] if pending else "finalize_phase_9_soak",
        completed_steps=completed,
        pending_steps=pending[1:] + (["finalize_phase_9_soak"] if pending else []),
        touched_files=["soak_observations.jsonl"],
    )
    cp_state = analyze_and_resume(root)

    entry = {
        "day_index": day_index,
        "observed_at_utc": datetime.now(UTC).isoformat(),
        "host": platform.node(),
        "os": platform.platform(),
        "doctor_healthy": doc_payload.get("healthy"),
        "doctor_read_only": doc_payload.get("read_only"),
        "dag_passed": dag.get("passed"),
        "key_provider_status": lfp.provider_health().status,
        "event_drained_status": drained[0].status if drained else "NONE",
        "dead_letter_total": dlq.get("dead_letter_total"),
        "retry_pending": dlq.get("retry_pending"),
        "backup_integrity_ok": bkp.get("integrity_ok"),
        "backup_size_bytes": bkp.get("size_bytes"),
        "storage_total_bytes": total_bytes,
        "checkpoint_next_step": cp_state.get("resume_from_step"),
    }
    with open(log_path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, sort_keys=True) + "\n")
    return entry
