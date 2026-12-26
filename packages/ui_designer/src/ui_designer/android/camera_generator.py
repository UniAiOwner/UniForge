"""P8.4: CameraX Lifecycle, Permission State Machine & Deterministic GS1 DataMatrix Generator."""

from __future__ import annotations

from typing import List, Tuple

from ui_designer.android.camera_permission_templates import (
    render_gs1_parser_kt,
    render_permission_fsm_kt,
)
from ui_designer.android.camera_scanner_template import render_scanner_pane_kt


class CameraGenerator:
    """Emits fail-closed permission FSM, CameraX preview/analyzer, and GS1 DataMatrix parser."""

    def emit_files(self, package_name: str, app_name: str = "This app") -> List[Tuple[str, str]]:
        java_base = f"app/src/main/java/{package_name.replace('.', '/')}"
        return [
            (f"{java_base}/camera/CameraPermissionState.kt", self._permission_fsm_kt(package_name)),
            (f"{java_base}/camera/Gs1DataMatrixParser.kt", self._gs1_parser_kt(package_name)),
            (f"{java_base}/camera/CameraScannerPane.kt", self._scanner_pane_kt(package_name, app_name=app_name)),
        ]

    def _permission_fsm_kt(self, package_name: str) -> str:
        return render_permission_fsm_kt(package_name)

    def _gs1_parser_kt(self, package_name: str) -> str:
        return render_gs1_parser_kt(package_name)

    def _scanner_pane_kt(self, package_name: str, app_name: str = "This app") -> str:
        return render_scanner_pane_kt(package_name, app_name=app_name)


__all__ = [
    "CameraGenerator",
    "render_gs1_parser_kt",
    "render_permission_fsm_kt",
    "render_scanner_pane_kt",
]
