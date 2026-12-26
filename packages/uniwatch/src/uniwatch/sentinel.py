"""
UniWatch Sensory Sentinel Bridge.
Connects filesystem mutations to:
1. UniBus (Pillar 6) -> Work Mutex Leases & Event Alerts
2. UniBeacon (Pillar 3) -> Mission Drift Interception
3. UniVerify (Pillar 4) -> Law-000 Invariant Guard
"""

import logging
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, List, Optional, Set, Tuple

logger = logging.getLogger(__name__)

_cached_bus: Optional[Any] = None
_last_notify_time: float = 0.0
_NOTIFY_COOLDOWN_SECONDS: float = 2.0


def _get_unibus(bus: Optional[Any] = None) -> Any:
    """Returns injected UniBus or lazily caches a singleton UniBus instance."""
    global _cached_bus
    if bus is not None:
        return bus
    if _cached_bus is None:
        from unibus import UniBus

        _cached_bus = UniBus()
    return _cached_bus


def _lease_match_candidates(file_path: Path, root_dir: Optional[Path] = None) -> Set[str]:
    """Builds exact relative and absolute resource_id candidates without basename collisions."""
    candidates: Set[str] = set()
    try:
        resolved = file_path.resolve()
    except OSError:
        resolved = file_path

    for p_str in {str(resolved), resolved.as_posix()}:
        candidates.add(p_str)
        candidates.add(f"file:{p_str}")

    if root_dir is not None:
        try:
            root_resolved = root_dir.resolve()
            if resolved.is_relative_to(root_resolved):
                rel = resolved.relative_to(root_resolved).as_posix()
                candidates.add(rel)
                candidates.add(f"file:{rel}")
        except OSError:
            pass

    if not file_path.is_absolute():
        raw_rel = file_path.as_posix()
        while raw_rel.startswith("./"):
            raw_rel = raw_rel[2:]
        if raw_rel:
            candidates.add(raw_rel)
            candidates.add(f"file:{raw_rel}")

    try:
        cwd_resolved = Path.cwd().resolve()
        if resolved.is_relative_to(cwd_resolved):
            rel_cwd = resolved.relative_to(cwd_resolved).as_posix()
            candidates.add(rel_cwd)
            candidates.add(f"file:{rel_cwd}")
    except OSError:
        pass

    return candidates


def check_unibus_lease(
    file_path: Path,
    bus: Optional[Any] = None,
    root_dir: Optional[Path] = None,
) -> Tuple[bool, Optional[str]]:
    """Checks if the file is currently locked under an active lease in UniBus."""
    try:
        target_bus = _get_unibus(bus)
        leases = target_bus.list_leases(active_only=True)
        candidates = _lease_match_candidates(file_path, root_dir=root_dir)

        for lease in leases:
            if lease.resource_id in candidates:
                return True, f"Active lease held by '{lease.owner_agent}' (expires {lease.expires_at[:19]})"
        return True, None
    except Exception as exc:
        logger.warning("UniBus lease check failed for %s: %s", file_path, exc)
        return True, None


def check_unibeacon_drift(file_path: Path, intent: str = "Filesystem Mutation") -> Tuple[bool, Optional[str]]:
    """Checks if the file modification deviates from the active UniBeacon mission."""
    try:
        from unimemory.engine import get_engine
        mem = get_engine()
        drift_res = mem.check_drift(target_path=str(file_path), intent_summary=intent)
        if not drift_res.allowed:
            return False, f"Drift Sentinel Violation: {drift_res.reason} (Forbidden: {', '.join(drift_res.forbidden_terms_hit)})"
        return True, None
    except Exception:
        return True, None


def check_univerify_invariants(code_text: str, file_path: Path) -> Tuple[bool, List[str]]:
    """Checks Law-000 invariants (zero-suppress, zero fake mocks, zero secrets) via UniVerify."""
    try:
        from univerify.invariants import InvariantGuard
        res = InvariantGuard.check_code(code_text, filename=file_path.name)
        if not res.passed:
            violations = [f"[{v.rule_name}] {v.explanation}" for v in res.violations]
            return False, violations
        return True, []
    except ImportError:
        # Fallback regex checks only if univerify package is not installed
        violations = []
        if "@Suppress" in code_text or "@SuppressWarnings" in code_text:
            violations.append("[LAW-000-SUPPRESS] @Suppress annotation strictly forbidden")
        return len(violations) == 0, violations


def dispatch_reflex_alert(
    file_path: Path,
    error_message: str,
    priority: str = "CRITICAL",
    bus: Optional[Any] = None,
) -> bool:
    """Publishes reflex alert onto UniBus and dispatches non-blocking desktop notification."""
    global _last_notify_time
    published = False
    # 1. Publish to UniBus
    try:
        from unibus import EventPriority

        target_bus = _get_unibus(bus)
        p_enum = getattr(EventPriority, priority.upper(), EventPriority.CRITICAL)
        target_bus.publish_event(
            topic="watch.syntax_violation",
            payload={"file": str(file_path), "error": error_message},
            priority=p_enum
        )
        published = True
    except Exception as exc:
        logger.warning("Failed to publish UniWatch alert to UniBus for %s: %s", file_path, exc)
        published = False

    # 2. Non-blocking, rate-limited desktop notification via notify-send
    now = time.monotonic()
    if (
        (now - _last_notify_time) >= _NOTIFY_COOLDOWN_SECONDS
        and shutil.which("notify-send")
        and (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    ):
        _last_notify_time = now
        try:
            subprocess.Popen(
                ["notify-send", "-u", "critical", "UniWatch Alert", f"{file_path.name}: {error_message}"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            logger.debug("Desktop notify-send alert failed for %s: %s", file_path.name, exc)
    return published
