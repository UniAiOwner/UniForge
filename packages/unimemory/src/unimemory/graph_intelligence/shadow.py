"""P8 Part A: Shadow Mode Prediction Store, Audit Trail & Outcome Evaluation."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import Field

from unimemory.graph_intelligence.contracts import (
    ContractModel,
    EvidenceReference,
    GraphProjection,
    ProjectionScope,
    ScopeKind,
)
from unimemory.graph_intelligence.engines.contracts import IntelligenceRequest
from unimemory.graph_intelligence.router import IntelligenceRouter


class ShadowObservation(ContractModel):
    observation_id: str = Field(min_length=1)
    project_id: str = Field(min_length=1)
    snapshot_id: str = Field(min_length=1)
    source_revision: str = Field(min_length=1)
    engine_id: str = Field(min_length=1)
    engine_version: str = Field(min_length=1)
    source_node_id: str = Field(min_length=1)
    target_node_id: str = Field(min_length=1)
    predicate: str = Field(min_length=1)
    calibrated_confidence: float = Field(ge=0.0, le=1.0)
    evidence: tuple[EvidenceReference, ...] = ()
    outcome_label: bool | None = None
    recorded_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class ShadowAuditEvent(ContractModel):
    event_id: str = Field(min_length=1)
    observation_id: str = Field(min_length=1)
    event_type: str = Field(min_length=1)
    detail: str = ""
    recorded_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class ShadowEvaluationReport(ContractModel):
    total_observations: int = Field(ge=0)
    labeled_observations: int = Field(ge=0)
    precision: float = Field(ge=0.0, le=1.0)
    hit_rate: float = Field(ge=0.0, le=1.0)
    calibration_error: float = Field(ge=0.0)


def _scope_project_id(scope: ProjectionScope) -> str:
    if scope.kind == ScopeKind.PROJECT and scope.project_id:
        return scope.project_id
    if scope.kind == ScopeKind.APPROVED_AGGREGATE and scope.aggregate_id:
        return f"agg:{scope.aggregate_id}"
    return "GLOBAL"


class ShadowPredictionStore:
    """Isolated SQLite WAL store for shadow-mode predictions and append-only audit events."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path).resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=10000")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS shadow_observations (
                    observation_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    snapshot_id TEXT NOT NULL,
                    source_revision TEXT NOT NULL,
                    engine_id TEXT NOT NULL,
                    engine_version TEXT NOT NULL,
                    source_node_id TEXT NOT NULL,
                    target_node_id TEXT NOT NULL,
                    predicate TEXT NOT NULL,
                    calibrated_confidence REAL NOT NULL,
                    evidence_json TEXT NOT NULL,
                    outcome_label INTEGER,
                    recorded_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_shadow_proj_snap
                    ON shadow_observations(project_id, snapshot_id);

                CREATE TABLE IF NOT EXISTS shadow_audit_events (
                    event_id TEXT PRIMARY KEY,
                    observation_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    detail TEXT NOT NULL DEFAULT '',
                    recorded_at TEXT NOT NULL
                );
                """
            )
            conn.commit()

    def append_audit_event(self, observation_id: str, event_type: str, detail: str = "") -> ShadowAuditEvent:
        ev = ShadowAuditEvent(
            event_id=f"saevt-{uuid.uuid4().hex[:12]}",
            observation_id=observation_id,
            event_type=event_type,
            detail=detail,
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO shadow_audit_events (event_id, observation_id, event_type, detail, recorded_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (ev.event_id, ev.observation_id, ev.event_type, ev.detail, ev.recorded_at),
            )
            conn.commit()
        return ev

    def record_observation(self, obs: ShadowObservation) -> ShadowObservation:
        ev_json = json.dumps([e.model_dump(mode="json") for e in obs.evidence], ensure_ascii=False)
        lbl = None if obs.outcome_label is None else (1 if obs.outcome_label else 0)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO shadow_observations (
                    observation_id, project_id, snapshot_id, source_revision,
                    engine_id, engine_version, source_node_id, target_node_id,
                    predicate, calibrated_confidence, evidence_json, outcome_label, recorded_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    obs.observation_id,
                    obs.project_id,
                    obs.snapshot_id,
                    obs.source_revision,
                    obs.engine_id,
                    obs.engine_version,
                    obs.source_node_id,
                    obs.target_node_id,
                    obs.predicate,
                    float(obs.calibrated_confidence),
                    ev_json,
                    lbl,
                    obs.recorded_at,
                ),
            )
            conn.execute(
                """
                INSERT INTO shadow_audit_events (event_id, observation_id, event_type, detail, recorded_at)
                VALUES (?, ?, 'SHADOW_RECORDED', ?, ?)
                """,
                (
                    f"saevt-{uuid.uuid4().hex[:12]}",
                    obs.observation_id,
                    f"engine={obs.engine_id};snap={obs.snapshot_id}",
                    obs.recorded_at,
                ),
            )
            conn.commit()
        return obs

    def get_observation(self, observation_id: str) -> ShadowObservation:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM shadow_observations WHERE observation_id = ?",
                (observation_id,),
            ).fetchone()
        if row is None:
            raise KeyError(f"ShadowObservation '{observation_id}' not found.")
        evs = tuple(EvidenceReference.model_validate(item) for item in json.loads(row["evidence_json"]))
        lbl = None if row["outcome_label"] is None else bool(int(row["outcome_label"]))
        return ShadowObservation(
            observation_id=str(row["observation_id"]),
            project_id=str(row["project_id"]),
            snapshot_id=str(row["snapshot_id"]),
            source_revision=str(row["source_revision"]),
            engine_id=str(row["engine_id"]),
            engine_version=str(row["engine_version"]),
            source_node_id=str(row["source_node_id"]),
            target_node_id=str(row["target_node_id"]),
            predicate=str(row["predicate"]),
            calibrated_confidence=float(row["calibrated_confidence"]),
            evidence=evs,
            outcome_label=lbl,
            recorded_at=str(row["recorded_at"]),
        )

    def record_outcome(self, observation_id: str, *, outcome_label: bool, note: str = "") -> ShadowObservation:
        now = datetime.now(UTC).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE shadow_observations SET outcome_label = ? WHERE observation_id = ?",
                (1 if outcome_label else 0, observation_id),
            )
            if cur.rowcount == 0:
                raise KeyError(f"ShadowObservation '{observation_id}' not found.")
            conn.execute(
                """
                INSERT INTO shadow_audit_events (event_id, observation_id, event_type, detail, recorded_at)
                VALUES (?, ?, 'OUTCOME_RECORDED', ?, ?)
                """,
                (
                    f"saevt-{uuid.uuid4().hex[:12]}",
                    observation_id,
                    f"outcome={outcome_label};{note}",
                    now,
                ),
            )
            conn.commit()
        return self.get_observation(observation_id)

    def list_audit_events(self, observation_id: str | None = None) -> list[ShadowAuditEvent]:
        with self._connect() as conn:
            if observation_id is not None:
                rows = conn.execute(
                    "SELECT * FROM shadow_audit_events WHERE observation_id = ? ORDER BY recorded_at ASC",
                    (observation_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM shadow_audit_events ORDER BY recorded_at ASC"
                ).fetchall()
        return [
            ShadowAuditEvent(
                event_id=str(r["event_id"]),
                observation_id=str(r["observation_id"]),
                event_type=str(r["event_type"]),
                detail=str(r["detail"]),
                recorded_at=str(r["recorded_at"]),
            )
            for r in rows
        ]

    def list_observations(self, *, project_id: str | None = None) -> list[ShadowObservation]:
        with self._connect() as conn:
            if project_id is not None:
                rows = conn.execute(
                    "SELECT observation_id FROM shadow_observations WHERE project_id = ? ORDER BY recorded_at ASC",
                    (project_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT observation_id FROM shadow_observations ORDER BY recorded_at ASC"
                ).fetchall()
        return [self.get_observation(str(r["observation_id"])) for r in rows]


def run_shadow_prediction(
    *,
    router: IntelligenceRouter,
    request: IntelligenceRequest,
    projection: GraphProjection,
    shadow_store: ShadowPredictionStore,
    preferred_engine_ids: tuple[str, ...] | None = None,
) -> tuple[Any, list[ShadowObservation]]:
    """Run shadow-mode prediction and record observations with ZERO writes to authoritative memory."""
    fused = router.route_and_fuse(request, projection, preferred_engine_ids=preferred_engine_ids)
    proj_id = _scope_project_id(projection.manifest.scope)
    default_engines = ",".join(
        sorted({r.engine_id for r in fused.raw_engine_outputs if r.error is None})
    ) or "fused"
    recorded: list[ShadowObservation] = []

    for cand in fused.candidates:
        cand_engines = ",".join(cand.supporting_engines) if cand.supporting_engines else default_engines
        obs_key = (
            f"{request.request_id}|{projection.manifest.snapshot_id}|"
            f"{cand.source_node_id}|{cand.target_node_id}|{cand.predicate}"
        )
        obs_id = f"shobs-{hashlib.sha256(obs_key.encode('utf-8')).hexdigest()[:16]}"
        obs = ShadowObservation(
            observation_id=obs_id,
            project_id=proj_id,
            snapshot_id=projection.manifest.snapshot_id,
            source_revision=projection.manifest.source_revision,
            engine_id=cand_engines,
            engine_version="fused-1.0.0",
            source_node_id=cand.source_node_id,
            target_node_id=cand.target_node_id,
            predicate=cand.predicate,
            calibrated_confidence=cand.fused_confidence,
            evidence=cand.evidence,
        )
        shadow_store.record_observation(obs)
        recorded.append(obs)
    return fused, recorded


def evaluate_shadow_outcomes(
    shadow_store: ShadowPredictionStore,
    *,
    project_id: str | None = None,
    confidence_threshold: float = 0.5,
) -> ShadowEvaluationReport:
    """Evaluate recorded shadow predictions against observed ground-truth outcomes."""
    all_obs = shadow_store.list_observations(project_id=project_id)
    labeled = [o for o in all_obs if o.outcome_label is not None]
    if not labeled:
        return ShadowEvaluationReport(
            total_observations=len(all_obs),
            labeled_observations=0,
            precision=0.0,
            hit_rate=0.0,
            calibration_error=0.0,
        )

    predicted_pos = [o for o in labeled if o.calibrated_confidence >= confidence_threshold]
    tp = sum(1 for o in predicted_pos if o.outcome_label is True)
    precision = (tp / float(len(predicted_pos))) if predicted_pos else 0.0
    total_pos = sum(1 for o in labeled if o.outcome_label is True)
    hit_rate = (tp / float(total_pos)) if total_pos > 0 else 0.0
    cal_err = sum(
        abs(o.calibrated_confidence - (1.0 if o.outcome_label else 0.0)) for o in labeled
    ) / float(len(labeled))

    return ShadowEvaluationReport(
        total_observations=len(all_obs),
        labeled_observations=len(labeled),
        precision=round(precision, 6),
        hit_rate=round(hit_rate, 6),
        calibration_error=round(cal_err, 6),
    )
