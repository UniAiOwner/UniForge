"""UF-RAG-01: Unified Evidence Intelligence & Live Code RAG Engine.

Connects:
  - Layer A: Vision & Decision RAG (preserved in UniMemory)
  - Layer B: Live Code Intelligence (VFS symbols, wiring_graph.json, change_log.jsonl)
  - Layer C: Verification & Evidence Intelligence (UniGov read-only snapshots, stage reports, P12 real-device scores)

Respects strict ownership:
  - UniGov (.unigov/state.db) owns task execution (read-only here).
  - UniMemory (brain_memory.db) owns persistent knowledge & retrieval.
  - Derived code graphs remain reproducible artifacts.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from uniforge.sqlite_utils import sqlite_connection

_SECRET_PATTERNS = [
    re.compile(r"\bAI" + r"za[0-9A-Za-z\-_]{35}\b"),
    re.compile(r"\bgh" + r"p_[0-9A-Za-z]{36}\b"),
    re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE),
    re.compile(r"-----BEGIN [A-Z ]+PRIVATE KEY-----[\s\S]*?-----END [A-Z ]+PRIVATE KEY-----"),
]

_INTENT_KEYWORDS = {
    "VISION_QUERY": ("vision", "intended", "original", "planned", "roadmap"),
    "DECISION_QUERY": ("decision", "superseded", "approved", "rejected", "why"),
    "FEATURE_TRACE_QUERY": ("trace", "flow", "screen to", "end-to-end", "wiring"),
    "CHANGE_QUERY": ("changed", "latest commit", "diff", "modified", "evolved"),
    "VERIFICATION_QUERY": ("verified", "tested", "production-ready", "certification", "p12", "score"),
    "RISK_QUERY": ("risk", "conditional", "blocked", "limitation", "stale", "missing"),
    "IMPLEMENTATION_QUERY": ("implement", "which files", "where is", "depend", "module"),
}


def redact_secrets(text: str) -> str:
    """Redact API keys, tokens, and private keys before indexing into UniMemory."""
    cleaned = text
    for pat in _SECRET_PATTERNS:
        cleaned = pat.sub("[REDACTED_SECRET]", cleaned)
    return cleaned


def classify_query_intent(query: str) -> str:
    """Classify retrieval query into canonical UF-RAG-01 intent."""
    low = query.lower()
    hits = [intent for intent, kws in _INTENT_KEYWORDS.items() if any(k in low for k in kws)]
    if len(hits) > 1:
        return "CROSS_LAYER_QUERY"
    return hits[0] if hits else "CROSS_LAYER_QUERY"


class EvidenceIntelligenceEngine:
    """Idempotent, provenance-aware ingestion & retrieval orchestrator over UniMemory."""

    def __init__(
        self,
        db_path: Path | None = None,
        *,
        project_registry=None,
        project_scope: str | None = None,
    ) -> None:
        from unimemory.engine import UniMemoryEngine

        self.project_scope = project_scope.strip() if project_scope is not None else None
        self.project_root: Path | None = None
        if project_scope is not None and not self.project_scope:
            raise ValueError("project_scope must be a non-empty project ID")
        if self.project_scope is not None:
            if project_registry is None:
                raise PermissionError(
                    "Project-scoped evidence RAG requires an explicitly configured ProjectRegistry"
                )
            record = project_registry.get_project(self.project_scope)
            if record is None:
                raise PermissionError(f"Project '{self.project_scope}' is not registered")
            self.project_root = Path(str(record["project_root"])).resolve()
            self.engine = project_registry.open_project_engine(self.project_scope)
            self.db_path = self.engine.db_path
        else:
            self.db_path = db_path
            self.engine = UniMemoryEngine(db_path=db_path)
        self._ensure_evidence_tables()

    def _assert_project_root(self, project_root: Path) -> None:
        if self.project_root is not None and project_root.resolve() != self.project_root:
            raise PermissionError(
                f"Evidence RAG workspace '{project_root.resolve()}' does not match registered project root '{self.project_root}'"
            )

    def _resolve_project_id(self, requested: str | None, default: str) -> str:
        if self.project_scope is not None:
            if requested is not None and requested != self.project_scope:
                raise PermissionError(
                    f"Evidence RAG scope '{requested}' does not match bound project '{self.project_scope}'"
                )
            return self.project_scope
        if self.db_path is None:
            raise PermissionError(
                "Project evidence ingestion cannot use the process-global UniMemory engine; open a registry-bound project engine"
            )
        if requested is not None:
            return requested
        from uniforge.memory_routing import sanitize_project_id

        return sanitize_project_id(default)

    def close(self) -> None:
        self.engine.close()

    def _ensure_evidence_tables(self) -> None:
        """Create auxiliary provenance & ingestion ledger tables inside UniMemory DB."""
        self.engine.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS rag_evidence_ledger (
                evidence_id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                layer TEXT NOT NULL,
                subject_id TEXT NOT NULL,
                verification_status TEXT NOT NULL,
                evidence_type TEXT NOT NULL,
                source_path TEXT NOT NULL,
                commit_sha TEXT DEFAULT '',
                content_sha256 TEXT NOT NULL,
                summary TEXT NOT NULL,
                limitations TEXT DEFAULT '',
                confidence TEXT NOT NULL DEFAULT 'EXPLICIT',
                recorded_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS rag_ingestion_watermarks (
                source_key TEXT PRIMARY KEY,
                content_sha256 TEXT NOT NULL,
                items_count INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            );
            """
        )
        self.engine.conn.commit()

    def _record_evidence_idempotent(
        self,
        *,
        evidence_id: str,
        project_id: str,
        layer: str,
        subject_id: str,
        verification_status: str,
        evidence_type: str,
        source_path: str,
        commit_sha: str,
        summary: str,
        limitations: str = "",
        confidence: str = "EXPLICIT",
    ) -> bool:
        safe_summary = redact_secrets(summary)[:1200]
        digest = hashlib.sha256(
            f"{project_id}|{layer}|{subject_id}|{verification_status}|{source_path}|{safe_summary}".encode()
        ).hexdigest()
        existing = self.engine.conn.execute(
            "SELECT content_sha256 FROM rag_evidence_ledger WHERE evidence_id = ?",
            (evidence_id,),
        ).fetchone()
        if existing and existing[0] == digest:
            return False

        now_iso = datetime.now(UTC).isoformat()
        self.engine.conn.execute(
            """
            INSERT OR REPLACE INTO rag_evidence_ledger (
                evidence_id, project_id, layer, subject_id, verification_status,
                evidence_type, source_path, commit_sha, content_sha256,
                summary, limitations, confidence, recorded_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                evidence_id, project_id, layer, subject_id, verification_status,
                evidence_type, source_path, commit_sha, digest,
                safe_summary, limitations, confidence, now_iso,
            ),
        )
        self.engine.semantic.add_fact(
            subject=f"{project_id}:{subject_id}",
            predicate=f"evidence_{verification_status.lower()}",
            target_object=f"[{evidence_type}] {safe_summary[:240]} ({source_path})",
            confidence=1.0 if confidence == "EXPLICIT" else 0.75,
        )
        self.engine.conn.commit()
        return True

    def ingest_unigov_readonly(self, repo_root: Path, project_id: str | None = None) -> dict[str, Any]:
        """Read-only snapshot ingestion of UniGov tasks & dependencies into UniMemory."""
        abs_root = repo_root.resolve()
        self._assert_project_root(abs_root)
        pid = self._resolve_project_id(project_id, abs_root.name)
        state_db = abs_root / ".unigov" / "state.db"
        if not state_db.is_file():
            return {"status": "SKIPPED", "reason": "No .unigov/state.db"}

        with sqlite_connection(state_db, readonly=True) as conn:
            rows = conn.execute(
                "SELECT task_id, level, title, status, verify_cmd, failure_reason FROM tasks ORDER BY task_id"
            ).fetchall()

        ingested = 0
        for tid, level, title, status, verify_cmd, failure_reason in rows:
            # Never equate UniGov COMPLETED directly with independent VERIFIED
            ev_status = "IMPLEMENTED" if status == "COMPLETED" else status
            summary = f"{level} {tid}: {title} (UniGov={status}, verify={verify_cmd or '-'})"
            if self._record_evidence_idempotent(
                evidence_id=f"unigov:{pid}:{tid}",
                project_id=pid,
                layer="VERIFICATION",
                subject_id=tid,
                verification_status=ev_status,
                evidence_type="DATABASE_RECORD",
                source_path=".unigov/state.db",
                commit_sha="",
                summary=summary,
                limitations=failure_reason or "",
                confidence="EXPLICIT",
            ):
                ingested += 1
        return {"status": "INDEXED", "project_id": pid, "tasks_seen": len(rows), "updated": ingested}

    def ingest_campaign_evidence(self, repo_root: Path, project_id: str | None = None) -> dict[str, Any]:
        """Ingest UF-REM-2026-01 reports and P12 real-device evaluation evidence."""
        abs_root = repo_root.resolve()
        self._assert_project_root(abs_root)
        pid = self._resolve_project_id(project_id, abs_root.name)
        camp_dir = abs_root / "PLANNING" / "remediation_campaign"
        if not camp_dir.is_dir():
            return {"status": "SKIPPED", "reason": "No PLANNING/remediation_campaign"}

        updated = 0
        for md in sorted(camp_dir.rglob("*.md")):
            rel = str(md.relative_to(abs_root)).replace("\\", "/")
            text = redact_secrets(md.read_text(encoding="utf-8", errors="ignore"))
            first_line = next((ln.strip("# ").strip() for ln in text.splitlines() if ln.strip()), md.name)
            ev_status = "CONDITIONAL" if "CONDITIONAL" in text or "BLOCKED" in text else "VERIFIED"
            if self._record_evidence_idempotent(
                evidence_id=f"report:{pid}:{rel}",
                project_id=pid,
                layer="VERIFICATION",
                subject_id=md.stem,
                verification_status=ev_status,
                evidence_type="CERTIFICATION_REPORT",
                source_path=rel,
                commit_sha="",
                summary=f"{first_line} | {text[:400]}",
                confidence="EXPLICIT",
            ):
                updated += 1

        p11_json = camp_dir / "p12_evidence" / "p11_real_eval.json"
        if p11_json.is_file():
            data = json.loads(p11_json.read_text(encoding="utf-8"))
            score = data.get("overall_score")
            if self._record_evidence_idempotent(
                evidence_id=f"p12_eval:{pid}:rmx3998",
                project_id=pid,
                layer="VERIFICATION",
                subject_id="P12_REAL_APK_VISUAL_VALIDATION",
                verification_status="CONDITIONAL",
                evidence_type="SCREENSHOT",
                source_path="PLANNING/remediation_campaign/p12_evidence/p11_real_eval.json",
                commit_sha="",
                summary=(
                    f"Real APK evaluation on {data.get('device_model')} (Android {data.get('android_version')}, "
                    f"{data.get('resolution')}): overall P11 score={score} (pipeline verified; low visual quality score preserved)"
                ),
                limitations="P11 score 49.88 indicates unresolved UI density/spacing observations; not a visual quality pass.",
                confidence="EXPLICIT",
            ):
                updated += 1

        return {"status": "INDEXED", "project_id": pid, "updated": updated}

    def ingest_wiring_graph(self, repo_root: Path, project_id: str | None = None) -> dict[str, Any]:
        """Ingest `.unigov/wiring_graph.json` vertical edges into UniMemory semantic graph."""
        abs_root = repo_root.resolve()
        self._assert_project_root(abs_root)
        pid = self._resolve_project_id(project_id, abs_root.name)
        wg_path = abs_root / ".unigov" / "wiring_graph.json"
        if not wg_path.is_file():
            return {"status": "SKIPPED", "reason": "No .unigov/wiring_graph.json"}

        graph = json.loads(wg_path.read_text(encoding="utf-8"))
        updated = 0
        for item in graph.get("wiring", []):
            layer = item.get("layer", "")
            name = item.get("name", "")
            file_rel = item.get("file", "")
            targets: list[tuple[str, str]] = []
            for vm in item.get("uses_viewmodels", []):
                targets.append(("uses_viewmodel", vm))
            for rp in item.get("uses_repositories", []):
                targets.append(("uses_repository", rp))
            for dao in item.get("uses_daos", []):
                targets.append(("uses_dao", dao))
            for ent in item.get("uses_entities", []):
                targets.append(("uses_entity", ent))
            for col in item.get("firestore_collections", []):
                targets.append(("syncs_collection", col))

            if targets:
                summary = f"{layer} {name} ({file_rel}) -> " + ", ".join(f"{p}:{t}" for p, t in targets)
                if self._record_evidence_idempotent(
                    evidence_id=f"wiring:{pid}:{layer}:{name}",
                    project_id=pid,
                    layer="CODE",
                    subject_id=name,
                    verification_status="IMPLEMENTED",
                    evidence_type="SOURCE_CODE",
                    source_path=file_rel,
                    commit_sha="",
                    summary=summary,
                    confidence="DERIVED",
                ):
                    updated += 1
        return {"status": "INDEXED", "project_id": pid, "counts": graph.get("counts", {}), "updated": updated}

    def ingest_change_log(self, repo_root: Path, project_id: str | None = None) -> dict[str, Any]:
        """Ingest `.unigov/change_log.jsonl` commits & working-tree diffs into UniMemory."""
        abs_root = repo_root.resolve()
        self._assert_project_root(abs_root)
        pid = self._resolve_project_id(project_id, abs_root.name)
        log_path = abs_root / ".unigov" / "change_log.jsonl"
        if not log_path.is_file():
            return {"status": "SKIPPED", "reason": "No .unigov/change_log.jsonl"}

        updated = 0
        for idx, line in enumerate(log_path.read_text(encoding="utf-8", errors="ignore").splitlines()):
            if not line.strip():
                continue
            rec = json.loads(line)
            kind = rec.get("kind", "CHANGE")
            reason = rec.get("reason") or "UNKNOWN"
            sha = rec.get("commit_sha", "")
            if kind == "GIT_COMMIT":
                files = [f.get("file_path", "") for f in rec.get("files", [])]
                summary = f"Commit {sha[:8]}: reason={reason} | files={', '.join(files[:10])}"
                eid = f"commit:{pid}:{sha or idx}"
                src = files[0] if files else ".unigov/change_log.jsonl"
            else:
                fp = rec.get("file_path", "")
                summary = f"Edit {fp} (+{rec.get('added', 0)}/-{rec.get('deleted', 0)}): reason={reason}"
                eid = f"edit:{pid}:{fp}:{rec.get('timestamp', idx)}"
                src = fp or ".unigov/change_log.jsonl"

            if self._record_evidence_idempotent(
                evidence_id=eid,
                project_id=pid,
                layer="CHANGE",
                subject_id=sha[:12] if sha else src,
                verification_status="IMPLEMENTED",
                evidence_type="SOURCE_CODE",
                source_path=src,
                commit_sha=sha,
                summary=summary,
                confidence="EXPLICIT" if reason != "UNKNOWN" else "INFERRED",
            ):
                updated += 1
        return {"status": "INDEXED", "project_id": pid, "updated": updated}

    def detect_stale_files(self, repo_root: Path, project_id: str | None = None) -> dict[str, Any]:
        """Detect files modified on disk whose SHA-256 differs from UniMemory `vfs_file_hashes`."""
        abs_root = repo_root.resolve()
        self._assert_project_root(abs_root)
        pid = self._resolve_project_id(project_id, abs_root.name)
        self.engine.vfs._ensure_hash_table(self.engine.conn)
        rows = self.engine.conn.execute(
            "SELECT rel_path, sha256 FROM vfs_file_hashes WHERE project = ?",
            (pid,),
        ).fetchall()
        stale, missing = [], []
        for rel, old_hash in rows:
            p = abs_root / rel
            if not p.is_file():
                missing.append(rel)
                continue
            cur_hash = hashlib.sha256(p.read_bytes()).hexdigest()
            if cur_hash != old_hash:
                stale.append(rel)
        return {"project_id": pid, "tracked_files": len(rows), "stale_files": stale, "missing_files": missing}

    def index_all(self, repo_root: Path, project_id: str | None = None) -> dict[str, Any]:
        """Run full idempotent UF-RAG-01 ingestion for a repository."""
        abs_root = repo_root.resolve()
        pid = self._resolve_project_id(project_id, abs_root.name)
        return {
            "project_id": pid,
            "unigov": self.ingest_unigov_readonly(abs_root, pid),
            "campaign": self.ingest_campaign_evidence(abs_root, pid),
            "wiring": self.ingest_wiring_graph(abs_root, pid),
            "changes": self.ingest_change_log(abs_root, pid),
            "stale_check": self.detect_stale_files(abs_root, pid),
        }

    def query_intelligence(
        self,
        query: str,
        *,
        project_scope: str | None = None,
        repo_root: Path | None = None,
        top_k: int = 8,
    ) -> dict[str, Any]:
        """Execute unified retrieval across UniMemory + evidence ledger + stale check."""
        intent = classify_query_intent(query)
        if self.project_scope is not None:
            if project_scope is not None and project_scope != self.project_scope:
                raise PermissionError(
                    f"Evidence RAG scope '{project_scope}' does not match bound project '{self.project_scope}'"
                )
            project_scope = self.project_scope
        elif self.db_path is None and project_scope is not None:
            raise PermissionError(
                "Project-scoped evidence query requires a registry-bound UniMemory engine"
            )
        if repo_root is not None:
            self._assert_project_root(repo_root.resolve())
        recall_res = self.engine.recall(query=query, project_scope=project_scope, top_k=top_k)

        tokens = [t.lower() for t in re.findall(r"[A-Za-z0-9_]+", query) if len(t) >= 3][:8]
        ev_rows = self.engine.conn.execute(
            "SELECT evidence_id, project_id, layer, subject_id, verification_status, evidence_type, source_path, summary, limitations, confidence "
            "FROM rag_evidence_ledger ORDER BY recorded_at DESC LIMIT 200"
        ).fetchall()

        matched_evidence = []
        for row in ev_rows:
            if project_scope and row[1] != project_scope:
                continue
            hay = f"{row[3]} {row[6]} {row[7]} {row[8]}".lower()
            score = sum(1 for tok in tokens if tok in hay)
            if score > 0:
                matched_evidence.append((score, row))
        matched_evidence.sort(key=lambda x: x[0], reverse=True)

        evidence_items = [
            {
                "evidence_id": r[0],
                "project_id": r[1],
                "layer": r[2],
                "subject_id": r[3],
                "status": r[4],
                "evidence_type": r[5],
                "source_path": r[6],
                "summary": r[7],
                "limitations": r[8],
                "confidence": r[9],
            }
            for _, r in matched_evidence[:top_k]
        ]

        candidates: list[dict[str, Any]] = []
        for sf in getattr(recall_res, "semantic_facts", [])[:top_k]:
            candidates.append({
                "tier": "semantic",
                "score": sf.confidence,
                "title": f"{sf.subject} {sf.predicate}",
                "snippet": str(getattr(sf, "object", getattr(sf, "target_object", "")))[:240],
                "source": "semantic_triplets",
            })
        for ep in getattr(recall_res, "episodic_lessons", [])[:top_k]:
            candidates.append({
                "tier": "episodic",
                "score": 1.0,
                "title": ep.goal,
                "snippet": ep.root_cause_lesson[:240],
                "source": "episodic_ledger",
            })
        for sym in getattr(recall_res, "codebase_symbols", [])[:top_k]:
            candidates.append({
                "tier": "vfs_symbol",
                "score": 1.0,
                "title": sym.symbol_name,
                "snippet": getattr(sym, "summary", "")[:240],
                "source": sym.file_path,
            })
        for pk in getattr(recall_res, "project_knowledge", [])[:top_k]:
            candidates.append({
                "tier": "project_knowledge",
                "score": getattr(pk, "confidence", 1.0),
                "title": getattr(pk, "topic", getattr(pk, "title", "")),
                "snippet": getattr(pk, "content", "")[:240],
                "source": getattr(pk, "source_path", "project_knowledge"),
            })
        candidates = candidates[:top_k]

        stale_info = self.detect_stale_files(repo_root, project_scope) if repo_root else {}
        statuses = sorted({e["status"] for e in evidence_items})
        limitations = [e["limitations"] for e in evidence_items if e["limitations"]]

        return {
            "query": query,
            "intent": intent,
            "project_scope": project_scope,
            "evidence_count": len(evidence_items),
            "memory_candidates_count": len(candidates),
            "verification_statuses": statuses or ["UNKNOWN"],
            "evidence": evidence_items,
            "memory_candidates": candidates,
            "limitations": limitations,
            "stale_check": stale_info,
        }

    def status_report(self) -> dict[str, Any]:
        """Return grounded status counts across UniMemory and rag_evidence_ledger."""
        counts = {}
        for tbl in ("project_knowledge", "codebase_symbols_vfs", "semantic_triplets", "episodic_ledger", "rag_evidence_ledger"):
            counts[tbl] = self.engine.conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        by_layer = self.engine.conn.execute(
            "SELECT layer, verification_status, COUNT(*) FROM rag_evidence_ledger GROUP BY layer, verification_status"
        ).fetchall()
        return {"counts": counts, "evidence_breakdown": [{"layer": r[0], "status": r[1], "count": r[2]} for r in by_layer]}
