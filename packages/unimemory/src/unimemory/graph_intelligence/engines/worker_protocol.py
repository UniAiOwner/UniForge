"""P3.5 Stdio JSON-RPC Worker Protocol & Resource Limit Helpers."""

from __future__ import annotations

import json
import math
import os
import sys
from enum import StrEnum
from typing import Any

from pydantic import Field

from unimemory.graph_intelligence.contracts import ContractModel


class WorkerMethod(StrEnum):
    HEALTH = "health"
    PREDICT = "predict"
    SHUTDOWN = "shutdown"


class WorkerRequest(ContractModel):
    request_id: str = Field(min_length=1)
    method: WorkerMethod
    params: dict[str, Any] = Field(default_factory=dict)


class WorkerResponse(ContractModel):
    request_id: str = Field(min_length=1)
    ok: bool
    result: dict[str, Any] | None = None
    error: str | None = None
    error_code: str | None = None


def encode_message(model: ContractModel) -> str:
    return model.model_dump_json() + "\n"


def decode_response(raw_line: str) -> WorkerResponse:
    data = json.loads(raw_line)
    return WorkerResponse.model_validate(data)


def decode_request(raw_line: str) -> WorkerRequest:
    data = json.loads(raw_line)
    return WorkerRequest.model_validate(data)


def apply_worker_resource_limits(*, max_memory_mb: int, timeout_ms: int) -> None:
    """Enforce POSIX RLIMIT_CORE, RLIMIT_CPU, and RLIMIT_AS inside isolated worker."""
    if sys.platform == "win32":
        return
    import resource

    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    cpu_secs = max(1, math.ceil(timeout_ms / 1000.0) + 1)
    soft_cpu, hard_cpu = resource.getrlimit(resource.RLIMIT_CPU)
    target_cpu = cpu_secs if hard_cpu == resource.RLIM_INFINITY else min(cpu_secs, hard_cpu)
    resource.setrlimit(resource.RLIMIT_CPU, (target_cpu, target_cpu))

    mem_bytes = max(32, int(max_memory_mb)) * 1024 * 1024
    _, hard_as = resource.getrlimit(resource.RLIMIT_AS)
    target_as = mem_bytes if hard_as == resource.RLIM_INFINITY else min(mem_bytes, hard_as)
    resource.setrlimit(resource.RLIMIT_AS, (target_as, target_as))


def current_rss_mb() -> float | None:
    """Read current process RSS in MiB without external dependencies."""
    statm = "/proc/self/statm"
    if os.path.exists(statm):
        try:
            parts = open(statm, encoding="ascii").read().split()
            if len(parts) >= 2:
                pages = int(parts[1])
                return round((pages * os.sysconf("SC_PAGE_SIZE")) / (1024 * 1024), 3)
        except OSError:
            pass
    return None
