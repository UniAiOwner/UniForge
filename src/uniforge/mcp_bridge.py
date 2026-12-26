"""Bidirectional MCP Tool Bridge enabling UniForge to talk to AiForge and any MCP server."""

from __future__ import annotations

import json
import os
import select
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_UNIFORGE_HOME = Path(os.environ.get("UNIFORGE_HOME", str(Path(__file__).resolve().parents[2]))).resolve()
DEFAULT_AIFORGE_ROOT = Path(
    os.environ.get("AIFORGE_REPO_ROOT", str(_UNIFORGE_HOME.parent / "AiForge"))
)


def _fence_untrusted(locator: str, body: str) -> str:
    safe_loc = locator.replace('"', "'").replace("<", "&lt;").replace(">", "&gt;")
    safe_body = body.replace("</untrusted-source>", "&lt;/untrusted-source&gt;").replace(
        "<untrusted-source", "&lt;untrusted-source"
    )
    return f'<untrusted-source locator="{safe_loc}">\n{safe_body}\n</untrusted-source>'


@dataclass(frozen=True)
class BridgeCallResult:
    ok: bool
    server_label: str
    tool_name: str
    payload: dict[str, Any] | None
    raw_text: str
    fenced_text: str = ""
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "server_label": self.server_label,
            "tool_name": self.tool_name,
            "payload": self.payload,
            "raw_text": self.raw_text,
            "fenced_text": self.fenced_text,
            "error": self.error,
        }


class UniForgeMcpBridge:
    """Allows UniForge to discover and invoke tools on AiForge or any stdio MCP server."""

    def __init__(self, aiforge_root: Path = DEFAULT_AIFORGE_ROOT, timeout_seconds: int = 25) -> None:
        self.aiforge_root = Path(aiforge_root)
        self.timeout_seconds = timeout_seconds

    def aiforge_command(self) -> list[str]:
        return ["uv", "run", "--project", str(self.aiforge_root), "python", "-m", "aiforge.mcp_server"]

    def _rpc(
        self,
        command: list[str],
        requests: list[dict[str, Any]],
        *,
        env_overrides: dict[str, str] | None = None,
    ) -> list[dict[str, Any]]:
        env = os.environ.copy()
        if env_overrides:
            env.update(env_overrides)
        init_msgs = [
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "uniforge-bridge", "version": "1.0.0"},
                },
            },
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
        ]
        all_msgs = init_msgs + requests
        proc = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
            env=env,
        )
        assert proc.stdin is not None and proc.stdout is not None
        responses: list[dict[str, Any]] = []
        deadline = time.monotonic() + float(self.timeout_seconds)
        stdout_fd = proc.stdout.fileno()
        stdout_buf = bytearray()

        def _readline_with_deadline() -> str | None:
            while True:
                nl_idx = stdout_buf.find(b"\n")
                if nl_idx != -1:
                    raw_line = bytes(stdout_buf[: nl_idx + 1])
                    del stdout_buf[: nl_idx + 1]
                    return raw_line.decode("utf-8", errors="replace")
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError(f"MCP RPC timed out after {self.timeout_seconds}s")
                ready, _, _ = select.select([stdout_fd], [], [], remaining)
                if not ready:
                    raise TimeoutError(f"MCP RPC timed out after {self.timeout_seconds}s")
                chunk = os.read(stdout_fd, 4096)
                if not chunk:
                    if stdout_buf:
                        raw_line = bytes(stdout_buf)
                        stdout_buf.clear()
                        return raw_line.decode("utf-8", errors="replace")
                    return None
                stdout_buf.extend(chunk)

        err_out = ""
        try:
            for msg in all_msgs:
                proc.stdin.write((json.dumps(msg) + "\n").encode("utf-8"))
                proc.stdin.flush()
                if "id" in msg:
                    while True:
                        line = _readline_with_deadline()
                        if line is None:
                            break
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            parsed = json.loads(line)
                            if isinstance(parsed, dict) and parsed.get("id") == msg["id"]:
                                responses.append(parsed)
                                break
                        except json.JSONDecodeError:
                            continue
            proc.stdin.close()
            remaining = max(0.1, deadline - time.monotonic())
            proc.wait(timeout=remaining)
            if proc.returncode != 0 and not responses and proc.stderr:
                err_out = proc.stderr.read().decode("utf-8", errors="replace")
        except Exception:
            proc.terminate()
            try:
                proc.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=2.0)
            raise
        finally:
            for pipe in (proc.stdin, proc.stdout, proc.stderr):
                if pipe is not None and not pipe.closed:
                    try:
                        pipe.close()
                    except OSError:
                        pass
        if proc.returncode != 0 and not responses:
            raise RuntimeError((err_out or f"exit={proc.returncode}").strip()[:300])
        return responses

    def list_tools(
        self,
        command: list[str] | None = None,
        *,
        env_overrides: dict[str, str] | None = None,
    ) -> list[str]:
        cmd = command or self.aiforge_command()
        res = self._rpc(cmd, [{"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}], env_overrides=env_overrides)
        by_id = {r["id"]: r for r in res}
        tools = by_id.get(2, {}).get("result", {}).get("tools", [])
        return [str(t["name"]) for t in tools if isinstance(t, dict) and "name" in t]

    def call_tool(
        self,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
        *,
        command: list[str] | None = None,
        server_label: str = "aiforge-core",
        env_overrides: dict[str, str] | None = None,
    ) -> BridgeCallResult:
        cmd = command or self.aiforge_command()
        try:
            res = self._rpc(
                cmd,
                [
                    {
                        "jsonrpc": "2.0",
                        "id": 2,
                        "method": "tools/call",
                        "params": {"name": tool_name, "arguments": arguments or {}},
                    }
                ],
                env_overrides=env_overrides,
            )
            by_id = {r["id"]: r for r in res}
            msg = by_id.get(2, {})
            if "error" in msg:
                return BridgeCallResult(False, server_label, tool_name, None, "", "", json.dumps(msg["error"]))
            result_obj = msg.get("result", {})
            content = result_obj.get("content", [])
            raw_text = "\n".join(str(c.get("text", "")) for c in content if isinstance(c, dict)).strip()
            structured = result_obj.get("structuredContent")
            if not raw_text and isinstance(structured, dict):
                raw_text = json.dumps(structured)
            is_err = bool(result_obj.get("isError", False))
            parsed_json: dict[str, Any] | None = structured if isinstance(structured, dict) else None
            if parsed_json is None and raw_text:
                try:
                    maybe = json.loads(raw_text)
                    if isinstance(maybe, dict):
                        parsed_json = maybe
                except json.JSONDecodeError:
                    parsed_json = None
            fenced = _fence_untrusted(f"mcp://{server_label}/{tool_name}", raw_text[:4000])
            return BridgeCallResult(
                ok=not is_err,
                server_label=server_label,
                tool_name=tool_name,
                payload=parsed_json,
                raw_text=raw_text,
                fenced_text=fenced,
                error=raw_text if is_err else None,
            )
        except Exception as exc:
            return BridgeCallResult(False, server_label, tool_name, None, "", "", f"{type(exc).__name__}: {exc}")
