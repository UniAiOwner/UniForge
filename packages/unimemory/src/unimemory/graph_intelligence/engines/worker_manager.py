"""P3.7–P3.8 Isolated Worker Containment, Budgets, Health & Deterministic Fallback."""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Sequence

import unimemory
from unimemory.graph_intelligence.contracts import GraphProjection
from unimemory.graph_intelligence.engines.contracts import (
    IntelligenceRequest,
    IntelligenceResult,
    WorkerHealthStatus,
)
from unimemory.graph_intelligence.engines.deterministic import DeterministicGraphEngine
from unimemory.graph_intelligence.engines.registry import validate_request_compatibility
from unimemory.graph_intelligence.engines.worker_protocol import (
    WorkerMethod,
    WorkerRequest,
    decode_response,
    encode_message,
)


class WorkerExecutionError(RuntimeError):
    """Raised when an isolated worker fails/times out and fallback is disabled."""

    def __init__(self, message: str, *, status: str = "WORKER_ERROR") -> None:
        super().__init__(message)
        self.status = status


class IsolatedWorkerManager:
    """Runs graph intelligence predictions in an isolated `python -I` subprocess with fallback."""

    def __init__(
        self,
        *,
        worker_command: Sequence[str] | None = None,
        fallback_engine: DeterministicGraphEngine | None = None,
    ) -> None:
        self._custom_command = list(worker_command) if worker_command is not None else None
        self.fallback_engine = fallback_engine or DeterministicGraphEngine()

    def _worker_env(self) -> dict[str, str]:
        unimemory_src = str(Path(unimemory.__file__).resolve().parents[1])
        env: dict[str, str] = {
            "PATH": os.environ.get("PATH", os.defpath),
            "PYTHONPATH": unimemory_src,
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        return env

    def _build_command(self, *, max_memory_mb: int, timeout_ms: int) -> list[str]:
        if self._custom_command is not None:
            return list(self._custom_command)
        unimemory_src = str(Path(unimemory.__file__).resolve().parents[1])
        bootstrap = (
            "import sys, runpy; "
            "src = sys.argv.pop(1); "
            "sys.path.insert(0, src); "
            "runpy.run_module('unimemory.graph_intelligence.engines.worker_main', run_name='__main__')"
        )
        return [
            sys.executable,
            "-I",
            "-c",
            bootstrap,
            unimemory_src,
            "--max-memory-mb",
            str(max_memory_mb),
            "--timeout-ms",
            str(timeout_ms),
        ]

    def _run_rpc(
        self,
        worker_req: WorkerRequest,
        *,
        max_memory_mb: int,
        timeout_ms: int,
    ):
        cmd = self._build_command(max_memory_mb=max_memory_mb, timeout_ms=timeout_ms)
        timeout_s = max(0.01, timeout_ms / 1000.0)
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=self._worker_env(),
            start_new_session=True,
        )
        payload = encode_message(worker_req) + encode_message(
            WorkerRequest(request_id=f"{worker_req.request_id}-sd", method=WorkerMethod.SHUTDOWN)
        )
        try:
            stdout, stderr = proc.communicate(input=payload, timeout=timeout_s)
        except subprocess.TimeoutExpired as exc:
            proc.kill()
            proc.wait()
            raise WorkerExecutionError(
                f"Isolated worker exceeded timeout ({timeout_ms} ms)",
                status="TIMED_OUT",
            ) from exc

        if proc.returncode != 0 and not (stdout or "").strip():
            detail = (stderr or f"exit={proc.returncode}").strip()[:300]
            raise WorkerExecutionError(f"Isolated worker crashed: {detail}", status="CRASHED")

        first_line = ""
        for line in (stdout or "").splitlines():
            if line.strip():
                first_line = line.strip()
                break
        if not first_line:
            detail = (stderr or f"exit={proc.returncode}").strip()[:300]
            raise WorkerExecutionError(f"Isolated worker produced no response: {detail}", status="CRASHED")

        try:
            resp = decode_response(first_line)
        except Exception as exc:
            raise WorkerExecutionError(f"Invalid worker response: {exc}", status="PROTOCOL_ERROR") from exc

        if not resp.ok or resp.result is None:
            raise WorkerExecutionError(
                resp.error or "Worker returned failure",
                status=resp.error_code or "WORKER_ERROR",
            )
        return resp.result

    def health_check(self, *, max_memory_mb: int = 512, timeout_ms: int = 2000) -> WorkerHealthStatus:
        req = WorkerRequest(request_id=f"hlth-{uuid.uuid4().hex[:8]}", method=WorkerMethod.HEALTH)
        try:
            raw = self._run_rpc(req, max_memory_mb=max_memory_mb, timeout_ms=timeout_ms)
            return WorkerHealthStatus.model_validate(raw)
        except WorkerExecutionError as exc:
            return WorkerHealthStatus(
                engine_id=self.fallback_engine.ENGINE_ID,
                healthy=False,
                detail=f"{exc.status}: {exc}",
            )

    def predict(self, request: IntelligenceRequest, projection: GraphProjection) -> IntelligenceResult:
        validate_request_compatibility(request, self.fallback_engine.CAPABILITY, projection)
        rpc_req = WorkerRequest(
            request_id=f"rpc-{request.request_id}",
            method=WorkerMethod.PREDICT,
            params={
                "request": request.model_dump(mode="json"),
                "projection": projection.model_dump(mode="json"),
            },
        )
        try:
            raw = self._run_rpc(
                rpc_req,
                max_memory_mb=request.policy.max_memory_mb,
                timeout_ms=request.policy.timeout_ms,
            )
            return IntelligenceResult.model_validate(raw)
        except WorkerExecutionError as exc:
            if not request.policy.allow_fallback:
                raise
            fb = self.fallback_engine.predict(request, projection)
            return fb.model_copy(
                update={
                    "fallback_used": True,
                    "warnings": (*fb.warnings, f"worker_fallback:{exc.status}:{exc}"),
                }
            )
