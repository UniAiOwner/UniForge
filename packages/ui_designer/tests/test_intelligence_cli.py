"""CLI integration tests for P3 `uniforge ui analyze|design-system|learn|knowledge`."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from uniforge.cli import app


def test_p3_cli_commands_offline_workflow(tmp_path: Path) -> None:
    runner = CliRunner()

    for args in (
        ["ui", "--help"],
        ["ui", "analyze", "--help"],
        ["ui", "design-system", "--help"],
        ["ui", "learn", "--help"],
        ["ui", "knowledge", "--help"],
        ["design", "--help"],
    ):
        assert runner.invoke(app, args).exit_code == 0

    out_analyze = tmp_path / "analyze_out"
    res_a = runner.invoke(
        app,
        [
            "ui",
            "analyze",
            "Offline mobile retail POS billing app",
            "--name",
            "UniRetail",
            "--output",
            str(out_analyze),
            "--json",
        ],
    )
    assert res_a.exit_code == 0
    a_json = json.loads(res_a.stdout)
    assert a_json["product_context"]["domain"] == "RETAIL_POS"
    assert (out_analyze / "product_context.json").is_file()
    assert (out_analyze / "udc_bundle.json").is_file()

    out_ds = tmp_path / "ds_out"
    res_ds = runner.invoke(
        app,
        [
            "ui",
            "design-system",
            "generate",
            "--context",
            str(out_analyze / "product_context.json"),
            "--output",
            str(out_ds),
            "--json",
        ],
    )
    assert res_ds.exit_code == 0
    assert (out_ds / "design_tokens.dtcg.json").is_file()
    assert json.loads(res_ds.stdout)["validation"]["valid"] is True

    store_file = tmp_path / "store.json"
    doc_file = tmp_path / "local_guide.html"
    doc_file.write_text("<html><body>WCAG contrast #0F766E and 48dp touch targets</body></html>", encoding="utf-8")
    res_learn = runner.invoke(
        app,
        ["ui", "learn", "--source", str(doc_file), "--offline", "--store", str(store_file), "--json"],
    )
    assert res_learn.exit_code == 0
    assert json.loads(res_learn.stdout)["total_trusted"] >= 4

    res_k = runner.invoke(
        app,
        ["ui", "knowledge", "--domain", "RETAIL_POS", "--store", str(store_file), "--json"],
    )
    assert res_k.exit_code == 0
    assert len(json.loads(res_k.stdout)) >= 1
