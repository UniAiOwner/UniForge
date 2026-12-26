"""
UniWatch Engine Facade.
"""

import logging
import sys
from pathlib import Path
from typing import Dict, Any, List
from uniwatch.config import INOTIFY_MAX_USER_WATCHES_PATH, IGNORED_DIRECTORIES
from uniwatch.inotify import NativeInotify
from uniwatch.watcher import audit_file, FileWatchAuditResult

logger = logging.getLogger(__name__)


class UniWatchEngine:
    """Master UniWatch engine providing pre-flight audits and diagnostics."""

    @staticmethod
    def check_file(file_path: Path) -> FileWatchAuditResult:
        return audit_file(Path(file_path))

    @staticmethod
    def check_tree(root_dir: Path) -> List[FileWatchAuditResult]:
        results: List[FileWatchAuditResult] = []
        raw_root = Path(root_dir)
        if raw_root.is_symlink():
            return results
        p = raw_root.resolve()
        if p.is_file():
            return [audit_file(p)]

        for item in p.rglob("*"):
            if item.is_symlink() or not item.is_file():
                continue
            try:
                if not item.resolve().is_relative_to(p):
                    continue
                rel_parts = item.relative_to(p).parts[:-1]
            except (OSError, ValueError):
                continue
            if any(part in IGNORED_DIRECTORIES or part.startswith(".") for part in rel_parts):
                continue
            res = audit_file(item, root_dir=p)
            if not res.is_passed or res.warnings:
                results.append(res)
        return results

    @staticmethod
    def doctor() -> Dict[str, Any]:
        if sys.platform == "win32":
            import importlib.util

            watchdog_ok = importlib.util.find_spec("watchdog.observers") is not None
            return {
                "status": "HEALTHY" if watchdog_ok else "DEGRADED",
                "backend": "windows_watchdog",
                "inotify_available": False,
                "watchdog_available": watchdog_ok,
                "max_user_watches": 0,
                "kernel_capacity_sufficient": watchdog_ok,
            }

        inotify = NativeInotify()
        inotify_ok = inotify.available
        inotify.close()

        max_watches = 0
        if INOTIFY_MAX_USER_WATCHES_PATH.exists():
            try:
                max_watches = int(INOTIFY_MAX_USER_WATCHES_PATH.read_text().strip())
            except (OSError, ValueError) as exc:
                logger.warning("Failed to read max_user_watches from %s: %s", INOTIFY_MAX_USER_WATCHES_PATH, exc)

        return {
            "status": "HEALTHY" if inotify_ok and max_watches > 8192 else "DEGRADED",
            "backend": "linux_inotify",
            "inotify_available": inotify_ok,
            "max_user_watches": max_watches,
            "kernel_capacity_sufficient": max_watches >= 65536,
        }

    @staticmethod
    def status() -> Dict[str, Any]:
        doc = UniWatchEngine.doctor()
        return {
            "inotify_available": doc["inotify_available"],
            "max_user_watches": doc["max_user_watches"],
            "status": doc["status"],
        }
