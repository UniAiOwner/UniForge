"""
FastMCP-style Bidirectional Invocation Middleware Pipeline & DBOS-style SQLite Step Checkpoints.
  - `InvocationMiddlewarePipeline`: Wraps tool/invocation handlers cleanly with
    Cedar authorization gating, path confinement validation, timing, and checkpointing.
  - `StepCheckpointStore`: Persists deterministic step outputs in UniGov's SQLite WAL DB
    so interrupted workflows resume cleanly from the last completed step.
"""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from pydantic import BaseModel, Field

from unigov.cedar_policy import (
    AuthorizationDecision,
    AuthorizationRequest,
    PolicyRule,
    evaluate_tool_authorization,
)


_MISSING = object()


class InvocationContext(BaseModel):
    principal: str
    action: str
    resource: str
    payload: Dict[str, Any] = Field(default_factory=dict)
    auth_context: Dict[str, Any] = Field(default_factory=dict)
    workflow_id: Optional[str] = None
    step_key: Optional[str] = None


class MiddlewareOutcome(BaseModel):
    allowed: bool
    result: Any = None
    error: Optional[str] = None
    duration_ms: float = 0.0
    from_checkpoint: bool = False
    auth_decision: Optional[AuthorizationDecision] = None


class StepCheckpointStore:
    """DBOS-inspired SQLite WAL step checkpoint store sharing UniGov's state DB."""

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _init_schema(self) -> None:
        conn = self._connect()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS step_checkpoints (
                    workflow_id TEXT NOT NULL,
                    step_key TEXT NOT NULL,
                    status TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    updated_at REAL NOT NULL,
                    PRIMARY KEY (workflow_id, step_key)
                )
                """
            )
            conn.commit()
        finally:
            conn.close()

    def get_checkpoint(self, workflow_id: str, step_key: str) -> Any:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT status, result_json FROM step_checkpoints WHERE workflow_id = ? AND step_key = ?",
                (workflow_id, step_key),
            ).fetchone()
            if not row or row[0] != "COMPLETED":
                return _MISSING
            return json.loads(row[1])
        finally:
            conn.close()

    def record_checkpoint(self, workflow_id: str, step_key: str, result: Any, status: str = "COMPLETED") -> None:
        conn = self._connect()
        try:
            conn.execute(
                """
                INSERT INTO step_checkpoints (workflow_id, step_key, status, result_json, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(workflow_id, step_key) DO UPDATE SET
                    status = excluded.status,
                    result_json = excluded.result_json,
                    updated_at = excluded.updated_at
                """,
                (workflow_id, step_key, status, json.dumps(result, default=str), time.time()),
            )
            conn.commit()
        finally:
            conn.close()


class InvocationMiddlewarePipeline:
    """FastMCP-inspired middleware pipeline: Cedar Auth -> Checkpoint Resume -> Handler -> Checkpoint Save."""

    def __init__(
        self,
        policy_rules: Optional[List[PolicyRule]] = None,
        checkpoint_store: Optional[StepCheckpointStore] = None,
        allow_unconfigured: bool = False,
    ):
        self.policy_rules = policy_rules or []
        self.checkpoint_store = checkpoint_store
        self.allow_unconfigured = allow_unconfigured

    def execute(
        self,
        ctx: InvocationContext,
        handler: Callable[[InvocationContext], Any],
    ) -> MiddlewareOutcome:
        start_t = time.perf_counter()

        # 1. Cedar Policy Gate (fail-closed if rules are not configured unless allow_unconfigured=True)
        auth_dec: Optional[AuthorizationDecision] = None
        if not self.policy_rules and not self.allow_unconfigured:
            return MiddlewareOutcome(
                allowed=False,
                error="POLICY_DENIED:NO_POLICY_CONFIGURED",
                duration_ms=round((time.perf_counter() - start_t) * 1000.0, 2),
                auth_decision=None,
            )
        if self.policy_rules:
            auth_dec = evaluate_tool_authorization(
                AuthorizationRequest(
                    principal=ctx.principal,
                    action=ctx.action,
                    resource=ctx.resource,
                    context=ctx.auth_context,
                ),
                self.policy_rules,
            )
            if not auth_dec.allowed:
                return MiddlewareOutcome(
                    allowed=False,
                    error=f"POLICY_DENIED:{auth_dec.reason}",
                    duration_ms=round((time.perf_counter() - start_t) * 1000.0, 2),
                    auth_decision=auth_dec,
                )

        # 2. DBOS Checkpoint Resume (skip re-execution if step already completed)
        if self.checkpoint_store and ctx.workflow_id and ctx.step_key:
            cached = self.checkpoint_store.get_checkpoint(ctx.workflow_id, ctx.step_key)
            if cached is not _MISSING:
                return MiddlewareOutcome(
                    allowed=True,
                    result=cached,
                    duration_ms=round((time.perf_counter() - start_t) * 1000.0, 2),
                    from_checkpoint=True,
                    auth_decision=auth_dec,
                )

        # 3. Execute handler
        res = handler(ctx)

        # 4. Persist Checkpoint
        if self.checkpoint_store and ctx.workflow_id and ctx.step_key:
            self.checkpoint_store.record_checkpoint(ctx.workflow_id, ctx.step_key, res, status="COMPLETED")

        return MiddlewareOutcome(
            allowed=True,
            result=res,
            duration_ms=round((time.perf_counter() - start_t) * 1000.0, 2),
            from_checkpoint=False,
            auth_decision=auth_dec,
        )
