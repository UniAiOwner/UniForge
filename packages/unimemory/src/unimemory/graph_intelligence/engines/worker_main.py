"""P3.6 Isolated `python -I` Stdio JSON-RPC Worker Entrypoint."""

from __future__ import annotations

import argparse
import os
import sys

from unimemory.graph_intelligence.contracts import GraphProjection
from unimemory.graph_intelligence.engines.contracts import (
    IntelligenceRequest,
    WorkerHealthStatus,
)
from unimemory.graph_intelligence.engines.deterministic import DeterministicGraphEngine
from unimemory.graph_intelligence.engines.worker_protocol import (
    WorkerMethod,
    WorkerResponse,
    apply_worker_resource_limits,
    current_rss_mb,
    decode_request,
    encode_message,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Isolated UniMemory graph intelligence worker")
    parser.add_argument("--max-memory-mb", type=int, default=512)
    parser.add_argument("--timeout-ms", type=int, default=5000)
    args = parser.parse_args(argv)

    apply_worker_resource_limits(
        max_memory_mb=args.max_memory_mb,
        timeout_ms=args.timeout_ms,
    )
    engine = DeterministicGraphEngine()

    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        req_id = "unknown"
        try:
            req = decode_request(line)
            req_id = req.request_id
            if req.method == WorkerMethod.HEALTH:
                status = WorkerHealthStatus(
                    engine_id=engine.ENGINE_ID,
                    healthy=True,
                    pid=os.getpid(),
                    rss_mb=current_rss_mb(),
                    detail="isolated_worker_ready",
                )
                resp = WorkerResponse(
                    request_id=req_id,
                    ok=True,
                    result=status.model_dump(mode="json"),
                )
            elif req.method == WorkerMethod.PREDICT:
                intel_req = IntelligenceRequest.model_validate(req.params["request"])
                projection = GraphProjection.model_validate(req.params["projection"])
                result = engine.predict(intel_req, projection)
                resp = WorkerResponse(
                    request_id=req_id,
                    ok=True,
                    result=result.model_dump(mode="json"),
                )
            elif req.method == WorkerMethod.SHUTDOWN:
                resp = WorkerResponse(request_id=req_id, ok=True, result={"shutdown": True})
                sys.stdout.write(encode_message(resp))
                sys.stdout.flush()
                return 0
            else:
                resp = WorkerResponse(
                    request_id=req_id,
                    ok=False,
                    error=f"Unsupported worker method: {req.method}",
                    error_code="UNSUPPORTED_METHOD",
                )
        except Exception as exc:
            resp = WorkerResponse(
                request_id=req_id,
                ok=False,
                error=f"{type(exc).__name__}: {exc}",
                error_code="WORKER_ERROR",
            )
        sys.stdout.write(encode_message(resp))
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
