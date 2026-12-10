"""E01: Product & User Context Engine (`WS-03`)."""

from __future__ import annotations

import hashlib
from typing import Dict, List, Optional, Tuple

from uniforge.ui_designer.architecture.layers import list_canonical_layers
from uniforge.ui_designer.core.intelligence_models import (
    EngineMetadata,
    EngineStatus,
    ProductPersona,
    RichProductContext,
    UserWorkflow,
)
from uniforge.ui_designer.core.models import LayerId, TargetPlatform

_DOMAIN_RULES: Tuple[Tuple[str, str, str, Tuple[str, ...]], ...] = (
    ("PHARMACY", "PHARMACY", "PHARMACY_PRECISION", ("pharmacy", "medicine", "batch", "fefo", "expiry", "rx", "tablet")),
    ("RETAIL_POS", "POS", "TACTILE_SHOP_POS", ("pos", "retail", "shop", "showroom", "billing", "cart", "inventory", "khata")),
    ("FINTECH", "FINTECH", "FINTECH_LEDGER", ("fintech", "ledger", "accounting", "invoice", "gst", "payment", "paise", "debit", "credit")),
    ("CLI", "CLI", "HIGH_CONTRAST_CLI", ("cli", "terminal", "console", "tui", "command-line", "developer tool")),
    ("WORKSPACE", "WORKSPACE", "LINEAR_MINIMAL_WORKSPACE", ("workspace", "dashboard", "notes", "tasks", "kanban", "crm", "admin")),
)

_HARDWARE_KEYWORDS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("barcode_scanner", ("barcode", "scanner", "qr", "datamatrix", "gs1", "imei")),
    ("receipt_printer", ("printer", "esc/pos", "escpos", "thermal", "receipt")),
    ("camera", ("camera", "camerax", "photo", "ocr")),
)


class ProductContextEngine:
    """Deterministic product & user context classifier reusing P2 canonical layers."""

    ENGINE_ID = "E01_PRODUCT_CONTEXT"
    ENGINE_VERSION = "1.0.0"

    def analyze(
        self,
        description: str,
        *,
        project_name: str = "UniApp",
        domain_hint: Optional[str] = None,
        platforms: Optional[List[TargetPlatform]] = None,
        offline_first: Optional[bool] = None,
        explicit_exclusions: Optional[Dict[LayerId, str]] = None,
    ) -> RichProductContext:
        """Classify product requirements into a typed RichProductContext."""
        cleaned = (description or "").strip()
        lowered = cleaned.lower()
        input_hash = hashlib.sha256(f"{project_name}:{cleaned}:{domain_hint or ''}".encode("utf-8")).hexdigest()[:16]

        matched_domain = "GENERAL"
        matched_category = "GENERAL"
        matched_archetype = "LINEAR_MINIMAL_WORKSPACE"
        assumptions: List[str] = []
        missing_info: List[str] = []
        warnings: List[str] = []
        confidence = 0.45

        for domain, category, archetype, keywords in _DOMAIN_RULES:
            if any(kw in lowered for kw in keywords):
                matched_domain = domain
                matched_category = category
                matched_archetype = archetype
                confidence = 0.85
                break

        if domain_hint:
            hint_norm = domain_hint.strip().upper()
            if matched_domain != "GENERAL" and hint_norm not in {matched_domain, matched_category}:
                warnings.append(
                    f"Explicit domain_hint '{hint_norm}' differs from inferred '{matched_domain}'; honoring explicit hint."
                )
            for domain, category, archetype, _ in _DOMAIN_RULES:
                if hint_norm in {domain, category}:
                    matched_domain = domain
                    matched_category = category
                    matched_archetype = archetype
                    confidence = max(confidence, 0.85)
                    break

        if matched_domain == "GENERAL":
            assumptions.append(
                "Prompt was ambiguous or domain-neutral; fell back deterministically to LINEAR_MINIMAL_WORKSPACE."
            )
            missing_info.append("Confirm target business domain (POS, Pharmacy, Fintech, Workspace, or CLI).")
            confidence = 0.45

        inferred_offline = offline_first if offline_first is not None else any(
            kw in lowered for kw in ("offline", "local-first", "room", "sqlite", "no internet")
        )
        if offline_first is None and not inferred_offline:
            assumptions.append("Connectivity not specified; defaulted offline_first=false.")

        hw_deps = [
            hw for hw, kws in _HARDWARE_KEYWORDS if any(kw in lowered for kw in kws)
        ]

        target_platforms = list(platforms) if platforms else (
            [TargetPlatform.CLI] if matched_domain == "CLI" else [TargetPlatform.ANDROID]
        )
        form_factors = ["compact"] if target_platforms == [TargetPlatform.CLI] else ["compact", "medium", "expanded"]

        personas, workflows = self._extract_personas_and_workflows(matched_domain, inferred_offline)

        security_constraints: List[str] = []
        if matched_domain in {"FINTECH", "PHARMACY"} or any(k in lowered for k in ("pin", "auth", "biometric", "password")):
            security_constraints.append("sensitive_screen_flag_secure_recommended")

        excluded_layers: Dict[LayerId, str] = dict(explicit_exclusions or {})
        if not hw_deps and LayerId.L11 not in excluded_layers:
            excluded_layers[LayerId.L11] = "No camera, scanner, or hardware peripheral requirements declared."

        all_layers = [layer.layer_id for layer in list_canonical_layers()]
        applicable_layers = [lid for lid in all_layers if lid not in excluded_layers]

        status = EngineStatus.SUCCESS if matched_domain != "GENERAL" else EngineStatus.PARTIAL
        return RichProductContext(
            project_name=project_name.strip() or "UniApp",
            domain=matched_domain,
            category=matched_category,
            archetype=matched_archetype,
            offline_first=inferred_offline,
            platforms=target_platforms,
            form_factors=form_factors,
            personas=personas,
            workflows=workflows,
            hardware_dependencies=hw_deps,
            security_constraints=security_constraints,
            applicable_layers=applicable_layers,
            excluded_layers=excluded_layers,
            assumptions=assumptions,
            missing_information=missing_info,
            confidence=confidence,
            metadata=EngineMetadata(
                engine_id=self.ENGINE_ID,
                engine_version=self.ENGINE_VERSION,
                operation_id=f"ctx-{input_hash}",
                status=status,
                input_hash=input_hash,
                assumptions=assumptions,
                warnings=warnings,
                limitations=["Deterministic keyword & hint classifier; semantic nuances require human confirmation."],
            ),
        )

    def _extract_personas_and_workflows(
        self, domain: str, offline_first: bool
    ) -> Tuple[List[ProductPersona], List[UserWorkflow]]:
        if domain == "RETAIL_POS":
            return (
                [ProductPersona(persona_id="cashier", role="Shop Operator", primary_goals=["Fast billing", "Stock check"])],
                [
                    UserWorkflow(workflow_id="wf_sale", name="New Sale & Payment", priority="critical", offline_capable=offline_first),
                    UserWorkflow(workflow_id="wf_stock", name="Stock Summary", priority="primary", offline_capable=offline_first),
                ],
            )
        if domain == "PHARMACY":
            return (
                [ProductPersona(persona_id="pharmacist", role="Pharmacist", primary_goals=["Accurate dispensing", "Expiry FEFO"])],
                [
                    UserWorkflow(workflow_id="wf_dispense", name="Dispense & Batch Scan", priority="critical", offline_capable=offline_first),
                    UserWorkflow(workflow_id="wf_expiry", name="Expiry Alert Review", priority="primary", offline_capable=offline_first),
                ],
            )
        if domain == "FINTECH":
            return (
                [ProductPersona(persona_id="accountant", role="Accountant", primary_goals=["Ledger accuracy", "Settlement"])],
                [
                    UserWorkflow(workflow_id="wf_ledger", name="Ledger Overview", priority="critical", offline_capable=offline_first),
                    UserWorkflow(workflow_id="wf_entry", name="Journal Entry", priority="primary", offline_capable=offline_first),
                ],
            )
        return (
            [ProductPersona(persona_id="operator", role="Primary User", primary_goals=["Task completion"])],
            [UserWorkflow(workflow_id="wf_home", name="Workspace Home", priority="primary", offline_capable=offline_first)],
        )
