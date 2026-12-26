"""
Backward-compatibility alias shim: antigravity_pm -> unigov
Officially renamed to UniGov by Founder Shoeb Ahmad.
"""
import importlib
import logging
import sys
import unigov

__all__ = list(getattr(unigov, "__all__", []))
for _name in __all__ or [n for n in dir(unigov) if not n.startswith("_")]:
    globals()[_name] = getattr(unigov, _name)

logger = logging.getLogger(__name__)

# Register aliases in sys.modules so imports like `from antigravity_pm import db` resolve to `unigov.db`
for attr in (
    "db", "cli", "executor", "ingest", "models", "reconciler", "reviewer",
    "scaffolder", "invariants", "baseline", "introspect", "auditor", "drift",
    "ecosystem", "llm", "telemetry", "tui", "worktree", "context_bundler", "tia", "mcp", "blueprint", "stress", "migration_guard", "adr"
):
    try:
        mod = getattr(unigov, attr, None)
        if mod is None:
            mod = importlib.import_module(f"unigov.{attr}")
        sys.modules[f"antigravity_pm.{attr}"] = mod
    except ImportError as exc:
        logger.debug("Optional alias unigov.%s not loaded: %s", attr, exc)
