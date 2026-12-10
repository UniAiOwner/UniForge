"""P8.4: UniMed CameraX, Permission Rationale FSM, GS1 DataMatrix & Cross-App Isolation Tests."""

from __future__ import annotations

from pathlib import Path
import pytest

from uniforge.ui_designer import UniUiDesigner
from uniforge.ui_designer.android.compiler import AndroidComposeCompiler
from uniforge.ui_designer.android.ir import AndroidTargetConfig, CompilationStatus, ProjectMode
from uniforge.ui_designer.android.runtime.privacy import PrivacyAndPermissionVerifier
from uniforge.ui_designer.core.models import LayerId, LayerStatus, TargetPlatform


def _compile_pilot(name: str, vision: str, tmp_path: Path):
    designer = UniUiDesigner()
    ctx = designer.build_product_context(vision, project_name=name, platforms=[TargetPlatform.ANDROID])
    spec = designer.generate_design_system(ctx)
    bundle = designer.compose(ctx, spec)
    slug = name.strip().lower().replace(" ", "_") or "empty"
    out_dir = tmp_path / slug
    pkg_slug = "".join(ch for ch in slug if ch.isalnum()) or "app"
    cfg = AndroidTargetConfig(
        mode=ProjectMode.NEW,
        package_name=f"com.uniforge.{pkg_slug}",
        application_id=f"com.uniforge.{pkg_slug}",
    )
    res = designer.generate_android(bundle, spec, out_dir, cfg)
    assert res.status in {CompilationStatus.SUCCESS, CompilationStatus.SUCCESS_WITH_WARNINGS}
    return bundle, res, out_dir


def test_unimed_emits_camerax_gs1_and_privacy_pass(tmp_path: Path) -> None:
    bundle, res, out_dir = _compile_pilot(
        "UniMed",
        "Pharmacy ERP with GS1 batch/expiry scan and patient prescription ledger",
        tmp_path,
    )
    paths = {a.rel_path for a in res.artifacts}
    assert "app/src/main/java/com/uniforge/unimed/camera/CameraPermissionState.kt" in paths
    assert "app/src/main/java/com/uniforge/unimed/camera/Gs1DataMatrixParser.kt" in paths
    assert "app/src/main/java/com/uniforge/unimed/camera/CameraScannerPane.kt" in paths

    manifest = (out_dir / "app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
    assert "android.permission.CAMERA" in manifest
    assert 'android:name="android.hardware.camera" android:required="false"' in manifest

    gradle_kts = (out_dir / "app/build.gradle.kts").read_text(encoding="utf-8")
    assert "androidx.camera:camera-core:1.4.1" in gradle_kts
    assert "androidx.camera:camera-camera2:1.4.1" in gradle_kts
    assert "androidx.camera:camera-lifecycle:1.4.1" in gradle_kts
    assert "androidx.camera:camera-view:1.4.1" in gradle_kts
    assert "com.google.mlkit:barcode-scanning:17.3.0" in gradle_kts

    main_activity = (out_dir / "app/src/main/java/com/uniforge/unimed/MainActivity.kt").read_text(encoding="utf-8")
    assert "FLAG_SECURE" in main_activity

    privacy = {p["check"]: p for p in PrivacyAndPermissionVerifier().inspect(bundle.contracts[0], out_dir)}
    assert privacy["flag_secure_policy"]["static_status"] == LayerStatus.PASS.value
    assert privacy["camera_least_privilege"]["static_status"] == LayerStatus.PASS.value


def test_uniretail_and_uniforge_exclude_camerax_boundary(tmp_path: Path) -> None:
    for name, vision in [
        ("UniRetail", "Offline-first retail POS billing and customer khata ledger"),
        ("UniForge", "Developer UI design studio and architecture console"),
    ]:
        _, res, out_dir = _compile_pilot(name, vision, tmp_path)
        paths = {a.rel_path for a in res.artifacts}
        assert not any(p.endswith("CameraScannerPane.kt") for p in paths)
        assert not any(p.endswith("Gs1DataMatrixParser.kt") for p in paths)
        gradle_kts = (out_dir / "app/build.gradle.kts").read_text(encoding="utf-8")
        assert "androidx.camera:camera-core" not in gradle_kts


def test_cross_app_isolation_matrix(tmp_path: Path) -> None:
    designer = UniUiDesigner()

    # 1. UniMed without L11 / CAMERA permission -> no CameraX
    ctx = designer.build_product_context("Pharmacy directory", project_name="UniMed", platforms=[TargetPlatform.ANDROID])
    ds = designer.generate_design_system(ctx)
    bundle = designer.compose(ctx, ds)
    for c in bundle.contracts:
        c.architecture.applicable_layers = [layer for layer in c.architecture.applicable_layers if layer != LayerId.L11]
    res_no_cam = designer.generate_android(
        bundle,
        ds,
        tmp_path / "unimed_nocam",
        AndroidTargetConfig(mode=ProjectMode.NEW, package_name="com.uniforge.unimed", application_id="com.uniforge.unimed"),
    )
    assert not any(a.rel_path.endswith("CameraScannerPane.kt") for a in res_no_cam.artifacts)

    # 2. Any app WITHOUT L11 / CAMERA permission -> must not emit CameraX (capability-driven, not name-driven)
    for name in ("RetailApp", "WorkspaceApp", "PharmacyLite"):
        ctx_x = designer.build_product_context("App", project_name=name, platforms=[TargetPlatform.ANDROID])
        ds_x = designer.generate_design_system(ctx_x)
        bundle_x = designer.compose(ctx_x, ds_x)
        for c in bundle_x.contracts:
            c.architecture.applicable_layers = [layer for layer in c.architecture.applicable_layers if layer != LayerId.L11]
        pkg = f"com.uniforge.{name.lower()}"
        res_x = designer.generate_android(
            bundle_x,
            ds_x,
            tmp_path / f"iso_{name.lower()}",
            AndroidTargetConfig(mode=ProjectMode.NEW, package_name=pkg, application_id=pkg),
        )
        assert not any(a.rel_path.endswith("CameraScannerPane.kt") for a in res_x.artifacts), f"{name} without L11 must not emit CameraX"

    # 3. Casing variations of UniMed WITH L11 / CAMERA -> enabled
    for idx, name in enumerate(("unimed", "UNIMED")):
        ctx_u = designer.build_product_context("Pharmacy scan", project_name=name, platforms=[TargetPlatform.ANDROID])
        ds_u = designer.generate_design_system(ctx_u)
        bundle_u = designer.compose(ctx_u, ds_u)
        for c in bundle_u.contracts:
            if LayerId.L11 not in c.architecture.applicable_layers:
                c.architecture.applicable_layers.append(LayerId.L11)
        res_u = designer.generate_android(
            bundle_u,
            ds_u,
            tmp_path / f"case_{idx}",
            AndroidTargetConfig(mode=ProjectMode.NEW, package_name="com.uniforge.unimed", application_id="com.uniforge.unimed"),
        )
        assert any(a.rel_path.endswith("CameraScannerPane.kt") for a in res_u.artifacts)

    # 4. Unsupported target platform -> fail closed
    ctx_web = designer.build_product_context("Pharmacy web", project_name="UniMed", platforms=[TargetPlatform.WEB])
    ds_web = designer.generate_design_system(ctx_web)
    bundle_web = designer.compose(ctx_web, ds_web)
    with pytest.raises(ValueError, match="UNSUPPORTED target platform"):
        AndroidComposeCompiler().build_ir(bundle_web, ds_web)


def test_permission_fsm_and_camerax_lifecycle_contracts(tmp_path: Path) -> None:
    _, _, out_dir = _compile_pilot(
        "UniMed",
        "Pharmacy ERP with GS1 batch/expiry scan",
        tmp_path,
    )
    fsm_kt = (out_dir / "app/src/main/java/com/uniforge/unimed/camera/CameraPermissionState.kt").read_text(encoding="utf-8")
    for state_name in (
        "NOT_REQUESTED",
        "RATIONALE_REQUIRED",
        "REQUESTING",
        "GRANTED",
        "DENIED_CAN_ASK_AGAIN",
        "DENIED_PERMANENTLY",
        "REVOKED",
        "UNAVAILABLE",
    ):
        assert state_name in fsm_kt

    pane_kt = (out_dir / "app/src/main/java/com/uniforge/unimed/camera/CameraScannerPane.kt").read_text(encoding="utf-8")
    for required_token in (
        "GS1 DataMatrix Scanner",
        "Continue to Camera",
        "shouldShowRequestPermissionRationale",
        "ACTION_APPLICATION_DETAILS_SETTINGS",
        "Lifecycle.Event.ON_RESUME",
        "ProcessCameraProvider",
        "STRATEGY_KEEP_ONLY_LATEST",
        "FORMAT_DATA_MATRIX",
        "imageProxy.close()",
        "DisposableEffect",
        "unbindAll()",
    ):
        assert required_token in pane_kt


def test_gs1_parser_contract_and_healthcare_date_policy(tmp_path: Path) -> None:
    _, _, out_dir = _compile_pilot(
        "UniMed",
        "Pharmacy ERP with GS1 batch/expiry scan",
        tmp_path,
    )
    parser_kt = (out_dir / "app/src/main/java/com/uniforge/unimed/camera/Gs1DataMatrixParser.kt").read_text(encoding="utf-8")
    for token in (
        "MAX_PAYLOAD_LENGTH = 512",
        "isValidGtin14CheckDigit",
        "validateHealthcareExpiryYymmdd",
        "]d2",
        "UNSUPPORTED_GS1_128_IDENTIFIER",
        "UNSUPPORTED_AIM_IDENTIFIER",
        "HEALTHCARE_DAY_00_PROHIBITED",
        "INVALID_EXPIRY_DATE",
        "INVALID_GTIN_CHECK_DIGIT",
        "MISSING_GTIN",
        "DUPLICATE_AI",
        "UNKNOWN_AI",
        "PAYLOAD_TOO_LARGE",
        "EMPTY_PAYLOAD",
    ):
        assert token in parser_kt
