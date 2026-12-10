"""Global Research-Backed UI/UX Knowledge Corpus (`UDS-OVERNIGHT-2026-01`)."""

from __future__ import annotations

from typing import List

from uniforge.ui_designer.design_intelligence.models import (
    ComponentPattern,
    DesignDirectionProfile,
    DesignPattern,
    DesignQualityRule,
    DesignSource,
    FormFactorProfile,
    InteractionPattern,
    LayoutPattern,
    MotionPattern,
    TypographyScale,
    VisualLanguage,
)


def get_research_sources() -> List[DesignSource]:
    return [
        DesignSource(
            source_id="src_m3_expressive",
            name="Google Material 3 Expressive",
            category="official_design_system",
            url="https://m3.material.io",
            credibility_score=0.98,
            key_takeaways=[
                "30 type styles (15 baseline + 15 emphasized) with variable font expression and script-height scaling.",
                "Reference -> System -> Component token hierarchy with dynamic color palettes.",
                "Spring-based physics motion and 35-shape scale for expressive visual hierarchy.",
            ],
        ),
        DesignSource(
            source_id="src_apple_hig",
            name="Apple Human Interface Guidelines (Liquid Glass)",
            category="platform_guideline",
            url="https://developer.apple.com/design/human-interface-guidelines/",
            credibility_score=0.98,
            key_takeaways=[
                "Separate functional navigation/control layer from content layer; avoid glass-on-glass stacking.",
                "Always provide Reduce Transparency & Increase Contrast solid fallbacks.",
                "Explicit VoiceOver labels for icon-only toolbar controls.",
            ],
        ),
        DesignSource(
            source_id="src_fluent2",
            name="Microsoft Fluent 2 Design System",
            category="official_design_system",
            url="https://fluent2.microsoft.design/",
            credibility_score=0.95,
            key_takeaways=[
                "Multi-tier primitive -> alias -> component token scaling across mobile and desktop.",
                "Explicit density modes for productivity vs touch workflows.",
            ],
        ),
        DesignSource(
            source_id="src_ibm_carbon",
            name="IBM Carbon Design System",
            category="official_design_system",
            url="https://carbondesignsystem.com/",
            credibility_score=0.96,
            key_takeaways=[
                "Strict 2x responsive grid and mathematical 2/4/8px spacing scale.",
                "Global primitive vs semantic alias token separation for enterprise themes.",
            ],
        ),
        DesignSource(
            source_id="src_polaris",
            name="Shopify Polaris",
            category="official_design_system",
            url="https://polaris.shopify.com/",
            credibility_score=0.94,
            key_takeaways=[
                "Commerce & merchant dashboard clarity with structured form flows and high-readability cards.",
            ],
        ),
        DesignSource(
            source_id="src_primer",
            name="GitHub Primer",
            category="official_design_system",
            url="https://primer.style/",
            credibility_score=0.94,
            key_takeaways=[
                "Developer-focused dense tables, command palettes, and semantic CSS token bindings.",
            ],
        ),
        DesignSource(
            source_id="src_govuk",
            name="GOV.UK Design System",
            category="official_design_system",
            url="https://design-system.service.gov.uk/",
            credibility_score=0.97,
            key_takeaways=[
                "Inclusive high-contrast typography, one-thing-per-page critical forms, and keyboard-first accessibility.",
            ],
        ),
        DesignSource(
            source_id="src_wcag22",
            name="W3C WCAG 2.2",
            category="accessibility_standard",
            url="https://www.w3.org/TR/WCAG22/",
            credibility_score=1.0,
            key_takeaways=[
                "SC 2.5.8 Target Size Minimum (24x24 CSS px; 48dp mobile touch physics).",
                "Minimum 4.5:1 normal text contrast (7.0:1 AAA) and 3.0:1 large text/UI components.",
            ],
        ),
        DesignSource(
            source_id="src_nng",
            name="Nielsen Norman Group (Visual Hierarchy & Progressive Disclosure)",
            category="ux_research",
            url="https://www.nngroup.com/",
            credibility_score=0.97,
            key_takeaways=[
                "Squint Test for visual hierarchy: scale, contrast, and grouping guide eye flow.",
                "Progressive disclosure reduces cognitive load and error rates by deferring secondary options.",
            ],
        ),
        DesignSource(
            source_id="src_oklch",
            name="OKLCH Perceptual Color Space",
            category="color_science",
            url="https://bottosson.github.io/posts/oklab/",
            credibility_score=0.96,
            key_takeaways=[
                "Perceptual lightness uniformity across hues (unlike HSL).",
                "Gamut-safe chroma clamping (<=0.15) and dark-mode lightness/hue remapping.",
            ],
        ),
        DesignSource(
            source_id="src_vivo_originos7",
            name="vivo OriginOS 7 Design System (Spatial Depth & Fluid Motion)",
            category="platform_guideline",
            url="https://www.vivo.com/en/originos",
            credibility_score=0.94,
            key_takeaways=[
                "OBSERVED_ORIGIN7: Layered Space System with Dynamic Translucent Material, Frosted Glass depth, and Card Stacking.",
                "OBSERVED_ORIGIN7: Origin Smooth Engine Fluid Motion and interruptible spring animations across touch gestures.",
                "OBSERVED_ORIGIN7: vivo Sans clean hierarchy with strong weight contrast and soft G2-rounded geometry.",
                "ENGINEERED_ADAPTATION: 60-30-10 neutral-first palette, zero pure #000000/#FFFFFF extremes, and controlled RenderEffect blur.",
            ],
        ),
    ]


def get_visual_languages() -> List[VisualLanguage]:
    return [
        VisualLanguage(
            language_id="vl_premium_minimal",
            profile=DesignDirectionProfile.PREMIUM_MINIMAL,
            name="Premium Functional Minimalism",
            category="minimal_editorial",
            principles=["Generous negative space", "Strict 8dp rhythm", "1 primary CTA per viewport"],
            suitable_domains=["fintech", "productivity", "personal", "healthcare"],
            color_behavior="Neutral canvas with high-contrast ink and single restrained accent.",
            typography_behavior="Clean geometric sans with crisp weight contrast and tabular numerals.",
            layout_geometry="Spacious single-column or 2-column balanced cards with 20dp+ margins.",
            surface_treatment="Flat hairline-outlined cards (`1dp` outline, zero heavy drop shadows).",
            component_style="Pill/12dp rounded buttons, quiet secondary actions.",
            motion_behavior="Fast crisp ease-out (`180ms`) with zero bounce.",
            accessibility_risks=["Over-minimalist low-contrast dividers or faint placeholder text"],
            avoid_when=["High-density industrial consoles requiring simultaneous multi-pane telemetry"],
            source_ids=["src_nng", "src_govuk"],
        ),
        VisualLanguage(
            language_id="vl_expressive_modern",
            profile=DesignDirectionProfile.EXPRESSIVE_MODERN,
            name="Material 3 Expressive Modern",
            category="digital_expressive",
            principles=["Emphasized display hierarchy", "35-shape morphing containers", "Spring physics"],
            suitable_domains=["consumer", "media", "onboarding", "lifestyle", "retail"],
            color_behavior="Rich tonal container shifts with dynamic accent pairing.",
            typography_behavior="Emphasized variable-weight headlines paired with clean body text.",
            layout_geometry="Bento/asymmetric hero cards with 16-24dp rounded geometry.",
            surface_treatment="Tonal elevation containers without harsh borders.",
            component_style="Split buttons, expressive FABs, rounded pill chips.",
            motion_behavior="Physics-based spring transitions (`300ms` settle).",
            accessibility_risks=["Excessive container color shifts hurting text contrast"],
            avoid_when=["Strict regulated medical/audit data tables"],
            source_ids=["src_m3_expressive"],
        ),
        VisualLanguage(
            language_id="vl_enterprise_pro",
            profile=DesignDirectionProfile.ENTERPRISE_PRO,
            name="Enterprise Pro (Carbon / Fluent)",
            category="enterprise",
            principles=["2x responsive grid", "Predictable keyboard & pointer density", "Semantic status tokens"],
            suitable_domains=["pharmacy", "erp", "inventory", "field_operations", "crm", "analytics"],
            color_behavior="Cool/muted neutral surfaces with strict semantic status colors (success/warn/error).",
            typography_behavior="High-legibility sans + monospace/tabular numerals for IDs, prices, batches.",
            layout_geometry="Master-detail on tablet/desktop, 16dp grid margins, compact 8dp gaps.",
            surface_treatment="Subtle surface_container layering with clear 1dp outlines.",
            component_style="Structured data cards, filter chips, persistent navigation rail on medium+.",
            motion_behavior="Deterministic 150-200ms functional transitions.",
            accessibility_risks=["Dense forms exceeding comfortable vertical scan length"],
            avoid_when=["Brand-storytelling editorial landing experiences"],
            source_ids=["src_ibm_carbon", "src_fluent2", "src_polaris"],
        ),
        VisualLanguage(
            language_id="vl_soft_depth",
            profile=DesignDirectionProfile.SOFT_DEPTH,
            name="Post-Neumorphic Soft Depth",
            category="digital_expressive",
            principles=["Tactile 2.5D surface separation", "Soft ambient elevation", "Clear active states"],
            suitable_domains=["retail_pos", "pharmacy", "smart_home", "consumer"],
            color_behavior="Warm or clinical neutral surfaces with distinct pressed/unpressed contrast.",
            typography_behavior="Semi-bold interactive labels for glare-resistant shop/showroom legibility.",
            layout_geometry="Thumb-zone ergonomic action pads with generous 12-16dp spacing.",
            surface_treatment="Elevated soft-bevel containers with mandatory `>=3:1` outline contrast.",
            component_style="Large tactile 56dp+ POS action tiles and clear toggle pills.",
            motion_behavior="Tactile press-scale (`120ms`) + subtle haptic feedback.",
            accessibility_risks=["Classic neumorphism low-contrast edges — mitigated by explicit outline tokens"],
            avoid_when=["Ultra-dense financial spreadsheets"],
            source_ids=["src_wcag22", "src_m3_expressive"],
        ),
        VisualLanguage(
            language_id="vl_glass_modern",
            profile=DesignDirectionProfile.GLASS_MODERN,
            name="Translucent Liquid Glass",
            category="digital_expressive",
            principles=["Translucent navigation layer over content", "Never stack glass-on-glass", "Opaque a11y fallback"],
            suitable_domains=["media", "travel", "lifestyle", "navigation_hud"],
            color_behavior="High-contrast text over frosted translucent nav bars; Reduce Transparency solid fallback.",
            typography_behavior="Reinforced medium/semibold weights for legibility over blurred backdrops.",
            layout_geometry="Edge-to-edge content canvas with floating pill nav/toolbar.",
            surface_treatment="Single frosted/blurred navigation overlay; solid content cards beneath.",
            component_style="Floating translucent bottom bar / inspector sheet.",
            motion_behavior="Fluid refractive spring morphing (`260ms`).",
            accessibility_risks=["Blurred background bleeding reducing text contrast below 4.5:1"],
            avoid_when=["Medical/pharmacy compliance forms or high-glare outdoor POS"],
            source_ids=["src_apple_hig", "src_wcag22"],
        ),
        VisualLanguage(
            language_id="vl_editorial",
            profile=DesignDirectionProfile.EDITORIAL,
            name="Swiss Grid & Editorial Typography",
            category="minimal_editorial",
            principles=["Typography-led hierarchy", "Asymmetric Swiss grid", "High-contrast ink"],
            suitable_domains=["media", "publishing", "ecommerce", "brand_portal"],
            color_behavior="Warm paper/alabaster or deep ink canvas with sharp editorial accent.",
            typography_behavior="Large display-to-body ratio (`>= 2.2x`) with generous `1.5x` line height.",
            layout_geometry="Asymmetric 2-3 column editorial split with wide outer margins.",
            surface_treatment="Borderless typographic blocks separated by whitespace & thin rules.",
            component_style="Text links, full-bleed media frames, sharp 4dp buttons.",
            motion_behavior="Smooth vertical reveal (`240ms`).",
            accessibility_risks=["Tiny uppercase labels dropping contrast or readability"],
            avoid_when=["Rapid barcode/POS billing terminals"],
            source_ids=["src_nng", "src_govuk"],
        ),
        VisualLanguage(
            language_id="vl_data_dense",
            profile=DesignDirectionProfile.DATA_DENSE,
            name="High-Density Operations Console",
            category="enterprise",
            principles=["Information-per-pixel efficiency", "Monospace alignment", "Progressive drill-down"],
            suitable_domains=["devtools", "analytics", "finance", "industrial", "operations"],
            color_behavior="Muted slate/cool neutral backdrop with high-signal status badges.",
            typography_behavior="Compact 13-14sp body, strict `tabular-nums`, monospace IDs.",
            layout_geometry="Multi-pane desktop/tablet split (`4dp` base unit, `8dp` cell padding).",
            surface_treatment="Crisp 1dp gridlines, zero decorative blur.",
            component_style="Sortable tables, inline KPI sparklines, command palette.",
            motion_behavior="Near-instant state swaps (`90ms`) to avoid slowing operators.",
            accessibility_risks=["Sub-48dp row targets on touch devices — enforce min row height on touch"],
            avoid_when=["Consumer onboarding or casual mobile browsing"],
            source_ids=["src_primer", "src_ibm_carbon"],
        ),
        VisualLanguage(
            language_id="vl_organic_modern",
            profile=DesignDirectionProfile.ORGANIC_MODERN,
            name="Organic Botanical & Calm UI",
            category="consumer_commerce",
            principles=["Earth/botanical harmony", "Soft rounded geometry", "Calm cognitive pacing"],
            suitable_domains=["healthcare", "wellness", "food", "agriculture", "sustainability"],
            color_behavior="Botanical greens & warm earth neutrals with gentle semantic contrast.",
            typography_behavior="Friendly humanist sans with `1.45x` breathing line height.",
            layout_geometry="Spacious bento & card flows with `20dp` rounded corners.",
            surface_treatment="Warm tinted `surface_container` layers.",
            component_style="Soft rounded cards, calm progress indicators.",
            motion_behavior="Gentle ease-in-out (`280ms`).",
            accessibility_risks=["Pastel greens failing 4.5:1 on cream surfaces — auto-darkened via color_engine"],
            avoid_when=["High-urgency trading or cyberpunk gaming"],
            source_ids=["src_oklch", "src_nng"],
        ),
        VisualLanguage(
            language_id="vl_commerce_premium",
            profile=DesignDirectionProfile.COMMERCE_PREMIUM,
            name="Luxury & Retail Commerce",
            category="consumer_commerce",
            principles=["Product imagery first", "Frictionless checkout CTA", "Clear price/discount hierarchy"],
            suitable_domains=["ecommerce", "marketplace", "retail", "pos"],
            color_behavior="Clean neutral backdrop letting product media + primary checkout CTA pop.",
            typography_behavior="Strong price numerals (`tabular-nums`) and crisp product titles.",
            layout_geometry="2-column product grid on mobile, 3-4 column on tablet/desktop.",
            surface_treatment="Elevated clean white/obsidian cards with subtle borders.",
            component_style="Sticky cart bar, quick-add pills, clear variant chips.",
            motion_behavior="Snappy add-to-cart spring (`200ms`).",
            accessibility_risks=["Text overlays on product photography without scrim"],
            avoid_when=["Internal clinical audit logs"],
            source_ids=["src_polaris", "src_nng"],
        ),
        VisualLanguage(
            language_id="vl_accessibility_first",
            profile=DesignDirectionProfile.ACCESSIBILITY_FIRST,
            name="WCAG AAA Accessibility-First (GOV.UK Inspired)",
            category="specialized",
            principles=["7:1+ contrast", "One primary task per view", "Large 52dp+ touch targets", "Zero color-only state"],
            suitable_domains=["healthcare", "public_service", "banking", "pharmacy", "eldercare"],
            color_behavior="Maximum luminance separation with explicit icons + text labels for every state.",
            typography_behavior="Large `16-18sp` body minimum, clear focus rings, zero truncation.",
            layout_geometry="Linear predictable single-column flow with generous spacing.",
            surface_treatment="High-contrast solid containers with `2dp` focus/active borders.",
            component_style="Full-width primary buttons, explicit error summaries above forms.",
            motion_behavior="Minimal/instant transitions respecting reduced-motion by default.",
            accessibility_risks=["None when strictly enforced — serves as benchmark"],
            avoid_when=["Purely decorative experimental art showcases"],
            source_ids=["src_wcag22", "src_govuk"],
        ),
        VisualLanguage(
            language_id="vl_neo_brutalist",
            profile=DesignDirectionProfile.NEO_BRUTALIST,
            name="Neo-Brutalist High-Contrast Grid",
            category="specialized",
            principles=["Bold 2-3dp solid borders", "Sharp 0-4dp corners", "Unapologetic typographic scale"],
            suitable_domains=["creative_tools", "indie_saas", "developer_events", "marketplace"],
            color_behavior="High-saturation primary blocks paired with pure ink borders and bright canvas.",
            typography_behavior="Heavy bold headlines + monospace accents.",
            layout_geometry="Visible grid cells and asymmetric bento blocks.",
            surface_treatment="Hard offset borders without blur or soft gradients.",
            component_style="Rectangular hard-edged buttons and high-contrast tags.",
            motion_behavior="Crisp zero-ease or instant snap (`80ms`).",
            accessibility_risks=["Clashing neon accents failing text contrast if unchecked"],
            avoid_when=["Calm clinical healthcare or conservative banking"],
            source_ids=["src_wcag22", "src_oklch"],
        ),
        VisualLanguage(
            language_id="vl_dark_professional",
            profile=DesignDirectionProfile.DARK_PROFESSIONAL,
            name="Dark Professional Console",
            category="enterprise",
            principles=["Low-glare OLED-friendly surfaces", "Desaturated dark-mode accents", "Clear elevation steps"],
            suitable_domains=["devtools", "analytics", "finance", "field_operations", "security"],
            color_behavior="OKLCH hue-shifted dark slate (`L=0.14..0.24`) with legible `>=4.5:1` cyan/emerald accents.",
            typography_behavior="Slightly increased tracking (`+0.01em`) for light-on-dark readability.",
            layout_geometry="Sidebar/rail + multi-card bento analytics grid.",
            surface_treatment="Stepped luminance elevation instead of shadows.",
            component_style="Dark tonal cards, glowing focus rings, compact command triggers.",
            motion_behavior="Smooth `160ms` fade/slide.",
            accessibility_risks=["Pure `#000000` + `#FFFFFF` halation for astigmatic readers — mitigated via `L=0.14` dark slate"],
            avoid_when=["Outdoor bright-sunlight POS without light-mode toggle"],
            source_ids=["src_oklch", "src_primer", "src_fluent2"],
        ),
    ]


def get_typography_scales() -> List[TypographyScale]:
    return [
        TypographyScale(
            scale_id="type_clinical_tabular",
            name="Clinical & Enterprise Tabular Scale",
            font_family_primary="Inter / Roboto",
            font_family_mono="JetBrains Mono",
            display_sp=32, headline_sp=24, title_sp=18, body_sp=15, label_sp=12,
            line_height_multiplier=1.4, tabular_numerals=True,
            suitable_directions=[DesignDirectionProfile.ENTERPRISE_PRO, DesignDirectionProfile.DATA_DENSE, DesignDirectionProfile.DARK_PROFESSIONAL],
        ),
        TypographyScale(
            scale_id="type_expressive_editorial",
            name="M3 Expressive & Editorial Scale",
            font_family_primary="Plus Jakarta Sans / Noto Sans",
            font_family_mono="Fira Code",
            display_sp=40, headline_sp=28, title_sp=20, body_sp=16, label_sp=12,
            line_height_multiplier=1.5, tabular_numerals=True,
            suitable_directions=[DesignDirectionProfile.EXPRESSIVE_MODERN, DesignDirectionProfile.EDITORIAL, DesignDirectionProfile.COMMERCE_PREMIUM],
        ),
        TypographyScale(
            scale_id="type_a11y_large",
            name="Accessibility-First High-Legibility Scale",
            font_family_primary="Atkinson Hyperlegible / Noto Sans",
            font_family_mono="Roboto Mono",
            display_sp=36, headline_sp=26, title_sp=20, body_sp=17, label_sp=14,
            line_height_multiplier=1.55, tabular_numerals=True,
            suitable_directions=[DesignDirectionProfile.ACCESSIBILITY_FIRST, DesignDirectionProfile.SOFT_DEPTH, DesignDirectionProfile.ORGANIC_MODERN],
        ),
        TypographyScale(
            scale_id="type_minimal_swiss",
            name="Minimal Swiss & Brutalist Scale",
            font_family_primary="Space Grotesk / Inter",
            font_family_mono="IBM Plex Mono",
            display_sp=38, headline_sp=26, title_sp=18, body_sp=15, label_sp=12,
            line_height_multiplier=1.45, tabular_numerals=True,
            suitable_directions=[DesignDirectionProfile.PREMIUM_MINIMAL, DesignDirectionProfile.NEO_BRUTALIST, DesignDirectionProfile.GLASS_MODERN],
        ),
        TypographyScale(
            scale_id="type_originos7_spatial",
            name="OriginOS 7 Spatial & Tabular Scale",
            font_family_primary="vivo Sans / Plus Jakarta Sans / Roboto",
            font_family_mono="JetBrains Mono",
            display_sp=34, headline_sp=24, title_sp=18, body_sp=15, label_sp=12,
            line_height_multiplier=1.45, tabular_numerals=True,
            suitable_directions=[DesignDirectionProfile.SOFT_DEPTH, DesignDirectionProfile.GLASS_MODERN, DesignDirectionProfile.COMMERCE_PREMIUM],
        ),
    ]


def get_layout_patterns() -> List[LayoutPattern]:
    return [
        LayoutPattern(layout_id="lay_spacious_card", name="Spacious Single/Two-Pane", base_unit_dp=8, grid_columns_compact=4, grid_columns_medium=8, grid_columns_expanded=12, density="spacious", composition_type="single_column", card_corner_radius_dp=16, horizontal_margin_dp=20, item_gap_dp=16, source_ids=["src_nng", "src_govuk"]),
        LayoutPattern(layout_id="lay_bento_grid", name="Expressive Bento Grid", base_unit_dp=8, grid_columns_compact=4, grid_columns_medium=8, grid_columns_expanded=12, density="balanced", composition_type="bento_grid", card_corner_radius_dp=20, horizontal_margin_dp=16, item_gap_dp=12, source_ids=["src_m3_expressive"]),
        LayoutPattern(layout_id="lay_enterprise_master_detail", name="Enterprise Master-Detail", base_unit_dp=4, grid_columns_compact=4, grid_columns_medium=8, grid_columns_expanded=12, density="compact", composition_type="master_detail", card_corner_radius_dp=12, horizontal_margin_dp=16, item_gap_dp=10, source_ids=["src_ibm_carbon", "src_fluent2"]),
        LayoutPattern(layout_id="lay_dense_console", name="High-Density Telemetry Grid", base_unit_dp=4, grid_columns_compact=4, grid_columns_medium=8, grid_columns_expanded=12, density="high_density", composition_type="dense_table", card_corner_radius_dp=8, horizontal_margin_dp=12, item_gap_dp=8, source_ids=["src_primer", "src_ibm_carbon"]),
        LayoutPattern(layout_id="lay_pos_split", name="Tactile POS Split Pane", base_unit_dp=8, grid_columns_compact=4, grid_columns_medium=8, grid_columns_expanded=12, density="balanced", composition_type="pos_split", card_corner_radius_dp=14, horizontal_margin_dp=16, item_gap_dp=12, source_ids=["src_wcag22", "src_polaris"]),
        LayoutPattern(layout_id="lay_editorial_split", name="Asymmetric Editorial Split", base_unit_dp=8, grid_columns_compact=4, grid_columns_medium=8, grid_columns_expanded=12, density="spacious", composition_type="editorial_split", card_corner_radius_dp=4, horizontal_margin_dp=24, item_gap_dp=20, source_ids=["src_nng"]),
        LayoutPattern(layout_id="lay_originos7_bento", name="OriginOS 7 Layered Spatial Bento", base_unit_dp=4, grid_columns_compact=4, grid_columns_medium=8, grid_columns_expanded=12, density="balanced", composition_type="bento_grid", card_corner_radius_dp=24, horizontal_margin_dp=16, item_gap_dp=12, source_ids=["src_vivo_originos7", "src_wcag22"]),
    ]


def get_component_patterns() -> List[ComponentPattern]:
    return [
        ComponentPattern(component_id="cmp_nav_adaptive", category="navigation", name="Adaptive Navigation Chrome", purpose="Switch cleanly between bottom bar (compact) and navigation rail/drawer (medium/expanded)", anatomy=["container", "icon", "label", "active_indicator"], variants=["bottom_bar", "navigation_rail", "persistent_drawer"], states=["selected", "unselected", "focused", "disabled"], accessibility_requirements=["48dp touch target", "explicit contentDescription"], anti_patterns=["More than 5 destinations in bottom bar"]),
        ComponentPattern(component_id="cmp_kpi_card", category="content", name="Tabular KPI & Summary Card", purpose="Display primary business metrics at a glance", anatomy=["title", "tabular_value", "delta_badge", "action_affordance"], variants=["flat_outline", "tonal", "bento_hero"], states=["loading", "content", "error"], accessibility_requirements=["Text contrast >= 4.5:1", "No color-only trend encoding"], anti_patterns=["Truncating monetary values"]),
        ComponentPattern(component_id="cmp_search_filter", category="input", name="Search + Filter Chip Bar", purpose="Rapid catalog/inventory lookup with instant feedback", anatomy=["search_field", "clear_button", "filter_chips"], variants=["docked_bar", "inline_header"], states=["empty", "focused", "filtering", "no_results"], accessibility_requirements=["Clear button >= 48dp", "Keyboard submit action"], anti_patterns=["Resetting scroll position unexpectedly"]),
        ComponentPattern(component_id="cmp_state_feedback", category="feedback", name="5-State Resilience Container", purpose="Explicit Loading, Content, Empty, Error, Offline recovery UI", anatomy=["status_icon", "headline", "explanation", "recovery_cta"], variants=["skeleton", "empty_cta", "offline_banner", "error_retry"], states=["loading", "content", "empty", "error", "offline"], accessibility_requirements=["Announce state change politely", "Actionable retry button >= 48dp"], anti_patterns=["Blank white screen on empty/error state"]),
    ]


def get_interaction_patterns() -> List[InteractionPattern]:
    return [
        InteractionPattern(interaction_id="int_primary_tap", trigger="Single tap / click on primary action", feedback_channel="visual", latency_budget_ms=100, accessibility_fallback="Keyboard Enter/Space activation"),
        InteractionPattern(interaction_id="int_destructive_confirm", trigger="Delete / void / irreversible mutation", feedback_channel="semantic_announcement", latency_budget_ms=120, accessibility_fallback="Explicit modal confirmation dialog with Cancel focus"),
        InteractionPattern(interaction_id="int_pos_scan", trigger="Barcode / GS1 DataMatrix scan match", feedback_channel="haptic", latency_budget_ms=50, accessibility_fallback="Manual GTIN/batch entry field always available"),
    ]


def get_motion_patterns() -> List[MotionPattern]:
    return [
        MotionPattern(motion_id="mot_crisp_functional", name="Crisp Functional", trigger="Screen/tab switch", duration_ms=160, easing="cubic-bezier(0.2, 0.0, 0.0, 1.0)", reduced_motion_fallback="Instant crossfade (0ms)"),
        MotionPattern(motion_id="mot_spring_expressive", name="M3 Expressive Spring", trigger="Card expand / sheet open", duration_ms=280, easing="spring(damping=0.8, stiffness=380)", reduced_motion_fallback="100ms opacity dissolve"),
        MotionPattern(motion_id="mot_instant_console", name="Zero-Lag Operator", trigger="Table sort / filter", duration_ms=80, easing="linear", reduced_motion_fallback="0ms state swap"),
        MotionPattern(motion_id="mot_originos7_fluid", name="OriginOS 7 Interruptible Fluid Spring", trigger="Card morph / sheet / tab transition", duration_ms=260, easing="spring(damping=0.82, stiffness=420)", reduced_motion_fallback="90ms opacity dissolve"),
    ]


def get_form_factor_profiles() -> List[FormFactorProfile]:
    return [
        FormFactorProfile(form_factor_id="ff_mobile_compact", device_class="mobile_compact", min_width_dp=320, max_width_dp=599, navigation_pattern="Bottom NavigationBar (3-5 items)", min_touch_target_dp=48, density_cap="balanced", input_methods=["touch", "voice"]),
        FormFactorProfile(form_factor_id="ff_foldable", device_class="mobile_foldable", min_width_dp=600, max_width_dp=839, navigation_pattern="NavigationRail + hinge-aware 2-pane", min_touch_target_dp=48, density_cap="balanced", input_methods=["touch", "fold_hinge"]),
        FormFactorProfile(form_factor_id="ff_tablet", device_class="tablet", min_width_dp=840, max_width_dp=1199, navigation_pattern="NavigationRail / Master-Detail 2-pane", min_touch_target_dp=48, density_cap="compact", input_methods=["touch", "stylus", "keyboard"]),
        FormFactorProfile(form_factor_id="ff_desktop_web", device_class="desktop_web", min_width_dp=1200, max_width_dp=3840, navigation_pattern="Persistent Sidebar + Command Palette", min_touch_target_dp=36, density_cap="high_density", input_methods=["mouse", "keyboard"]),
        FormFactorProfile(form_factor_id="ff_pos_kiosk", device_class="pos_kiosk", min_width_dp=720, max_width_dp=1920, navigation_pattern="Split Catalog + Sticky Cart Dock", min_touch_target_dp=56, density_cap="balanced", input_methods=["touch", "barcode_scanner"]),
        FormFactorProfile(form_factor_id="ff_wearable", device_class="wearable", min_width_dp=180, max_width_dp=260, navigation_pattern="Vertical swipe + single primary action", min_touch_target_dp=48, density_cap="spacious", input_methods=["touch", "rotary"]),
        FormFactorProfile(form_factor_id="ff_automotive", device_class="automotive", min_width_dp=800, max_width_dp=1920, navigation_pattern="Pinned dock + high-contrast glanceable cards", min_touch_target_dp=64, density_cap="spacious", input_methods=["touch", "voice", "rotary"]),
    ]


def get_design_patterns() -> List[DesignPattern]:
    return [
        DesignPattern(pattern_id="pat_progressive_disclosure", domain="ux_architecture", name="Progressive Disclosure", why_it_works="Defers secondary/advanced controls so primary workflows stay low-friction.", when_to_use=["Complex forms", "Settings", "Batch details"], when_to_avoid=["Critical emergency/medical alerts"], source_ids=["src_nng"], confidence=0.97),
        DesignPattern(pattern_id="pat_squint_hierarchy", domain="visual_hierarchy", name="Scale + Contrast + Grouping Hierarchy", why_it_works="Guides eye scan order within 500ms without reading every label.", when_to_use=["Dashboards", "Checkout/Billing", "Onboarding"], when_to_avoid=["Uniform raw log streams"], source_ids=["src_nng", "src_m3_expressive"], confidence=0.95),
        DesignPattern(pattern_id="pat_5_state_resilience", domain="state_architecture", name="Explicit 5-State Resilience", why_it_works="Eliminates blank screens and provides recovery CTAs during offline/empty/error conditions.", when_to_use=["All offline-first retail, pharmacy, and field apps"], when_to_avoid=["Static splash-only views"], source_ids=["src_govuk", "src_polaris"], confidence=0.98),
        DesignPattern(pattern_id="pat_tabular_finance", domain="typography", name="Tabular Monospace Financial Alignment", why_it_works="Aligns currency columns and batch/GTIN codes vertically for zero misreads.", when_to_use=["Invoices", "Inventory", "POS Billing", "Fintech"], when_to_avoid=["Decorative marketing headlines"], source_ids=["src_ibm_carbon", "src_polaris"], confidence=0.96),
        DesignPattern(pattern_id="pat_originos7_60_30_10", domain="color_and_depth", name="OriginOS 7 60-30-10 Luminance Stacking", why_it_works="Uses 60% soft neutral canvas, 30% translucent elevated cards, and 10% desaturated semantic accents so interfaces feel calm and human-crafted.", when_to_use=["Retail POS", "Pharmacy", "Enterprise Mobile Apps"], when_to_avoid=["Brutalist monochrome posters"], source_ids=["src_vivo_originos7", "src_oklch"], confidence=0.95),
    ]


def get_design_quality_rules() -> List[DesignQualityRule]:
    return [
        DesignQualityRule(rule_id="DQR-CONTRAST-AA", category="contrast", description="Normal text and semantic fg/bg pairs must achieve >= 4.5:1 WCAG AA contrast.", threshold=">= 4.5:1", source_ids=["src_wcag22"]),
        DesignQualityRule(rule_id="DQR-TOUCH-48DP", category="touch_target", description="Interactive mobile controls must provide >= 48x48dp hit bounds.", threshold=">= 48dp", source_ids=["src_wcag22"]),
        DesignQualityRule(rule_id="DQR-GRID-4PT", category="spacing", description="All spacing and padding tokens must align to a 4dp/8dp mathematical grid.", threshold="mod 4 == 0", source_ids=["src_ibm_carbon"]),
        DesignQualityRule(rule_id="DQR-HIERARCHY-SCALE", category="typography", description="Display/headline size must be >= 1.5x body size for clear hierarchy.", threshold=">= 1.5x", source_ids=["src_m3_expressive", "src_nng"]),
        DesignQualityRule(rule_id="DQR-REDUCED-MOTION", category="motion", description="Every non-trivial motion token must declare a reduced-motion fallback.", threshold="required", source_ids=["src_apple_hig", "src_m3_expressive"]),
        DesignQualityRule(rule_id="DQR-ORIGIN7-603010", category="contrast", description="Enforce 60% neutral canvas, 30% elevated card surfaces, and <=10% desaturated semantic accents (zero neon/cyber glows).", threshold="60/30/10", source_ids=["src_vivo_originos7"]),
        DesignQualityRule(rule_id="DQR-ORIGIN7-NO-PURE-EXTREMES", category="contrast", description="Avoid pure #000000 OLED smear and #FFFFFF full-screen glare; use tiered charcoal (#12151C) and mist canvas (#EFF3F9).", threshold="L in [0.12, 0.985]", source_ids=["src_vivo_originos7", "src_oklch"]),
        DesignQualityRule(rule_id="DQR-ORIGIN7-CONTROLLED-BLUR", category="layout", description="Restrict RenderEffect Gaussian blur to floating navigation docks, dialogs, and modal sheets (API 31+) with solid fallback.", threshold="floating_chrome_only", source_ids=["src_vivo_originos7", "src_apple_hig"]),
    ]
