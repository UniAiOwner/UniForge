"""UniForge Design & Learning Engine: Context-driven UI/UX compiler, WCAG contrast math, and online pattern learner."""

from __future__ import annotations

import hashlib
import html
import json
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel, Field


def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) == 3:
        cleaned = "".join(ch * 2 for ch in cleaned)
    if len(cleaned) != 6 or not re.fullmatch(r"[0-9a-fA-F]{6}", cleaned):
        raise ValueError(f"Invalid hex color: {hex_color}")
    return int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16)


def _rgb_to_hex(r: int, g: int, b: int) -> str:
    return f"#{max(0, min(255, r)):02X}{max(0, min(255, g)):02X}{max(0, min(255, b)):02X}"


def relative_luminance(hex_color: str) -> float:
    """Compute WCAG 2.2 relative luminance in [0.0, 1.0]."""
    r, g, b = _hex_to_rgb(hex_color)
    channels = []
    for c in (r / 255.0, g / 255.0, b / 255.0):
        channels.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    """Compute WCAG 2.2 contrast ratio between foreground and background hex colors."""
    l1 = relative_luminance(fg_hex)
    l2 = relative_luminance(bg_hex)
    lighter, darker = max(l1, l2), min(l1, l2)
    return round((lighter + 0.05) / (darker + 0.05), 2)


def ensure_contrast(fg_hex: str, bg_hex: str, min_ratio: float = 4.5) -> str:
    """Adjust foreground brightness deterministically until contrast_ratio >= min_ratio."""
    if contrast_ratio(fg_hex, bg_hex) >= min_ratio:
        return fg_hex.upper()
    bg_lum = relative_luminance(bg_hex)
    r, g, b = _hex_to_rgb(fg_hex)
    # Darken on light backgrounds, lighten on dark backgrounds
    step_toward = (0, 0, 0) if bg_lum > 0.4 else (255, 255, 255)
    for step in range(1, 26):
        t = step / 25.0
        nr = int(round(r + (step_toward[0] - r) * t))
        ng = int(round(g + (step_toward[1] - g) * t))
        nb = int(round(b + (step_toward[2] - b) * t))
        candidate = _rgb_to_hex(nr, ng, nb)
        if contrast_ratio(candidate, bg_hex) >= min_ratio:
            return candidate
    return "#0F172A" if bg_lum > 0.4 else "#F8FAFC"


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


class DesignLearningEngine:
    """Learns verified UI/UX patterns from trusted online docs and syncs to UniMemory."""

    def __init__(self, repo_root: Optional[Path] = None):
        self.root = Path(repo_root).resolve() if repo_root else Path.cwd().resolve()
        self.store_path = self.root / ".unigov" / "design_knowledge.json"
        self.global_store_path = Path.home() / ".unicortex" / "design_knowledge.json"

    def load_patterns(self, include_global: bool = True) -> List[DesignPatternCard]:
        merged: Dict[str, DesignPatternCard] = {}
        paths = [self.global_store_path, self.store_path] if include_global else [self.store_path]
        for p in paths:
            if not p.is_file():
                continue
            try:
                raw = json.loads(p.read_text(encoding="utf-8"))
                for item in raw:
                    card = DesignPatternCard.model_validate(item)
                    merged[card.pattern_id] = card
            except Exception:
                continue
        return list(merged.values())

    def save_patterns(self, patterns: List[DesignPatternCard]) -> None:
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        dedup: Dict[str, DesignPatternCard] = {p.pattern_id: p for p in patterns}
        payload = [p.model_dump() for p in dedup.values()]
        self.store_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    @staticmethod
    def _extract_pattern_from_text(text: str, title: str, domain: str, source_url: str) -> DesignPatternCard:
        clean_text = html.unescape(re.sub(r"<[^>]+>", " ", text))
        clean_text = re.sub(r"\s+", " ", clean_text).strip()
        hexes = list(dict.fromkeys(re.findall(r"#[0-9A-Fa-f]{6}\b", clean_text)))[:6]
        rules: List[str] = []
        lower = clean_text.lower()
        if "contrast" in lower or "accessibility" in lower or "wcag" in lower:
            rules.append("Verify >= 4.5:1 foreground-to-background contrast")
        if "spring" in lower or "motion" in lower or "animation" in lower:
            rules.append("Prefer spring physics over linear duration easing")
        if "token" in lower or "theme" in lower or "variable" in lower:
            rules.append("Bind UI colors/spacing to semantic design tokens")
        if "responsive" in lower or "adaptive" in lower or "breakpoint" in lower:
            rules.append("Support compact phone and expanded tablet breakpoints")
        if not rules:
            rules.append("Enforce clean hierarchy, 48dp touch targets, and semantic color tokens")

        pid = hashlib.sha256(f"{source_url}:{title}".encode("utf-8")).hexdigest()[:12]
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return DesignPatternCard(
            pattern_id=f"pat-{pid}",
            title=title[:120],
            domain=domain,
            source_url=source_url,
            layout_rules=rules,
            palette_hints=hexes,
            fetched_at=now,
            verified=True,
        )

    def _sync_to_unimemory(self, card: DesignPatternCard) -> None:
        try:
            from unimemory.engine import MemoryEngine

            eng = MemoryEngine()
            eng.store_fact(
                subject=f"DesignPattern:{card.pattern_id}",
                predicate="teaches_ui_rule",
                target_object=f"{card.title} | {'; '.join(card.layout_rules)}",
                confidence=0.95,
            )
        except Exception:
            pass

    def learn_from_url(
        self, url: str, title: str = "Online Design Reference", domain: str = "GENERAL_UI", timeout: int = 8
    ) -> Optional[DesignPatternCard]:
        req = urllib.request.Request(url, headers={"User-Agent": "UniForge-DesignLearner/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read(250_000).decode("utf-8", errors="ignore")
        except (urllib.error.URLError, TimeoutError, ValueError, OSError):
            return None

        title_m = re.search(r"<title[^>]*>(.*?)</title>", raw, re.IGNORECASE | re.DOTALL)
        parsed_title = html.unescape(title_m.group(1)).strip() if title_m else title
        card = self._extract_pattern_from_text(raw, title=parsed_title or title, domain=domain, source_url=url)
        existing = self.load_patterns()
        existing.append(card)
        self.save_patterns(existing)
        self._sync_to_unimemory(card)
        return card

    def learn_curated(
        self, topic: Optional[str] = None, custom_url: Optional[str] = None, offline_seed_only: bool = False
    ) -> Dict[str, Any]:
        learned: List[DesignPatternCard] = []
        online_fetched = 0

        if custom_url and not offline_seed_only:
            c = self.learn_from_url(custom_url, title=topic or "Custom Design Reference")
            if c:
                learned.append(c)
                online_fetched += 1
        elif not offline_seed_only:
            for title, dom, url in CURATED_DESIGN_FEEDS:
                if topic and topic.lower() not in title.lower() and topic.lower() not in dom.lower():
                    continue
                c = self.learn_from_url(url, title=title, domain=dom)
                if c:
                    learned.append(c)
                    online_fetched += 1

        # Always ensure verified 2026 baseline patterns exist (offline resilience)
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        existing = self.load_patterns()
        existing_ids = {p.pattern_id for p in existing}
        seeded = 0
        for item in BUILTIN_LEARNED_PATTERNS:
            if item["pattern_id"] not in existing_ids:
                card = DesignPatternCard(**item, fetched_at=now, verified=True)
                existing.append(card)
                learned.append(card)
                self._sync_to_unimemory(card)
                seeded += 1
        self.save_patterns(existing)

        return {
            "online_fetched": online_fetched,
            "seeded_baselines": seeded,
            "total_patterns": len(self.load_patterns()),
            "store_path": str(self.store_path),
        }


class DesignEngine:
    """Context-driven UI/UX Design Engine with WCAG contrast verification and multi-stack emission."""

    def __init__(self, repo_root: Optional[Path] = None):
        self.root = Path(repo_root).resolve() if repo_root else Path.cwd().resolve()
        self.learner = DesignLearningEngine(self.root)

    @staticmethod
    def select_archetype(vision: str, stack: str = "kotlin_android", domain: Optional[str] = None) -> str:
        low = f"{vision} {domain or ''}".lower()
        if "cli" in stack.lower() or "terminal" in low:
            return "HIGH_CONTRAST_CLI"
        if any(k in low for k in ("pharmacy", "medicine", "clinic", "hospital", "rx", "healthcare")):
            return "PHARMACY_PRECISION"
        if any(k in low for k in ("pos", "retail", "shop", "store", "billing", "showroom", "inventory")):
            return "TACTILE_SHOP_POS"
        if any(k in low for k in ("ledger", "khata", "finance", "invoice", "gst", "accounting", "bank")):
            return "FINTECH_LEDGER"
        return "LINEAR_MINIMAL_WORKSPACE"

    @staticmethod
    def _build_color_tokens(raw: Dict[str, str]) -> ColorTokens:
        bg = raw["background"]
        surf = raw["surface"]
        return ColorTokens(
            primary=ensure_contrast(raw["primary"], bg, min_ratio=3.0),
            on_primary=ensure_contrast("#FFFFFF", raw["primary"], min_ratio=4.5),
            secondary=ensure_contrast(raw["secondary"], bg, min_ratio=3.0),
            background=bg,
            surface=surf,
            text_primary=ensure_contrast(raw["text_primary"], surf, min_ratio=4.5),
            text_secondary=ensure_contrast(raw["text_secondary"], surf, min_ratio=4.5),
            error=ensure_contrast(raw["error"], surf, min_ratio=4.5),
            success=ensure_contrast(raw["success"], surf, min_ratio=4.5),
        )

    def build_spec(
        self, vision: str, project_name: str = "UniApp", stack: str = "kotlin_android", domain: Optional[str] = None
    ) -> DesignSystemSpec:
        archetype = self.select_archetype(vision, stack=stack, domain=domain)
        preset = ARCHETYPE_PRESETS[archetype]
        all_patterns = self.learner.load_patterns()
        if not all_patterns:
            all_patterns = [
                DesignPatternCard(**item, fetched_at="2026-12-05T00:00:00Z", verified=True)
                for item in BUILTIN_LEARNED_PATTERNS
            ]
        stack_hint = "compose" if ("android" in stack.lower() or "kotlin" in stack.lower()) else "css"
        prioritized = sorted(
            all_patterns,
            key=lambda p: (
                1 if (stack_hint in p.title.lower() or stack_hint in p.domain.lower() or "accessibility" in p.title.lower()) else 0,
                len(p.layout_rules),
            ),
            reverse=True,
        )
        learned = [p.title for p in prioritized[:6]]
        rules_seen: List[str] = []
        for p in prioritized[:10]:
            for r in p.layout_rules:
                if r not in rules_seen:
                    rules_seen.append(r)
        return DesignSystemSpec(
            project_name=project_name,
            archetype=archetype,
            domain=domain or archetype,
            stack=stack,
            ergonomics=preset["ergonomics"],
            typography=preset["typography"],
            motion_physics=preset["motion"],
            colors_light=self._build_color_tokens(preset["light"]),
            colors_dark=self._build_color_tokens(preset["dark"]),
            applied_patterns=learned,
            learned_rules=rules_seen[:8],
            screens=preset["screens"],
        )

    def audit_spec(self, spec: DesignSystemSpec, target_label: str = "design_tokens.json") -> DesignAuditReport:
        checks: List[Dict[str, Any]] = []
        violations: List[str] = []
        for mode, pal in (("light", spec.colors_light), ("dark", spec.colors_dark)):
            pairs = [
                ("text_primary/surface", pal.text_primary, pal.surface, 4.5),
                ("text_secondary/surface", pal.text_secondary, pal.surface, 4.5),
                ("on_primary/primary", pal.on_primary, pal.primary, 4.5),
                ("error/surface", pal.error, pal.surface, 4.5),
            ]
            for name, fg, bg, min_r in pairs:
                ratio = contrast_ratio(fg, bg)
                ok = ratio >= min_r
                checks.append({"mode": mode, "pair": name, "ratio": ratio, "min": min_r, "passed": ok})
                if not ok:
                    violations.append(f"{mode} {name} contrast {ratio} < {min_r}")
        if spec.min_touch_target_dp < 48:
            violations.append(f"min_touch_target_dp ({spec.min_touch_target_dp}) < 48dp")
        return DesignAuditReport(target=target_label, passed=len(violations) == 0, contrast_checks=checks, violations=violations)

    def generate(
        self, vision: str, project_name: str = "UniApp", stack: str = "kotlin_android", domain: Optional[str] = None
    ) -> DesignGenerateResult:
        spec = self.build_spec(vision, project_name=project_name, stack=stack, domain=domain)
        out_files: List[str] = []

        tokens_path = self.root / "design_tokens.json"
        dtcg = {
            "$schema": "https://tr.designtokens.org/format/",
            "meta": {"project": project_name, "archetype": spec.archetype, "ergonomics": spec.ergonomics},
            "color": {
                "light": {k: {"$type": "color", "$value": v} for k, v in spec.colors_light.model_dump().items()},
                "dark": {k: {"$type": "color", "$value": v} for k, v in spec.colors_dark.model_dump().items()},
            },
            "dimension": {
                "cornerRadius": {"$type": "dimension", "$value": f"{spec.corner_radius_dp}dp"},
                "minTouchTarget": {"$type": "dimension", "$value": f"{spec.min_touch_target_dp}dp"},
            },
        }
        tokens_path.write_text(json.dumps(dtcg, indent=2), encoding="utf-8")
        out_files.append(str(tokens_path.relative_to(self.root)))

        if "android" in stack.lower() or "kotlin" in stack.lower():
            theme_dir = self.root / "app" / "src" / "main" / "java" / "com" / "uniforge" / "ui" / "theme"
            ui_dir = self.root / "app" / "src" / "main" / "java" / "com" / "uniforge" / "ui"
            theme_dir.mkdir(parents=True, exist_ok=True)
            ui_dir.mkdir(parents=True, exist_ok=True)

            color_kt = theme_dir / "Color.kt"
            c_l, c_d = spec.colors_light, spec.colors_dark
            color_kt.write_text(
                "package com.uniforge.ui.theme\n\nimport androidx.compose.ui.graphics.Color\n\n"
                f"val LightPrimary = Color(0xFF{c_l.primary.lstrip('#')})\n"
                f"val LightOnPrimary = Color(0xFF{c_l.on_primary.lstrip('#')})\n"
                f"val LightBackground = Color(0xFF{c_l.background.lstrip('#')})\n"
                f"val LightSurface = Color(0xFF{c_l.surface.lstrip('#')})\n"
                f"val LightTextPrimary = Color(0xFF{c_l.text_primary.lstrip('#')})\n"
                f"val DarkPrimary = Color(0xFF{c_d.primary.lstrip('#')})\n"
                f"val DarkBackground = Color(0xFF{c_d.background.lstrip('#')})\n"
                f"val DarkSurface = Color(0xFF{c_d.surface.lstrip('#')})\n",
                encoding="utf-8",
            )
            out_files.append(str(color_kt.relative_to(self.root)))

            type_kt = theme_dir / "Type.kt"
            type_kt.write_text(
                "package com.uniforge.ui.theme\n\n"
                "import androidx.compose.material3.Typography\n"
                "import androidx.compose.ui.text.TextStyle\n"
                "import androidx.compose.ui.text.font.FontWeight\n"
                "import androidx.compose.ui.unit.sp\n\n"
                "val UniForgeTypography = Typography(\n"
                "    headlineMedium = TextStyle(fontSize = 24.sp, lineHeight = 32.sp, fontWeight = FontWeight.SemiBold),\n"
                "    titleMedium = TextStyle(fontSize = 16.sp, lineHeight = 24.sp, fontWeight = FontWeight.Medium),\n"
                "    bodyLarge = TextStyle(fontSize = 16.sp, lineHeight = 24.sp, fontFeatureSettings = \"tnum\"),\n"
                "    labelLarge = TextStyle(fontSize = 14.sp, lineHeight = 20.sp, fontWeight = FontWeight.SemiBold, fontFeatureSettings = \"tnum\")\n"
                ")\n",
                encoding="utf-8",
            )
            out_files.append(str(type_kt.relative_to(self.root)))

            motion_kt = theme_dir / "Motion.kt"
            motion_kt.write_text(
                "package com.uniforge.ui.theme\n\n"
                "import androidx.compose.animation.core.Spring\n"
                "import androidx.compose.animation.core.spring\n\n"
                "object UniForgeMotion {\n"
                "    fun <T> crispSpring(reducedMotion: Boolean = false) =\n"
                "        if (reducedMotion) spring<T>(stiffness = Spring.StiffnessHigh, dampingRatio = Spring.DampingRatioNoBouncy)\n"
                "        else spring<T>(stiffness = 500f, dampingRatio = 0.85f)\n"
                "}\n",
                encoding="utf-8",
            )
            out_files.append(str(motion_kt.relative_to(self.root)))

            theme_kt = theme_dir / "Theme.kt"
            theme_kt.write_text(
                "package com.uniforge.ui.theme\n\n"
                "import androidx.compose.foundation.isSystemInDarkTheme\n"
                "import androidx.compose.foundation.shape.RoundedCornerShape\n"
                "import androidx.compose.material3.*\n"
                "import androidx.compose.runtime.Composable\n"
                "import androidx.compose.ui.unit.dp\n\n"
                "val UniForgeShapes = Shapes(\n"
                f"    small = RoundedCornerShape({max(8, spec.corner_radius_dp - 4)}.dp),\n"
                f"    medium = RoundedCornerShape({spec.corner_radius_dp}.dp),\n"
                f"    large = RoundedCornerShape({spec.corner_radius_dp + 8}.dp)\n"
                ")\n\n"
                "@Composable\n"
                f"fun {project_name}Theme(darkTheme: Boolean = isSystemInDarkTheme(), content: @Composable () -> Unit) {{\n"
                "    val colors = if (darkTheme) darkColorScheme(primary = DarkPrimary, background = DarkBackground, surface = DarkSurface)\n"
                "                 else lightColorScheme(primary = LightPrimary, onPrimary = LightOnPrimary, background = LightBackground, surface = LightSurface)\n"
                "    MaterialTheme(colorScheme = colors, typography = UniForgeTypography, shapes = UniForgeShapes, content = content)\n"
                "}\n",
                encoding="utf-8",
            )
            out_files.append(str(theme_kt.relative_to(self.root)))

            screen_name = spec.screens[0]["name"] if spec.screens else "HomeDashboard"
            screen_kt = ui_dir / f"{screen_name}.kt"
            screen_kt.write_text(
                "package com.uniforge.ui\n\n"
                "import androidx.compose.foundation.layout.*\n"
                "import androidx.compose.material3.*\n"
                "import androidx.compose.runtime.*\n"
                "import androidx.compose.ui.Modifier\n"
                "import androidx.compose.ui.unit.dp\n\n"
                "sealed interface UiScreenState {\n"
                "    data object Loading : UiScreenState\n"
                "    data object Empty : UiScreenState\n"
                "    data class Error(val message: String) : UiScreenState\n"
                "    data class Content(val totalPaise: Long, val offlinePending: Boolean = false) : UiScreenState\n"
                "}\n\n"
                "@OptIn(ExperimentalMaterial3Api::class)\n"
                "@Composable\n"
                f"fun {screen_name}(state: UiScreenState = UiScreenState.Content(0L), onPrimaryAction: () -> Unit = {{}}, onRetry: () -> Unit = {{}}) {{\n"
                "    var showFilterSheet by remember { mutableStateOf(false) }\n"
                "    BoxWithConstraints(modifier = Modifier.fillMaxSize()) {\n"
                "        val isExpanded = maxWidth >= 600.dp\n"
                "        Scaffold(\n"
                "            bottomBar = {\n"
                "                if (!isExpanded) {\n"
                "                    Surface(tonalElevation = 2.dp) {\n"
                "                        Row(modifier = Modifier.fillMaxWidth().padding(12.dp)) {\n"
                "                            Button(onClick = onPrimaryAction, modifier = Modifier.weight(1f).defaultMinSize(minWidth = 48.dp, minHeight = 48.dp)) {\n"
                "                                Text(\"Primary Action\")\n"
                "                            }\n"
                "                        }\n"
                "                    }\n"
                "                }\n"
                "            }\n"
                "        ) { padding ->\n"
                "            Row(modifier = Modifier.fillMaxSize().padding(padding)) {\n"
                "                if (isExpanded) {\n"
                "                    NavigationRail { NavigationRailItem(selected = true, onClick = onPrimaryAction, icon = {}, label = { Text(\"Home\") }) }\n"
                "                }\n"
                "                Column(modifier = Modifier.weight(1f).padding(16.dp)) {\n"
                f"                    Text(\"{project_name}\", style = MaterialTheme.typography.headlineMedium)\n"
                "                    Spacer(modifier = Modifier.height(12.dp))\n"
                "                    when (state) {\n"
                "                        UiScreenState.Loading -> CircularProgressIndicator()\n"
                "                        UiScreenState.Empty -> Button(onClick = onPrimaryAction, modifier = Modifier.defaultMinSize(minWidth = 48.dp, minHeight = 48.dp)) { Text(\"Create First\") }\n"
                "                        is UiScreenState.Error -> Button(onClick = onRetry, modifier = Modifier.defaultMinSize(minWidth = 48.dp, minHeight = 48.dp)) { Text(\"Retry: ${state.message}\") }\n"
                "                        is UiScreenState.Content -> Row(modifier = Modifier.fillMaxWidth()) {\n"
                f"                            Text(\"{spec.archetype} • tnum\", modifier = Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge)\n"
                "                            Button(onClick = { showFilterSheet = true }, modifier = Modifier.defaultMinSize(minWidth = 48.dp, minHeight = 48.dp)) { Text(\"Filters\") }\n"
                "                        }\n"
                "                    }\n"
                "                }\n"
                "            }\n"
                "            if (showFilterSheet) {\n"
                "                ModalBottomSheet(onDismissRequest = { showFilterSheet = false }) {\n"
                "                    Column(modifier = Modifier.padding(16.dp)) { Text(\"Quick Filters\") }\n"
                "                }\n"
                "            }\n"
                "        }\n"
                "    }\n"
                "}\n",
                encoding="utf-8",
            )
            out_files.append(str(screen_kt.relative_to(self.root)))

        elif "next" in stack.lower() or "web" in stack.lower():
            styles_dir = self.root / "src" / "styles"
            app_dir = self.root / "src" / "app" / "design-preview"
            styles_dir.mkdir(parents=True, exist_ok=True)
            app_dir.mkdir(parents=True, exist_ok=True)
            css_path = styles_dir / "design-tokens.css"
            c_l = spec.colors_light
            css_path.write_text(
                "/* Generated by UniForge DesignEngine */\n:root {\n"
                f"  --color-primary: {c_l.primary};\n"
                f"  --color-on-primary: {c_l.on_primary};\n"
                f"  --color-background: {c_l.background};\n"
                f"  --color-surface: {c_l.surface};\n"
                f"  --color-text-primary: {c_l.text_primary};\n"
                f"  --radius-card: {spec.corner_radius_dp}px;\n"
                "  --motion-spring: cubic-bezier(0.22, 1, 0.36, 1);\n"
                "}\n"
                ".tabular-nums { font-variant-numeric: tabular-nums; }\n"
                "@media (prefers-reduced-motion: reduce) { * { transition-duration: 0.01ms !important; } }\n",
                encoding="utf-8",
            )
            out_files.append(str(css_path.relative_to(self.root)))

            page_tsx = app_dir / "page.tsx"
            page_tsx.write_text(
                "export default function DesignPreviewPage() {\n"
                "  return (\n"
                "    <main className=\"@container p-4 min-h-screen\">\n"
                f"      <h1 className=\"text-2xl font-semibold\">{project_name}</h1>\n"
                "      <p className=\"tabular-nums\">0.00</p>\n"
                "    </main>\n"
                "  );\n"
                "}\n",
                encoding="utf-8",
            )
            out_files.append(str(page_tsx.relative_to(self.root)))
        else:
            src_dir = self.root / "src"
            src_dir.mkdir(parents=True, exist_ok=True)
            py_theme = src_dir / "ui_theme.py"
            c_d = spec.colors_dark
            py_theme.write_text(
                f'"""Generated Rich CLI theme for {project_name}."""\n'
                "RICH_THEME = {\n"
                f'    "primary": "{c_d.primary}",\n'
                f'    "success": "{c_d.success}",\n'
                f'    "error": "{c_d.error}",\n'
                "}\n",
                encoding="utf-8",
            )
            out_files.append(str(py_theme.relative_to(self.root)))

        audit = self.audit_repo_ui(spec=spec)
        return DesignGenerateResult(spec=spec, generated_files=out_files, audit=audit)

    def audit_repo_ui(self, spec: Optional[DesignSystemSpec] = None) -> DesignAuditReport:
        """Audit design tokens + generated .kt/.tsx UI code + Screen Studio blueprint."""
        violations: List[str] = []
        checks: List[Dict[str, Any]] = []
        if spec is not None:
            tok_rep = self.audit_spec(spec, target_label=str(self.root / "design_tokens.json"))
            checks.extend(tok_rep.contrast_checks)
            violations.extend(tok_rep.violations)

        for kt in self.root.rglob("*Screen.kt"):
            txt = kt.read_text(encoding="utf-8", errors="ignore")
            if "Button(" in txt and "48.dp" not in txt:
                violations.append(f"{kt.name}: interactive Button missing explicit 48.dp minimum touch bounds")
            if "Row(" in txt and "weight(" not in txt:
                violations.append(f"{kt.name}: horizontal Row missing Modifier.weight(1f) anti-starvation")
            try:
                from unigov.screen_renderer import build_screen_audit, extract_screen_blueprint

                bp = extract_screen_blueprint(kt)
                sa = build_screen_audit(bp)
                if sa.get("touch_target_issues"):
                    violations.append(f"{kt.name}: Screen Studio flagged <48dp node(s): {sa['touch_target_issues']}")
            except Exception:
                pass

        for tsx in self.root.rglob("*.tsx"):
            txt = tsx.read_text(encoding="utf-8", errors="ignore")
            if "tabular-nums" not in txt and ("price" in txt.lower() or "total" in txt.lower()):
                violations.append(f"{tsx.name}: numeric/currency UI missing tabular-nums")

        return DesignAuditReport(
            target=str(self.root),
            passed=len(violations) == 0,
            contrast_checks=checks,
            violations=violations,
        )
