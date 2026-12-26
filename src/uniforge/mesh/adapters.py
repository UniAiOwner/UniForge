"""Concrete reactive pillar adapters wired onto UniBus without breaking the 10-package DAG."""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from unibus import MeshEnvelope, UniBus
from uniforge.mesh.dispatcher import MeshContext, MeshDispatcher, file_sha256, make_idempotency_key
from uniforge.sqlite_utils import sqlite_connection

logger = logging.getLogger(__name__)


class UniWatchMeshAdapter:
    """Publishes filesystem change events with intent context onto the mesh."""

    pillar_name = "uniwatch"
    subscribed_topics: Tuple[str, ...] = ()

    def on_mesh_event(
        self,
        envelope: MeshEnvelope,
        bus: UniBus,
        ctx: MeshContext,
    ) -> List[MeshEnvelope]:
        return []

    @staticmethod
    def build_file_changed_envelope(
        *,
        trace_id: str,
        file_path: str,
        modified_symbols: Optional[List[str]] = None,
        intent_why: str = "Filesystem modification detected by UniWatch sentinel",
    ) -> MeshEnvelope:
        symbols = modified_symbols or []
        return MeshEnvelope(
            trace_id=trace_id,
            hop_count=0,
            max_hops=3,
            idempotency_key=make_idempotency_key("watch", trace_id, file_path, ",".join(symbols)),
            source_pillar="uniwatch",
            target_pillar="*",
            topic="mesh.watch.file_changed",
            intent_why=intent_why,
            payload={"file_path": file_path, "modified_symbols": symbols},
        )


class UniReviewMeshAdapter:
    """Reacts to code edits & UI proposals; shares blast radius and raises 2-way challenges."""

    pillar_name = "unireview"
    subscribed_topics: Tuple[str, ...] = (
        "mesh.watch.file_changed",
        "mesh.proposal.created",
    )

    def __init__(
        self,
        blast_fn: Optional[Callable[[Path, str], List[str]]] = None,
        sig_hash_fn: Optional[Callable[[Path, str], str]] = None,
    ) -> None:
        self._blast_fn = blast_fn
        self._sig_hash_fn = sig_hash_fn

    def _signature_hash(self, root: Path, rel_path: str) -> str:
        if self._sig_hash_fn is not None:
            return self._sig_hash_fn(root, rel_path)
        target = root / rel_path
        if not target.is_file():
            return "missing"
        lines = [
            ln.strip()
            for ln in target.read_text(encoding="utf-8", errors="replace").splitlines()
            if ln.strip() and not ln.strip().startswith(("#", "//"))
        ]
        sig_lines = [ln for ln in lines if ln.startswith(("def ", "class ", "async def ", "fun ", "pub fn ", "fn "))]
        payload = "\n".join(sig_lines) if sig_lines else "\n".join(lines)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _compute_dependents(self, root: Path, rel_path: str) -> List[str]:
        if self._blast_fn is not None:
            return self._blast_fn(root, rel_path)
        try:
            from unireview.diff_blast import compute_blast_radius

            report = compute_blast_radius(root, changed_files=[rel_path])
            return [str(p) for p in getattr(report, "scoped_files", []) if str(p) != rel_path]
        except Exception as exc:
            logger.warning("UniReview blast-radius lookup fallback for %s: %s", rel_path, exc)
            return []

    def on_mesh_event(
        self,
        envelope: MeshEnvelope,
        bus: UniBus,
        ctx: MeshContext,
    ) -> List[MeshEnvelope]:
        rel_path = str(envelope.payload.get("file_path", ""))
        if not rel_path:
            return []

        if envelope.topic == "mesh.watch.file_changed":
            target = ctx.project_root / rel_path
            c_hash = file_sha256(target) or "missing"
            s_hash = self._signature_hash(ctx.project_root, rel_path)
            rg_state = ctx.revision_tracker.record_check(
                rel_path,
                content_hash=c_hash,
                signature_hash=s_hash,
            )
            if rg_state in ("GREEN", "EARLY_CUTOFF"):
                bus.upsert_blackboard(
                    mission_id=ctx.mission_id,
                    pillar=self.pillar_name,
                    status="DONE",
                    intent_why=f"Red-Green {rg_state} for {rel_path} (signature unchanged)",
                    hypothesis="Early cutoff: downstream blast-radius cascade skipped",
                    affected_paths=[rel_path],
                    trace_id=envelope.trace_id,
                )
                return []

        dependents = self._compute_dependents(ctx.project_root, rel_path)
        if envelope.topic == "mesh.watch.file_changed":
            bus.upsert_blackboard(
                mission_id=ctx.mission_id,
                pillar=self.pillar_name,
                status="WORKING",
                intent_why=f"Checking AST blast radius for {rel_path}",
                hypothesis=f"{len(dependents)} dependent file(s) impacted",
                affected_paths=[rel_path, *dependents],
                trace_id=envelope.trace_id,
            )
            if dependents:
                return [
                    envelope.next_hop(
                        source_pillar=self.pillar_name,
                        target_pillar="unigov",
                        topic="mesh.review.finding",
                        intent_why=f"Blast radius covers {len(dependents)} dependent file(s)",
                        idempotency_key=make_idempotency_key("review", envelope.trace_id, rel_path),
                        payload={"file_path": rel_path, "dependents": dependents},
                    )
                ]
            return []

        if envelope.topic == "mesh.proposal.created":
            proposer = str(envelope.payload.get("proposer", envelope.source_pillar))
            if dependents:
                reason = f"{len(dependents)} dependent screen(s)/module(s) rely on {rel_path}: {dependents}"
                bus.upsert_blackboard(
                    mission_id=ctx.mission_id,
                    pillar=self.pillar_name,
                    status="CHALLENGED",
                    intent_why="Preventing downstream regression on proposed token/API edit",
                    hypothesis=reason,
                    affected_paths=[rel_path, *dependents],
                    blocking_reason=reason,
                    trace_id=envelope.trace_id,
                )
                ctx.negotiation_log.append(
                    {"stage": "CHALLENGED", "by": self.pillar_name, "target": proposer, "reason": reason}
                )
                return [
                    envelope.next_hop(
                        source_pillar=self.pillar_name,
                        target_pillar=proposer,
                        topic="mesh.proposal.challenged",
                        intent_why=reason,
                        idempotency_key=make_idempotency_key("challenge", envelope.trace_id, rel_path),
                        payload={
                            "proposal_id": envelope.payload.get("proposal_id"),
                            "file_path": rel_path,
                            "dependents": dependents,
                            "reason": reason,
                        },
                    )
                ]
            return [
                envelope.next_hop(
                    source_pillar=self.pillar_name,
                    target_pillar="unigov",
                    topic="mesh.proposal.converged",
                    intent_why=f"No downstream blast-radius conflicts for {rel_path}",
                    idempotency_key=make_idempotency_key("converged", envelope.trace_id, rel_path),
                    payload=envelope.payload,
                )
            ]

        return []


class UiDesignerMeshAdapter:
    """Reacts to UI file edits and adjusts proposals when challenged by UniReview."""

    pillar_name = "ui_designer"
    subscribed_topics: Tuple[str, ...] = (
        "mesh.watch.file_changed",
        "mesh.proposal.challenged",
    )

    UI_EXTENSIONS = (".kt", ".tsx", ".jsx", ".css")

    def on_mesh_event(
        self,
        envelope: MeshEnvelope,
        bus: UniBus,
        ctx: MeshContext,
    ) -> List[MeshEnvelope]:
        rel_path = str(envelope.payload.get("file_path", ""))
        if envelope.topic == "mesh.watch.file_changed":
            if not rel_path.endswith(self.UI_EXTENSIONS):
                return []
            bus.upsert_blackboard(
                mission_id=ctx.mission_id,
                pillar=self.pillar_name,
                status="WORKING",
                intent_why=f"Evaluating UI contrast & 48dp touch targets for {rel_path}",
                hypothesis="Proposing scoped UI token update",
                affected_paths=[rel_path],
                trace_id=envelope.trace_id,
            )
            proposal_id = f"prop-{make_idempotency_key(envelope.trace_id, rel_path)[:8]}"
            ctx.negotiation_log.append(
                {"stage": "PROPOSED", "by": self.pillar_name, "proposal_id": proposal_id, "file": rel_path}
            )
            return [
                envelope.next_hop(
                    source_pillar=self.pillar_name,
                    target_pillar="*",
                    topic="mesh.proposal.created",
                    intent_why=f"UI polish proposal for {rel_path}",
                    idempotency_key=make_idempotency_key("ui-prop", envelope.trace_id, rel_path),
                    payload={
                        "proposal_id": proposal_id,
                        "proposer": self.pillar_name,
                        "file_path": rel_path,
                        "scope": [rel_path],
                    },
                )
            ]

        if envelope.topic == "mesh.proposal.challenged":
            dependents = list(envelope.payload.get("dependents", []))
            expanded_scope = [rel_path, *[str(d) for d in dependents]]
            proposal_id = str(envelope.payload.get("proposal_id", "prop-adjusted"))
            bus.upsert_blackboard(
                mission_id=ctx.mission_id,
                pillar=self.pillar_name,
                status="CONVERGED",
                intent_why="Adjusted UI token proposal to include all challenged dependents",
                hypothesis=f"Expanded scope to {len(expanded_scope)} file(s)",
                affected_paths=expanded_scope,
                trace_id=envelope.trace_id,
            )
            ctx.negotiation_log.append(
                {"stage": "ADJUSTED_AND_CONVERGED", "by": self.pillar_name, "scope": expanded_scope}
            )
            return [
                envelope.next_hop(
                    source_pillar=self.pillar_name,
                    target_pillar="unigov",
                    topic="mesh.proposal.converged",
                    intent_why="Proposal adjusted to satisfy UniReview blast-radius challenge",
                    idempotency_key=make_idempotency_key("ui-converged", envelope.trace_id, proposal_id),
                    payload={
                        "proposal_id": proposal_id,
                        "proposer": self.pillar_name,
                        "file_path": rel_path,
                        "scope": expanded_scope,
                    },
                )
            ]

        return []


class UniVerifyMeshAdapter:
    """Checks deterministic Law-000 & invariant rules on changed files."""

    pillar_name = "univerify"
    subscribed_topics: Tuple[str, ...] = ("mesh.watch.file_changed",)

    def __init__(
        self,
        verify_fn: Optional[Callable[[Path], Tuple[bool, str]]] = None,
    ) -> None:
        self._verify_fn = verify_fn

    def on_mesh_event(
        self,
        envelope: MeshEnvelope,
        bus: UniBus,
        ctx: MeshContext,
    ) -> List[MeshEnvelope]:
        rel_path = str(envelope.payload.get("file_path", ""))
        if not rel_path:
            return []

        target = ctx.project_root / rel_path
        pre_hash = file_sha256(target)
        passed = True
        reason = "Invariants clean"
        if self._verify_fn is not None:
            passed, reason = self._verify_fn(target)
        elif target.is_file():
            text = target.read_text(encoding="utf-8", errors="replace")
            if "@Suppress(" in text or "# type: ignore" in text:
                passed = False
                reason = "Law-000 suppression annotation detected"
        post_hash = file_sha256(target)
        if pre_hash is not None and post_hash != pre_hash:
            passed = False
            reason = "TOCTOU_MODIFIED_DURING_CHECK: file changed during verification"

        bus.upsert_blackboard(
            mission_id=ctx.mission_id,
            pillar=self.pillar_name,
            status="DONE" if passed else "BLOCKED",
            intent_why=f"Verifying Law-000 & invariants for {rel_path}",
            hypothesis=reason,
            affected_paths=[rel_path],
            blocking_reason=None if passed else reason,
            trace_id=envelope.trace_id,
        )
        if not passed:
            return [
                envelope.next_hop(
                    source_pillar=self.pillar_name,
                    target_pillar="unigov",
                    topic="mesh.verify.failed",
                    intent_why=reason,
                    idempotency_key=make_idempotency_key("verify-fail", envelope.trace_id, rel_path),
                    payload={"file_path": rel_path, "reason": reason},
                )
            ]
        return []


class UniGovMeshAdapter:
    """Sole governance gatekeeper: converts mesh findings & converged proposals into tasks."""

    pillar_name = "unigov"
    subscribed_topics: Tuple[str, ...] = (
        "mesh.review.finding",
        "mesh.verify.failed",
        "mesh.proposal.converged",
    )

    def _persist_task_if_db_exists(self, project_root: Path, task_record: dict) -> bool:
        state_db = project_root / ".unigov" / "state.db"
        if not state_db.is_file():
            return False
        try:
            with sqlite_connection(state_db) as conn:
                has_tasks = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name='tasks'"
                ).fetchone()
                if has_tasks is None:
                    return False
                target_files = list(
                    task_record["payload"].get("scope", [task_record["payload"].get("file_path", "")])
                )
                target_files = [str(p) for p in target_files if p]
                conn.execute(
                    """
                    INSERT OR IGNORE INTO tasks (
                        task_id, parent_id, level, title, description,
                        target_files_json, verify_cmd, status
                    )
                    VALUES (?, NULL, 'TASK', ?, ?, ?, '', 'READY')
                    """,
                    (
                        task_record["task_id"],
                        f"[{task_record['source_pillar']}] {task_record['topic']}",
                        task_record["intent_why"],
                        json.dumps(target_files),
                    ),
                )
                conn.commit()
                return True
        except Exception as exc:
            logger.warning("Failed to persist mesh task %s into %s: %s", task_record["task_id"], state_db, exc)
            return False

    def on_mesh_event(
        self,
        envelope: MeshEnvelope,
        bus: UniBus,
        ctx: MeshContext,
    ) -> List[MeshEnvelope]:
        task_record = {
            "task_id": f"MESH-{make_idempotency_key(envelope.trace_id, envelope.topic, envelope.idempotency_key)[:8]}",
            "source_pillar": envelope.source_pillar,
            "topic": envelope.topic,
            "intent_why": envelope.intent_why,
            "payload": envelope.payload,
            "trace_id": envelope.trace_id,
            "status": "READY",
        }
        persisted = self._persist_task_if_db_exists(ctx.project_root, task_record)
        task_record["persisted_to_state_db"] = persisted
        ctx.proposed_tasks.append(task_record)
        bus.upsert_blackboard(
            mission_id=ctx.mission_id,
            pillar=self.pillar_name,
            status="DONE",
            intent_why=f"Governed task queued from {envelope.source_pillar}",
            hypothesis=f"Queued {task_record['task_id']} ({envelope.topic}, persisted={persisted})",
            affected_paths=list(envelope.payload.get("scope", [envelope.payload.get("file_path", "")])),
            trace_id=envelope.trace_id,
        )
        return []


def build_default_mesh(
    project_root: Path,
    *,
    bus: Optional[UniBus] = None,
    mission_id: str = "default-mission",
    blast_fn: Optional[Callable[[Path, str], List[str]]] = None,
    verify_fn: Optional[Callable[[Path], Tuple[bool, str]]] = None,
) -> Tuple[MeshDispatcher, MeshContext]:
    """Wire all 5 reactive pillar adapters onto a UniBus-backed MeshDispatcher."""
    resolved_bus = bus if bus is not None else UniBus()
    ctx = MeshContext(project_root=Path(project_root), mission_id=mission_id)
    dispatcher = MeshDispatcher(bus=resolved_bus, ctx=ctx)
    dispatcher.register(UniWatchMeshAdapter())
    dispatcher.register(UniReviewMeshAdapter(blast_fn=blast_fn))
    dispatcher.register(UiDesignerMeshAdapter())
    dispatcher.register(UniVerifyMeshAdapter(verify_fn=verify_fn))
    dispatcher.register(UniGovMeshAdapter())
    return dispatcher, ctx
