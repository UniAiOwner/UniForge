"""Compose Hygiene & Design DNA Static Analyzer + Deterministic Psychology Rubric."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from ui_designer.core.contracts import UniDesignContract
from ui_designer.core.models import (
    AuditSeverity,
    EvidenceType,
    LayerFinding,
    LayerId,
    LayerStatus,
    PsychologyRubricScore,
)

_TOAST_RE = re.compile(r"\bToast\s*\.\s*makeText\b|\bandroid\.widget\.Toast\b")
_STATIC_COLOR_RE = re.compile(
    r"\bColor\s*\(\s*0x[0-9a-fA-F]{6,8}\s*\)|\bColor\s*\.\s*(?:White|Black)\b"
)
_STRING_LITERAL_RE = re.compile(r'"([^"\\]*(?:\\.[^"\\]*)*)"')
_COPY_HYGIENE_RE = re.compile(
    r"\b(?:DEF-[A-Za-z0-9_-]+|Law\s+FVL-[A-Za-z0-9_-]+|DPC\s+LockTask|TODO)\b"
)
_NEUGLASS_CLUTTER_RE = re.compile(
    r"\b(?:neuglass|glassmorphism|HazeChild|RenderEffect|createBlurEffect|blur\s*\()\b",
    re.IGNORECASE,
)
_SQUARE_POS_RE = re.compile(r"\b(?:square\s+pos|squarepos|square_pos)\b", re.IGNORECASE)


def _make_hygiene_finding(
    *,
    rule_id: str,
    check_id: str,
    layer_id: LayerId,
    status: LayerStatus,
    file_path: str,
    line: int | None,
    severity: AuditSeverity,
    evidence: str,
    source_hash: str | None,
    remediation: str,
) -> LayerFinding:
    loc = f"{file_path}:{line or 0}:{rule_id}"
    return LayerFinding(
        finding_id=f"{rule_id}:{abs(hash(loc)) % 100000:05d}",
        rule_id=rule_id,
        check_id=check_id,
        layer_id=layer_id,
        status=status,
        static_status=status,
        runtime_status=LayerStatus.UNVERIFIED,
        tool="ui_designer.compose_hygiene",
        file_path=file_path,
        line=line,
        severity=severity,
        evidence=evidence,
        evidence_type=EvidenceType.STATIC_PATTERN,
        confidence=0.9,
        source_hash=source_hash,
        remediation=remediation,
        limitations=[],
    )


def _is_screen_or_composable(rel_path: str, text: str) -> bool:
    name = Path(rel_path).name.lower()
    return ("screen" in name and name.endswith(".kt")) or "@Composable" in text


class ComposeHygieneAnalyzer:
    """Static analyzer for Compose feedback channels, static colors, copy hygiene, and Design DNA."""

    def check_toast_vs_snackbar(
        self,
        kt_files: List[Tuple[str, str, str]],
        contract: UniDesignContract,
    ) -> List[LayerFinding]:
        """Flag Toast.makeText in @Composable / *Screen*.kt when feedback_channel == 'snackbar'."""
        if contract.product_context.feedback_channel != "snackbar":
            return []
        findings: List[LayerFinding] = []
        for rel_path, text, sha in kt_files:
            if not _is_screen_or_composable(rel_path, text):
                continue
            for idx, line in enumerate(text.splitlines(), start=1):
                if _TOAST_RE.search(line):
                    findings.append(
                        _make_hygiene_finding(
                            rule_id="UD-L07-002",
                            check_id="toast_vs_snackbar",
                            layer_id=LayerId.L07,
                            status=LayerStatus.FAIL,
                            file_path=rel_path,
                            line=idx,
                            severity=AuditSeverity.HIGH,
                            evidence="Toast used in Compose screen when contract feedback_channel='snackbar'.",
                            source_hash=sha,
                            remediation="Replace Toast.makeText with SnackbarHost / SnackbarHostState.showSnackbar().",
                        )
                    )
        return findings

    def check_static_colors(
        self,
        kt_files: List[Tuple[str, str, str]],
        contract: Optional[UniDesignContract] = None,
    ) -> List[LayerFinding]:
        """Flag hardcoded Color(0xFF...) / Color.White / Color.Black outside Theme.kt and Color.kt."""
        del contract
        findings: List[LayerFinding] = []
        for rel_path, text, sha in kt_files:
            if Path(rel_path).name in {"Theme.kt", "Color.kt"}:
                continue
            for idx, line in enumerate(text.splitlines(), start=1):
                if _STATIC_COLOR_RE.search(line):
                    findings.append(
                        _make_hygiene_finding(
                            rule_id="UD-L02-003",
                            check_id="static_dark_container_colors",
                            layer_id=LayerId.L02,
                            status=LayerStatus.FAIL,
                            file_path=rel_path,
                            line=idx,
                            severity=AuditSeverity.HIGH,
                            evidence="Hardcoded Color(0xFF...) / Color.White / Color.Black used outside Theme.kt/Color.kt.",
                            source_hash=sha,
                            remediation="Use MaterialTheme.colorScheme semantic tokens instead of hardcoded Color literals.",
                        )
                    )
        return findings

    def check_copy_hygiene(
        self,
        kt_files: List[Tuple[str, str, str]],
    ) -> List[LayerFinding]:
        """Flag internal/dev copy (DEF-*, Law FVL-*, DPC LockTask, TODO) in user-facing Compose text."""
        findings: List[LayerFinding] = []
        for rel_path, text, sha in kt_files:
            if not _is_screen_or_composable(rel_path, text):
                continue
            for idx, line in enumerate(text.splitlines(), start=1):
                stripped = line.lstrip()
                if stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*"):
                    continue
                for lit_match in _STRING_LITERAL_RE.finditer(line):
                    literal = lit_match.group(1)
                    if literal.strip().lower() == "pending":
                        continue
                    bad = _COPY_HYGIENE_RE.search(literal)
                    if bad:
                        findings.append(
                            _make_hygiene_finding(
                                rule_id="UD-L13-004",
                                check_id="ui_copy_hygiene",
                                layer_id=LayerId.L13,
                                status=LayerStatus.FAIL,
                                file_path=rel_path,
                                line=idx,
                                severity=AuditSeverity.HIGH,
                                evidence=f"Internal/developer token '{bad.group(0)}' leaked in user-facing Compose string.",
                                source_hash=sha,
                                remediation="Replace internal/dev terminology with clear, user-facing retail copy.",
                            )
                        )
        return findings

    def check_design_dna(
        self,
        kt_files: List[Tuple[str, str, str]],
        contract: UniDesignContract,
    ) -> List[LayerFinding]:
        """Flag forbidden Design DNA patterns declared in ProductContext.forbidden_design_dna."""
        forbidden = [item.strip() for item in contract.product_context.forbidden_design_dna if item.strip()]
        if not forbidden:
            return []
        findings: List[LayerFinding] = []
        for rel_path, text, sha in kt_files:
            lines = text.splitlines()
            for dna in forbidden:
                dna_low = dna.lower()
                if dna_low == "neuglass clutter":
                    for idx, line in enumerate(lines, start=1):
                        if _NEUGLASS_CLUTTER_RE.search(line) or dna_low in line.lower():
                            findings.append(
                                _make_hygiene_finding(
                                    rule_id="UD-L02-004",
                                    check_id="forbidden_design_dna_neuglass",
                                    layer_id=LayerId.L02,
                                    status=LayerStatus.FAIL,
                                    file_path=rel_path,
                                    line=idx,
                                    severity=AuditSeverity.HIGH,
                                    evidence=f"Forbidden Design DNA '{dna}' detected in Compose source.",
                                    source_hash=sha,
                                    remediation="Remove NeuGlass/blur clutter and use crisp tonal elevation surfaces.",
                                )
                            )
                elif dna_low == "square pos":
                    for idx, line in enumerate(lines, start=1):
                        if _SQUARE_POS_RE.search(line):
                            findings.append(
                                _make_hygiene_finding(
                                    rule_id="UD-L07-003",
                                    check_id="forbidden_design_dna_square_pos",
                                    layer_id=LayerId.L07,
                                    status=LayerStatus.FAIL,
                                    file_path=rel_path,
                                    line=idx,
                                    severity=AuditSeverity.HIGH,
                                    evidence=f"Forbidden Design DNA '{dna}' detected in Compose source.",
                                    source_hash=sha,
                                    remediation="Remove Square POS branding/pattern references and use contract archetype.",
                                )
                            )
                else:
                    for idx, line in enumerate(lines, start=1):
                        if dna_low in line.lower():
                            findings.append(
                                _make_hygiene_finding(
                                    rule_id="UD-L07-003",
                                    check_id="forbidden_design_dna",
                                    layer_id=LayerId.L07,
                                    status=LayerStatus.FAIL,
                                    file_path=rel_path,
                                    line=idx,
                                    severity=AuditSeverity.HIGH,
                                    evidence=f"Forbidden Design DNA '{dna}' detected in Compose source.",
                                    source_hash=sha,
                                    remediation=f"Remove '{dna}' pattern to comply with ProductContext.forbidden_design_dna.",
                                )
                            )
        return findings

    def analyze(
        self,
        kt_files: List[Tuple[str, str, str]],
        contract: UniDesignContract,
    ) -> Dict[LayerId, List[LayerFinding]]:
        """Run all Compose hygiene and Design DNA checks, grouped by LayerId."""
        by_layer: Dict[LayerId, List[LayerFinding]] = {
            LayerId.L02: [],
            LayerId.L07: [],
            LayerId.L13: [],
        }
        by_layer[LayerId.L02].extend(self.check_static_colors(kt_files, contract))
        by_layer[LayerId.L07].extend(self.check_toast_vs_snackbar(kt_files, contract))
        by_layer[LayerId.L13].extend(self.check_copy_hygiene(kt_files))
        for finding in self.check_design_dna(kt_files, contract):
            by_layer[finding.layer_id].append(finding)
        return by_layer

    def score_psychology_rubric(
        self,
        kt_files: List[Tuple[str, str, str]],
        contract: UniDesignContract,
        all_findings: Optional[List[LayerFinding]] = None,
    ) -> PsychologyRubricScore:
        """Compute deterministic 100-point rubric as an explicit sum of static checks."""
        hygiene_by_layer = self.analyze(kt_files, contract)
        hygiene_findings = [f for items in hygiene_by_layer.values() for f in items]
        combined = list(all_findings or []) + hygiene_findings
        violated_rules = {f.rule_id for f in combined if f.status == LayerStatus.FAIL}

        checks = [
            ("touch_targets_48dp", 20, {"UD-L09-001"}, "Sub-48dp interactive touch target detected (UD-L09-001)."),
            ("semantic_colors", 20, {"UD-L02-003"}, "Hardcoded static colors outside Theme.kt/Color.kt (UD-L02-003)."),
            ("feedback_channel", 20, {"UD-L07-002"}, "Toast used instead of SnackbarHost (UD-L07-002)."),
            ("copy_hygiene", 20, {"UD-L13-004"}, "Internal/developer copy leaked in UI text (UD-L13-004)."),
            ("design_dna", 20, {"UD-L02-004", "UD-L07-003"}, "Forbidden Design DNA pattern detected (UD-L02-004/UD-L07-003)."),
        ]
        breakdown: Dict[str, int] = {}
        deductions: List[str] = []
        passed = 0
        for name, weight, rule_set, reason in checks:
            if violated_rules & rule_set:
                breakdown[name] = 0
                deductions.append(reason)
            else:
                breakdown[name] = weight
                passed += 1

        return PsychologyRubricScore(
            score=sum(breakdown.values()),
            max_score=100,
            checks_passed=passed,
            checks_total=len(checks),
            breakdown=breakdown,
            deductions=deductions,
        )
