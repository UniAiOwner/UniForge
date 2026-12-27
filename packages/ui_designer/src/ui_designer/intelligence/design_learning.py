"""E02 (Part 2) & WS-09: Offline Seed Library, Deduplication & Provenance-Gated UniMemory Sync."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Protocol, Tuple

from pydantic import BaseModel, Field

from ui_designer.core.intelligence_models import (
    DesignPatternCard,
    KnowledgePromotionDecision,
    PromotionResult,
    SourceProvenance,
    StagedRecord,
    SyncState,
    TrustTier,
)
from ui_designer.core.models import LayerId
from ui_designer.intelligence.pattern_sanitizer import (
    LayoutAestheticScore,
    SanitizedPatternPack,
)

_TRUST_RANK: Dict[TrustTier, int] = {
    TrustTier.T0_UNTRUSTED: 0,
    TrustTier.T1_QUARANTINED: 1,
    TrustTier.T2_CURATED: 2,
    TrustTier.T3_VERIFIED: 3,
}

_LOCKED_STYLE_KEYS: frozenset[str] = frozenset(
    {"style_pack_id", "brand_seed", "a11y_floor", "numeric_precision"}
)
_SAFE_AUTONOMOUS_KEYS: frozenset[str] = frozenset(
    {
        "density_hint",
        "layout_hint",
        "candidate_rank",
        "pattern_weight",
        "viewport_class",
        "composition_hint",
        "spacing_hint",
    }
)


class BetaBernoulliPosterior(BaseModel):
    """Bayesian Beta-Bernoulli posterior (alpha, beta) per (pattern_id, target, viewport_class)."""

    pattern_id: str
    target: str
    viewport_class: str
    alpha: float = Field(default=1.0, ge=0.0)
    beta: float = Field(default=1.0, ge=0.0)
    updates: int = Field(default=0, ge=0)
    score_vector: Optional[LayoutAestheticScore] = None
    last_proof_hash: Optional[str] = None
    updated_at: Optional[str] = None

    @property
    def posterior_mean(self) -> float:
        denom = self.alpha + self.beta
        return self.alpha / denom if denom > 0.0 else 0.5


class ProofUpdateResult(BaseModel):
    """Outcome of attempting to update a posterior from `.unigov/ui_qa_proof.json`."""

    accepted: bool
    reason: str
    verdict: Optional[str] = None
    posterior: Optional[BetaBernoulliPosterior] = None


def compute_proof_hash(payload: Mapping[str, Any]) -> str:
    """Compute canonical SHA-256 hash of a QA proof payload excluding `proof_hash`."""
    canonical = {k: v for k, v in payload.items() if k != "proof_hash"}
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def guard_autonomous_tuning(proposed_updates: Mapping[str, Any]) -> Dict[str, Any]:
    """Enforce `_SAFE_AUTONOMOUS_KEYS` immutability guard against locked style fields."""
    for key in proposed_updates:
        if key in _LOCKED_STYLE_KEYS:
            raise PermissionError(
                f"Immutable locked style field '{key}' in .unigov/ui_style_lock.json cannot be mutated by self-learning."
            )
        if key not in _SAFE_AUTONOMOUS_KEYS:
            raise PermissionError(
                f"Key '{key}' is outside _SAFE_AUTONOMOUS_KEYS and cannot be mutated by self-learning."
            )
    return dict(proposed_updates)


def _verify_qa_proof(
    proof: Mapping[str, Any],
    *,
    expected_proof_hash: Optional[str] = None,
    expected_style_lock_hash: Optional[str] = None,
) -> Tuple[bool, str, Optional[str]]:
    """Validate that a QA proof is non-stale, hash-consistent, and Gate 1-4 verified."""
    raw_status = str(proof.get("status", "")).strip().upper()
    raw_verdict = str(proof.get("verdict") or proof.get("status") or "").strip().upper()

    if raw_status == "STALE" or raw_verdict == "STALE":
        return False, "Rejected STALE ui_qa_proof.json record.", None

    if raw_verdict not in {"PASS", "BLOCKED"}:
        return False, f"Rejected unverified QA verdict '{raw_verdict}'.", None

    computed_hash = compute_proof_hash(proof)
    embedded_hash = proof.get("proof_hash")
    if embedded_hash is not None and str(embedded_hash) != computed_hash:
        return False, "Rejected ui_qa_proof.json due to proof_hash mismatch.", None

    if expected_proof_hash is not None:
        effective_hash = str(embedded_hash) if embedded_hash is not None else computed_hash
        if effective_hash != expected_proof_hash:
            return False, "Rejected ui_qa_proof.json due to expected_proof_hash mismatch.", None

    if expected_style_lock_hash is not None:
        lock_hash = proof.get("style_lock_hash")
        if not lock_hash or str(lock_hash) != expected_style_lock_hash:
            return False, "Rejected ui_qa_proof.json due to style_lock_hash mismatch.", None

    gates = proof.get("gates")
    if not isinstance(gates, Mapping) or not gates:
        return False, "Rejected ui_qa_proof.json: missing Gate 1-4 verification records.", None

    gate_values: List[str] = []
    for idx in (1, 2, 3, 4):
        val = gates.get(f"gate{idx}")
        if val is None:
            val = gates.get(f"gate_{idx}")
        if val is None or not str(val).strip():
            return False, f"Rejected ui_qa_proof.json: missing gate{idx} verification status.", None
        gate_values.append(str(val).strip().upper())

    if raw_verdict == "PASS" and any(v != "PASS" for v in gate_values):
        return False, "Rejected PASS verdict: all Gates 1-4 must be PASS.", None

    if raw_verdict == "BLOCKED" and not any(v in {"BLOCKED", "FAIL"} for v in gate_values):
        return False, "Rejected BLOCKED verdict: at least one of Gates 1-4 must be BLOCKED or FAIL.", None

    return True, "Verified Gate 1-4 QA proof.", raw_verdict


class DesignKnowledgeSink(Protocol):
    """Narrow injectable persistence/sync boundary for UniMemory (full adapter in P6)."""

    def stage_pattern(self, pattern: DesignPatternCard) -> StagedRecord:
        ...

    def promote_pattern(
        self,
        record_id: str,
        approval: KnowledgePromotionDecision,
    ) -> PromotionResult:
        ...


class InMemoryKnowledgeSink:
    """Deterministic, idempotent, approval-gated knowledge sink for P3 & offline tests."""

    def __init__(self, fail_on_promote: bool = False) -> None:
        self._records: Dict[str, StagedRecord] = {}
        self._by_dedup: Dict[str, str] = {}
        self._fail_on_promote = fail_on_promote

    def stage_pattern(self, pattern: DesignPatternCard) -> StagedRecord:
        if _TRUST_RANK[pattern.trust_tier] < _TRUST_RANK[TrustTier.T2_CURATED]:
            raise PermissionError(
                f"Cannot stage pattern '{pattern.pattern_id}' with trust tier {pattern.trust_tier.value}"
            )
        if not pattern.source_provenance.source_hash:
            raise ValueError("Cannot stage pattern without valid source_hash provenance")

        if pattern.deduplication_key in self._by_dedup:
            existing_id = self._by_dedup[pattern.deduplication_key]
            return self._records[existing_id]

        rec_id = f"stg-{pattern.deduplication_key[:12]}"
        rec = StagedRecord(
            record_id=rec_id,
            pattern_id=pattern.pattern_id,
            pattern_version=pattern.pattern_version,
            deduplication_key=pattern.deduplication_key,
            trust_tier=pattern.trust_tier,
            sync_state=SyncState.PENDING_APPROVAL,
        )
        self._records[rec_id] = rec
        self._by_dedup[pattern.deduplication_key] = rec_id
        return rec

    def promote_pattern(
        self,
        record_id: str,
        approval: KnowledgePromotionDecision,
    ) -> PromotionResult:
        if record_id not in self._records:
            return PromotionResult(
                record_id=record_id,
                sync_state=SyncState.REJECTED,
                promoted=False,
                reason=f"Unknown staged record_id '{record_id}'",
            )
        rec = self._records[record_id]
        if rec.sync_state == SyncState.SYNCED:
            return PromotionResult(
                record_id=record_id,
                sync_state=SyncState.SYNCED,
                promoted=True,
                reason="Idempotent: record already synced.",
            )
        if not approval.approved:
            rec.sync_state = SyncState.REJECTED
            return PromotionResult(
                record_id=record_id,
                sync_state=SyncState.REJECTED,
                promoted=False,
                reason=f"Rejected by {approval.reviewer}: {approval.reason}",
            )
        if self._fail_on_promote:
            rec.sync_state = SyncState.SYNC_FAILED
            return PromotionResult(
                record_id=record_id,
                sync_state=SyncState.SYNC_FAILED,
                promoted=False,
                reason="Downstream knowledge sink unavailable; local pattern store preserved.",
            )
        rec.sync_state = SyncState.SYNCED
        return PromotionResult(
            record_id=record_id,
            sync_state=SyncState.SYNCED,
            promoted=True,
            reason=f"Approved by {approval.reviewer} and synced with provenance.",
        )


def build_offline_seed_patterns() -> List[DesignPatternCard]:
    """Return deterministic built-in P3 seed patterns (zero network calls, no fabricated URLs)."""
    seed_ts = "2026-01-01T00:00:00+00:00"
    specs = [
        (
            "seed-m3-expressive",
            "Material 3 Expressive Baseline",
            "surface_and_motion",
            "Superellipse G2 squircle geometry, harmonic spring motion, 48dp targets, semantic contrast >= 4.5:1.",
            ["RETAIL_POS", "PHARMACY", "FINTECH", "WORKSPACE", "GENERAL"],
            [LayerId.L02, LayerId.L04, LayerId.L09, LayerId.L10, LayerId.L13],
            "internal://seed/m3_expressive",
        ),
        (
            "seed-liquid-glass",
            "Liquid Glass / NeuGlass Surface Guard",
            "adaptive_surfaces",
            "Translucent elevation surfaces with mandatory opaque text scrims to preserve >= 4.5:1 contrast.",
            ["WORKSPACE", "RETAIL_POS", "GENERAL"],
            [LayerId.L02, LayerId.L10, LayerId.L13],
            "internal://seed/liquid_glass",
        ),
        (
            "seed-tactile-pos-erp",
            "Tactile Shop POS & Tabular Ledger",
            "domain_ergonomics",
            "Thumb-zone 48dp+ primary actions, tabular numerals (tnum) on currency, offline-first queue banner.",
            ["RETAIL_POS", "PHARMACY", "FINTECH"],
            [LayerId.L03, LayerId.L05, LayerId.L08, LayerId.L09],
            "internal://seed/tactile_pos_erp",
        ),
    ]
    cards: List[DesignPatternCard] = []
    for pid, title, cat, principle, domains, layers, url in specs:
        src_hash = hashlib.sha256(f"{pid}:{principle}".encode("utf-8")).hexdigest()[:16]
        cards.append(
            DesignPatternCard(
                pattern_id=pid,
                pattern_version="1.0.0",
                title=title,
                category=cat,
                description=principle,
                design_principle=principle,
                applicable_domains=domains,
                applicable_layers=layers,
                source_provenance=SourceProvenance(
                    source_id=pid,
                    source_type="offline_seed",
                    source_hash=src_hash,
                    retrieved_at=seed_ts,
                    extraction_method="internal_seed_library",
                    license="INTERNAL_SEED",
                ),
                source_url=url,
                license="INTERNAL_SEED",
                trust_tier=TrustTier.T2_CURATED,
                evidence=["Verified deterministic baseline rule from internal UniForge seed library."],
                confidence=0.9,
                created_at=seed_ts,
                updated_at=seed_ts,
                deduplication_key=src_hash,
            )
        )
    return cards


class DesignLearningEngine:
    """Manages local pattern storage, deduplication, trust-filtered retrieval, and sync."""

    def __init__(
        self,
        store_path: Optional[Path] = None,
        sink: Optional[DesignKnowledgeSink] = None,
    ) -> None:
        self.store_path = Path(store_path) if store_path is not None else None
        self.sink = sink if sink is not None else InMemoryKnowledgeSink()
        self._patterns: Dict[str, DesignPatternCard] = {}
        self._posteriors: Dict[Tuple[str, str, str], BetaBernoulliPosterior] = {}
        self._autonomous_hints: Dict[str, Any] = {}

    def ingest_sanitized_pattern(
        self,
        pack: SanitizedPatternPack,
        *,
        target: str = "android",
        viewport_class: str = "mobile_compact",
    ) -> BetaBernoulliPosterior:
        """Bind a verified PatternSanitizer 6-D aesthetic vector to a Bayesian posterior key."""
        if not pack.sanitization_verified or pack.trust_tier == "T1_QUARANTINED":
            raise ValueError(
                f"Cannot ingest unverified or quarantined pattern '{pack.pattern_id}': {pack.leak_findings}"
            )
        key = (pack.pattern_id, target, viewport_class)
        posterior = self._posteriors.get(key)
        if posterior is None:
            posterior = BetaBernoulliPosterior(
                pattern_id=pack.pattern_id,
                target=target,
                viewport_class=viewport_class,
                score_vector=pack.score_vector,
                updated_at=datetime.now(timezone.utc).isoformat(),
            )
        else:
            posterior = posterior.model_copy(
                update={
                    "score_vector": pack.score_vector,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
            )
        self._posteriors[key] = posterior
        return posterior

    def get_posterior(
        self,
        pattern_id: str,
        target: str,
        viewport_class: str,
    ) -> BetaBernoulliPosterior:
        """Return the current Beta-Bernoulli posterior (or uniform Beta(1, 1) prior)."""
        key = (pattern_id, target, viewport_class)
        existing = self._posteriors.get(key)
        if existing is not None:
            return existing
        return BetaBernoulliPosterior(
            pattern_id=pattern_id,
            target=target,
            viewport_class=viewport_class,
        )

    def list_posteriors(
        self,
        *,
        target: Optional[str] = None,
        viewport_class: Optional[str] = None,
    ) -> List[BetaBernoulliPosterior]:
        """List stored posteriors optionally filtered by target and viewport_class."""
        items: List[BetaBernoulliPosterior] = []
        for (pid, tgt, vp), post in sorted(self._posteriors.items()):
            if target is not None and tgt != target:
                continue
            if viewport_class is not None and vp != viewport_class:
                continue
            items.append(post)
        return items

    def record_qa_outcome(
        self,
        *,
        pattern_id: str,
        target: str,
        viewport_class: str,
        proof_path: Optional[Path] = None,
        proof_data: Optional[Mapping[str, Any]] = None,
        expected_proof_hash: Optional[str] = None,
        expected_style_lock_hash: Optional[str] = None,
        score_vector: Optional[LayoutAestheticScore] = None,
    ) -> ProofUpdateResult:
        """Update (alpha, beta) strictly from verified Gate 1-4 `.unigov/ui_qa_proof.json`."""
        loaded_proof: Optional[Mapping[str, Any]] = proof_data
        if loaded_proof is None and proof_path is not None:
            p = Path(proof_path)
            if not p.is_file():
                return ProofUpdateResult(
                    accepted=False,
                    reason=f"Missing ui_qa_proof.json at '{p}'.",
                )
            try:
                loaded_proof = json.loads(p.read_text(encoding="utf-8"))
            except ValueError as exc:
                return ProofUpdateResult(
                    accepted=False,
                    reason=f"Malformed ui_qa_proof.json: {exc}",
                )

        if not isinstance(loaded_proof, Mapping):
            return ProofUpdateResult(
                accepted=False,
                reason="No ui_qa_proof.json payload provided.",
            )

        ok, reason, verdict = _verify_qa_proof(
            loaded_proof,
            expected_proof_hash=expected_proof_hash,
            expected_style_lock_hash=expected_style_lock_hash,
        )
        if not ok or verdict is None:
            return ProofUpdateResult(accepted=False, reason=reason, verdict=verdict)

        key = (pattern_id, target, viewport_class)
        current = self.get_posterior(pattern_id, target, viewport_class)
        new_alpha = current.alpha + (1.0 if verdict == "PASS" else 0.0)
        new_beta = current.beta + (1.0 if verdict == "BLOCKED" else 0.0)
        updated = current.model_copy(
            update={
                "alpha": new_alpha,
                "beta": new_beta,
                "updates": current.updates + 1,
                "score_vector": score_vector or current.score_vector,
                "last_proof_hash": compute_proof_hash(loaded_proof),
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        self._posteriors[key] = updated
        return ProofUpdateResult(
            accepted=True,
            reason=reason,
            verdict=verdict,
            posterior=updated,
        )

    def apply_autonomous_hints(
        self,
        proposed_updates: Mapping[str, Any],
        *,
        style_lock_path: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """Apply only `_SAFE_AUTONOMOUS_KEYS`; fail closed on any locked style field."""
        validated = guard_autonomous_tuning(proposed_updates)
        if style_lock_path is not None and Path(style_lock_path).is_file():
            # Read-only verification: locked fields remain untouched on disk
            raw_lock = json.loads(Path(style_lock_path).read_text(encoding="utf-8"))
            for locked_key in _LOCKED_STYLE_KEYS:
                if locked_key in validated:
                    raise PermissionError(f"Cannot mutate locked field '{locked_key}' in {style_lock_path}")
            _ = raw_lock  # explicit read-only check
        self._autonomous_hints.update(validated)
        return dict(self._autonomous_hints)

    def seed_offline_baselines(self) -> int:
        """Load built-in offline seed patterns without overwriting newer revisions."""
        added = 0
        for card in build_offline_seed_patterns():
            if card.deduplication_key not in self._patterns:
                self._patterns[card.deduplication_key] = card
                added += 1
        return added

    def add_pattern(self, card: DesignPatternCard) -> tuple[DesignPatternCard, bool]:
        """Add pattern with deterministic deduplication; returns (card, inserted_new)."""
        existing = self._patterns.get(card.deduplication_key)
        if existing is not None:
            return existing, False
        self._patterns[card.deduplication_key] = card
        return card, True

    def query(
        self,
        text: str = "",
        *,
        domain: Optional[str] = None,
        layer: Optional[LayerId] = None,
        min_trust_tier: TrustTier = TrustTier.T2_CURATED,
        category: Optional[str] = None,
        limit: int = 20,
    ) -> List[DesignPatternCard]:
        """Search patterns while excluding untrusted/quarantined patterns by default."""
        min_rank = _TRUST_RANK[min_trust_tier]
        q = text.strip().lower()
        results: List[DesignPatternCard] = []
        for card in sorted(self._patterns.values(), key=lambda c: c.pattern_id):
            if _TRUST_RANK[card.trust_tier] < min_rank:
                continue
            if domain and domain.upper() not in card.applicable_domains and "GENERAL" not in card.applicable_domains:
                continue
            if layer and layer not in card.applicable_layers:
                continue
            if category and card.category != category:
                continue
            if q and q not in card.title.lower() and q not in card.description.lower() and q not in card.design_principle.lower():
                continue
            results.append(card)
            if len(results) >= limit:
                break
        return results

    def stage_for_sync(self, card: DesignPatternCard) -> StagedRecord:
        """Stage a curated/verified pattern into the injected KnowledgeSink."""
        return self.sink.stage_pattern(card)

    def promote_staged(
        self,
        record_id: str,
        approval: KnowledgePromotionDecision,
    ) -> PromotionResult:
        """Promote a staged pattern only with an explicit governance approval decision."""
        return self.sink.promote_pattern(record_id, approval)

    def save(self) -> Optional[Path]:
        """Persist local pattern store deterministically when `store_path` is configured."""
        if self.store_path is None:
            return None
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        payload = [
            card.model_dump(mode="json")
            for card in sorted(self._patterns.values(), key=lambda c: c.pattern_id)
        ]
        self.store_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return self.store_path

    def load(self) -> int:
        """Load persisted patterns from `store_path` if present."""
        if self.store_path is None or not self.store_path.is_file():
            return 0
        raw = json.loads(self.store_path.read_text(encoding="utf-8"))
        count = 0
        for item in raw:
            card = DesignPatternCard.model_validate(item)
            self._patterns[card.deduplication_key] = card
            count += 1
        return count


def make_approval_decision(approved: bool, reviewer: str, reason: str) -> KnowledgePromotionDecision:
    """Helper to construct a timestamped KnowledgePromotionDecision."""
    return KnowledgePromotionDecision(
        approved=approved,
        reviewer=reviewer,
        reason=reason,
        decided_at=datetime.now(timezone.utc).isoformat(),
    )
