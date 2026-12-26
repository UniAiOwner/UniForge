"""Structured Advisory Decision Records & Deliberation Engine (`councils.decision_record`).

Preserves alternatives, trade-offs, dissent, evidence citations, and enforces
the `advisory_only=True` invariant so councils advise without executing or
bypassing governance authorization.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Literal, Optional, Sequence
import uuid
from pydantic import BaseModel, ConfigDict, Field, field_validator


class AlternativeOption(BaseModel):
    """A candidate architectural or implementation option considered during deliberation."""

    option_id: str
    title: str
    summary: str
    pros: List[str] = Field(default_factory=list)
    cons: List[str] = Field(default_factory=list)
    estimated_risk: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "MEDIUM"
    rejected_reason: Optional[str] = None


class TradeOffItem(BaseModel):
    """Explicit trade-off surfaced between competing engineering dimensions."""

    dimension: str
    chosen_stance: str
    sacrificed_aspect: str
    rationale: str


class EvidenceCitation(BaseModel):
    """Traceable citation linking a council claim to empirical evidence."""

    evidence_id: str
    source: str
    claim: str
    revision_id: Optional[str] = None


class DissentNote(BaseModel):
    """Preserved minority or objecting stance from a council member."""

    council_member: str
    position: str
    rationale: str
    severity: Literal["MINOR", "MAJOR", "BLOCKING"] = "MINOR"
    evidence_citations: List[str] = Field(default_factory=list)


class DecisionRecord(BaseModel):
    """Immutable, strictly advisory deliberation record."""

    model_config = ConfigDict(frozen=True)

    decision_id: str
    topic: str
    task_id: str
    recommended_option_id: str
    recommendation_summary: str
    alternatives: List[AlternativeOption] = Field(default_factory=list)
    trade_offs: List[TradeOffItem] = Field(default_factory=list)
    dissent: List[DissentNote] = Field(default_factory=list)
    evidence_citations: List[EvidenceCitation] = Field(default_factory=list)
    advisory_only: Literal[True] = True
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @field_validator("advisory_only")
    @classmethod
    def _enforce_advisory_only(cls, value: bool) -> Literal[True]:
        if value is not True:
            raise ValueError("DecisionRecord invariant violated: advisory_only must be True.")
        return True

    @property
    def has_dissent(self) -> bool:
        return len(self.dissent) > 0

    @property
    def blocking_dissents(self) -> List[DissentNote]:
        return [d for d in self.dissent if d.severity == "BLOCKING"]


class CouncilProposal(BaseModel):
    """Input submission from a single council member or specialist."""

    council_member: str
    option: AlternativeOption
    supports_option: bool = True
    score: float = Field(default=0.5, ge=0.0, le=1.0)
    trade_offs: List[TradeOffItem] = Field(default_factory=list)
    dissent_rationale: Optional[str] = None
    dissent_severity: Literal["MINOR", "MAJOR", "BLOCKING"] = "MINOR"
    evidence_citations: List[EvidenceCitation] = Field(default_factory=list)


class DeliberationEngine:
    """Synthesizes council proposals into a strictly advisory DecisionRecord."""

    def deliberate(
        self,
        *,
        topic: str,
        task_id: str,
        proposals: Sequence[CouncilProposal],
        decision_id: Optional[str] = None,
    ) -> DecisionRecord:
        clean_topic = topic.strip()
        clean_task_id = task_id.strip()
        if not clean_topic:
            raise ValueError("topic must be non-empty.")
        if not clean_task_id:
            raise ValueError("task_id must be non-empty.")
        if not proposals:
            raise ValueError("proposals must contain at least one CouncilProposal.")

        supporting = [p for p in proposals if p.supports_option]
        if not supporting:
            raise ValueError("At least one supporting proposal is required to form a recommendation.")

        # Deterministic selection: highest score, tie-broken by option_id
        winner = max(supporting, key=lambda p: (p.score, p.option.option_id))
        winner_id = winner.option.option_id

        alternatives_by_id: Dict[str, AlternativeOption] = {}
        for proposal in proposals:
            opt = proposal.option
            if opt.option_id not in alternatives_by_id:
                if opt.option_id != winner_id and opt.rejected_reason is None:
                    opt = opt.model_copy(
                        update={
                            "rejected_reason": (
                                f"Not selected (score={proposal.score:.2f} vs "
                                f"recommended '{winner_id}' score={winner.score:.2f})."
                            )
                        }
                    )
                alternatives_by_id[opt.option_id] = opt

        trade_offs: List[TradeOffItem] = []
        seen_trade_offs = set()
        citations: List[EvidenceCitation] = []
        seen_citation_ids = set()
        dissent_notes: List[DissentNote] = []

        for proposal in proposals:
            for item in proposal.trade_offs:
                key = (item.dimension, item.chosen_stance, item.sacrificed_aspect)
                if key not in seen_trade_offs:
                    seen_trade_offs.add(key)
                    trade_offs.append(item)

            for cite in proposal.evidence_citations:
                if cite.evidence_id not in seen_citation_ids:
                    seen_citation_ids.add(cite.evidence_id)
                    citations.append(cite)

            is_dissenting = (
                not proposal.supports_option
                or proposal.dissent_rationale is not None
                or proposal.option.option_id != winner_id
            )
            if is_dissenting:
                rationale = (
                    proposal.dissent_rationale
                    or f"Preferred option '{proposal.option.option_id}': {proposal.option.summary}"
                )
                dissent_notes.append(
                    DissentNote(
                        council_member=proposal.council_member,
                        position=proposal.option.title,
                        rationale=rationale,
                        severity=proposal.dissent_severity,
                        evidence_citations=[c.evidence_id for c in proposal.evidence_citations],
                    )
                )

        return DecisionRecord(
            decision_id=(decision_id or f"dec-{uuid.uuid4().hex[:12]}"),
            topic=clean_topic,
            task_id=clean_task_id,
            recommended_option_id=winner_id,
            recommendation_summary=winner.option.summary,
            alternatives=list(alternatives_by_id.values()),
            trade_offs=trade_offs,
            dissent=dissent_notes,
            evidence_citations=citations,
            advisory_only=True,
        )
