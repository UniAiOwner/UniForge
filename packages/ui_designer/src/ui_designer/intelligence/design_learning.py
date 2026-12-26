"""E02 (Part 2) & WS-09: Offline Seed Library, Deduplication & Provenance-Gated UniMemory Sync."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Protocol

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

_TRUST_RANK: Dict[TrustTier, int] = {
    TrustTier.T0_UNTRUSTED: 0,
    TrustTier.T1_QUARANTINED: 1,
    TrustTier.T2_CURATED: 2,
    TrustTier.T3_VERIFIED: 3,
}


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
