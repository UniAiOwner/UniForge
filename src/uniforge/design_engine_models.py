"""Pydantic models and curated archetype presets for UniForge DesignEngine."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from pydantic import BaseModel, Field


class DesignPatternCard(BaseModel):
    pattern_id: str
    title: str
    domain: str
    source_url: str
    typography: str = "Inter / Plus Jakarta Sans"
    motion_physics: str = "M3 Expressive Harmonic Spring"
    layout_rules: List[str] = Field(default_factory=list)
    palette_hints: List[str] = Field(default_factory=list)
    fetched_at: str
    verified: bool = True


class ColorTokens(BaseModel):
    primary: str
    on_primary: str
    secondary: str
    background: str
    surface: str
    text_primary: str
    text_secondary: str
    error: str
    success: str


class DesignSystemSpec(BaseModel):
    project_name: str
    archetype: str
    domain: str
    stack: str
    ergonomics: str
    typography: str
    corner_radius_dp: int = 16
    min_touch_target_dp: int = 48
    motion_physics: str
    colors_light: ColorTokens
    colors_dark: ColorTokens
    applied_patterns: List[str] = Field(default_factory=list)
    learned_rules: List[str] = Field(default_factory=list)
    screens: List[Dict[str, str]] = Field(default_factory=list)


class DesignAuditReport(BaseModel):
    target: str
    passed: bool
    contrast_checks: List[Dict[str, Any]] = Field(default_factory=list)
    violations: List[str] = Field(default_factory=list)


class DesignGenerateResult(BaseModel):
    spec: DesignSystemSpec
    generated_files: List[str] = Field(default_factory=list)
    audit: DesignAuditReport


ARCHETYPE_PRESETS: Dict[str, Dict[str, Any]] = {
    "TACTILE_SHOP_POS": {
        "ergonomics": "One-hand thumb-zone priority, 48dp+ tactile buttons, high-glare shop-floor legibility",
        "typography": "Plus Jakarta Sans + Tabular Numerals",
        "motion": "Crisp Spring (stiffness=500, damping=0.85)",
        "light": {
            "primary": "#0F766E",
            "secondary": "#2563EB",
            "background": "#F8FAFC",
            "surface": "#FFFFFF",
            "text_primary": "#0F172A",
            "text_secondary": "#475569",
            "error": "#DC2626",
            "success": "#15803D",
        },
        "dark": {
            "primary": "#2DD4BF",
            "secondary": "#60A5FA",
            "background": "#0B1120",
            "surface": "#111827",
            "text_primary": "#F8FAFC",
            "text_secondary": "#94A3B8",
            "error": "#F87171",
            "success": "#4ADE80",
        },
        "screens": [
            {"name": "HomeDashboard", "purpose": "Daily summary, quick actions & alerts"},
            {"name": "NewSaleScreen", "purpose": "Fast scan/search, cart & checkout"},
            {"name": "StockInScreen", "purpose": "Purchase bill inward & batch verification"},
            {"name": "CustomerKhataScreen", "purpose": "Due balances, statements & reminders"},
        ],
    },
    "PHARMACY_PRECISION": {
        "ergonomics": "Clinical clarity, GS1 scan focus, zero-ambiguity expiry/batch badges",
        "typography": "Inter + JetBrains Mono (Batch/GTIN)",
        "motion": "Smooth Clinical Spring (stiffness=400, damping=0.9)",
        "light": {
            "primary": "#0369A1",
            "secondary": "#0D9488",
            "background": "#F0F9FF",
            "surface": "#FFFFFF",
            "text_primary": "#0C4A6E",
            "text_secondary": "#475569",
            "error": "#B91C1C",
            "success": "#15803D",
        },
        "dark": {
            "primary": "#38BDF8",
            "secondary": "#2DD4BF",
            "background": "#082F49",
            "surface": "#0F172A",
            "text_primary": "#F0F9FF",
            "text_secondary": "#94A3B8",
            "error": "#FCA5A5",
            "success": "#4ADE80",
        },
        "screens": [
            {"name": "DispenseDashboard", "purpose": "Fast Rx/barcode dispense & expiry alerts"},
            {"name": "BatchInventoryScreen", "purpose": "FEFO stock, Schedule H1 & inward scan"},
            {"name": "PatientBillsScreen", "purpose": "GST tax invoices & credit khata"},
        ],
    },
    "FINTECH_LEDGER": {
        "ergonomics": "Zero-error numeric alignment, Squircle G2 cards, clear debit/credit hierarchy",
        "typography": "Inter + Tabular Numerals",
        "motion": "Harmonic Settled Spring (stiffness=380, damping=0.88)",
        "light": {
            "primary": "#1D4ED8",
            "secondary": "#059669",
            "background": "#F8FAFC",
            "surface": "#FFFFFF",
            "text_primary": "#0F172A",
            "text_secondary": "#475569",
            "error": "#DC2626",
            "success": "#047857",
        },
        "dark": {
            "primary": "#60A5FA",
            "secondary": "#34D399",
            "background": "#090D16",
            "surface": "#111827",
            "text_primary": "#F8FAFC",
            "text_secondary": "#9CA3AF",
            "error": "#F87171",
            "success": "#34D399",
        },
        "screens": [
            {"name": "LedgerOverview", "purpose": "Net balance hero card, quick entry & cashflow"},
            {"name": "TransactionsScreen", "purpose": "Filterable debit/credit journal & receipts"},
            {"name": "AnalyticsScreen", "purpose": "Category breakdown & daily closing"},
        ],
    },
    "LINEAR_MINIMAL_WORKSPACE": {
        "ergonomics": "Keyboard-friendly density, clear visual hierarchy, responsive master-detail",
        "typography": "Inter / Plus Jakarta Sans",
        "motion": "Subtle Spring (stiffness=450, damping=0.9)",
        "light": {
            "primary": "#4F46E5",
            "secondary": "#0EA5E9",
            "background": "#F9FAFB",
            "surface": "#FFFFFF",
            "text_primary": "#111827",
            "text_secondary": "#4B5563",
            "error": "#DC2626",
            "success": "#16A34A",
        },
        "dark": {
            "primary": "#818CF8",
            "secondary": "#38BDF8",
            "background": "#0B0F19",
            "surface": "#111827",
            "text_primary": "#F9FAFB",
            "text_secondary": "#9CA3AF",
            "error": "#F87171",
            "success": "#4ADE80",
        },
        "screens": [
            {"name": "WorkspaceHome", "purpose": "Primary metrics, active items & quick CTA"},
            {"name": "DetailInspector", "purpose": "Structured editor & status controls"},
            {"name": "SettingsScreen", "purpose": "Preferences, sync & access controls"},
        ],
    },
    "HIGH_CONTRAST_CLI": {
        "ergonomics": "80-column terminal clarity, accessible ANSI palette, crisp status badges",
        "typography": "JetBrains Mono / Fira Code",
        "motion": "Instant Deterministic Output",
        "light": {
            "primary": "#0E7490",
            "secondary": "#2563EB",
            "background": "#FFFFFF",
            "surface": "#F1F5F9",
            "text_primary": "#0F172A",
            "text_secondary": "#334155",
            "error": "#B91C1C",
            "success": "#15803D",
        },
        "dark": {
            "primary": "#22D3EE",
            "secondary": "#60A5FA",
            "background": "#0F172A",
            "surface": "#1E293B",
            "text_primary": "#F8FAFC",
            "text_secondary": "#CBD5E1",
            "error": "#F87171",
            "success": "#4ADE80",
        },
        "screens": [
            {"name": "StatusDashboard", "purpose": "Rich status tables, health & task progress"},
            {"name": "InteractiveWizard", "purpose": "Step-by-step validated CLI prompts"},
        ],
    },
}

BUILTIN_LEARNED_PATTERNS: List[Dict[str, Any]] = [
    {
        "pattern_id": "m3-expressive-squircle-2026",
        "title": "Material 3 Expressive Harmonic Springs & Squircle G2",
        "domain": "MOBILE_UI",
        "source_url": "https://m3.material.io",
        "typography": "Plus Jakarta Sans + Tabular Numerals",
        "motion_physics": "Harmonic Spring (no mechanical cubic-bezier)",
        "layout_rules": [
            "Enforce 48x48dp minimum interactive bounds",
            "Use Modifier.weight(1f) on flexible Row text to prevent truncation",
            "Use 16dp-24dp continuous rounded corners (Squircle G2)",
        ],
        "palette_hints": ["#0F766E", "#2563EB", "#F8FAFC"],
    },
    {
        "pattern_id": "liquid-glass-surface-2026",
        "title": "Liquid Glass / NeuGlass Edge Highlight Physics",
        "domain": "PREMIUM_SURFACES",
        "source_url": "https://developer.android.com/develop/ui/compose",
        "typography": "Inter Display + Tabular Numerals",
        "motion_physics": "Damped Spring Surface Elevation",
        "layout_rules": [
            "Maintain >= 4.5:1 foreground contrast over translucent surfaces",
            "Limit frosted glass layers to navigation bars and hero overlays",
        ],
        "palette_hints": ["#4F46E5", "#0EA5E9", "#0B0F19"],
    },
]

CURATED_DESIGN_FEEDS: List[Tuple[str, str, str]] = [
    ("Material 3 Guidelines", "MOBILE_UI", "https://m3.material.io"),
    ("Android Compose Design Systems", "MOBILE_UI", "https://developer.android.com/develop/ui/compose/designsystems/material3"),
    ("Tailwind CSS Theme Tokens", "WEB_UI", "https://tailwindcss.com/docs/theme"),
]


__all__ = [
    "ARCHETYPE_PRESETS",
    "BUILTIN_LEARNED_PATTERNS",
    "CURATED_DESIGN_FEEDS",
    "ColorTokens",
    "DesignAuditReport",
    "DesignGenerateResult",
    "DesignPatternCard",
    "DesignSystemSpec",
]
