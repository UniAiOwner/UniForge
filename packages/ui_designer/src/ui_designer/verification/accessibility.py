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
_SUB_48DP_RE = re.compile(
    r"\.(?:size|height|width|defaultMinSize|sizeIn)\s*\(([^)]*)\)",
    re.DOTALL,
)
_DP_VALUE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*\.dp\b")
_INTERACTIVE_CALL_RE = re.compile(
    r"\b(?:IconButton|FilledIconButton|OutlinedIconButton|FilledTonalIconButton|"
    r"FloatingActionButton|SmallFloatingActionButton|ExtendedFloatingActionButton|"
    r"Button|TextButton|OutlinedButton|ElevatedButton|FilledTonalButton)\s*\("
)
_MODIFIER_START_RE = re.compile(r"\bModifier\b")
_RTL_LEFT_RIGHT_RE = re.compile(
    r"\b(?:Arrangement|Alignment)\.(?:Left|Right)\b|\bpadding\s*\([^)]*\b(?:left|right)\s*="
)
_FONT_DP_RE = re.compile(r"fontSize\s*=\s*\d+(?:\.\d+)?\.dp")


def _scan_balanced(text: str, start_idx: int, open_ch: str, close_ch: str) -> int:
    """Return index of matching `close_ch` for `open_ch` at `start_idx`, or len(text) - 1."""
    depth = 0
    i = start_idx
    n = len(text)
    in_str: str | None = None
    while i < n:
        ch = text[i]
        if in_str is not None:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == in_str:
                in_str = None
        else:
            if ch in ('"', "'"):
                in_str = ch
            elif ch == "/" and i + 1 < n and text[i + 1] == "/":
                nl = text.find("\n", i)
                i = nl if nl != -1 else n
                continue
            elif ch == "/" and i + 1 < n and text[i + 1] == "*":
                end = text.find("*/", i + 2)
                i = end + 2 if end != -1 else n
                continue
            elif ch == open_ch:
                depth += 1
            elif ch == close_ch:
                depth -= 1
                if depth == 0:
                    return i
        i += 1
    return n - 1


def _mask_braced_blocks(text: str, start_idx: int, end_idx: int) -> str:
    """Extract `text[start_idx:end_idx+1]` replacing nested `{...}` contents with spaces (preserving newlines)."""
    out: List[str] = []
    brace_depth = 0
    i = start_idx
    in_str: str | None = None
    while i <= end_idx and i < len(text):
        ch = text[i]
        if in_str is not None:
            out.append("\n" if (brace_depth > 0 and ch == "\n") else (" " if brace_depth > 0 else ch))
            if ch == "\\" and i + 1 <= end_idx:
                i += 1
                out.append("\n" if (brace_depth > 0 and text[i] == "\n") else (" " if brace_depth > 0 else text[i]))
                i += 1
                continue
            if ch == in_str:
                in_str = None
        else:
            if ch in ('"', "'"):
                in_str = ch
                out.append(" " if brace_depth > 0 else ch)
            elif ch == "{":
                brace_depth += 1
                out.append(" ")
            elif ch == "}":
                if brace_depth > 0:
                    brace_depth -= 1
                out.append(" ")
            elif brace_depth > 0:
                out.append("\n" if ch == "\n" else " ")
            else:
                out.append(ch)
        i += 1
    return "".join(out)


def _extract_clickable_modifier_chains(text: str) -> List[Tuple[int, str]]:
    """Return `(start_offset, chain_text)` for multi-line `Modifier` chains containing `.clickable`."""
    chains: List[Tuple[int, str]] = []
    n = len(text)
    for m in _MODIFIER_START_RE.finditer(text):
        pos = m.end()
        while pos < n:
            ws = pos
            while ws < n and text[ws].isspace():
                ws += 1
            if ws >= n or text[ws] != ".":
                break
            ident = ws + 1
            while ident < n and (text[ident].isalnum() or text[ident] == "_"):
                ident += 1
            after_ident = ident
            while after_ident < n and text[after_ident].isspace():
                after_ident += 1
            if after_ident < n and text[after_ident] == "(":
                pos = _scan_balanced(text, after_ident, "(", ")") + 1
                # Optional trailing lambda after call
                lam = pos
                while lam < n and text[lam].isspace():
                    lam += 1
                if lam < n and text[lam] == "{":
                    pos = _scan_balanced(text, lam, "{", "}") + 1
            elif after_ident < n and text[after_ident] == "{":
                pos = _scan_balanced(text, after_ident, "{", "}") + 1
            else:
                pos = ident
        if pos > m.end():
            raw_chain = text[m.start() : pos]
            if ".clickable" in raw_chain:
                masked = _mask_braced_blocks(text, m.start(), pos - 1)
                chains.append((m.start(), masked))
    return chains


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

            # L09: multi-line Modifier chains bound only to clickable/button call expressions (never nested Icon children)
            seen_l09: set[Tuple[int, float]] = set()
            l09_spans: List[Tuple[int, str]] = []
            for call_match in _INTERACTIVE_CALL_RE.finditer(text):
                open_idx = call_match.end() - 1
                close_idx = _scan_balanced(text, open_idx, "(", ")")
                masked_args = _mask_braced_blocks(text, open_idx, close_idx)
                l09_spans.append((open_idx, masked_args))
            l09_spans.extend(_extract_clickable_modifier_chains(text))

            for span_start, span_text in l09_spans:
                for size_match in _SUB_48DP_RE.finditer(span_text):
                    args_str = size_match.group(1)
                    for dp_match in _DP_VALUE_RE.finditer(args_str):
                        val = float(dp_match.group(1))
                        if val < min_dp:
                            abs_pos = span_start + size_match.start(1) + dp_match.start()
                            line_num = text.count("\n", 0, abs_pos) + 1
                            key = (line_num, val)
                            if key in seen_l09:
                                continue
                            seen_l09.add(key)
                            by_layer[LayerId.L09].append(
                                _make_finding(
                                    rule_id="UD-L09-001",
                                    check_id="touch_target_48dp",
                                    layer_id=LayerId.L09,
                                    status=LayerStatus.FAIL,
                                    file_path=rel_path,
                                    line=line_num,
                                    severity=AuditSeverity.HIGH,
                                    evidence=f"Interactive control specifies {val}dp < {min_dp}dp minimum.",
                                    evidence_type=EvidenceType.STATIC_PATTERN,
                                    confidence=0.9,
                                    source_hash=sha,
                                    remediation=f"Ensure interactive hitbounds are at least {int(min_dp)}.dp via defaultMinSize/sizeIn.",
                                    limitations=["Static modifier inspection cannot verify final rendered bounds."],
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
