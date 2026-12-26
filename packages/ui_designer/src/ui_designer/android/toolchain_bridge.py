"""Decoupled Android toolchain bridge for standalone `ui_designer`."""

from __future__ import annotations

import importlib
import logging
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable, Optional, Protocol, runtime_checkable

from pydantic import BaseModel, Field


class FallbackToolchainInfo(BaseModel):
    sdk_root: Optional[str] = None
    adb_path: Optional[str] = None
    gradle_path: Optional[str] = None
    java_path: Optional[str] = None


class FallbackComplianceReport(BaseModel):
    passed: bool = True
    violations: list[str] = Field(default_factory=list)


class FallbackBuildReport(BaseModel):
    passed: bool = False
    exit_code: int = 1
    stdout: str = ""
    stderr: str = ""


@runtime_checkable
class AndroidToolchainProtocol(Protocol):
    def detect_toolchain(self, repo_root: Optional[Path] = None) -> Any: ...
    def check_compliance(self, repo_root: Path) -> Any: ...
    def run_gradle(self, repo_root: Path, task: str = ":app:testDebugUnitTest", timeout: int = 600) -> Any: ...


_ENGINE_FACTORY: Optional[Callable[[], AndroidToolchainProtocol]] = None
logger = logging.getLogger(__name__)


def register_android_engine_factory(
    factory: Optional[Callable[[], AndroidToolchainProtocol]],
) -> None:
    """Register an external AndroidEngine factory (e.g., from UniForge host)."""
    global _ENGINE_FACTORY
    _ENGINE_FACTORY = factory


class _StandaloneAndroidToolchainFallback:
    """Pure standalone Android toolchain fallback when host engine is absent."""

    def detect_toolchain(self, repo_root: Optional[Path] = None) -> FallbackToolchainInfo:
        sdk = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
        gradle = shutil.which("gradle")
        if repo_root is not None and (repo_root / "gradlew").is_file():
            gradle = str(repo_root / "gradlew")
        return FallbackToolchainInfo(
            sdk_root=sdk if sdk and Path(sdk).is_dir() else None,
            adb_path=shutil.which("adb"),
            gradle_path=gradle,
            java_path=shutil.which("java"),
        )

    def check_compliance(self, repo_root: Path) -> FallbackComplianceReport:
        return FallbackComplianceReport(passed=repo_root.exists(), violations=[])

    def run_gradle(
        self,
        repo_root: Path,
        task: str = ":app:testDebugUnitTest",
        timeout: int = 600,
    ) -> FallbackBuildReport:
        gradlew = repo_root / "gradlew"
        cmd_bin = str(gradlew) if gradlew.is_file() else shutil.which("gradle")
        if not cmd_bin:
            return FallbackBuildReport(passed=False, exit_code=127, stderr="Gradle not found")
        proc = subprocess.run(
            [cmd_bin, task, "--offline"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return FallbackBuildReport(
            passed=proc.returncode == 0,
            exit_code=proc.returncode,
            stdout=proc.stdout,
            stderr=proc.stderr,
        )


def get_android_engine() -> AndroidToolchainProtocol:
    """Return registered/discovered AndroidEngine or standalone fallback."""
    if _ENGINE_FACTORY is not None:
        return _ENGINE_FACTORY()
    try:
        mod = importlib.import_module(".".join(["uniforge", "android_engine"]))
        engine_cls = getattr(mod, "AndroidEngine", None)
        if engine_cls is not None:
            return engine_cls()
    except (ImportError, OSError) as exc:
        logger.debug("Host AndroidEngine unavailable (%s); using standalone fallback", exc)
    return _StandaloneAndroidToolchainFallback()
