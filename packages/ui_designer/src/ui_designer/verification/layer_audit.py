"""Deterministic 14-Layer Static Audit Engine (`WS-04` - `WS-06`)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Tuple

from ui_designer.architecture.layers import CANONICAL_LAYERS
from ui_designer.core.contracts import UniDesignContract, validate_udc
from ui_designer.core.models import (
    AuditReport,
    LayerAuditResult,
    LayerDefinition,
    LayerFinding,
    LayerId,
    LayerStatus,
    RequirementLevel,
)
from ui_designer.verification.accessibility import AccessibilityStaticAnalyzer
from ui_designer.verification.compose_hygiene import ComposeHygieneAnalyzer
from ui_designer.verification.layer_audit_corpus import (
    _DEFAULT_MAX_FILE_BYTES,
    _IGNORED_DIRS,
    _ROUTE_DEF_RE,
    _SUPPORTED_EXTENSIONS,
    _SourceCorpus,
    _aggregate_static_status,
    _make_static_finding,
    _sha256_bytes,
)
from ui_designer.verification.layer_audit_evaluators import LayerEvaluatorsMixin


class LayerAuditEngine(LayerEvaluatorsMixin):
    """Deterministic 14-Layer Static Audit Engine with strict static/runtime separation."""

    def __init__(self, max_file_bytes: int = _DEFAULT_MAX_FILE_BYTES) -> None:
        self.max_file_bytes = max_file_bytes
        self.accessibility = AccessibilityStaticAnalyzer()
        self.compose_hygiene = ComposeHygieneAnalyzer()

    def audit(
        self,
        contract: UniDesignContract,
        target_path: Path,
    ) -> AuditReport:
        """Audit `target_path` against `contract` across all 14 canonical layers."""
        validation = validate_udc(contract)
        if not validation.valid:
            raise ValueError(f"Invalid UDC contract: {'; '.join(validation.errors)}")

        resolved_root = Path(target_path).resolve(strict=True)
        if not resolved_root.is_dir():
            raise NotADirectoryError(f"Audit target is not a directory: {target_path}")

        corpus = _SourceCorpus(resolved_root, max_file_bytes=self.max_file_bytes)
        token_findings = self.accessibility.analyze_tokens_contrast(corpus.token_files, contract)
        kt_a11y = self.accessibility.analyze_kotlin_accessibility(corpus.kt_files, contract)
        hygiene_by_layer = self.compose_hygiene.analyze(corpus.kt_files, contract)

        evaluators: Dict[LayerId, Callable[[LayerDefinition], Tuple[List[LayerFinding], List[str], List[str]]]] = {
            LayerId.L01: lambda d: self._eval_l01(corpus),
            LayerId.L02: lambda d: self._eval_l02(corpus, contract, token_findings, hygiene_by_layer.get(LayerId.L02, [])),
            LayerId.L03: lambda d: self._eval_l03(corpus, kt_a11y.get(LayerId.L03, [])),
            LayerId.L04: lambda d: self._eval_l04(corpus),
            LayerId.L05: lambda d: self._eval_l05(corpus, contract),
            LayerId.L06: lambda d: self._eval_l06(corpus, contract),
            LayerId.L07: lambda d: self._eval_l07(corpus, contract, hygiene_by_layer.get(LayerId.L07, [])),
            LayerId.L08: lambda d: self._eval_l08(corpus, contract),
            LayerId.L09: lambda d: self._eval_l09(corpus, kt_a11y.get(LayerId.L09, [])),
            LayerId.L10: lambda d: self._eval_l10(corpus),
            LayerId.L11: lambda d: self._eval_l11(corpus),
            LayerId.L12: lambda d: self._eval_l12(corpus, contract),
            LayerId.L13: lambda d: self._eval_l13(corpus, kt_a11y.get(LayerId.L13, []), token_findings, hygiene_by_layer.get(LayerId.L13, [])),
            LayerId.L14: lambda d: self._eval_l14(corpus),
        }

        layer_results: List[LayerAuditResult] = []
        all_unsupported: List[str] = []
        for layer_def in CANONICAL_LAYERS:
            lid = layer_def.layer_id
            if lid in contract.architecture.excluded_layers:
                reason = contract.architecture.excluded_layers[lid]
                layer_results.append(
                    LayerAuditResult(
                        layer_id=lid,
                        layer_name=layer_def.name,
                        applicable=False,
                        exclusion_reason=reason,
                        status=LayerStatus.NOT_APPLICABLE,
                        static_status=LayerStatus.NOT_APPLICABLE,
                        runtime_status=LayerStatus.NOT_APPLICABLE,
                        findings=[],
                        checks_executed=0,
                    )
                )
                continue

            findings, unsupported, limitations = evaluators[lid](layer_def)
            default_status = LayerStatus.PASS if corpus.stats.supported_files else LayerStatus.UNVERIFIED
            static_status = _aggregate_static_status(findings, default_when_empty=default_status)
            runtime_status = LayerStatus.UNVERIFIED
            overall_layer_status = static_status if static_status != LayerStatus.PASS else LayerStatus.PASS

            all_unsupported.extend(unsupported)
            layer_results.append(
                LayerAuditResult(
                    layer_id=lid,
                    layer_name=layer_def.name,
                    applicable=True,
                    status=overall_layer_status,
                    static_status=static_status,
                    runtime_status=runtime_status,
                    findings=sorted(findings, key=lambda f: (f.file_path, f.line or 0, f.rule_id)),
                    checks_executed=len(layer_def.static_checks),
                    unsupported_checks=unsupported,
                    limitations=limitations + [f"Runtime checks UNVERIFIED in P2 static audit: {', '.join(layer_def.runtime_checks)}"],
                )
            )

        summary = self._build_summary(layer_results)
        all_findings = [f for layer in layer_results for f in layer.findings]
        psychology_score = self.compose_hygiene.score_psychology_rubric(
            corpus.kt_files, contract, all_findings=all_findings
        )
        static_overall = self._aggregate_overall_static(layer_results, corpus)
        runtime_required = (
            contract.verification.visual_regression == RequirementLevel.REQUIRED
            or contract.verification.runtime_ui_test == RequirementLevel.REQUIRED
        )
        if static_overall == LayerStatus.FAIL:
            overall = LayerStatus.FAIL
        elif runtime_required or static_overall == LayerStatus.UNVERIFIED:
            overall = LayerStatus.UNVERIFIED
        elif static_overall == LayerStatus.WARN:
            overall = LayerStatus.WARN
        else:
            overall = LayerStatus.PASS

        global_limitations = [
            "Static audit does NOT certify runtime behavior (TalkBack, IME layout, process death, frame timing, visual diff).",
        ]
        if corpus.stats.unreadable_files:
            global_limitations.append(f"Unreadable/oversized files skipped: {len(corpus.stats.unreadable_files)}")
        if corpus.stats.unsupported_files:
            global_limitations.append(f"Unsupported non-Android/token files ignored: {len(corpus.stats.unsupported_files)}")

        return AuditReport(
            audit_id=f"audit-{corpus.stats.source_tree_hash or 'empty'}",
            contract_id=contract.contract_id,
            contract_version=contract.contract_version,
            target_path=resolved_root.name,
            timestamp=datetime.now(timezone.utc).isoformat(),
            overall_status=overall,
            static_overall_status=static_overall,
            runtime_overall_status=LayerStatus.UNVERIFIED,
            discovery=corpus.stats,
            layers=layer_results,
            summary=summary,
            psychology_score=psychology_score,
            unsupported_checks=sorted(set(all_unsupported)),
            limitations=global_limitations,
        )


__all__ = [
    "LayerAuditEngine",
    "LayerEvaluatorsMixin",
    "_DEFAULT_MAX_FILE_BYTES",
    "_IGNORED_DIRS",
    "_ROUTE_DEF_RE",
    "_SUPPORTED_EXTENSIONS",
    "_SourceCorpus",
    "_aggregate_static_status",
    "_make_static_finding",
    "_sha256_bytes",
]
