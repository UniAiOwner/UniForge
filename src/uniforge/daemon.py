"""Continuous active-workspace-aware governance & drift watcher supervisor."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

ACTIVE_WS_FILE = Path.home() / ".uniforge" / "active_workspace"
DEFAULT_WORKSPACE = Path(__file__).resolve().parents[2]


def read_active_workspace(default_ws: Path = DEFAULT_WORKSPACE) -> Path:
    """Return the current active workspace from ~/.uniforge/active_workspace."""
    if ACTIVE_WS_FILE.exists():
        try:
            candidate = Path(ACTIVE_WS_FILE.read_text(encoding="utf-8").strip()).expanduser().resolve()
            if candidate.is_dir():
                return candidate
        except OSError as exc:
            sys.stderr.write(f"[watch-active] failed reading {ACTIVE_WS_FILE}: {exc}\n")
    return default_ws.resolve()


def _spawn_watcher(ws: Path, interval: int) -> subprocess.Popen[str]:
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    return subprocess.Popen(
        [sys.executable, "-m", "unigov.cli", "watch", "--daemon", "--interval", str(interval)],
        cwd=str(ws),
        env=env,
        text=True,
    )


def run_active_watcher(interval: int = 30, poll_seconds: float = 5.0) -> None:
    """Continuously run unigov watcher on the active workspace, switching on change."""
    current_ws = read_active_workspace()
    proc = _spawn_watcher(current_ws, interval)
    sys.stderr.write(f"[watch-active] started watcher on {current_ws} (pid={proc.pid})\n")

    try:
        while True:
            time.sleep(poll_seconds)
            next_ws = read_active_workspace()
            if next_ws != current_ws:
                sys.stderr.write(f"[watch-active] workspace switched: {current_ws} -> {next_ws}\n")
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                current_ws = next_ws
                proc = _spawn_watcher(current_ws, interval)
                sys.stderr.write(f"[watch-active] restarted watcher on {current_ws} (pid={proc.pid})\n")
            elif proc.poll() is not None:
                sys.stderr.write(f"[watch-active] watcher exited ({proc.returncode}); restarting on {current_ws}\n")
                proc = _spawn_watcher(current_ws, interval)
    except KeyboardInterrupt:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
