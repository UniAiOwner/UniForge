"""Per-layer static evaluators and summary helpers for 14-layer audit."""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Tuple

from ui_designer.core.contracts import UniDesignContract
from ui_designer.core.models import (
    AuditSeverity,
    AuditSummary,
    EvidenceType,
    LayerAuditResult,
    LayerFinding,
    LayerId,
    LayerStatus,
)
from ui_designer.verification.layer_audit_corpus import (
    _ROUTE_DEF_RE,
    _SourceCorpus,
    _make_static_finding,
)


class LayerEvaluatorsMixin:
    """Mixin implementing static evaluators for layers L01 through L14."""

    def _eval_l01(self, corpus: _SourceCorpus) -> Tuple[List[LayerFinding], List[str], List[str]]:
        findings: List[LayerFinding] = []
        manifests = [item for item in corpus.xml_files if item[0].endswith("AndroidManifest.xml")]
        for rel, text, sha in manifests:
            try:
                ET.fromstring(text)
            except ET.ParseError as exc:
                findings.append(
                    _make_static_finding(
                        rule_id="UD-L01-001",
                        check_id="manifest_xml_valid",
                        layer_id=LayerId.L01,
                        status=LayerStatus.FAIL,
                        file_path=rel,
                        line=1,
                        severity=AuditSeverity.HIGH,
                        evidence=f"Malformed AndroidManifest.xml: {exc}",
                        evidence_type=EvidenceType.MANIFEST_XML,
                        confidence=1.0,
                        source_hash=sha,
                        remediation="Fix XML syntax in AndroidManifest.xml.",
                    )
                )
        activities = [item for item in corpus.kt_files if "Activity" in item[1]]
        for rel, text, sha in activities:
            if "enableEdgeToEdge" not in text:
                findings.append(
                    _make_static_finding(
                        rule_id="UD-L01-002",
                        check_id="edge_to_edge_entry",
                        layer_id=LayerId.L01,
                        status=LayerStatus.WARN,
                        file_path=rel,
                        line=1,
                        severity=AuditSeverity.MEDIUM,
                        evidence="Activity source does not reference enableEdgeToEdge().",
                        evidence_type=EvidenceType.STATIC_PATTERN,
                        confidence=0.85,
                        source_hash=sha,
                        remediation="Call enableEdgeToEdge() before setContent {} in ComponentActivity.",
                    )
                )
        if not manifests and not activities:
            findings.append(
                _make_static_finding(
                    rule_id="UD-L01-001",
                    check_id="os_shell_presence",
                    layer_id=LayerId.L01,
                    status=LayerStatus.UNVERIFIED,
                    file_path=".",
                    line=None,
                    severity=AuditSeverity.INFO,
                    evidence="No AndroidManifest.xml or Activity file found in target.",
                    evidence_type=EvidenceType.RUNTIME_ABSENT,
                    confidence=0.7,
                    source_hash=None,
                    remediation="Include AndroidManifest.xml and MainActivity.kt for L01 verification.",
                )
            )
        return findings, [], []

    def _eval_l02(
        self,
        corpus: _SourceCorpus,
        contract: UniDesignContract,
        token_findings: List[LayerFinding],
        hygiene_findings: Optional[List[LayerFinding]] = None,
    ) -> Tuple[List[LayerFinding], List[str], List[str]]:
        findings = [f for f in token_findings if f.layer_id == LayerId.L02]
        if hygiene_findings:
            findings.extend(hygiene_findings)
        if not corpus.token_files and not any("Theme.kt" in p or "Color.kt" in p for p, _, _ in corpus.kt_files):
            findings.append(
                _make_static_finding(
                    rule_id="UD-L02-001",
                    check_id="token_or_theme_presence",
                    layer_id=LayerId.L02,
                    status=LayerStatus.FAIL,
                    file_path=".",
                    line=None,
                    severity=AuditSeverity.HIGH,
                    evidence="Neither design_tokens.json nor Theme.kt/Color.kt found.",
                    evidence_type=EvidenceType.TOKEN_SCHEMA,
                    confidence=0.95,
                    source_hash=None,
                    remediation="Generate or add design_tokens.json and Theme.kt/Color.kt.",
                )
            )
            return findings, [], []

        for rel, text, sha in corpus.token_files:
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                continue
            if isinstance(data, dict):
                for req_theme in contract.design_tokens.themes:
                    if req_theme not in data:
                        findings.append(
                            _make_static_finding(
                                rule_id="UD-L02-001",
                                check_id="required_theme_coverage",
                                layer_id=LayerId.L02,
                                status=LayerStatus.FAIL,
                                file_path=rel,
                                line=1,
                                severity=AuditSeverity.HIGH,
                                evidence=f"Token file missing required theme '{req_theme}'.",
                                evidence_type=EvidenceType.TOKEN_SCHEMA,
                                confidence=1.0,
                                source_hash=sha,
                                remediation=f"Add '{req_theme}' color token palette to {rel}.",
                            )
                        )
        return findings, [], []

    def _eval_l03(
        self, corpus: _SourceCorpus, l03_a11y: List[LayerFinding]
    ) -> Tuple[List[LayerFinding], List[str], List[str]]:
        if not corpus.kt_files:
            return (
                [
                    _make_static_finding(
                        rule_id="UD-L03-001",
                        check_id="typography_kt_presence",
                        layer_id=LayerId.L03,
                        status=LayerStatus.UNVERIFIED,
                        file_path=".",
                        line=None,
                        severity=AuditSeverity.INFO,
                        evidence="No Kotlin files found to inspect typography scale.",
                        evidence_type=EvidenceType.RUNTIME_ABSENT,
                        confidence=0.7,
                        source_hash=None,
                        remediation="Include Kotlin UI files for typography inspection.",
                    )
                ],
                [],
                [],
            )
        return list(l03_a11y), [], []

    def _eval_l04(self, corpus: _SourceCorpus) -> Tuple[List[LayerFinding], List[str], List[str]]:
        findings: List[LayerFinding] = []
        for rel, text, sha in corpus.kt_files:
            for idx, line in enumerate(text.splitlines(), start=1):
                if "Row(" in line and "Text(" in line and "weight(" not in line and "Spacer(" not in line:
                    findings.append(
                        _make_static_finding(
                            rule_id="UD-L04-001",
                            check_id="row_anti_starvation",
                            layer_id=LayerId.L04,
                            status=LayerStatus.WARN,
                            file_path=rel,
                            line=idx,
                            severity=AuditSeverity.MEDIUM,
                            evidence="Inline Row contains Text without flexible weight/Spacer; verify sibling control cannot starve.",
                            evidence_type=EvidenceType.STATIC_PATTERN,
                            confidence=0.75,
                            source_hash=sha,
                            remediation="Apply Modifier.weight(1f, fill = false) on flexible text in constrained Rows.",
                        )
                    )
        return findings, [], []

    def _eval_l05(
        self, corpus: _SourceCorpus, contract: UniDesignContract
    ) -> Tuple[List[LayerFinding], List[str], List[str]]:
        findings: List[LayerFinding] = []
        if not corpus.kt_files:
            return findings, [], []
        needs_multi = len(contract.target.form_factors) > 1
        has_adaptive = any(
            any(tok in text for tok in ("BoxWithConstraints", "WindowSizeClass", "NavigationSuiteScaffold"))
            for _, text, _ in corpus.kt_files
        )
        if needs_multi and not has_adaptive:
            findings.append(
                _make_static_finding(
                    rule_id="UD-L05-001",
                    check_id="adaptive_form_factor",
                    layer_id=LayerId.L05,
                    status=LayerStatus.FAIL,
                    file_path=corpus.kt_files[0][0],
                    line=1,
                    severity=AuditSeverity.HIGH,
                    evidence="Multi-form-factor UDC has no WindowSizeClass or BoxWithConstraints evidence.",
                    evidence_type=EvidenceType.STATIC_PATTERN,
                    confidence=0.85,
                    source_hash=corpus.kt_files[0][2],
                    remediation="Adapt layout using WindowSizeClass or BoxWithConstraints.",
                )
            )
        for rel, text, sha in corpus.kt_files:
            if ("TextField(" in text or "OutlinedTextField(" in text) and "imePadding" not in text:
                findings.append(
                    _make_static_finding(
                        rule_id="UD-L05-002",
                        check_id="ime_insets",
                        layer_id=LayerId.L05,
                        status=LayerStatus.WARN,
                        file_path=rel,
                        line=1,
                        severity=AuditSeverity.MEDIUM,
                        evidence="Text input composable lacks imePadding() modifier.",
                        evidence_type=EvidenceType.STATIC_PATTERN,
                        confidence=0.8,
                        source_hash=sha,
                        remediation="Add Modifier.imePadding() to scrollable/input containers.",
                    )
                )
        return findings, [], []

    def _eval_l06(
        self, corpus: _SourceCorpus, contract: UniDesignContract
    ) -> Tuple[List[LayerFinding], List[str], List[str]]:
        findings: List[LayerFinding] = []
        seen_routes: Dict[str, str] = {}
        for rel, text, sha in corpus.kt_files:
            for idx, line in enumerate(text.splitlines(), start=1):
                for match in _ROUTE_DEF_RE.finditer(line):
                    route = match.group(1)
                    if route in seen_routes:
                        findings.append(
                            _make_static_finding(
                                rule_id="UD-L06-001",
                                check_id="duplicate_nav_route",
                                layer_id=LayerId.L06,
                                status=LayerStatus.FAIL,
                                file_path=rel,
                                line=idx,
                                severity=AuditSeverity.HIGH,
                                evidence=f"Duplicate navigation route '{route}' (first seen in {seen_routes[route]}).",
                                evidence_type=EvidenceType.STATIC_PATTERN,
                                confidence=0.95,
                                source_hash=sha,
                                remediation="Ensure every composable() route identifier is unique.",
                            )
                        )
                    else:
                        seen_routes[route] = rel
        if contract.navigation and contract.navigation.predictive_back:
            has_back = any(
                "PredictiveBackHandler" in text or "BackHandler" in text for _, text, _ in corpus.kt_files
            )
            if corpus.kt_files and not has_back:
                findings.append(
                    _make_static_finding(
                        rule_id="UD-L06-002",
                        check_id="predictive_back_presence",
                        layer_id=LayerId.L06,
                        status=LayerStatus.WARN,
                        file_path=corpus.kt_files[0][0],
                        line=1,
                        severity=AuditSeverity.LOW,
                        evidence="UDC declares predictive_back=true without BackHandler/PredictiveBackHandler reference.",
                        evidence_type=EvidenceType.STATIC_PATTERN,
                        confidence=0.75,
                        source_hash=corpus.kt_files[0][2],
                        remediation="Verify predictive back gesture support in navigation host.",
                    )
                )
        return findings, [], []

    def _eval_l07(
        self,
        corpus: _SourceCorpus,
        contract: UniDesignContract,
        hygiene_findings: Optional[List[LayerFinding]] = None,
    ) -> Tuple[List[LayerFinding], List[str], List[str]]:
        findings: List[LayerFinding] = list(hygiene_findings or [])
        seen_ids: set[str] = set()
        for comp in contract.components:
            if comp.id in seen_ids:
                findings.append(
                    _make_static_finding(
                        rule_id="UD-L07-001",
                        check_id="component_id_unique",
                        layer_id=LayerId.L07,
                        status=LayerStatus.FAIL,
                        file_path="contract",
                        line=None,
                        severity=AuditSeverity.HIGH,
                        evidence=f"Duplicate UDC component id '{comp.id}'.",
                        evidence_type=EvidenceType.CONTRACT_RULE,
                        confidence=1.0,
                        source_hash=None,
                        remediation="Give every component in UDC a unique id.",
                    )
                )
            seen_ids.add(comp.id)
        return findings, [], []

    def _eval_l08(
        self, corpus: _SourceCorpus, contract: UniDesignContract
    ) -> Tuple[List[LayerFinding], List[str], List[str]]:
        findings: List[LayerFinding] = []
        if not corpus.kt_files:
            return findings, [], []
        combined = "\n".join(text for _, text, _ in corpus.kt_files).lower()
        for st in contract.states:
            if st.lower() not in combined:
                findings.append(
                    _make_static_finding(
                        rule_id="UD-L08-001",
                        check_id="declared_state_coverage",
                        layer_id=LayerId.L08,
                        status=LayerStatus.FAIL,
                        file_path=corpus.kt_files[0][0],
                        line=1,
                        severity=AuditSeverity.HIGH,
                        evidence=f"UDC-declared screen state '{st}' not referenced in Kotlin UI sources.",
                        evidence_type=EvidenceType.STATIC_PATTERN,
                        confidence=0.85,
                        source_hash=corpus.kt_files[0][2],
                        remediation=f"Implement explicit UI state branch for '{st}' in sealed UiState.",
                    )
                )
        if "viewmodel" in combined and "savedstatehandle" not in combined:
            findings.append(
                _make_static_finding(
                    rule_id="UD-L08-002",
                    check_id="saved_state_handle",
                    layer_id=LayerId.L08,
                    status=LayerStatus.WARN,
                    file_path=corpus.kt_files[0][0],
                    line=1,
                    severity=AuditSeverity.MEDIUM,
                    evidence="ViewModel detected without SavedStateHandle for process-death state restoration.",
                    evidence_type=EvidenceType.STATIC_PATTERN,
                    confidence=0.8,
                    source_hash=corpus.kt_files[0][2],
                    remediation="Inject SavedStateHandle or persist transient screen state.",
                )
            )
        return findings, [], []

    def _eval_l09(
        self, corpus: _SourceCorpus, l09_a11y: List[LayerFinding]
    ) -> Tuple[List[LayerFinding], List[str], List[str]]:
        return list(l09_a11y), [], []

    def _eval_l10(self, corpus: _SourceCorpus) -> Tuple[List[LayerFinding], List[str], List[str]]:
        findings: List[LayerFinding] = []
        for rel, text, sha in corpus.kt_files:
            if "rememberInfiniteTransition" in text and "DurationScale" not in text and "reducedMotion" not in text:
                findings.append(
                    _make_static_finding(
                        rule_id="UD-L10-001",
                        check_id="reduced_motion_guard",
                        layer_id=LayerId.L10,
                        status=LayerStatus.WARN,
                        file_path=rel,
                        line=1,
                        severity=AuditSeverity.MEDIUM,
                        evidence="Infinite animation lacks explicit reduced-motion guard.",
                        evidence_type=EvidenceType.STATIC_PATTERN,
                        confidence=0.8,
                        source_hash=sha,
                        remediation="Respect system animator duration scale / reduced-motion preference.",
                    )
                )
        return findings, [], []

    def _eval_l11(self, corpus: _SourceCorpus) -> Tuple[List[LayerFinding], List[str], List[str]]:
        findings: List[LayerFinding] = []
        for rel, text, sha in corpus.xml_files:
            if rel.endswith("AndroidManifest.xml") and "android.permission.CAMERA" in text:
                has_rationale = any(
                    "shouldShowRequestPermissionRationale" in kt_txt or "Permission" in kt_txt
                    for _, kt_txt, _ in corpus.kt_files
                )
                if not has_rationale:
                    findings.append(
                        _make_static_finding(
                            rule_id="UD-L11-001",
                            check_id="camera_permission_rationale",
                            layer_id=LayerId.L11,
                            status=LayerStatus.WARN,
                            file_path=rel,
                            line=1,
                            severity=AuditSeverity.MEDIUM,
                            evidence="Manifest requests CAMERA permission without detectable permission rationale UI.",
                            evidence_type=EvidenceType.MANIFEST_XML,
                            confidence=0.85,
                            source_hash=sha,
                            remediation="Implement permission rationale and denied-state UI.",
                        )
                    )
        return findings, [], []

    def _eval_l12(
        self, corpus: _SourceCorpus, contract: UniDesignContract
    ) -> Tuple[List[LayerFinding], List[str], List[str]]:
        findings: List[LayerFinding] = []
        if not corpus.kt_files:
            return findings, [], []
        combined = "\n".join(text for _, text, _ in corpus.kt_files)
        if contract.security_privacy.flag_secure and "FLAG_SECURE" not in combined:
            findings.append(
                _make_static_finding(
                    rule_id="UD-L12-001",
                    check_id="flag_secure_policy",
                    layer_id=LayerId.L12,
                    status=LayerStatus.FAIL,
                    file_path=corpus.kt_files[0][0],
                    line=1,
                    severity=AuditSeverity.CRITICAL,
                    evidence="UDC requires flag_secure=true, but FLAG_SECURE is absent from Kotlin sources.",
                    evidence_type=EvidenceType.STATIC_PATTERN,
                    confidence=0.95,
                    source_hash=corpus.kt_files[0][2],
                    remediation="Set WindowManager.LayoutParams.FLAG_SECURE on sensitive screen window.",
                )
            )
        if contract.security_privacy.destructive_confirm_required and re.search(
            r"\b(?:delete|wipe|reset)\b", combined, re.IGNORECASE
        ) and "AlertDialog" not in combined and "Confirm" not in combined:
            findings.append(
                _make_static_finding(
                    rule_id="UD-L12-002",
                    check_id="destructive_confirmation",
                    layer_id=LayerId.L12,
                    status=LayerStatus.WARN,
                    file_path=corpus.kt_files[0][0],
                    line=1,
                    severity=AuditSeverity.HIGH,
                    evidence="Destructive action keywords found without AlertDialog/Confirm safeguard.",
                    evidence_type=EvidenceType.STATIC_PATTERN,
                    confidence=0.75,
                    source_hash=corpus.kt_files[0][2],
                    remediation="Add explicit confirmation dialog before destructive actions.",
                )
            )
        return findings, [], []

    def _eval_l13(
        self,
        corpus: _SourceCorpus,
        l13_a11y: List[LayerFinding],
        token_findings: List[LayerFinding],
        hygiene_findings: Optional[List[LayerFinding]] = None,
    ) -> Tuple[List[LayerFinding], List[str], List[str]]:
        findings = (
            list(l13_a11y)
            + [f for f in token_findings if f.layer_id == LayerId.L13]
            + list(hygiene_findings or [])
        )
        return findings, [], []

    def _eval_l14(self, corpus: _SourceCorpus) -> Tuple[List[LayerFinding], List[str], List[str]]:
        findings: List[LayerFinding] = []
        for rel, text, sha in corpus.kt_files:
            if "data class " in text and "UiState" in text and "@Immutable" not in text and "@Stable" not in text:
                findings.append(
                    _make_static_finding(
                        rule_id="UD-L14-001",
                        check_id="uistate_stability_annotation",
                        layer_id=LayerId.L14,
                        status=LayerStatus.WARN,
                        file_path=rel,
                        line=1,
                        severity=AuditSeverity.LOW,
                        evidence="UiState data class lacks @Immutable or @Stable Compose stability annotation.",
                        evidence_type=EvidenceType.STATIC_PATTERN,
                        confidence=0.8,
                        source_hash=sha,
                        remediation="Annotate immutable UiState models with @Immutable.",
                    )
                )
        return findings, [], []

    def _build_summary(self, layers: List[LayerAuditResult]) -> AuditSummary:
        all_findings = [f for layer in layers for f in layer.findings]
        sev_counts = {sev.value: 0 for sev in AuditSeverity}
        for f in all_findings:
            sev_counts[f.severity.value] += 1
        applicable = sum(1 for layer in layers if layer.applicable)
        not_app = sum(1 for layer in layers if layer.status == LayerStatus.NOT_APPLICABLE)
        return AuditSummary(
            total_layers=len(layers),
            applicable_layers=applicable,
            not_applicable_layers=not_app,
            pass_layers=sum(1 for layer in layers if layer.static_status == LayerStatus.PASS),
            warn_layers=sum(1 for layer in layers if layer.static_status == LayerStatus.WARN),
            fail_layers=sum(1 for layer in layers if layer.static_status == LayerStatus.FAIL),
            unverified_layers=sum(1 for layer in layers if layer.static_status == LayerStatus.UNVERIFIED),
            total_findings=len(all_findings),
            findings_by_severity=sev_counts,
            static_checks_executed=sum(layer.checks_executed for layer in layers),
            runtime_checks_verified=0,
            runtime_checks_unverified=applicable,
        )

    def _aggregate_overall_static(self, layers: List[LayerAuditResult], corpus: _SourceCorpus) -> LayerStatus:
        if not corpus.stats.supported_files:
            return LayerStatus.UNVERIFIED
        statuses = {layer.static_status for layer in layers if layer.applicable}
        if LayerStatus.FAIL in statuses:
            return LayerStatus.FAIL
        if LayerStatus.UNVERIFIED in statuses:
            return LayerStatus.UNVERIFIED
        if LayerStatus.WARN in statuses:
            return LayerStatus.WARN
        return LayerStatus.PASS


__all__ = ["LayerEvaluatorsMixin"]
