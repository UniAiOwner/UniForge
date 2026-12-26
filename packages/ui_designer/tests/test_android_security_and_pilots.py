"""Security, SafeSourceWriter, and 3-Target-App (UniRetail, UniMed, UniForge) P4 Tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from ui_designer import UniUiDesigner
from ui_designer.android.ir import AndroidTargetConfig, CompilationStatus, GeneratedSourceArtifact, ProjectMode
from ui_designer.android.source_writer import SafeSourceWriter
from ui_designer.android.validation import check_unique_normalized_names, validate_package_name
from ui_designer.core.models import LayerStatus, TargetPlatform


def test_validation_and_source_writer_security(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="reserved Kotlin keyword"):
        validate_package_name("com.class.app")
    with pytest.raises(ValueError, match="Unsafe path"):
        validate_package_name("com.example/../evil")
    with pytest.raises(ValueError, match="collision"):
        check_unique_normalized_names(["home-view", "home_view"])

    writer = SafeSourceWriter()
    out = tmp_path / "out"
    out.mkdir()
    unmanaged = out / "UserOwned.kt"
    unmanaged.write_text("// user code", encoding="utf-8")

    # Path traversal rejected
    with pytest.raises(ValueError, match="Unsafe"):
        writer.write_artifacts(
            out,
            [GeneratedSourceArtifact(rel_path="../escape.kt", content="x", sha256="a", owner_stage="test")],
            compilation_id="c1",
            input_hash="h1",
        )

    # Unmanaged overwrite rejected without force=True
    with pytest.raises(FileExistsError):
        writer.write_artifacts(
            out,
            [GeneratedSourceArtifact(rel_path="UserOwned.kt", content="new", sha256="b", owner_stage="test")],
            compilation_id="c1",
            input_hash="h1",
            force=False,
        )


@pytest.mark.parametrize(
    ("name", "brief", "expect_flag_secure"),
    [
        ("UniRetail", "Offline-first retail POS billing, inventory and GST receipt with barcode scanner", False),
        ("UniMed", "Pharmacy ERP with medicine batch inventory, FEFO expiry alerts and GS1 DataMatrix scanner", True),
        ("UniForge", "Developer tooling workspace dashboard with task DAG and review telemetry", False),
    ],
)
def test_three_target_product_generations_and_compliance(
    tmp_path: Path, name: str, brief: str, expect_flag_secure: bool
) -> None:
    designer = UniUiDesigner()
    ctx = designer.build_product_context(brief, project_name=name, platforms=[TargetPlatform.ANDROID])
    ds = designer.generate_design_system(ctx)
    bundle = designer.compose(ctx, ds)

    out_dir = tmp_path / name.lower()
    cfg = AndroidTargetConfig(
        mode=ProjectMode.NEW,
        package_name=f"com.uniforge.{name.lower()}",
        application_id=f"com.uniforge.{name.lower()}",
    )
    gen = designer.generate_android(bundle, ds, out_dir, cfg)
    assert gen.status in {CompilationStatus.SUCCESS, CompilationStatus.SUCCESS_WITH_WARNINGS}
    assert gen.android_compliance_passed is True
    assert gen.p2_audit_runtime_status == LayerStatus.UNVERIFIED

    pkg_dir = out_dir / "app" / "src" / "main" / "java" / "com" / "uniforge" / name.lower()
    main_act = (pkg_dir / "MainActivity.kt").read_text(encoding="utf-8")
    assert "enableEdgeToEdge()" in main_act
    if expect_flag_secure:
        assert "FLAG_SECURE" in main_act
