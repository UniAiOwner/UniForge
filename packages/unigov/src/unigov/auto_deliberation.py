"""
UniGov 2.0 Organ 4: Autonomous Deliberative Reflex & Red Team Auto-Trigger.
Computes risk and blast-radius scores for proposed code changes, automatically
summoning the Devil's Advocate and Red Team Councils whenever risk crosses thresholds.
"""

from enum import Enum
from pathlib import Path
from typing import Dict, List, Set, Optional, Tuple, Any
from pydantic import BaseModel, Field


class RiskLevel(str, Enum):
    EXTREME = "EXTREME"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class DomainRiskCategory(str, Enum):
    FINANCIAL_LEDGER = "FINANCIAL_LEDGER"
    AUTH_SECURITY = "AUTH_SECURITY"
    DATABASE_MIGRATION = "DATABASE_MIGRATION"
    PAYMENT_GATEWAY = "PAYMENT_GATEWAY"
    CORE_SAFETY_INVARIANT = "CORE_SAFETY_INVARIANT"
    UI_SURFACE = "UI_SURFACE"
    STANDARD = "STANDARD"


class AdversarialCritique(BaseModel):
    council_name: str
    attack_vector: str
    failure_scenario: str
    countermeasure: str
    blocking: bool = True


class DeliberationDecision(BaseModel):
    file_path: str
    risk_score: int  # 0 to 100
    risk_level: RiskLevel
    detected_categories: List[DomainRiskCategory] = Field(default_factory=list)
    auto_triggered_councils: List[str] = Field(default_factory=list)
    adversarial_critiques: List[AdversarialCritique] = Field(default_factory=list)
    ratified: bool = True
    summary: str


class AutoDeliberationOrchestrator:
    """
    Evaluates proposed changes and autonomously triggers Red Team / Devil's Advocate deliberation.
    """

    CRITICAL_KEYWORDS = {
        DomainRiskCategory.FINANCIAL_LEDGER: ["ledger", "transaction", "invoice", "payment", "paise", "gst", "tax"],
        DomainRiskCategory.AUTH_SECURITY: ["token", "password", "crypto", "aes", "secret", "bearer", "auth"],
        DomainRiskCategory.DATABASE_MIGRATION: ["migration", "alter table", "drop table", "foreign key", "schema"],
        DomainRiskCategory.CORE_SAFETY_INVARIANT: ["z3", "prover", "invariant", "gatekeeper", "anti_rogue"],
    }

    def evaluate_change_risk(
        self,
        file_path: str,
        diff_text: str,
        affected_file_count: int = 1,
    ) -> DeliberationDecision:
        """Calculates risk score and autonomously decides whether to trigger Red Team & Devil's Advocate."""
        detected_categories: List[DomainRiskCategory] = []
        lower_path = file_path.lower()
        lower_diff = diff_text.lower()

        for category, keywords in self.CRITICAL_KEYWORDS.items():
            if any(kw in lower_path or kw in lower_diff for kw in keywords):
                detected_categories.append(category)

        if not detected_categories:
            detected_categories.append(DomainRiskCategory.STANDARD)

        # Compute risk score (0 - 100)
        score = 10
        if DomainRiskCategory.FINANCIAL_LEDGER in detected_categories:
            score += 35
        if DomainRiskCategory.AUTH_SECURITY in detected_categories:
            score += 35
        if DomainRiskCategory.CORE_SAFETY_INVARIANT in detected_categories:
            score += 40
        if DomainRiskCategory.DATABASE_MIGRATION in detected_categories:
            score += 30

        # Factor in blast radius
        score += min(affected_file_count * 5, 25)
        score = min(score, 100)

        risk_level = RiskLevel.LOW
        if score >= 75:
            risk_level = RiskLevel.EXTREME
        elif score >= 50:
            risk_level = RiskLevel.HIGH
        elif score >= 30:
            risk_level = RiskLevel.MEDIUM

        # Determine auto-triggered councils
        auto_councils = []
        critiques: List[AdversarialCritique] = []
        ratified = True

        # Autonomous trigger gate: Score >= 50 automatically invokes Devil's Advocate & Red Team!
        if score >= 50:
            auto_councils.append("Devil's Advocate Council")
            auto_councils.append("Red Team Adversarial Council")

            # Check financial edge cases
            if DomainRiskCategory.FINANCIAL_LEDGER in detected_categories:
                if "float" in lower_diff or "double" in lower_diff:
                    critiques.append(AdversarialCritique(
                        council_name="Devil's Advocate Council",
                        attack_vector="Floating-Point Imprecision in Financial Calculations",
                        failure_scenario="Using floating point for currency arithmetic creates cumulative fractional paise drift and statutory invoice mismatch.",
                        countermeasure="Enforce integer paise math (Law ACC-001) verified by Z3 SMT prover.",
                        blocking=True,
                    ))
                    ratified = False

            # Check race conditions
            if DomainRiskCategory.DATABASE_MIGRATION in detected_categories:
                critiques.append(AdversarialCritique(
                    council_name="Red Team Adversarial Council",
                    attack_vector="Concurrent SQLite Database Lock Contention",
                    failure_scenario="Unbounded table alter during offline sync can lock SQLite WAL writer for >5 seconds, freezing POS checkout.",
                    countermeasure="Use non-blocking batch migrations with explicit busy_timeout.",
                    blocking=False,
                ))

        summary = (
            f"Evaluated '{file_path}' (Risk Score: {score}/100, Level: {risk_level.value}). "
            f"Auto-triggered: {', '.join(auto_councils) if auto_councils else 'None (Standard Risk)'}."
        )

        return DeliberationDecision(
            file_path=file_path,
            risk_score=score,
            risk_level=risk_level,
            detected_categories=detected_categories,
            auto_triggered_councils=auto_councils,
            adversarial_critiques=critiques,
            ratified=ratified,
            summary=summary,
        )
