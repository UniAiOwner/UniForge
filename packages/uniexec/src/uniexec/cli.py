"""Dependency-free CLI for UniExec 2.0."""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from uniexec import __version__
from uniexec.runtime import build_default_compat_engine


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="uniexec",
        description="UniExec 2.0: Policy-governed, capability-gated sandbox runtime.",
    )
    parser.add_argument(
        "--allow-unverified-for-testing",
        action="store_true",
        help="Explicit opt-in to run the experimental Linux Bubblewrap backend.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("version", help="Print UniExec 2.0 version.")

    doctor_p = sub.add_parser("doctor", help="Run host isolation and sandbox preflight checks.")
    doctor_p.add_argument("--json", action="store_true", help="Output JSON diagnostics.")

    eval_p = sub.add_parser("eval", help="Execute an inline Python snippet in the sandbox.")
    eval_p.add_argument("code", help="Python source code to execute.")
    eval_p.add_argument("-t", "--timeout", type=float, default=10.0, help="Timeout in seconds.")
    eval_p.add_argument("--json", action="store_true", help="Output JSON result.")

    run_p = sub.add_parser("run", help="Execute a Python script file in the sandbox.")
    run_p.add_argument("script_path", type=Path, help="Path to Python script.")
    run_p.add_argument("-t", "--timeout", type=float, default=10.0, help="Timeout in seconds.")
    run_p.add_argument("--json", action="store_true", help="Output JSON result.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "version":
        print(f"uniexec {__version__}")
        return 0

    allow_unverified = args.allow_unverified_for_testing or (
        os.environ.get("UNIEXEC_ALLOW_UNVERIFIED_FOR_TESTING") == "1"
    )
    engine = build_default_compat_engine(allow_unverified_for_testing=allow_unverified)

    if args.command == "doctor":
        doc = engine.doctor()
        if args.json:
            print(json.dumps(doc, indent=2, default=str))
        else:
            status_label = "HEALTHY" if doc["is_healthy"] else "UNHEALTHY"
            print(f"UniExec 2.0 Doctor: {status_label}")
            print(f"  Backend: {doc['backend']}")
            print(f"  Platform: {doc['platform']}")
            print(f"  Sandbox Micro-Exec: {doc['sandbox_micro_execution']}")
            print(f"  Latency: {doc['execution_latency_ms']:.2f}ms")
            if doc.get("preflight"):
                failures = doc["preflight"].get("failures", [])
                if failures:
                    print(f"  Preflight Failures: {', '.join(failures)}")
        return 0 if doc["is_healthy"] else 1

    if args.command == "eval":
        res = engine.execute(args.code, timeout_seconds=args.timeout)
    else:
        script_path: Path = args.script_path
        if not script_path.is_file():
            print(f"Error: script not found: {script_path}", file=sys.stderr)
            return 1
        code = script_path.read_text(encoding="utf-8", errors="replace")
        res = engine.execute(code, timeout_seconds=args.timeout)

    if args.json:
        print(
            json.dumps(
                {
                    "status": res.status,
                    "result": res.result,
                    "stdout": res.stdout,
                    "stderr": res.stderr,
                    "execution_time_ms": res.execution_time_ms,
                    "error": res.error,
                },
                indent=2,
                default=str,
            )
        )
    else:
        print(f"Status: {res.status} ({res.execution_time_ms:.2f}ms)")
        if res.result is not None:
            print(f"Result: {res.result!r}")
        if res.stdout:
            print(f"Stdout:\n{res.stdout}", end="" if res.stdout.endswith("\n") else "\n")
        if res.stderr:
            print(f"Stderr:\n{res.stderr}", file=sys.stderr, end="" if res.stderr.endswith("\n") else "\n")
        if res.error:
            print(f"Error: {res.error}", file=sys.stderr)

    return 0 if res.status == "SUCCESS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
