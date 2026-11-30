"""UniForge SpecArchitect: Principal Product & Systems Document Designer Persona.

Enforces zero-guesswork engineering specifications:
- Rejects shallow 1-page summaries and TBD/placeholder stubs.
- Requires concrete contracts (schemas, state machines, tokens, wireframes, or test inputs).
- Requires failure-mode / edge-case matrices and verifiable acceptance criteria.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


PLACEHOLDER_RE = re.compile(r"\b(?:TODO|TBD|FIXME|coming soon|to be decided)\b", re.IGNORECASE)


class SpecAuditItem(BaseModel):
    file_path: str
    size_bytes: int
    word_count: int
    has_concrete_artifacts: bool
    has_edge_cases: bool
    has_acceptance_criteria: bool
    has_placeholders: bool
    passed: bool
    gaps: List[str] = Field(default_factory=list)


class SpecDirectoryReport(BaseModel):
    plan_dir: str
    total_docs: int
    passed_docs: int
    failed_docs: int
    passed: bool
    items: List[SpecAuditItem] = Field(default_factory=list)


class SpecArchitect:
    """Principal Engineering Doc Designer persona for UniForge."""

    ROLE_SUMMARY = (
        "Principal Product & Systems Spec Architect — produces zero-guesswork blueprints "
        "with exact schemas, MVI state contracts, edge-case matrices, and test criteria."
    )

    def audit_spec_file(self, path: Path, min_bytes: int = 4096) -> SpecAuditItem:
        p = Path(path)
        if not p.exists() or not p.is_file():
            return SpecAuditItem(
                file_path=str(p),
                size_bytes=0,
                word_count=0,
                has_concrete_artifacts=False,
                has_edge_cases=False,
                has_acceptance_criteria=False,
                has_placeholders=False,
                passed=False,
                gaps=[f"File not found: {p}"],
            )

        text = p.read_text(encoding="utf-8", errors="ignore")
        size_bytes = len(text.encode("utf-8"))
        words = len(text.split())

        has_code_or_table = ("```" in text) or ("|---" in text) or ("| :---" in text)
        has_edge_cases = bool(re.search(r"(?:edge\s*case|failure\s*mode|offline|error\s*state|rollback|lockout)", text, re.IGNORECASE))
        has_acceptance = bool(re.search(r"(?:acceptance|test|verify|sla|criteria|contract|assert)", text, re.IGNORECASE))
        has_placeholders = bool(PLACEHOLDER_RE.search(text))

        gaps: List[str] = []
        if size_bytes < min_bytes:
            gaps.append(f"Document too shallow ({size_bytes} bytes < {min_bytes} bytes minimum for Principal spec).")
        if not has_code_or_table:
            gaps.append("Missing concrete artifacts (no code/schema blocks, wireframes, or structured tables).")
        if not has_edge_cases:
            gaps.append("Missing explicit edge-case or failure-mode analysis.")
        if not has_acceptance:
            gaps.append("Missing verifiable acceptance criteria / test contracts.")
        if has_placeholders:
            gaps.append("Contains unresolved placeholder markers (TODO/TBD/FIXME).")

        return SpecAuditItem(
            file_path=str(p),
            size_bytes=size_bytes,
            word_count=words,
            has_concrete_artifacts=has_code_or_table,
            has_edge_cases=has_edge_cases,
            has_acceptance_criteria=has_acceptance,
            has_placeholders=has_placeholders,
            passed=(len(gaps) == 0),
            gaps=gaps,
        )

    def audit_spec_dir(self, plan_dir: Path, min_bytes: int = 4096) -> SpecDirectoryReport:
        root = Path(plan_dir).resolve()
        if not root.exists() or not root.is_dir():
            return SpecDirectoryReport(
                plan_dir=str(root),
                total_docs=0,
                passed_docs=0,
                failed_docs=1,
                passed=False,
                items=[SpecAuditItem(
                    file_path=str(root),
                    size_bytes=0,
                    word_count=0,
                    has_concrete_artifacts=False,
                    has_edge_cases=False,
                    has_acceptance_criteria=False,
                    has_placeholders=False,
                    passed=False,
                    gaps=[f"Plan directory not found: {root}"],
                )],
            )

        md_files = sorted(
            f for f in root.rglob("*.md")
            if f.name.upper() not in ("00_MASTER_INDEX.MD", "MASTER_ARCHITECTURE_BLUEPRINT.MD")
        )
        items = [self.audit_spec_file(f, min_bytes=min_bytes) for f in md_files]
        passed_count = sum(1 for i in items if i.passed)
        failed_count = len(items) - passed_count
        return SpecDirectoryReport(
            plan_dir=str(root),
            total_docs=len(items),
            passed_docs=passed_count,
            failed_docs=failed_count,
            passed=(len(items) > 0 and failed_count == 0),
            items=items,
        )

    def build_domain_invariants(self, domain: str) -> List[str]:
        d = domain.lower()
        invariants = [
            "Zero-Guesswork Contracts: Define exact field types, nullability, and error states.",
            "Fail-Closed Boundaries: Every I/O, network, and user-input boundary must validate and recover cleanly.",
        ]
        if any(k in d for k in ("ledger", "fintech", "finance", "payment", "khata", "pos")):
            invariants.extend([
                "Law ACC-001 (64-bit Integer Paise): All monetary values stored/computed as Long/Int minor units; BigDecimal for string parsing; zero Double/Float.",
                "Append-Only Financial Integrity: Never silently overwrite ledger entries; use is_superseded + reversal records.",
            ])
        if any(k in d for k in ("android", "kotlin", "mobile")):
            invariants.extend([
                "Safe Room Migrations: exportSchema=true + explicit Migration(from, to); fallbackToDestructiveMigration strictly banned.",
                "Security: android:allowBackup=false; PBKDF2-600k/Argon2id PIN + Android Keystore biometrics.",
                "Ergonomics & Sunlight UI: >=48dp touch targets, >=4.5:1 text contrast, 60fps LazyColumn without heavy blur shaders.",
            ])
        return invariants

    def scaffold_step_blueprint(
        self,
        step_title: str,
        project_name: str,
        domain: str,
        vision: str,
    ) -> str:
        invariants = self.build_domain_invariants(domain)
        inv_md = "\n".join(f"- {inv}" for inv in invariants)
        return f"""# {step_title} — {project_name}

> **Persona:** UniForge `SpecArchitect` (Zero-Guesswork Engineering Blueprint)  
> **Domain:** `{domain}`  
> **Core Vision:** {vision}

---

## 1. Context, User Psychology & Design Intent
- Explain *why* this layer exists, what human friction it removes, and what happens if it is designed poorly.

---

## 2. Locked Domain Invariants
{inv_md}

---

## 3. Concrete Contracts, Schemas & Flows
```text
Define exact Kotlin/Python models, MVI UiState/UiIntent/UiEffect, Room DDL, or ASCII wireframes here.
```

| Dimension | Specification | Constraint / SLA |
|---|---|---|
| Primary Contract | Exact typed model / API | Strict validation |
| Latency / FPS | Target response budget | Measurable SLA |

---

## 4. Failure Modes & Edge-Case Matrix

| ID | Failure / Edge Scenario | Trigger | Deterministic Recovery Behavior |
|---|---|---|---|
| **EC-01** | Offline / Network Drop | Airplane mode or timeout | Persist locally; queue background retry |
| **EC-02** | Invalid / Boundary Input | Negative, overflow, or malformed input | Fail-closed validation with human message |
| **EC-03** | Mid-Operation Process Kill | OS kills process mid-write | Atomic DB transaction rollback; zero partial state |

---

## 5. Verifiable Acceptance Criteria & Test Contracts
1. **Unit Contract:** Exact function/usecase + exact input/output assertions.
2. **Integration / Migration Contract:** Real DB/API lifecycle verification.
3. **UniForge Gate:** Must pass `uniforge spec audit`, `uniwatch check`, and `uniforge repo audit`.
"""
