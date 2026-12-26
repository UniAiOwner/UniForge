"""Deterministic static accessibility analyzer reusing the P1 WCAG color engine."""

from __future__ import annotations

import json
import re
from typing import Dict, List, Tuple

from ui_designer.core.contracts import UniDesignContract
from ui_designer.core.models import (
    AuditSeverity,
    EvidenceType,
    LayerFinding,
    LayerId,
    LayerStatus,
)
from ui_designer.design_system.color_engine import contrast_ratio, ensure_contrast

_HEX_RE = re.compile(r"^#?(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_SUB_48DP_RE = re.compile(r"\.(?:size|height|width|defaultMinSize)\s*\(\s*(\d+(?:\.\d+)?)\s*\.dp")
_RTL_LEFT_RIGHT_RE = re.compile(
    r"\b(?:Arrangement|Alignment)\.(?:Left|Right)\b|\bpadding\s*\([^)]*\b(?:left|right)\s*="
)
_FONT_DP_RE = re.compile(r"fontSize\s*=\s*\d+(?:\.\d+)?\.dp")


def _make_finding(
    *,
    rule_id: str,
    check_id: str,
    layer_id: LayerId,
    status: LayerStatus,
    file_path: str,
    line: int | None,
    severity: AuditSeverity,
    evidence: str,
    evidence_type: EvidenceType,
    confidence: float,
    source_hash: str | None,
    remediation: str,
    limitations: List[str] | None = None,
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
        tool="ui_designer.accessibility",
        file_path=file_path,
        line=line,
        severity=severity,
        evidence=evidence,
        evidence_type=evidence_type,
        confidence=confidence,
        source_hash=source_hash,
        remediation=remediation,
        limitations=limitations or [],
    )


class AccessibilityStaticAnalyzer:
    """Inspects supported token JSON and Kotlin/Compose patterns for static accessibility rules."""

    def analyze_tokens_contrast(
        self,
        token_files: List[Tuple[str, str, str]],
        contract: UniDesignContract,
    ) -> List[LayerFinding]:
        """Validate semantic fg/bg contrast ratios in token JSON using P1 color_engine."""
        findings: List[LayerFinding] = []
        min_ratio = float(contract.accessibility.min_contrast_ratio)
        for rel_path, text, sha in token_files:
            try:
                data = json.loads(text)
            except json.JSONDecodeError as exc:
                findings.append(
                    _make_finding(
                        rule_id="UD-L02-002",
                        check_id="token_contrast_parse",
                        layer_id=LayerId.L02,
                        status=LayerStatus.FAIL,
                        file_path=rel_path,
                        line=1,
                        severity=AuditSeverity.HIGH,
                        evidence=f"Malformed token JSON: {exc}",
                        evidence_type=EvidenceType.TOKEN_SCHEMA,
                        confidence=1.0,
                        source_hash=sha,
                        remediation="Fix JSON syntax in design tokens file.",
                    )
                )
                continue
            if not isinstance(data, dict):
                continue

            for mode in ("light", "dark"):
                pal = data.get(mode)
                if not isinstance(pal, dict):
                    continue
                pairs = (
                    ("text_primary", "surface"),
                    ("text_secondary", "surface"),
                    ("on_primary", "primary"),
                    ("error", "surface"),
                )
                for fg_key, bg_key in pairs:
                    fg = pal.get(fg_key)
                    bg = pal.get(bg_key)
                    if fg is None or bg is None:
                        continue
                    if not (isinstance(fg, str) and isinstance(bg, str) and _HEX_RE.fullmatch(fg) and _HEX_RE.fullmatch(bg)):
                        findings.append(
                            _make_finding(
                                rule_id="UD-L13-002",
                                check_id=f"contrast_{mode}_{fg_key}",
                                layer_id=LayerId.L13,
                                status=LayerStatus.UNVERIFIED,
                                file_path=rel_path,
                                line=1,
                                severity=AuditSeverity.INFO,
                                evidence=f"{mode}.{fg_key}/{bg_key} uses non-hex or dynamic color reference; static contrast unverified.",
                                evidence_type=EvidenceType.COLOR_MATH,
                                confidence=0.5,
                                source_hash=sha,
                                remediation="Provide concrete hex fallback tokens for static WCAG verification.",
                                limitations=["Dynamic/alpha/scrim contrast requires runtime screenshot evaluation."],
                            )
                        )
                        continue
                    ratio = contrast_ratio(fg, bg)
                    if ratio < min_ratio:
                        healed = ensure_contrast(fg, bg, min_ratio=min_ratio)
                        findings.append(
                            _make_finding(
                                rule_id="UD-L13-002",
                                check_id=f"contrast_{mode}_{fg_key}",
                                layer_id=LayerId.L13,
                                status=LayerStatus.FAIL,
                                file_path=rel_path,
                                line=1,
                                severity=AuditSeverity.HIGH,
                                evidence=f"{mode} {fg_key}/{bg_key} contrast {ratio}:1 < required {min_ratio}:1",
                                evidence_type=EvidenceType.COLOR_MATH,
                                confidence=1.0,
                                source_hash=sha,
                                remediation=f"Adjust {mode}.{fg_key} to {healed} or higher contrast.",
                            )
                        )
        return findings

    def analyze_kotlin_accessibility(
        self,
        kt_files: List[Tuple[str, str, str]],
        contract: UniDesignContract,
    ) -> Dict[LayerId, List[LayerFinding]]:
        """Inspect Kotlin/Compose files for L03 typography, L09 touch bounds, and L13 semantics/RTL."""
        by_layer: Dict[LayerId, List[LayerFinding]] = {
            LayerId.L03: [],
            LayerId.L09: [],
            LayerId.L13: [],
        }
        min_dp = float(contract.accessibility.touch_target_min_dp)

        for rel_path, text, sha in kt_files:
            lines = text.splitlines()
            for idx, line in enumerate(lines, start=1):
                # L03: fontSize in .dp instead of .sp
                if _FONT_DP_RE.search(line):
                    by_layer[LayerId.L03].append(
                        _make_finding(
                            rule_id="UD-L03-001",
                            check_id="font_size_sp",
                            layer_id=LayerId.L03,
                            status=LayerStatus.FAIL,
                            file_path=rel_path,
                            line=idx,
                            severity=AuditSeverity.MEDIUM,
                            evidence="Text fontSize uses .dp instead of scalable .sp units.",
                            evidence_type=EvidenceType.STATIC_PATTERN,
                            confidence=0.95,
                            source_hash=sha,
                            remediation="Replace .dp with .sp so user font-scale accessibility settings apply.",
                            limitations=["2.0x dynamic font-scale layout fit still requires runtime snapshot test."],
                        )
                    )

                # L09: explicit sub-48dp clickable/button bounds
                if any(tok in line for tok in ("Button(", "IconButton(", ".clickable")):
                    for match in _SUB_48DP_RE.finditer(line):
                        val = float(match.group(1))
                        if val < min_dp:
                            by_layer[LayerId.L09].append(
                                _make_finding(
                                    rule_id="UD-L09-001",
                                    check_id="touch_target_48dp",
                                    layer_id=LayerId.L09,
                                    status=LayerStatus.FAIL,
                                    file_path=rel_path,
                                    line=idx,
                                    severity=AuditSeverity.HIGH,
                                    evidence=f"Interactive control specifies {val}dp < {min_dp}dp minimum.",
                                    evidence_type=EvidenceType.STATIC_PATTERN,
                                    confidence=0.9,
                                    source_hash=sha,
                                    remediation=f"Ensure interactive hitbounds are at least {int(min_dp)}.dp via defaultMinSize/sizeIn.",
                                    limitations=["Static modifier inspection cannot verify final rendered bounds."],
                                )
                            )

                # L13: IconButton containing Icon with contentDescription = null
                if "IconButton(" in line:
                    window = "\n".join(lines[idx - 1 : min(len(lines), idx + 5)])
                    if "Icon(" in window and "contentDescription = null" in window:
                        by_layer[LayerId.L13].append(
                            _make_finding(
                                rule_id="UD-L13-001",
                                check_id="icon_button_semantics",
                                layer_id=LayerId.L13,
                                status=LayerStatus.FAIL,
                                file_path=rel_path,
                                line=idx,
                                severity=AuditSeverity.HIGH,
                                evidence="Interactive IconButton contains Icon with contentDescription = null.",
                                evidence_type=EvidenceType.STATIC_PATTERN,
                                confidence=0.9,
                                source_hash=sha,
                                remediation="Provide a localized contentDescription string for interactive IconButtons.",
                                limitations=["TalkBack traversal order requires runtime semantics verification."],
                            )
                        )

                # L13: RTL-unsafe Left/Right alignment or padding when rtl_required=True
                if contract.accessibility.rtl_required and _RTL_LEFT_RIGHT_RE.search(line):
                    by_layer[LayerId.L13].append(
                        _make_finding(
                            rule_id="UD-L13-003",
                            check_id="rtl_logical_edges",
                            layer_id=LayerId.L13,
                            status=LayerStatus.WARN,
                            file_path=rel_path,
                            line=idx,
                            severity=AuditSeverity.MEDIUM,
                            evidence="Hardcoded Left/Right alignment or padding detected when rtl_required=true.",
                            evidence_type=EvidenceType.STATIC_PATTERN,
                            confidence=0.85,
                            source_hash=sha,
                            remediation="Use Arrangement.Start/End, Alignment.Start/End, and start/end padding.",
                            limitations=["RTL visual mirroring must be verified in Arabic/Urdu snapshots."],
                        )
                    )

            # L03: Tabular numerals check if contract requires it and numeric/currency text exists
            if contract.design_tokens.tabular_numerals_required:
                lowered = text.lower()
                if any(k in lowered for k in ("price", "total", "amount", "currency", "rupee", "balance")) and (
                    "tnum" not in text and "fontFeatureSettings" not in text
                ):
                    by_layer[LayerId.L03].append(
                        _make_finding(
                            rule_id="UD-L03-002",
                            check_id="tabular_numerals_tnum",
                            layer_id=LayerId.L03,
                            status=LayerStatus.WARN,
                            file_path=rel_path,
                            line=1,
                            severity=AuditSeverity.MEDIUM,
                            evidence="Numeric/currency UI lacks fontFeatureSettings = \"tnum\" required by contract.",
                            evidence_type=EvidenceType.STATIC_PATTERN,
                            confidence=0.8,
                            source_hash=sha,
                            remediation="Apply fontFeatureSettings = \"tnum\" to numeric typography styles.",
                        )
                    )
        return by_layer
