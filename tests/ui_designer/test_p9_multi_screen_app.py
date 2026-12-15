"""P9: ApplicationContract, ScreenGraph, Shared DesignSystem, ComponentRegistry & 9-Screen Compiler Tests."""

from __future__ import annotations

from pathlib import Path
import pytest

from uniforge.ui_designer import UniUiDesigner
from uniforge.ui_designer.android.ir import CompilationStatus
from uniforge.ui_designer.architecture.screen_graph import ScreenGraphEngine
from tests.ui_designer.fixtures import build_unimed_application_contract
from uniforge.ui_designer.core.application_contract import (
    ApplicationContract,
    ApplicationScreenSpec,
    ComponentRefSpec,
    NavigationArgumentSpec,
    NavigationEdgeSpec,
)
from uniforge.ui_designer.core.models import TargetPlatform


def test_p9_application_contract_validation_and_adversarial_cases() -> None:
    app = build_unimed_application_contract()
    assert len(app.screens) == 9
    # Deterministic JSON round-trip
    raw_json = app.model_dump_json()
    reloaded = ApplicationContract.model_validate_json(raw_json)
    assert reloaded.model_dump_json() == raw_json

    # Duplicate screen_id rejected
    dup_screen = app.model_copy(deep=True)
    dup_screen.screens[1].screen_id = dup_screen.screens[0].screen_id
    with pytest.raises(ValueError, match="Duplicate screen_id"):
        ApplicationContract.model_validate(dup_screen.model_dump())

    # Duplicate route rejected
    dup_route = app.model_copy(deep=True)
    dup_route.screens[1].route = dup_route.screens[0].route
    with pytest.raises(ValueError, match="Duplicate route"):
        ApplicationContract.model_validate(dup_route.model_dump())

    # Unknown component rejected
    bad_comp = app.model_copy(deep=True)
    bad_comp.screens[0].component_ids.append("nonexistent_widget")
    with pytest.raises(ValueError, match="unknown component"):
        ApplicationContract.model_validate(bad_comp.model_dump())

    # Unknown navigation target rejected
    bad_tgt = app.model_copy(deep=True)
    bad_tgt.screens[0].navigation_targets.append("ghost_screen")
    with pytest.raises(ValueError, match="unknown navigation target"):
        ApplicationContract.model_validate(bad_tgt.model_dump())


def test_p9_screen_graph_reachability_cycles_and_arguments() -> None:
    app = build_unimed_application_contract()
    report = ScreenGraphEngine().validate(app)
    assert report.valid is True
    assert len(report.reachable_screen_ids) == 9
    assert report.unreachable_screen_ids == []
    assert len(report.cycles) > 0  # Bidirectional hub-and-spoke cycles are valid

    # Unreachable screen detected
    isolated = ApplicationContract(
        application_id="com.example.iso",
        package_name="com.example.iso",
        project_name="IsoApp",
        app_name="Iso App",
        design_system_ref="LINEAR_MINIMAL_WORKSPACE",
        start_screen_id="home",
        shared_components=[ComponentRefSpec(component_id="summary_card", category="data", accessibility_label="Summary")],
        screens=[
            ApplicationScreenSpec(screen_id="home", name="Home", route="app/home", screen_type="dashboard", purpose="Home", component_ids=["summary_card"]),
            ApplicationScreenSpec(screen_id="orphan", name="Orphan", route="app/orphan", screen_type="list", purpose="Orphan", component_ids=["summary_card"]),
        ],
    )
    iso_report = ScreenGraphEngine().validate(isolated)
    assert iso_report.valid is False
    assert iso_report.unreachable_screen_ids == ["orphan"]

    # Missing route argument detected
    arg_app = ApplicationContract(
        application_id="com.example.args",
        package_name="com.example.args",
        project_name="ArgApp",
        app_name="Arg App",
        design_system_ref="LINEAR_MINIMAL_WORKSPACE",
        start_screen_id="home",
        shared_components=[ComponentRefSpec(component_id="summary_card", category="data", accessibility_label="Summary")],
        screens=[
            ApplicationScreenSpec(screen_id="home", name="Home", route="app/home", screen_type="dashboard", purpose="Home", component_ids=["summary_card"], navigation_targets=["detail"]),
            ApplicationScreenSpec(screen_id="detail", name="Detail", route="app/detail/{itemId}", screen_type="detail", purpose="Detail", component_ids=["summary_card"]),
        ],
        navigation_edges=[
            NavigationEdgeSpec(from_screen_id="home", to_screen_id="detail", action_id="open_detail", label="Open Detail", arguments=[]),
        ],
    )
    arg_report = ScreenGraphEngine().validate(arg_app)
    assert arg_report.valid is False
    assert any("itemId" in err for err in arg_report.errors)

    arg_app.navigation_edges[0].arguments.append(NavigationArgumentSpec(name="itemId"))
    assert ScreenGraphEngine().validate(arg_app).valid is True


def test_p9_unimed_nine_screen_compilation_and_determinism(tmp_path: Path) -> None:
    designer = UniUiDesigner()
    ctx = designer.build_product_context(
        "Pharmacy ERP with medicine batch inventory, FEFO expiry alerts and GS1 DataMatrix scanner",
        project_name="UniMed",
        platforms=[TargetPlatform.ANDROID],
    )
    ds = designer.generate_design_system(ctx)
    app_contract = build_unimed_application_contract()

    out1 = tmp_path / "run1"
    out2 = tmp_path / "run2"
    res1 = designer.compile_application(app_contract, ds, output_dir=out1)
    res2 = designer.compile_application(app_contract, ds, output_dir=out2)

    assert res1.status in {CompilationStatus.SUCCESS, CompilationStatus.SUCCESS_WITH_WARNINGS}
    assert [(a.rel_path, a.sha256) for a in res1.artifacts] == [(a.rel_path, a.sha256) for a in res2.artifacts]

    paths = {a.rel_path for a in res1.artifacts}
    # All 9 screen files + 9 MVI state/ViewModel files
    expected_screens = [
        "Dashboard", "MedicineSearch", "Inventory", "Purchase",
        "Sales", "Customers", "Suppliers", "Reports", "Settings",
    ]
    for sname in expected_screens:
        assert f"app/src/main/java/com/uniforge/unimed/screens/{sname}Screen.kt" in paths
        assert f"app/src/main/java/com/uniforge/unimed/state/{sname}State.kt" in paths

    # Shared components emitted ONCE and reused
    assert "app/src/main/java/com/uniforge/unimed/components/SearchField.kt" in paths
    assert "app/src/main/java/com/uniforge/unimed/components/EntityListItem.kt" in paths
    assert "app/src/main/java/com/uniforge/unimed/components/StateFeedbackViews.kt" in paths

    # CameraX & GS1 preserved
    assert "app/src/main/java/com/uniforge/unimed/camera/CameraScannerPane.kt" in paths
    assert "app/src/main/java/com/uniforge/unimed/camera/Gs1DataMatrixParser.kt" in paths

    # AppNavigation includes all 9 routes
    nav_kt = (out1 / "app/src/main/java/com/uniforge/unimed/navigation/AppNavigation.kt").read_text(encoding="utf-8")
    for scr in app_contract.screens:
        assert f'composable("{scr.route}")' in nav_kt

    # Unknown token ref fails closed
    bad_tok_app = app_contract.model_copy(deep=True)
    bad_tok_app.screens[0].token_refs.append("color.nonexistent_token")
    with pytest.raises(ValueError, match="Unknown token reference"):
        designer.compile_application(bad_tok_app, ds)
