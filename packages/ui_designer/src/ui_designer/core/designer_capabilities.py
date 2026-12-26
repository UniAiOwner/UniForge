"""Canonical capability declarations for UniUiDesigner."""

from __future__ import annotations

from typing import List

from ui_designer.core.models import CapabilityEntry, CapabilityStatus


def get_canonical_capabilities() -> List[CapabilityEntry]:
    """Return honest capability status across P1–P7."""
    return [
        CapabilityEntry(
            name="udc_v1_validation",
            phase="P1",
            status=CapabilityStatus.IMPLEMENTED,
            detail="Strict Pydantic v2 UDC v1.0 schema, version check, JSON/YAML serialization.",
        ),
        CapabilityEntry(
            name="wcag_color_engine",
            phase="P1",
            status=CapabilityStatus.IMPLEMENTED,
            detail="Deterministic sRGB relative luminance, contrast ratio, and auto-heal.",
        ),
        CapabilityEntry(
            name="legacy_design_engine_facade",
            phase="P1",
            status=CapabilityStatus.IMPLEMENTED,
            detail="Backward-compatible DesignEngine API and uniforge design CLI.",
        ),
        CapabilityEntry(
            name="14_layer_audit_engine",
            phase="P2",
            status=CapabilityStatus.IMPLEMENTED,
            detail="Deterministic L01-L14 static audit engine with UDC applicability and evidence model.",
        ),
        CapabilityEntry(
            name="static_accessibility_analysis",
            phase="P2",
            status=CapabilityStatus.IMPLEMENTED,
            detail="Static contrast, Compose semantics, 48dp bounds, RTL, and typography checks (runtime UNVERIFIED).",
        ),
        CapabilityEntry(
            name="audit_report_generation",
            phase="P2",
            status=CapabilityStatus.IMPLEMENTED,
            detail="Deterministic JSON and Markdown 14-layer audit reports.",
        ),
        CapabilityEntry(
            name="product_context_engine",
            phase="P3",
            status=CapabilityStatus.IMPLEMENTED,
            detail="Deterministic E01 domain, persona, workflow, and layer-applicability classifier.",
        ),
        CapabilityEntry(
            name="design_research_and_learning",
            phase="P3",
            status=CapabilityStatus.IMPLEMENTED,
            detail="E02 provenance-enforced research, prompt-injection sanitizer, and offline seed library.",
        ),
        CapabilityEntry(
            name="four_tier_dtcg_design_system",
            phase="P3",
            status=CapabilityStatus.IMPLEMENTED,
            detail="E03 W3C DTCG 2025.10 4-tier tokens, alias/cycle checks, typography, and components.",
        ),
        CapabilityEntry(
            name="visual_reference_intelligence",
            phase="P3",
            status=CapabilityStatus.IMPLEMENTED,
            detail="E04 deterministic PNG/JPEG/SVG palette and geometric region extraction (no VLM/OCR).",
        ),
        CapabilityEntry(
            name="design_composition_and_udc_bundles",
            phase="P3",
            status=CapabilityStatus.IMPLEMENTED,
            detail="E05 multi-screen topology, state contracts, and P1-validated UDCBundle synthesis.",
        ),
        CapabilityEntry(
            name="controlled_evolution_and_memory_sync",
            phase="P3",
            status=CapabilityStatus.PARTIAL,
            detail="E06 proposals & provenance-gated DesignKnowledgeSink implemented; full UniMemory/UniGov adapters in P6.",
        ),
        CapabilityEntry(
            name="android_compose_compiler",
            phase="P4",
            status=CapabilityStatus.IMPLEMENTED,
            detail="UDC-driven multi-screen Kotlin/Jetpack Compose compiler with Theme, Components, Navigation, MVI, Adaptive & OS Shell.",
        ),
        CapabilityEntry(
            name="visual_qa_and_runtime_verification",
            phase="P5",
            status=CapabilityStatus.PARTIAL,
            detail="P5 environment, build gate, screenshot, pixel-diff, privacy & L01-L14 evidence pipeline implemented; live device/Gradle execution depends on host environment.",
        ),
        CapabilityEntry(
            name="cross_pillar_adapters",
            phase="P6",
            status=CapabilityStatus.IMPLEMENTED,
            detail="P6 typed integration registry, 11 ecosystem adapters, and fail-closed workflow orchestrator.",
        ),
    ]


__all__ = ["get_canonical_capabilities"]
