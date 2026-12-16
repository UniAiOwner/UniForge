"""Persistent Autonomous Schedule Runner for UniForge."""

from __future__ import annotations

import json
import shlex
import subprocess
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


DEFAULT_ALLOWED_EXECUTABLES = frozenset({"uniforge", "uv", "pytest", "python", "python3"})


@dataclass
class ScheduledJob:
    name: str
    command: str
    interval_minutes: int
    enabled: bool = True
    last_run_epoch: float = 0.0
    last_exit_code: int | None = None
    last_summary: str = ""
    run_count: int = 0


@dataclass
class ScheduleRunReport:
    checked: int
    executed: int
    results: list[dict[str, Any]] = field(default_factory=list)


class AutonomousScheduleRunner:
    """Stores and runs periodic UniForge/AiForge jobs under <project>/.uniforge/schedules.json."""

    def __init__(
        self,
        project_root: Path,
        allowed_executables: frozenset[str] | None = None,
    ) -> None:
        self.project_root = Path(project_root).resolve()
        self.state_file = self.project_root / ".uniforge" / "schedules.json"
        self.allowed_executables = allowed_executables or DEFAULT_ALLOWED_EXECUTABLES

    def _load(self) -> list[ScheduledJob]:
        if not self.state_file.exists():
            return []
        raw = json.loads(self.state_file.read_text(encoding="utf-8"))
        return [ScheduledJob(**item) for item in raw]

    def _save(self, jobs: list[ScheduledJob]) -> None:
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        self.state_file.write_text(
            json.dumps([asdict(j) for j in jobs], indent=2) + "\n",
            encoding="utf-8",
        )

    def add_job(self, name: str, command: str, interval_minutes: int = 120) -> ScheduledJob:
        if interval_minutes < 1:
            raise ValueError("interval_minutes must be >= 1")
        jobs = [j for j in self._load() if j.name != name]
        job = ScheduledJob(name=name, command=command, interval_minutes=interval_minutes)
        jobs.append(job)
        self._save(jobs)
        return job

    def list_jobs(self) -> list[ScheduledJob]:
        return self._load()

    def run_due_jobs(
        self,
        *,
        now_epoch: float | None = None,
        force: bool = False,
        timeout_seconds: int = 60,
    ) -> ScheduleRunReport:
        now = time.time() if now_epoch is None else now_epoch
        jobs = self._load()
        results: list[dict[str, Any]] = []
        executed = 0

        for job in jobs:
            if not job.enabled:
                continue
            due = force or (now - job.last_run_epoch) >= (job.interval_minutes * 60)
            if not due:
                continue
            executed += 1
            try:
                args = shlex.split(job.command)
                exe_name = Path(args[0]).name if args else ""
                if not args or exe_name not in self.allowed_executables:
                    raise PermissionError(f"Blocked by scheduler allowlist: '{exe_name}'")
                proc = subprocess.run(
                    args,
                    cwd=str(self.project_root),
                    capture_output=True,
                    text=True,
                    timeout=timeout_seconds,
                    check=False,
                )
                job.last_run_epoch = now
                job.last_exit_code = proc.returncode
                job.last_summary = (proc.stdout or proc.stderr or "").strip()[:300]
                job.run_count += 1
                results.append(
                    {
                        "name": job.name,
                        "exit_code": proc.returncode,
                        "ok": proc.returncode == 0,
                        "summary": job.last_summary,
                    }
                )
            except Exception as exc:
                job.last_run_epoch = now
                job.last_exit_code = -1
                job.last_summary = f"{type(exc).__name__}: {exc}"
                job.run_count += 1
                results.append(
                    {
                        "name": job.name,
                        "exit_code": -1,
                        "ok": False,
                        "summary": job.last_summary,
                    }
                )

        self._save(jobs)
        return ScheduleRunReport(checked=len(jobs), executed=executed, results=results)
