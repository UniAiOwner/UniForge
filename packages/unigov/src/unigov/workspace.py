"""Pure governance workspace path resolution for UniGov.

Contains zero import-time side-effects, zero SQLite connections, and zero
global registry mutations.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from .tenancy import TenantContext


def resolve_gov_dir(
    project_root: Path = Path("."),
    *,
    tenant: Optional[TenantContext] = None,
) -> Path:
    """Resolve sovereign governance directory without import-time or lookup side-effects."""
    abs_root = Path(project_root).resolve()

    if tenant is not None:
        base_gov = resolve_gov_dir(abs_root, tenant=None)
        return base_gov / tenant.relative_state_dir()

    curr = abs_root
    while curr != curr.parent:
        if curr != Path.home():
            unigov_dir = curr / ".unigov"
            ag_dir = curr / ".antigravity"
            if (unigov_dir / "state.db").exists():
                return unigov_dir
            if (ag_dir / "state.db").exists():
                return ag_dir
        curr = curr.parent

    git_pointer = abs_root / ".git"
    if git_pointer.is_file():
        try:
            content = git_pointer.read_text(encoding="utf-8", errors="ignore").strip()
            if content.startswith("gitdir:"):
                gitdir = Path(content.split(":", 1)[1].strip())
                if not gitdir.is_absolute():
                    gitdir = (abs_root / gitdir).resolve()
                if gitdir.parent.name == "worktrees" and gitdir.parent.parent.name == ".git":
                    main_repo = gitdir.parent.parent.parent
                    main_unigov = main_repo / ".unigov"
                    if (main_unigov / "state.db").exists():
                        return main_unigov
        except OSError:
            pass

    local_unigov = abs_root / ".unigov"
    if local_unigov.exists() and (local_unigov / "docs").exists():
        return local_unigov

    local_ag = abs_root / ".antigravity"
    if local_ag.exists():
        return local_ag

    return local_unigov


__all__ = ["resolve_gov_dir"]
