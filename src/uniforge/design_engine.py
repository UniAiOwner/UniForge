"""UniForge Design & Learning Engine: Context-driven UI/UX compiler, WCAG contrast math, and online pattern learner.

Note: ``UniUiDesigner`` (``uniforge.ui_designer``) is the canonical UI engine.
``DesignEngine`` is retained as a compatibility facade for existing callers and CLI workflows.
"""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ui_designer.core.contracts import UniDesignContract
from ui_designer.core.models import LayerId, LayerStatus
from ui_designer.design_system.color_engine import (
    contrast_ratio as contrast_ratio,
    ensure_contrast as ensure_contrast,
    relative_luminance as relative_luminance,
)
from ui_designer.verification.accessibility import AccessibilityStaticAnalyzer
from ui_designer.verification.compose_hygiene import ComposeHygieneAnalyzer
from uniforge.design_engine_learning import DesignLearningEngine
from uniforge.design_engine_models import (
    ARCHETYPE_PRESETS,
    BUILTIN_LEARNED_PATTERNS,
    CURATED_DESIGN_FEEDS,
    ColorTokens,
    DesignAuditReport,
    DesignGenerateResult,
    DesignPatternCard,
    DesignSystemSpec,
)

logger = logging.getLogger(__name__)


class DesignEngine:
    """Compatibility UI/UX Design Engine facade with WCAG contrast verification and multi-stack emission.

    Deprecated in favor of ``UniUiDesigner`` (``uniforge.ui_designer``), which is the canonical UI engine.
    """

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

    def _emit_android_files(self, spec: DesignSystemSpec, project_name: str) -> List[str]:
        """Emit Jetpack Compose theme and adaptive screen files."""
        theme_dir = self.root / "app" / "src" / "main" / "java" / "com" / "uniforge" / "ui" / "theme"
        ui_dir = self.root / "app" / "src" / "main" / "java" / "com" / "uniforge" / "ui"
        theme_dir.mkdir(parents=True, exist_ok=True)
        ui_dir.mkdir(parents=True, exist_ok=True)
        out_files: List[str] = []

        c_l, c_d = spec.colors_light, spec.colors_dark
        color_kt = theme_dir / "Color.kt"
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
        out_files.append(self._emit_android_screen(ui_dir, spec, project_name))
        return out_files

    def _emit_android_screen(self, ui_dir: Path, spec: DesignSystemSpec, project_name: str) -> str:
        """Emit primary adaptive Jetpack Compose screen."""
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
            "    data class Content(val primaryMetric: Long = 0L, val offlinePending: Boolean = false) : UiScreenState\n"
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
        return str(screen_kt.relative_to(self.root))

    def _emit_web_files(self, spec: DesignSystemSpec, project_name: str) -> List[str]:
        """Emit CSS design tokens and Next.js preview page."""
        styles_dir = self.root / "src" / "styles"
        app_dir = self.root / "src" / "app" / "design-preview"
        styles_dir.mkdir(parents=True, exist_ok=True)
        app_dir.mkdir(parents=True, exist_ok=True)
        c_l = spec.colors_light

        css_path = styles_dir / "design-tokens.css"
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
        return [str(css_path.relative_to(self.root)), str(page_tsx.relative_to(self.root))]

    def _emit_python_theme(self, spec: DesignSystemSpec, project_name: str) -> List[str]:
        """Emit Python Rich CLI theme tokens."""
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
        return [str(py_theme.relative_to(self.root))]

    def generate(
        self, vision: str, project_name: str = "UniApp", stack: str = "kotlin_android", domain: Optional[str] = None
    ) -> DesignGenerateResult:
        spec = self.build_spec(vision, project_name=project_name, stack=stack, domain=domain)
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
        out_files: List[str] = [str(tokens_path.relative_to(self.root))]

        stack_lower = stack.lower()
        if "android" in stack_lower or "kotlin" in stack_lower:
            out_files.extend(self._emit_android_files(spec, project_name))
        elif "next" in stack_lower or "web" in stack_lower:
            out_files.extend(self._emit_web_files(spec, project_name))
        else:
            out_files.extend(self._emit_python_theme(spec, project_name))

        audit = self.audit_repo_ui(spec=spec)
        return DesignGenerateResult(spec=spec, generated_files=out_files, audit=audit)

    def _build_audit_contract(self, spec: Optional[DesignSystemSpec]) -> UniDesignContract:
        project_name = spec.project_name if spec is not None else (self.root.name or "UniApp")
        domain = (spec.domain if spec is not None and spec.domain else "GENERAL").replace(" ", "_")
        archetype = spec.archetype if spec is not None else "LINEAR_MINIMAL_WORKSPACE"
        min_dp = max(48, spec.min_touch_target_dp) if spec is not None else 48
        slug = "".join(ch if (ch.isalnum() or ch in "._-") else "_" for ch in project_name.lower()).strip("._-") or "app"
        return UniDesignContract.model_validate(
            {
                "contract_version": "1.0",
                "contract_id": f"udc.audit.{slug[:48]}",
                "product_context": {
                    "project_name": project_name[:120],
                    "domain": domain[:64],
                    "archetype": archetype[:64],
                    "feedback_channel": "snackbar",
                },
                "architecture": {"applicable_layers": [layer.value for layer in LayerId], "excluded_layers": {}},
                "states": ["loading", "content"],
                "accessibility": {"touch_target_min_dp": min_dp},
            }
        )

    def audit_repo_ui(self, spec: Optional[DesignSystemSpec] = None) -> DesignAuditReport:
        """Audit design tokens + generated .kt/.tsx UI code + ComposeHygieneAnalyzer + Screen Studio."""
        violations: List[str] = []
        checks: List[Dict[str, Any]] = []
        if spec is not None:
            tok_rep = self.audit_spec(spec, target_label=str(self.root / "design_tokens.json"))
            checks.extend(tok_rep.contrast_checks)
            violations.extend(tok_rep.violations)

        ignored = {".git", ".gradle", "build", ".idea", ".venv", "venv", "node_modules", "__pycache__"}
        kt_corpus: List[Tuple[str, str, str]] = []
        for kt in sorted(self.root.rglob("*.kt"), key=lambda p: p.as_posix()):
            if any(part in ignored for part in kt.parts):
                continue
            raw = kt.read_bytes()
            rel = kt.relative_to(self.root).as_posix()
            txt = raw.decode("utf-8", errors="ignore")
            sha = hashlib.sha256(raw).hexdigest()[:16]
            kt_corpus.append((rel, txt, sha))

        if kt_corpus:
            contract = self._build_audit_contract(spec)
            hygiene = ComposeHygieneAnalyzer()
            hygiene_by_layer = hygiene.analyze(kt_corpus, contract)
            for layer_findings in hygiene_by_layer.values():
                for f in layer_findings:
                    if f.status == LayerStatus.FAIL:
                        violations.append(f"{f.file_path}:{f.line or 1} [{f.rule_id}] {f.evidence}")
            a11y = AccessibilityStaticAnalyzer().analyze_kotlin_accessibility(kt_corpus, contract)
            for f in a11y.get(LayerId.L09, []):
                if f.status == LayerStatus.FAIL:
                    violations.append(f"{f.file_path}:{f.line or 1} [{f.rule_id}] {f.evidence}")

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
            except (ImportError, OSError, RuntimeError, ValueError) as exc:
                logger.warning("Screen Studio audit skipped for %s: %s", kt.name, exc)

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


__all__ = [
    "ARCHETYPE_PRESETS",
    "BUILTIN_LEARNED_PATTERNS",
    "CURATED_DESIGN_FEEDS",
    "ColorTokens",
    "DesignAuditReport",
    "DesignEngine",
    "DesignGenerateResult",
    "DesignLearningEngine",
    "DesignPatternCard",
    "DesignSystemSpec",
    "contrast_ratio",
    "ensure_contrast",
    "relative_luminance",
]
