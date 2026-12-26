"""Modular CLI sub-apps for UniForge."""

from uniforge.cli_subapps.android_rag_design import (
    android_app,
    design_app,
    invent_app,
    rag_app,
)
from uniforge.cli_subapps.repo_spec_task import (
    repo_app,
    spec_app,
    task_app,
)

__all__ = [
    "android_app",
    "design_app",
    "invent_app",
    "rag_app",
    "repo_app",
    "spec_app",
    "task_app",
]
