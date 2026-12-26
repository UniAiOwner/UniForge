"""
UniWatch Event Loop & Debounced Reflex Dispatcher.
"""

import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Callable, Generator

from uniwatch.config import MONITORED_EXTENSIONS, IGNORED_DIRECTORIES, DEFAULT_DEBOUNCE_MS, MAX_SCAN_BYTES
from uniwatch.inotify import IN_CLOSE_WRITE, IN_CREATE, IN_ISDIR, IN_MOVED_TO, NativeInotify
from uniwatch.parsers import validate_file_syntax
from uniwatch.sentinel import (
    check_unibus_lease,
    check_unibeacon_drift,
    check_univerify_invariants,
    dispatch_reflex_alert,
)

logger = logging.getLogger(__name__)


class FileWatchAuditResult:
    def __init__(self, file_path: Path, is_passed: bool, errors: List[str], warnings: List[str]):
        self.file_path = file_path
        self.is_passed = is_passed
        self.errors = errors
        self.warnings = warnings


def audit_file(
    path: Path,
    bus: Optional[Any] = None,
    root_dir: Optional[Path] = None,
) -> FileWatchAuditResult:
    """Synchronous full-spectrum audit of a single file."""
    errors: List[str] = []
    warnings: List[str] = []

    if path.is_symlink():
        logger.debug("Skipping symlink: %s", path)
        return FileWatchAuditResult(path, True, [], [])

    if root_dir is not None:
        try:
            if not path.resolve().is_relative_to(root_dir.resolve()):
                logger.warning("Skipping path escaping root_dir (%s): %s", root_dir, path)
                return FileWatchAuditResult(path, True, [], [])
        except OSError:
            return FileWatchAuditResult(path, True, [], [])

    if not path.exists() or not path.is_file():
        return FileWatchAuditResult(path, False, [f"File not found: {path}"], [])

    if path.suffix.lower() not in MONITORED_EXTENSIONS:
        return FileWatchAuditResult(path, True, [], [])

    try:
        size = path.stat().st_size
        if size > MAX_SCAN_BYTES:
            warnings.append(f"Skipping large file ({size} bytes > {MAX_SCAN_BYTES})")
            return FileWatchAuditResult(path, True, [], warnings)
        content = path.read_text(encoding="utf-8", errors="replace")
    except Exception as e:
        return FileWatchAuditResult(path, False, [f"Failed to read file: {e}"], [])

    # 1. Delimiter & Syntax Validation
    syntax_ok, syntax_err = validate_file_syntax(path, content=content)
    if not syntax_ok and syntax_err:
        errors.append(syntax_err)

    # 2. Law-000 Invariant Checks (Zero @Suppress, Zero fake mocks, Zero secrets)
    inv_ok, inv_violations = check_univerify_invariants(content, path)
    if not inv_ok:
        errors.extend(inv_violations)

    # 3. UniBeacon Mission Drift Check
    drift_ok, drift_warn = check_unibeacon_drift(path)
    if not drift_ok and drift_warn:
        errors.append(drift_warn)

    # 4. UniBus Lease Status Check
    lease_ok, lease_warn = check_unibus_lease(path, bus=bus, root_dir=root_dir)
    if lease_warn:
        warnings.append(lease_warn)

    is_passed = len(errors) == 0
    return FileWatchAuditResult(path, is_passed, errors, warnings)


class WatcherLoop:
    """Continuous Inotify Watcher Loop with debouncing and reflex alerts."""

    def __init__(
        self,
        root_dir: Path,
        debounce_ms: int = DEFAULT_DEBOUNCE_MS,
        on_violation: Optional[Callable[[FileWatchAuditResult], None]] = None,
        bus: Optional[Any] = None,
        on_file_audited: Optional[Callable[[FileWatchAuditResult], None]] = None,
    ):
        self.root_dir = Path(root_dir).resolve()
        self.debounce_ms = debounce_ms
        self.on_violation = on_violation or (lambda res: None)
        self.bus = bus
        self.on_file_audited = on_file_audited
        self.inotify = NativeInotify()
        self.is_running = False
        self.last_seen_times: Dict[str, float] = {}
        self._mtime_snapshot: Dict[str, float] = {}
        self.total_scans = 0
        self.total_violations = 0

    def _snapshot_tree_mtimes(self) -> Dict[str, float]:
        snapshot: Dict[str, float] = {}
        if not self.root_dir.exists():
            return snapshot
        for item in self.root_dir.rglob("*"):
            if item.is_symlink() or not item.is_file():
                continue
            try:
                if not item.resolve().is_relative_to(self.root_dir):
                    continue
                rel_parts = item.relative_to(self.root_dir).parts[:-1]
            except (OSError, ValueError):
                continue
            if any(part in IGNORED_DIRECTORIES or part.startswith(".") for part in rel_parts):
                continue
            if item.suffix.lower() not in MONITORED_EXTENSIONS:
                continue
            try:
                snapshot[str(item)] = item.stat().st_mtime
            except OSError:
                continue
        return snapshot

    def _iter_events(self, timeout_seconds: float = 0.05) -> Generator[str, None, None]:
        if self.inotify.available:
            for full_path, mask in self.inotify.read_events(timeout_seconds=timeout_seconds):
                if mask & IN_ISDIR:
                    continue
                if (mask & IN_CREATE) and not (mask & (IN_CLOSE_WRITE | IN_MOVED_TO)):
                    continue
                yield full_path
            return

        time.sleep(min(0.1, max(0.01, timeout_seconds)))
        current = self._snapshot_tree_mtimes()
        for path_str, mtime in current.items():
            prev = self._mtime_snapshot.get(path_str)
            if prev is None or mtime > prev:
                yield path_str
        self._mtime_snapshot = current

    def _prune_debounce_cache(self, now: float):
        if len(self.last_seen_times) <= 5000:
            return
        max_age = max(5.0, (self.debounce_ms / 1000.0) * 10.0)
        self.last_seen_times = {
            k: v for k, v in self.last_seen_times.items()
            if (now - v) < max_age
        }
        if len(self.last_seen_times) > 5000:
            # Evict oldest entries in O(n log n) only when >5000 distinct files burst within max_age
            newest = sorted(self.last_seen_times.items(), key=lambda item: item[1], reverse=True)[:5000]
            self.last_seen_times = dict(newest)

    def _is_safe_target(self, path: Path) -> bool:
        if path.is_symlink():
            logger.debug("Skipping symlink event: %s", path)
            return False
        try:
            return path.resolve().is_relative_to(self.root_dir)
        except OSError:
            return False

    def start(self, max_events: Optional[int] = None):
        """Starts monitoring (Linux inotify, or mtime polling fallback on Windows/macOS)."""
        if not self.inotify.available and hasattr(self.inotify, "reopen"):
            self.inotify.reopen()

        if self.inotify.available:
            self.inotify.add_watch_recursive(self.root_dir)
        else:
            self._mtime_snapshot = self._snapshot_tree_mtimes()

        self.is_running = True
        events_processed = 0
        pending_events: Dict[str, float] = {}

        try:
            while self.is_running:
                now = time.monotonic()
                poll_timeout = 0.05
                if pending_events:
                    debounce_s = max(0.0, self.debounce_ms / 1000.0)
                    oldest = min(pending_events.values())
                    remaining = max(0.0, debounce_s - (now - oldest))
                    poll_timeout = min(0.05, max(0.005, remaining))

                for full_path in self._iter_events(timeout_seconds=poll_timeout):
                    p = Path(full_path)
                    if p.suffix.lower() not in MONITORED_EXTENSIONS:
                        continue
                    if not self._is_safe_target(p):
                        continue
                    # Trailing-edge coalescing debounce: record latest write timestamp
                    pending_events[full_path] = time.monotonic()

                now = time.monotonic()
                ready_paths = [
                    path_str for path_str, ts in pending_events.items()
                    if (now - ts) * 1000.0 >= self.debounce_ms
                ]

                for path_str in ready_paths:
                    pending_events.pop(path_str, None)
                    p = Path(path_str)
                    if not self._is_safe_target(p):
                        continue

                    self.last_seen_times[path_str] = now
                    self._prune_debounce_cache(now)

                    # Audit
                    res = audit_file(p, bus=self.bus, root_dir=self.root_dir)
                    self.total_scans += 1
                    events_processed += 1

                    if self.on_file_audited is not None:
                        self.on_file_audited(res)

                    if not res.is_passed:
                        self.total_violations += 1
                        dispatch_reflex_alert(p, "; ".join(res.errors), bus=self.bus)
                        self.on_violation(res)

                    if max_events is not None and events_processed >= max_events:
                        self.is_running = False
                        break
        finally:
            self.stop()

    def stop(self):
        self.is_running = False
        self.inotify.close()
