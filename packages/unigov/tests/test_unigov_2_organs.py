"""
Unit tests for UniGov 2.0 (The Autonomous Sovereign Chief Architect).
Empirically verifies all 5 Cognitive Organs using isolated mock fixtures:
- Organ 1: Universal Codebase & Architecture Cartography
- Organ 2: Screen & Spatial UI Layout Intelligence
- Organ 3: Founder Vision & Ground Reality Anchor
- Organ 4: Autonomous Deliberative Reflex & Red Team Auto-Trigger
- Organ 5: Episodic Learning & Reflexive Rule Synthesizer
"""

import pytest
from pathlib import Path
from unigov.cartography import (
    ArchitectureCartographer,
    ArchitectureLayer,
    TechStackType,
)
from unigov.screen_intel import (
    ScreenIntelligenceScanner,
    UIComponentType,
)
from unigov.vision_anchor import (
    VisionAnchorAuditor,
    VisionViolationSeverity,
)
from unigov.auto_deliberation import (
    AutoDeliberationOrchestrator,
    DomainRiskCategory,
    RiskLevel,
)
from unigov.reflexive_learner import (
    ReflexiveLearner,
    ErrorCategory,
)


def test_organ1_cartography_stack_and_layers(tmp_path: Path):
    """Proves that Cartographer detects tech stack and Clean Architecture layers."""
    mock_project = tmp_path / "mock_app"
    mock_project.mkdir()
    (mock_project / "build.gradle.kts").write_text("// gradle android app")

    # Domain Layer
    domain_dir = mock_project / "src" / "domain"
    domain_dir.mkdir(parents=True)
    (domain_dir / "UserContract.kt").write_text("package domain\ninterface UserContract")

    # Data Layer
    data_dir = mock_project / "src" / "data"
    data_dir.mkdir(parents=True)
    (data_dir / "UserRepositoryImpl.kt").write_text("package data\nclass UserRepositoryImpl : UserContract")

    # Presentation Layer (with a layer leak: importing data.repository.UserRepositoryImpl)
    ui_dir = mock_project / "src" / "ui"
    ui_dir.mkdir(parents=True)
    (ui_dir / "UserScreen.kt").write_text(
        "package ui\nimport data.repository.UserRepositoryImpl;\n@Composable fun UserScreen() {}"
    )

    cartographer = ArchitectureCartographer(mock_project)
    arch_map = cartographer.scan()

    assert arch_map.primary_stack == TechStackType.ANDROID_COMPOSE
    assert arch_map.total_files_scanned == 3
    assert arch_map.layer_counts[ArchitectureLayer.DOMAIN.value] == 1
    assert arch_map.layer_counts[ArchitectureLayer.DATA.value] == 1
    assert arch_map.layer_counts[ArchitectureLayer.PRESENTATION.value] == 1
    assert len(arch_map.layer_violations) == 1
    assert "LAYER_LEAK" in arch_map.layer_violations[0]


def test_organ2_screen_intel_compose_wireframe(tmp_path: Path):
    """Proves that Screen Intelligence extracts UI wireframes and flags sub-48dp touch targets."""
    mock_project = tmp_path / "mock_compose"
    mock_project.mkdir()

    compose_file = mock_project / "CheckoutScreen.kt"
    compose_file.write_text("""
    @Composable
    fun CheckoutScreen() {
        Scaffold(
            topBar = { TopAppBar(title = { Text("Checkout") }) },
            bottomBar = { NavigationBar() }
        ) { paddingValues ->
            LazyColumn {
                item {
                    Button(modifier = Modifier.size(32.dp), onClick = {}) {
                        Text("Pay Now")
                    }
                    OutlinedTextField(value = "", onValueChange = {})
                }
            }
        }
    }
    """)

    scanner = ScreenIntelligenceScanner(mock_project)
    screens = scanner.scan_all_screens()

    assert len(screens) == 1
    screen = screens[0]
    assert screen.screen_name == "CheckoutScreen"
    assert screen.has_scaffold is True
    assert screen.has_top_bar is True
    assert screen.has_bottom_bar is True
    assert screen.has_scroll_container is True
    assert screen.edge_to_edge_compliant is True

    # Verify Button touch bounds check caught the 32.dp button
    assert len(screen.touch_target_violations) == 1
    assert "WCAG 48x48dp touch bounds" in screen.touch_target_violations[0]


def test_organ3_vision_anchor_money_and_suppress(tmp_path: Path):
    """Proves that Vision Anchor flags Float money (Law ACC-001) and @Suppress (Law-000)."""
    mock_project = tmp_path / "mock_retail"
    mock_project.mkdir()

    bad_retail_file = mock_project / "BillingLogic.kt"
    bad_retail_file.write_text("""
    package billing
    @Suppress("UNCHECKED_CAST")
    class BillingLogic {
        val totalPrice: Float = 199.99f
    }
    """)

    auditor = VisionAnchorAuditor(mock_project)
    report = auditor.audit_project()

    assert report.passed is False
    assert report.critical_count == 2
    rule_ids = [v.rule_id for v in report.violations]
    assert "LAW-ACC-001" in rule_ids
    assert "LAW-000-SUPPRESS" in rule_ids


def test_organ4_auto_deliberation_red_team_trigger():
    """Proves that high-risk financial code automatically triggers Devil's Advocate & Red Team."""
    orchestrator = AutoDeliberationOrchestrator()

    # Low risk standard change
    low_risk = orchestrator.evaluate_change_risk(
        file_path="src/ui/theme/Color.kt",
        diff_text="val BrandBlue = Color(0xFF0055FF)",
        affected_file_count=1,
    )
    assert low_risk.risk_level == RiskLevel.LOW
    assert len(low_risk.auto_triggered_councils) == 0
    assert low_risk.ratified is True

    # High risk financial change with float money bug
    high_risk = orchestrator.evaluate_change_risk(
        file_path="src/domain/invoice/TaxCalculator.kt",
        diff_text="fun calculateGst(amount: Double): Float { return amount * 0.18f }",
        affected_file_count=5,
    )
    assert high_risk.risk_score >= 50
    assert high_risk.risk_level in [RiskLevel.HIGH, RiskLevel.EXTREME]
    assert "Devil's Advocate Council" in high_risk.auto_triggered_councils
    assert "Red Team Adversarial Council" in high_risk.auto_triggered_councils
    assert high_risk.ratified is False  # Blocked by Devil's Advocate critique!
    assert len(high_risk.adversarial_critiques) >= 1
    assert "Floating-Point Imprecision" in high_risk.adversarial_critiques[0].attack_vector


def test_organ5_reflexive_learner_rule_synthesis():
    """Proves that recurring failure episodes are clustered and synthesized into candidate invariant rules."""
    learner = ReflexiveLearner()

    # Record two identical syntax/import failures
    learner.record_failure(
        category=ErrorCategory.MISSING_IMPORT,
        file_path="src/domain/Invoice.kt",
        error_message="Unresolved reference: IntegerPaise in billing domain",
    )
    learner.record_failure(
        category=ErrorCategory.MISSING_IMPORT,
        file_path="src/data/InvoiceDao.kt",
        error_message="Unresolved reference: IntegerPaise in billing domain",
    )

    rules = learner.cluster_and_synthesize_rules(recurrence_threshold=2)

    assert len(rules) == 1
    rule = rules[0]
    assert "INV-AUTO-" in rule.rule_id
    assert rule.target_category == ErrorCategory.MISSING_IMPORT
    assert rule.frequency_count == 2
    assert rule.status == "PENDING_APPROVAL"  # Protected by UniEvolve Lock 3
