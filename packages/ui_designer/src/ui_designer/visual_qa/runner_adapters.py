"""
Visual QA Runner Adapters for Android (Roborazzi) & Web (Playwright + axe-core).
Probes real host toolchains honestly (fail-closed / UNAVAILABLE when missing)
and generates deterministic runner scripts for Compose & Web visual/a11y verification.
"""

from __future__ import annotations

import shutil
import subprocess
from enum import Enum
from pathlib import Path
from pydantic import BaseModel


class RunnerState(str, Enum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"


class VisualQARunnerProbe(BaseModel):
    runner: str
    target_platform: str
    state: RunnerState
    command_hint: str
    reason: str = ""


class VisualQARunResult(BaseModel):
    runner: str
    executed: bool
    passed: bool
    exit_code: int = 1
    summary: str


def probe_roborazzi_runner(project_root: Path) -> VisualQARunnerProbe:
    """Checks if an Android Gradle wrapper and Roborazzi config exist in project_root."""
    gradlew = project_root / "gradlew"
    if not gradlew.is_file():
        return VisualQARunnerProbe(
            runner="roborazzi",
            target_platform="android_compose",
            state=RunnerState.UNAVAILABLE,
            command_hint="./gradlew verifyRoborazziDebug",
            reason=f"gradlew not found in {project_root}",
        )
    build_files = list(project_root.rglob("build.gradle*"))
    has_roborazzi = any("roborazzi" in bf.read_text(encoding="utf-8", errors="ignore").lower() for bf in build_files[:20])
    if not has_roborazzi:
        return VisualQARunnerProbe(
            runner="roborazzi",
            target_platform="android_compose",
            state=RunnerState.UNAVAILABLE,
            command_hint="./gradlew verifyRoborazziDebug",
            reason="Roborazzi plugin not configured in Gradle build files.",
        )
    return VisualQARunnerProbe(
        runner="roborazzi",
        target_platform="android_compose",
        state=RunnerState.AVAILABLE,
        command_hint="./gradlew verifyRoborazziDebug",
    )


def probe_playwright_axe_runner() -> VisualQARunnerProbe:
    """Checks if npx / playwright is installed on PATH."""
    npx = shutil.which("npx")
    pw = shutil.which("playwright")
    if pw or npx:
        return VisualQARunnerProbe(
            runner="playwright_axe",
            target_platform="web",
            state=RunnerState.AVAILABLE,
            command_hint="npx playwright test",
        )
    return VisualQARunnerProbe(
        runner="playwright_axe",
        target_platform="web",
        state=RunnerState.UNAVAILABLE,
        command_hint="npx playwright test",
        reason="playwright / npx not found on PATH.",
    )


def generate_roborazzi_compose_test(
    package_name: str,
    composable_name: str,
    screenshot_name: str,
) -> str:
    """Generates a Robolectric + Roborazzi Compose screenshot + interaction test."""
    return f"""package {package_name}

import androidx.compose.ui.test.junit4.createComposeRule
import com.github.takahirom.roborazzi.captureRoboImage
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class {composable_name}ScreenshotTest {{
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun capture{composable_name}() {{
        composeRule.setContent {{
            {composable_name}()
        }}
        composeRule.captureRoboImage("{screenshot_name}.png")
    }}
}}
"""


def generate_playwright_axe_spec(url: str, screenshot_name: str) -> str:
    """Generates a Playwright visual snapshot + axe-core WCAG accessibility test."""
    return f"""import {{ test, expect }} from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

test('{screenshot_name} visual and WCAG AA audit', async ({{ page }}) => {{
  await page.goto('{url}');
  const accessibilityScanResults = await new AxeBuilder({{ page }})
    .withTags(['wcag2a', 'wcag2aa', 'wcag22aa'])
    .analyze();
  expect(accessibilityScanResults.violations).toEqual([]);
  await expect(page).toHaveScreenshot('{screenshot_name}.png');
}});
"""


def generate_composable_preview_scanner_test(
    package_name: str,
    scan_package: str,
) -> str:
    """Generates a ComposablePreviewScanner + Roborazzi test scanning all @Preview composables."""
    return f"""package {package_name}

import com.github.takahirom.roborazzi.captureRoboImage
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.ParameterizedRobolectricTestRunner
import org.robolectric.annotation.GraphicsMode
import sergio.sastre.composable.preview.scanner.android.AndroidComposablePreviewScanner
import sergio.sastre.composable.preview.scanner.android.AndroidPreviewInfo
import sergio.sastre.composable.preview.scanner.core.preview.ComposablePreview

@RunWith(ParameterizedRobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class AutoPreviewRoborazziTest(
    private val preview: ComposablePreview<AndroidPreviewInfo>,
) {{
    companion object {{
        @JvmStatic
        @ParameterizedRobolectricTestRunner.Parameters
        fun values(): List<ComposablePreview<AndroidPreviewInfo>> =
            AndroidComposablePreviewScanner()
                .scanPackageTrees("{scan_package}")
                .getPreviews()
    }}

    @Test
    fun snapshotPreview() {{
        captureRoboImage("${{preview.methodName}}.png") {{
            preview()
        }}
    }}
}}
"""


def run_roborazzi_verify(project_root: Path, task: str = "verifyRoborazziDebug") -> VisualQARunResult:
    """Executes Roborazzi Gradle verification if configured, otherwise fails closed."""
    probe = probe_roborazzi_runner(project_root)
    if probe.state != RunnerState.AVAILABLE:
        return VisualQARunResult(
            runner="roborazzi",
            executed=False,
            passed=False,
            exit_code=1,
            summary=f"UNAVAILABLE: {probe.reason}",
        )
    proc = subprocess.run(
        [str(project_root / "gradlew"), task],
        cwd=str(project_root),
        capture_output=True,
        text=True,
        check=False,
        timeout=180,
    )
    return VisualQARunResult(
        runner="roborazzi",
        executed=True,
        passed=(proc.returncode == 0),
        exit_code=proc.returncode,
        summary=(proc.stdout or proc.stderr or "").strip()[:500],
    )
