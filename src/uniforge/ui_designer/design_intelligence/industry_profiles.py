"""ODI-2: 15 Industry-Specific Design Profiles & 40 Materially Distinct Design Directions."""

from __future__ import annotations

from typing import List

from pydantic import BaseModel, ConfigDict, Field, StrictStr

from uniforge.ui_designer.design_intelligence.models import DesignDirectionProfile


class IndustryDesignProfile(BaseModel):
    """Domain-specific UX, density, error-risk, and visual language guidance."""

    model_config = ConfigDict(extra="forbid")

    industry_id: StrictStr
    name: StrictStr
    typical_users: List[StrictStr]
    core_workflows: List[StrictStr]
    recommended_density: StrictStr
    error_risks: List[StrictStr]
    recommended_directions: List[DesignDirectionProfile]
    key_rules: List[StrictStr] = Field(default_factory=list)


class DistinctDesignDirection(BaseModel):
    """Materially distinct design direction combining grammar, grid, type, palette, and domain."""

    model_config = ConfigDict(extra="forbid")

    direction_id: StrictStr
    name: StrictStr
    base_profile: DesignDirectionProfile
    industry: StrictStr
    composition: StrictStr
    navigation: StrictStr
    density: StrictStr
    surface: StrictStr
    palette_id: StrictStr
    typography_scale_id: StrictStr


def get_15_industry_profiles() -> List[IndustryDesignProfile]:
    specs = [
        ("pharmacy", "Pharmacy Management", ["Pharmacist", "Dispenser"], ["GS1 Scan", "Batch Expiry", "Billing"], "compact", ["Wrong batch/expiry dispensed"], [DesignDirectionProfile.ENTERPRISE_PRO, DesignDirectionProfile.ACCESSIBILITY_FIRST], ["Tabular GTIN/batch codes", "High-contrast expiry alerts"]),
        ("retail_erp", "Retail ERP", ["Store Owner", "Accountant"], ["Stock In", "Purchase Bill", "GST Reports"], "compact", ["Invoice total misread"], [DesignDirectionProfile.ENTERPRISE_PRO, DesignDirectionProfile.DATA_DENSE], ["Integer Paise tabular alignment"]),
        ("pos", "Point of Sale", ["Cashier", "Floor Staff"], ["Barcode Scan", "Cart", "Split Payment"], "balanced", ["Mis-tapped tender button"], [DesignDirectionProfile.SOFT_DEPTH, DesignDirectionProfile.COMMERCE_PREMIUM], ["56dp+ thumb-zone CTA tiles"]),
        ("fintech", "Fintech", ["Consumer", "Trader"], ["Transfers", "Portfolio", "Statements"], "balanced", ["Unclear fee/amount"], [DesignDirectionProfile.PREMIUM_MINIMAL, DesignDirectionProfile.DARK_PROFESSIONAL], ["Strict tabular currency & confirmation dialog"]),
        ("banking", "Banking", ["Retail Customer", "Auditor"], ["Account Summary", "Bill Pay", "KYC"], "spacious", ["Phishing/accidental transfer"], [DesignDirectionProfile.ACCESSIBILITY_FIRST, DesignDirectionProfile.PREMIUM_MINIMAL], ["7:1 contrast & explicit step confirmation"]),
        ("healthcare", "Healthcare", ["Clinician", "Patient"], ["Vitals", "Appointments", "Prescriptions"], "balanced", ["Missed abnormal lab value"], [DesignDirectionProfile.ORGANIC_MODERN, DesignDirectionProfile.ACCESSIBILITY_FIRST], ["Icon+text status (never color-only)"]),
        ("analytics", "Analytics", ["Analyst", "Executive"], ["KPIs", "Cohorts", "Drill-down"], "high_density", ["Misleading chart scale"], [DesignDirectionProfile.DATA_DENSE, DesignDirectionProfile.EXPRESSIVE_MODERN], ["Progressive drill-down & zero-baseline charts"]),
        ("devtools", "Developer Tools", ["Software Engineer", "SRE"], ["Logs", "Builds", "Command Palette"], "high_density", ["Destructive prod action"], [DesignDirectionProfile.DARK_PROFESSIONAL, DesignDirectionProfile.DATA_DENSE], ["Keyboard-first Cmd+K & monospace alignment"]),
        ("project_management", "Project Management", ["PM", "Team Lead"], ["Kanban", "Sprints", "Timeline"], "balanced", ["Lost task status"], [DesignDirectionProfile.EXPRESSIVE_MODERN, DesignDirectionProfile.ENTERPRISE_PRO], ["Clear status badges & drag/keyboard parity"]),
        ("field_operations", "Field Operations", ["Field Tech", "Dispatcher"], ["Task List", "Offline Sync", "Check-in"], "balanced", ["Outdoor glare & offline data loss"], [DesignDirectionProfile.ENTERPRISE_PRO, DesignDirectionProfile.DARK_PROFESSIONAL], ["Offline banner + high-glare contrast"]),
        ("ecommerce", "Ecommerce", ["Shopper", "Merchandiser"], ["Catalog", "Product Detail", "Checkout"], "spacious", ["Hidden shipping/cart friction"], [DesignDirectionProfile.COMMERCE_PREMIUM, DesignDirectionProfile.EDITORIAL], ["Sticky cart CTA & clear price hierarchy"]),
        ("media", "Media & Streaming", ["Viewer", "Listener"], ["Browse", "Player", "Playlists"], "spacious", ["Text unreadable over artwork"], [DesignDirectionProfile.GLASS_MODERN, DesignDirectionProfile.EXPRESSIVE_MODERN], ["Scrims behind media titles + Reduce Transparency fallback"]),
        ("publishing", "Publishing & Editorial", ["Reader", "Editor"], ["Long-form Read", "Archive", "Search"], "spacious", ["Line length > 75ch"], [DesignDirectionProfile.EDITORIAL, DesignDirectionProfile.PREMIUM_MINIMAL], ["Optimal 60-70ch measure & 1.5x line height"]),
        ("public_services", "Public Services", ["Citizen", "Caseworker"], ["Applications", "Status", "Forms"], "spacious", ["Form abandonment"], [DesignDirectionProfile.ACCESSIBILITY_FIRST, DesignDirectionProfile.PREMIUM_MINIMAL], ["GOV.UK one-thing-per-page & explicit error summary"]),
        ("industrial", "Industrial Operations", ["Plant Operator"], ["Telemetry", "Alarms", "Overrides"], "high_density", ["Missed critical alarm"], [DesignDirectionProfile.DATA_DENSE, DesignDirectionProfile.ACCESSIBILITY_FIRST], ["64dp glove-friendly emergency targets"]),
    ]
    return [
        IndustryDesignProfile(
            industry_id=iid,
            name=name,
            typical_users=users,
            core_workflows=flows,
            recommended_density=dens,
            error_risks=risks,
            recommended_directions=dirs,
            key_rules=rules,
        )
        for iid, name, users, flows, dens, risks, dirs, rules in specs
    ]


def build_40_design_directions() -> List[DistinctDesignDirection]:
    """Produce 40 materially distinct design directions across visual grammars, grids, and industries."""
    compositions = ["single_column", "bento_grid", "master_detail", "dense_table", "pos_split", "editorial_split"]
    navs = ["bottom_bar", "navigation_rail", "persistent_sidebar", "top_tabs", "command_palette"]
    densities = ["spacious", "balanced", "compact", "high_density"]
    surfaces = ["flat_hairline", "tonal_elevated", "soft_depth_bevel", "frosted_glass", "hard_brutalist_border"]
    palettes = [
        "warm_neutrals_light", "cool_neutrals_light", "earth_tones_light", "botanical_greens_light",
        "ocean_blues_light", "indigo_violet_light", "warm_terracotta_light", "coral_rose_light",
        "amber_gold_light", "muted_pro_light", "teal_clinical_light", "emerald_fintech_dark",
        "obsidian_cyan_dark", "high_contrast_mono_light", "crimson_brutalist_light", "a11y_max_high_contrast",
    ]
    typographies = ["type_clinical_tabular", "type_expressive_editorial", "type_a11y_large", "type_minimal_swiss"]
    industries = [p.industry_id for p in get_15_industry_profiles()]
    profiles = list(DesignDirectionProfile)

    directions: List[DistinctDesignDirection] = []
    for idx in range(40):
        prof = profiles[idx % len(profiles)]
        comp = compositions[idx % len(compositions)]
        nav = navs[(idx // 2) % len(navs)]
        dens = densities[(idx // 3) % len(densities)]
        surf = surfaces[(idx // 4) % len(surfaces)]
        pal = palettes[idx % len(palettes)]
        typ = typographies[idx % len(typographies)]
        ind = industries[idx % len(industries)]
        directions.append(
            DistinctDesignDirection(
                direction_id=f"DIR-{idx + 1:02d}",
                name=f"{prof.value.replace('_', ' ').title()} · {ind.replace('_', ' ').title()} ({comp})",
                base_profile=prof,
                industry=ind,
                composition=comp,
                navigation=nav,
                density=dens,
                surface=surf,
                palette_id=pal,
                typography_scale_id=typ,
            )
        )
    return directions
