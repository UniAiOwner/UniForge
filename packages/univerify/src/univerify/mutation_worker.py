"""Fresh single-threaded fork-isolated mutation worker run inside UniExec Bubblewrap.

Invoked via ``python -m univerify.mutation_worker`` BEFORE any threads, SQLite
connections, or asyncio loops are initialized in the process.
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import sys
import time
import unittest
from pathlib import Path
from typing import Any, Dict, List


def _run_single_mutant(spec: Dict[str, Any], per_mutant_timeout_sec: float) -> Dict[str, Any]:
    mutant_id = str(spec["mutant_id"])
    import_package = str(spec["import_package"]).strip("/")
    rel_module_path = str(spec["rel_module_path"]).lstrip("/")
    mutated_source = str(spec["mutated_source"])
    test_module = str(spec["test_module"])

    overlay_root = Path(f"/tmp/mutant_overlay_{os.getpid()}_{mutant_id}")
    target_path = overlay_root / import_package / rel_module_path
    target_path.parent.mkdir(parents=True, exist_ok=True)
    pkg_init = overlay_root / import_package / "__init__.py"
    if not pkg_init.exists():
        pkg_init.write_text("", encoding="utf-8")
    target_path.write_text(mutated_source, encoding="utf-8")

    t0 = time.monotonic()
    pid = os.fork()
    if pid == 0:
        try:
            os.setpgrp()
            sys.path.insert(0, str(overlay_root))
            existing_pp = os.environ.get("PYTHONPATH", "")
            os.environ["PYTHONPATH"] = f"{overlay_root}:{existing_pp}" if existing_pp else str(overlay_root)
            os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
            # Purge any pre-cached imports of the target package
            for mod_name in [k for k in list(sys.modules) if k == import_package or k.startswith(f"{import_package}.")]:
                sys.modules.pop(mod_name, None)

            loader = unittest.defaultTestLoader
            suite = loader.loadTestsFromName(test_module)
            runner = unittest.TextTestRunner(verbosity=0, stream=open(os.devnull, "w", encoding="utf-8"))
            res = runner.run(suite)
            os._exit(0 if res.wasSuccessful() else 1)
        except BaseException:
            os._exit(2)

    deadline = t0 + per_mutant_timeout_sec
    exit_code = 1
    timed_out = False
    while True:
        wpid, status = os.waitpid(pid, os.WNOHANG)
        if wpid == pid:
            if os.WIFEXITED(status):
                exit_code = os.WEXITSTATUS(status)
            elif os.WIFSIGNALED(status):
                exit_code = 128 + os.WTERMSIG(status)
            break
        if time.monotonic() >= deadline:
            timed_out = True
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                os.waitpid(pid, 0)
            except ChildProcessError:
                pass
            exit_code = 124
            break
        time.sleep(0.01)

    shutil.rmtree(overlay_root, ignore_errors=True)
    dur = round(time.monotonic() - t0, 4)
    if timed_out:
        return {
            "mutant_id": mutant_id,
            "killed": True,
            "status": "TIMEOUT",
            "exit_code": exit_code,
            "duration_sec": dur,
        }
    killed = exit_code != 0
    return {
        "mutant_id": mutant_id,
        "killed": killed,
        "status": "KILLED" if killed else "SURVIVED",
        "exit_code": exit_code,
        "duration_sec": dur,
    }


def main() -> int:
    raw = sys.stdin.read()
    payload = json.loads(raw)
    mutants: List[Dict[str, Any]] = list(payload.get("mutants", []))
    timeout_sec = float(payload.get("per_mutant_timeout_sec", 5.0))
    outcomes = [_run_single_mutant(m, timeout_sec) for m in mutants]
    sys.stdout.write(json.dumps({"outcomes": outcomes}) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
