"""
UV-C2 Language Parser Completion & Adversarial Security Tests (C2-ADV-01..C2-ADV-15).
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
from pathlib import Path

import pytest

from uniexec.parser_sandbox import run_isolated_parser
from uniexec.trusted_runtime import (
    DEFAULT_KOTLIN_PSI_RUNTIME_DIR,
    DEFAULT_TRUSTED_RUNTIME_ROOT,
    DEFAULT_TYPESCRIPT_AST_RUNTIME_DIR,
    verify_trusted_parser_runtime,
)
from univerify.analysis.orchestrator import LayeredStaticAnalyzer
from univerify.analysis.parsers import parse_kotlin_psi_isolated, parse_typescript_ast_isolated


def _uvc2_live_available() -> bool:
    return (
        shutil.which("bwrap") is not None
        and DEFAULT_KOTLIN_PSI_RUNTIME_DIR.exists()
        and DEFAULT_TYPESCRIPT_AST_RUNTIME_DIR.exists()
    )


pytestmark = pytest.mark.skipif(
    not _uvc2_live_available(),
    reason="Live Bubblewrap + UV-C2 Kotlin PSI & TypeScript AST runtimes required",
)


def test_c2_kotlin_psi_all_constructs_and_unicode() -> None:
    src = '''package demo.psi

import kotlin.math.max

/** KDoc comment */
annotation class Tag(val name: String)

interface Greeter {
    fun greet(who: String): String
}

object Registry {
    val version: Int = 1
}

@Tag("core")
class Box<T>(val value: T) : Greeter {
    var count: Int = 0
    constructor(value: T, init: Int) : this(value) { count = init }
    override fun greet(who: String): String {
        val fn = { x: Int -> x * 2 }
        val αβγ = fn(1)
        if (αβγ > 0) return "hi " + who
        return ""
    }
}

fun String.shout(): String = this.uppercase()
'''
    report = LayeredStaticAnalyzer().analyze(src, filename="Box.kt", require_parser=True)
    assert report.status == "PASS"
    assert report.capability == "PSI"
    assert report.parser_result is not None
    assert report.parser_result.source_digest == hashlib.sha256(src.encode("utf-8")).hexdigest()
    counts = report.parser_result.structural_summary["psi_node_counts"]
    assert counts["packages"] == 1
    assert counts["imports"] == 1
    assert counts["classes"] >= 2
    assert counts["interfaces"] == 1
    assert counts["objects"] == 1
    assert counts["functions"] >= 3
    assert counts["extension_functions"] == 1
    assert counts["primary_constructors"] >= 1
    assert counts["secondary_constructors"] == 1
    assert counts["type_parameters"] == 1
    assert counts["annotations"] == 1
    assert counts["lambdas"] == 1
    assert counts["control_flow"] == 1


def test_c2_kotlin_psi_empty_source() -> None:
    report = LayeredStaticAnalyzer().analyze("", filename="Empty.kt", require_parser=True)
    assert report.status == "PASS"
    assert report.capability == "PSI"


def test_c2_typescript_ast_all_constructs_tsx_and_dts() -> None:
    ts_src = '''import type { Foo } from "./foo";
export interface Box<T> { value: T; }
export type Id = string | number;
export enum Mode { Fast, Safe }
function dec() { return function(_t: unknown) {}; }
@dec()
export class Service {
  async run(id: Id): Promise<void> {}
}
export namespace Util { export const ok = true; }
'''
    rep_ts = LayeredStaticAnalyzer().analyze(ts_src, filename="Service.ts", require_parser=True)
    assert rep_ts.status == "PASS"
    assert rep_ts.capability == "AST"
    assert rep_ts.parser_result is not None
    counts = rep_ts.parser_result.structural_summary["ast_node_counts"]
    assert counts["interfaces"] == 1
    assert counts["type_aliases"] == 1
    assert counts["enums"] == 1
    assert counts["classes"] == 1
    assert counts["functions"] >= 2
    assert counts["async_functions"] == 1
    assert counts["imports"] == 1
    assert counts["namespaces"] == 1
    assert counts["decorators"] == 1
    assert counts["type_parameters"] == 1

    tsx_src = "export const View = () => <div className='ok'>hi</div>;\n"
    rep_tsx = LayeredStaticAnalyzer().analyze(tsx_src, filename="View.tsx", require_parser=True)
    assert rep_tsx.status == "PASS"
    assert rep_tsx.parser_result.structural_summary["ast_node_counts"]["jsx_elements"] >= 1

    dts_src = "export declare function ping(x: string): number;\n"
    rep_dts = LayeredStaticAnalyzer().analyze(dts_src, filename="api.d.ts", require_parser=True)
    assert rep_dts.status == "PASS"


def test_c2_adv_01_kotlin_deeply_nested_syntax() -> None:
    nested = "fun f(): Int = " + ("(" * 80) + "1" + (")" * 80) + "\n"
    res = parse_kotlin_psi_isolated(nested, "Nested.kt")
    assert res.status == "SUCCESS"


def test_c2_adv_02_typescript_deeply_nested_syntax() -> None:
    nested = "export const n = " + ("(" * 120) + "1" + (")" * 120) + ";\n"
    res = parse_typescript_ast_isolated(nested, "nested.ts")
    assert res.status == "SUCCESS"


def test_c2_adv_03_oversized_source_rejected() -> None:
    big = "val x = 1\n" * 300_000  # > 2 MiB
    rep = LayeredStaticAnalyzer().analyze(big, filename="Big.kt", require_parser=True)
    assert rep.status == "INVALID"
    assert rep.passed is False


def test_c2_adv_04_malformed_source_diagnostics() -> None:
    kt_rep = LayeredStaticAnalyzer().analyze("fun broken(a: Int { }\n", filename="Bad.kt", require_parser=True)
    assert kt_rep.status == "FAIL"
    assert any(f.status == "SYNTAX_ERROR" for f in kt_rep.findings)

    ts_rep = LayeredStaticAnalyzer().analyze("export interface Bad { x: }\n", filename="bad.ts", require_parser=True)
    assert ts_rep.status == "FAIL"
    assert any(f.status == "SYNTAX_ERROR" for f in ts_rep.findings)


def test_c2_adv_05_invalid_utf8_surrogate_rejected() -> None:
    bad_str = "val x = '\ud800'"
    rep = LayeredStaticAnalyzer().analyze(bad_str, filename="Surrogate.kt", require_parser=True)
    assert rep.status == "INVALID"


def test_c2_adv_06_path_traversal_returns_invalid(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "UNIEXEC_TYPESCRIPT_AST_RUNTIME_DIR",
        str(DEFAULT_TRUSTED_RUNTIME_ROOT / "typescript-ast" / ".." / "other"),
    )
    rep = LayeredStaticAnalyzer().analyze("export const x = 1;", filename="a.ts", require_parser=True)
    assert rep.status == "INVALID"


def test_c2_adv_07_symlink_escape_returns_invalid(tmp_path: Path) -> None:
    link_dir = tmp_path / "sym_rt"
    link_dir.symlink_to(DEFAULT_TYPESCRIPT_AST_RUNTIME_DIR)
    res = verify_trusted_parser_runtime(
        link_dir,
        expected_runtime_id="uniexec-typescript-ast",
        approved_roots=(tmp_path,),
    )
    assert res.valid is False
    assert res.classification == "INVALID"


def test_c2_adv_08_parser_timeout_returns_incomplete(monkeypatch: pytest.MonkeyPatch) -> None:
    def _timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="bwrap", timeout=0.1)

    monkeypatch.setattr(subprocess, "run", _timeout)
    rep = LayeredStaticAnalyzer().analyze("export const x = 1;", filename="a.ts", require_parser=True)
    assert rep.status == "INCOMPLETE"
    assert rep.parser_result is not None
    assert rep.parser_result.status == "TIMEOUT"


def test_c2_adv_09_parser_crash_returns_incomplete(monkeypatch: pytest.MonkeyPatch) -> None:
    def _crash(*args, **kwargs):
        return subprocess.CompletedProcess(args[0], 139, stdout=b"", stderr=b"Segmentation fault")

    monkeypatch.setattr(subprocess, "run", _crash)
    rep = LayeredStaticAnalyzer().analyze("export const x = 1;", filename="a.ts", require_parser=True)
    assert rep.status == "INCOMPLETE"
    assert rep.parser_result is not None
    assert rep.parser_result.status == "CRASHED"


def test_c2_adv_10_missing_runtime_returns_incomplete(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "UNIEXEC_TYPESCRIPT_AST_RUNTIME_DIR",
        str(DEFAULT_TRUSTED_RUNTIME_ROOT / "_missing_ts_runtime"),
    )
    rep = LayeredStaticAnalyzer().analyze("export const x = 1;", filename="a.ts", require_parser=True)
    assert rep.status == "INCOMPLETE"
    assert rep.parser_result is not None
    assert rep.parser_result.status == "UNAVAILABLE"


def test_c2_adv_11_runtime_hash_tamper_returns_invalid(tmp_path: Path) -> None:
    fake_rt = tmp_path / "typescript-ast"
    shutil.copytree(DEFAULT_TYPESCRIPT_AST_RUNTIME_DIR, fake_rt)
    (fake_rt / "ts_ast_adapter.mjs").write_text("// TAMPERED\n", encoding="utf-8")
    res = verify_trusted_parser_runtime(
        fake_rt,
        expected_runtime_id="uniexec-typescript-ast",
        approved_roots=(tmp_path,),
    )
    assert res.valid is False
    assert res.classification == "INVALID"
    assert res.error_code == "RUNTIME_HASH_MISMATCH"


def test_c2_adv_12_source_digest_mismatch_returns_invalid(monkeypatch: pytest.MonkeyPatch) -> None:
    bad_json = (
        b'{"request_id":"req-1","language":"typescript","parser_id":"typescript-compiler-api",'
        b'"parser_version":"5.8.3","runtime_id":"uniexec-typescript-ast","capability":"AST",'
        b'"status":"SUCCESS","source_digest":"0000000000000000","diagnostics":[],"structural_summary":{},"errors":[]}'
    )
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: subprocess.CompletedProcess(a[0], 0, stdout=bad_json, stderr=b""),
    )
    res = parse_typescript_ast_isolated("export const x = 1;", "a.ts", request_id="req-1")
    assert res.status == "INVALID_RESULT"


def test_c2_adv_13_oversized_parser_output_rejected() -> None:
    raw = b"export const x = 1;"
    digest = hashlib.sha256(raw).hexdigest()
    node_bin = Path(shutil.which("node") or (Path.home() / ".local" / "bin" / "node")).resolve()
    res = run_isolated_parser(
        runtime_id="uniexec-typescript-ast",
        runtime_dir=DEFAULT_TYPESCRIPT_AST_RUNTIME_DIR,
        command_args=[
            str(node_bin),
            f"{DEFAULT_TYPESCRIPT_AST_RUNTIME_DIR}/ts_ast_adapter.mjs",
            "req-out",
            "a.ts",
            digest,
        ],
        source_bytes=raw,
        expected_request_id="req-out",
        expected_digest=digest,
        max_output_bytes=32,
        extra_ro_binds=(node_bin.parent.parent,),
    )
    assert res["status"] == "INVALID_RESULT"
    assert res["error_code"] == "OVERSIZED_PARSER_OUTPUT"


def test_c2_adv_14_malicious_tsconfig_ignored_in_parse_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "tsconfig.json").write_text('{"extends": "/etc/passwd"}', encoding="utf-8")
    app_ts = tmp_path / "app.ts"
    app_ts.write_text("export const ok: number = 1;\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    rep = LayeredStaticAnalyzer().analyze(
        app_ts.read_text(encoding="utf-8"),
        filename="app.ts",
        require_parser=True,
    )
    assert rep.status == "PASS"


def test_c2_adv_15_no_host_fallback_when_bwrap_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: None if name == "bwrap" else f"/usr/bin/{name}")
    rep = LayeredStaticAnalyzer().analyze("export const x = 1;", filename="a.ts", require_parser=True)
    assert rep.status == "INCOMPLETE"
    assert rep.parser_result is not None
    assert rep.parser_result.status == "UNAVAILABLE"
