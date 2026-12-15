"""WS-12: Privacy, FLAG_SECURE & Least-Privilege Permission Verifier."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List

from uniforge.ui_designer.core.contracts import UniDesignContract
from uniforge.ui_designer.core.models import LayerId, LayerStatus


class PrivacyAndPermissionVerifier:
    """Verifies FLAG_SECURE and least-privilege manifest permissions against UDC."""

    def inspect(self, contract: UniDesignContract, project_path: Path) -> List[Dict[str, Any]]:
        root = Path(project_path)
        findings: List[Dict[str, Any]] = []

        manifests = list(root.rglob("AndroidManifest.xml"))
        kt_texts = [p.read_text(encoding="utf-8", errors="ignore") for p in sorted(root.rglob("*.kt"))]
        combined_kt = "\n".join(kt_texts)

        # 1. FLAG_SECURE policy check
        if contract.security_privacy.flag_secure:
            has_flag = "FLAG_SECURE" in combined_kt
            findings.append(
                {
                    "check": "flag_secure_policy",
                    "static_status": LayerStatus.PASS.value if has_flag else LayerStatus.FAIL.value,
                    "runtime_status": LayerStatus.UNVERIFIED.value,
                    "detail": (
                        "FLAG_SECURE present in MainActivity; runtime screenshot blocking requires device test."
                        if has_flag
                        else "UDC requires flag_secure=true, but FLAG_SECURE is missing."
                    ),
                }
            )

        # 2. Manifest CAMERA least-privilege check
        declared_perms: List[str] = []
        for m in manifests:
            try:
                tree = ET.fromstring(m.read_text(encoding="utf-8"))
                for elem in tree.findall("uses-permission"):
                    name = elem.attrib.get("{http://schemas.android.com/apk/res/android}name")
                    if name:
                        declared_perms.append(name)
            except ET.ParseError:
                continue

        if "android.permission.CAMERA" in declared_perms:
            l11_applicable = LayerId.L11 in contract.architecture.applicable_layers
            has_camera_ui = any(
                tok in combined_kt
                for tok in ("CameraX", "rememberCamera", "shouldShowRequestPermissionRationale", "Manifest.permission.CAMERA")
            )
            if not l11_applicable:
                findings.append(
                    {
                        "check": "camera_least_privilege",
                        "static_status": LayerStatus.FAIL.value,
                        "runtime_status": LayerStatus.UNVERIFIED.value,
                        "detail": "AndroidManifest.xml declares CAMERA permission while L11 is excluded in UDC.",
                    }
                )
            elif not has_camera_ui:
                findings.append(
                    {
                        "check": "camera_least_privilege",
                        "static_status": LayerStatus.WARN.value,
                        "runtime_status": LayerStatus.UNVERIFIED.value,
                        "detail": (
                            "Manifest declares android.permission.CAMERA for L11, but generated screens do not yet "
                            "implement CameraX or permission rationale UX; gate or defer permission until scanner UI is wired."
                        ),
                    }
                )
            else:
                findings.append(
                    {
                        "check": "camera_least_privilege",
                        "static_status": LayerStatus.PASS.value,
                        "runtime_status": LayerStatus.UNVERIFIED.value,
                        "detail": "CAMERA permission aligns with L11 and rationale/camera UI hooks.",
                    }
                )
        return findings
