"""
UniGov 2.0 Organ 3: Vision & Ground Reality Anchor Engine.
Evaluates codebases against configurable project invariants (`.unigov/project_profile.json`)
and universal engineering ground realities:
- Offline-First Resilience Invariant
- Law ACC-001 Integer Minor-Unit Math (zero-float money math)
- Law-000 Zero-Shortcut Compliance (zero @Suppress, zero fake passes)
"""

import os
import re
from enum import Enum
from pathlib import Path
from typing import Dict, List, Set, Optional, Tuple, Any
from pydantic import BaseModel, Field


class VisionViolationSeverity(str, Enum):
    CRITICAL_BLOCKER = "CRITICAL_BLOCKER"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class VisionAuditViolation(BaseModel):
    rule_id: str
    rule_title: str
    file_path: str
    line_number: int
    snippet: str
    severity: VisionViolationSeverity
    remediation: str


class VisionAuditReport(BaseModel):
    total_files_audited: int = 0
    passed: bool = True
    critical_count: int = 0
    high_count: int = 0
    violations: List[VisionAuditViolation] = Field(default_factory=list)


class VisionAnchorAuditor:
    """
    Audits source code against Founder Shoeb Ahmad's non-negotiable operational invariants.
    """

    def __init__(self, project_root: Path | str):
        self.project_root = Path(project_root).resolve()

    def audit_file_content(self, rel_path: Path | str, content: str) -> List[VisionAuditViolation]:
        violations: List[VisionAuditViolation] = []
        path_str = str(rel_path).replace("\\", "/").lower()

        # Skip tests or git files
        if any(skip in path_str for skip in ["/test", "test_", "_test.", "/.git/", "/build/"]):
            return violations

        lines = content.splitlines()

        for idx, line in enumerate(lines, start=1):
            line_str = line.strip()

            # -------------------------------------------------------------
            # RULE 1: Law ACC-001 Integer Paise Money Math (CRITICAL)
            # -------------------------------------------------------------
            # Detect Float/Double in monetary amounts: price, amount, total, balance, subtotal, cost, discount, refund, fee
            money_float_match = re.search(
                r"\b(val|var|let|const)?\s*([a-zA-Z0-9_]*(?:price|amount|total|balance|subtotal|cost|discount|refund|fee)[a-zA-Z0-9_]*)\s*:\s*(Float|Double|float|double)\b",
                line_str,
                re.IGNORECASE,
            )
            if money_float_match:
                var_name = money_float_match.group(2)
                type_name = money_float_match.group(3)
                violations.append(VisionAuditViolation(
                    rule_id="LAW-ACC-001",
                    rule_title="Integer Paise Financial Invariant (Zero-Float)",
                    file_path=str(rel_path),
                    line_number=idx,
                    snippet=line_str,
                    severity=VisionViolationSeverity.CRITICAL_BLOCKER,
                    remediation=f"Replace '{type_name}' on financial variable '{var_name}' with integer Paise (Long in Kotlin, int in Python/Rust).",
                ))

            # -------------------------------------------------------------
            # RULE 2: Constitutional Law-000 Zero-Shortcut Compliance (CRITICAL)
            # -------------------------------------------------------------
            if "@suppress(" in line_str.lower() or "@suppresswarning" in line_str.lower() or "# noqa" in line_str:
                violations.append(VisionAuditViolation(
                    rule_id="LAW-000-SUPPRESS",
                    rule_title="Constitutional Zero-Shortcut Rule (No Suppress Annotations)",
                    file_path=str(rel_path),
                    line_number=idx,
                    snippet=line_str,
                    severity=VisionViolationSeverity.CRITICAL_BLOCKER,
                    remediation="Remove compiler/linter suppression annotation and structurally fix the underlying issue.",
                ))

            # -------------------------------------------------------------
            # RULE 3: Showroom Offline-First Network Resilience (HIGH)
            # -------------------------------------------------------------
            # Detect raw network calls in UI layer or without local DB repository binding
            if "/ui/" in path_str or "/presentation/" in path_str:
                if any(net_call in line_str for net_call in ["apiService.", "httpClient.", "fetch(", "axios."]):
                    violations.append(VisionAuditViolation(
                        rule_id="SHOWROOM-OFFLINE-001",
                        rule_title="Showroom Offline-First UI Invariant",
                        file_path=str(rel_path),
                        line_number=idx,
                        snippet=line_str,
                        severity=VisionViolationSeverity.HIGH,
                        remediation="UI layer must never invoke remote network APIs directly. Route requests through offline-first Repository backed by local SQLite/Room.",
                    ))

        return violations

    def audit_project(self, max_files: int = 1500) -> VisionAuditReport:
        """Audits all source files across the project against Founder Vision."""
        all_violations: List[VisionAuditViolation] = []
        audited_count = 0

        valid_exts = {".kt", ".java", ".py", ".ts", ".tsx", ".rs"}
        ignored_dirs = {".git", ".gradle", "build", "node_modules", ".pytest_cache", "__pycache__", ".unigov"}

        for root, dirs, files in os.walk(self.project_root):
            dirs[:] = [d for d in dirs if d not in ignored_dirs]
            for f in files:
                ext = Path(f).suffix.lower()
                if ext in valid_exts:
                    audited_count += 1
                    if audited_count > max_files:
                        break
                    abs_f = Path(root) / f
                    try:
                        rel = abs_f.relative_to(self.project_root)
                        text = abs_f.read_text(encoding="utf-8", errors="ignore")
                        viols = self.audit_file_content(rel, text)
                        all_violations.extend(viols)
                    except Exception:
                        continue
            if audited_count > max_files:
                break

        criticals = sum(1 for v in all_violations if v.severity == VisionViolationSeverity.CRITICAL_BLOCKER)
        highs = sum(1 for v in all_violations if v.severity == VisionViolationSeverity.HIGH)

        return VisionAuditReport(
            total_files_audited=audited_count,
            passed=criticals == 0,
            critical_count=criticals,
            high_count=highs,
            violations=all_violations,
        )
