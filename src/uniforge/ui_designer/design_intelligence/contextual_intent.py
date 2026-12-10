"""UOD-02: Contextual Intent-to-Action Engine extending OriginIslandSpec."""

from __future__ import annotations

from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictFloat,
    StrictInt,
    StrictStr,
)

from uniforge.ui_designer.design_intelligence.originos7_interactions import (
    OriginIslandSpec,
)

TriggerSource = Literal["barcode_scan", "clipboard", "connectivity", "sync_queue", "alert", "unknown"]

_CONFIDENCE_THRESHOLD = 0.65


class ContextualTrigger(BaseModel):
    """Sanitized trigger event; raw clipboard/scan PII is never stored in telemetry."""

    model_config = ConfigDict(extra="forbid")

    event_id: StrictStr = Field(min_length=1)
    source: TriggerSource
    signal_type: StrictStr = Field(min_length=1)
    confidence_hint: StrictFloat = Field(default=0.0, ge=0.0, le=1.0)
    timestamp_ms: StrictInt = Field(ge=0)


class IntentClassification(BaseModel):
    """Deterministic classification output for a contextual trigger."""

    model_config = ConfigDict(extra="forbid")

    intent_id: StrictStr
    confidence: StrictFloat = Field(ge=0.0, le=1.0)
    rationale: StrictStr
    is_actionable: StrictBool


class ContextualActionRecommendation(BaseModel):
    """User-controlled recommendation bound to OriginIslandSpec."""

    model_config = ConfigDict(extra="forbid")

    event_id: StrictStr
    intent_id: StrictStr
    action_id: StrictStr
    label: StrictStr
    confidence: StrictFloat = Field(ge=0.0, le=1.0)
    island: OriginIslandSpec
    requires_user_action: StrictBool = True
    auto_executed: StrictBool = False
    telemetry_summary: StrictStr


_INTENT_RULES: dict[tuple[str, str], tuple[str, str, str, float]] = {
    ("barcode_scan", "gs1_datamatrix"): ("SCAN_LOOKUP", "act_open_scan_item", "Open Scanned Item", 0.92),
    ("barcode_scan", "imei_15"): ("IMEI_ATTACH", "act_attach_imei", "Attach IMEI to Bill", 0.90),
    ("clipboard", "gstin_format"): ("GSTIN_FILL", "act_fill_gstin", "Fill GSTIN Field", 0.84),
    ("clipboard", "phone_10d"): ("CUSTOMER_LOOKUP", "act_lookup_customer", "Find Customer", 0.78),
    ("connectivity", "printer_disconnected"): ("PRINTER_RECONNECT", "act_reconnect_printer", "Reconnect Printer", 0.95),
    ("sync_queue", "pending_records"): ("SYNC_PENDING", "act_trigger_sync", "Sync Pending Records", 0.88),
}


class ContextualIntentEngine:
    """Deterministic, fail-closed Event -> Intent -> OriginIsland Recommendation engine."""

    def __init__(self, confidence_threshold: float = _CONFIDENCE_THRESHOLD) -> None:
        self._threshold = confidence_threshold
        self._processed_events: set[str] = set()

    def classify(self, trigger: ContextualTrigger) -> IntentClassification:
        """Classify a trigger deterministically; fail closed below threshold or unknown."""
        rule = _INTENT_RULES.get((trigger.source, trigger.signal_type))
        if rule is None:
            return IntentClassification(
                intent_id="NO_RECOMMENDATION",
                confidence=0.0,
                rationale="Unknown or unsupported contextual signal; failing closed.",
                is_actionable=False,
            )
        intent_id, _, _, base_conf = rule
        effective_conf = min(base_conf, trigger.confidence_hint) if trigger.confidence_hint > 0.0 else base_conf
        if effective_conf < self._threshold:
            return IntentClassification(
                intent_id="NO_RECOMMENDATION",
                confidence=round(effective_conf, 3),
                rationale=f"Confidence {effective_conf:.2f} below threshold {self._threshold:.2f}.",
                is_actionable=False,
            )
        return IntentClassification(
            intent_id=intent_id,
            confidence=round(effective_conf, 3),
            rationale=f"Matched {trigger.source}:{trigger.signal_type}.",
            is_actionable=True,
        )

    def recommend(
        self,
        trigger: ContextualTrigger,
        island: OriginIslandSpec | None = None,
    ) -> ContextualActionRecommendation:
        """Produce a user-controlled recommendation without auto-executing or storing raw PII."""
        base_island = island or OriginIslandSpec()
        if trigger.event_id in self._processed_events:
            return ContextualActionRecommendation(
                event_id=trigger.event_id,
                intent_id="NO_RECOMMENDATION",
                action_id="none",
                label="Duplicate event ignored",
                confidence=0.0,
                island=base_island,
                requires_user_action=True,
                auto_executed=False,
                telemetry_summary=f"source={trigger.source};status=duplicate_rejected",
            )
        self._processed_events.add(trigger.event_id)

        classification = self.classify(trigger)
        if not classification.is_actionable:
            return ContextualActionRecommendation(
                event_id=trigger.event_id,
                intent_id="NO_RECOMMENDATION",
                action_id="none",
                label="No Action",
                confidence=classification.confidence,
                island=base_island,
                requires_user_action=True,
                auto_executed=False,
                telemetry_summary=f"source={trigger.source};status=no_recommendation",
            )

        _, action_id, label, _ = _INTENT_RULES[(trigger.source, trigger.signal_type)]
        next_island = base_island.transition("ACTION_REQUIRED") if base_island.current_state in {"COMPACT", "EXPANDED"} else base_island
        return ContextualActionRecommendation(
            event_id=trigger.event_id,
            intent_id=classification.intent_id,
            action_id=action_id,
            label=label,
            confidence=classification.confidence,
            island=next_island,
            requires_user_action=True,
            auto_executed=False,
            telemetry_summary=f"source={trigger.source};intent={classification.intent_id};pii_redacted=true",
        )

    def rank_recommendations(self, triggers: list[ContextualTrigger]) -> list[ContextualActionRecommendation]:
        """Rank actionable recommendations deterministically by (-confidence, action_id)."""
        recs = [self.recommend(t) for t in triggers]
        actionable = [r for r in recs if r.intent_id != "NO_RECOMMENDATION"]
        return sorted(actionable, key=lambda r: (-r.confidence, r.action_id))
