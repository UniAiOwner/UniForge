"""Pydantic models and layer priority constants for UniForge TaskEngine."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class TaskItem(BaseModel):
    task_id: str
    parent_id: Optional[str] = None
    level: str
    title: str
    description: str
    target_files: List[str] = Field(default_factory=list)
    do_not_edit: List[str] = Field(default_factory=list)
    verify_cmd: Optional[str] = None
    status: str
    retry_count: int = 0
    last_error: Optional[str] = None


LAYER_PRIORITY = {
    "domain": 1,
    "data": 2,
    "di": 3,
    "presentation": 4,
    "app": 5,
    "test": 6,
}


class TaskBoardSummary(BaseModel):
    repo_root: str
    total_tasks: int
    ready: int
    in_progress: int
    completed: int
    pending: int
    failed: int
    next_ready_tasks: List[TaskItem] = Field(default_factory=list)


__all__ = [
    "LAYER_PRIORITY",
    "TaskBoardSummary",
    "TaskItem",
]
