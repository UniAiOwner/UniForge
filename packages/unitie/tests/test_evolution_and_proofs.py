"""End-to-end tests for UF-TIE-03..07 and Rule-of-Three Workflow A + B proofs (`UF-TIE-08`)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import subprocess

from unitie.contracts import ScenarioSpec, TemporalEdge
from unitie.current_state import build_current_system_model
from unitie.direction import recommend_direction
from unitie.evolution import analyze_evolution_signals, propose_causal_hypotheses
from unitie.forecasting import evaluate_forecast_outcome, forecast_metric_with_baseline
from unitie.history import ingest_git_history
from unitie.ledger import TemporalEvidenceLedger
from unitie.simulation import simulate_scenario


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def test_workflow_a_live_uniforge_evolution_proof(tmp_path: Path) -> None:
    """Workflow A: UniForge-2.0-offline history -> current state -> forecast -> outcome -> direction."""
    repo_root = Path(__file__).resolve().parents[3]
    ledger = TemporalEvidenceLedger(tmp_path / "uniforge_unitie.db")

    ingest_rep = ingest_git_history(repo_root, ledger, project_scope="uniforge", max_commits=12)
    assert 1 <= ingest_rep.commits_ingested <= 12

    snap = ledger.reconstruct_snapshot("uniforge")
    assert snap.commit_sha is not None and len(snap.artifacts) > 0

    current = build_current_system_model(repo_root / "packages" / "unitie", project_scope="uniforge", ledger=ledger)
    assert current.domain_coverage["code"] > 0.0
    assert current.domain_coverage["test"] > 0.0

    signals = analyze_evolution_signals(ledger, project_scope="uniforge")
    assert any(s.metric_name == "commit_delta_churn" for s in signals)

    propose_causal_hypotheses(signals, project_scope="uniforge")
    fc = forecast_metric_with_baseline(
        [3.0, 4.0, 5.0, 6.0, 6.0],
        project_scope="uniforge",
        target_metric="commit_delta_churn",
        horizon_days=7,
    )
    outcome = evaluate_forecast_outcome(fc, observed_value=fc.predicted_value, risk_threshold=10.0)
    assert outcome.within_interval_80 is True
    assert outcome.brier_score is not None and outcome.brier_score <= 0.05

    target_id = current.artifacts[0].artifact_id
    sim_low = simulate_scenario(
        ScenarioSpec(
            scenario_id="keep-ports",
            project_scope="uniforge",
            description="Keep typed protocol ports",
            target_artifacts=[target_id],
            proposed_changes=["keep protocol ports"],
            fidelity="static",
        ),
        current_model=current,
        edges=[],
    )
    assert sim_low.mutated_production_state is False

    rec = recommend_direction(
        project_scope="uniforge",
        current_model=current,
        forecasts=[fc],
        scenarios={"keep-ports": sim_low},
    )
    assert rec.requires_human_approval is True
    assert "keep-ports" in rec.alternatives_considered


def test_workflow_b_uidesigner_to_code_evolution_proof(tmp_path: Path) -> None:
    """Workflow B: UiDesigner tokens/screen -> code -> test drift, simulation & calibration."""
    app_repo = tmp_path / "shop_ui_app"
    (app_repo / "design").mkdir(parents=True)
    (app_repo / "src").mkdir(parents=True)
    (app_repo / "tests").mkdir(parents=True)

    _git(app_repo, "init")
    _git(app_repo, "config", "user.name", "UI Tester")
    _git(app_repo, "config", "user.email", "ui@example.com")

    (app_repo / "design" / "tokens.json").write_text('{"primary": "#0055FF"}\n', encoding="utf-8")
    (app_repo / "src" / "HomeScreen.kt").write_text("fun HomeScreen() {}\n", encoding="utf-8")
    (app_repo / "tests" / "test_home.py").write_text("def test_ok(): assert True\n", encoding="utf-8")
    (app_repo / "README.md").write_text("See `src/MissingOldScreen.kt` for legacy flow.\n", encoding="utf-8")
    _git(app_repo, "add", ".")
    _git(app_repo, "commit", "-m", "feat(ui): initial tokens and HomeScreen")

    (app_repo / "design" / "tokens.json").write_text('{"primary": "#0033CC", "radius": 12}\n', encoding="utf-8")
    _git(app_repo, "add", "design/tokens.json")
    _git(app_repo, "commit", "-m", "style(ui): refine primary token and radius")

    ledger = TemporalEvidenceLedger(tmp_path / "ui_unitie.db")
    rep = ingest_git_history(app_repo, ledger, project_scope="shop_ui_app")
    assert rep.commits_ingested == 2

    current = build_current_system_model(app_repo, project_scope="shop_ui_app", ledger=ledger)
    assert current.domain_coverage["ui"] > 0.0
    assert any("src/MissingOldScreen.kt" in f for f in current.drift_findings)

    by_path = {a.path: a.artifact_id for a in current.artifacts}
    now = datetime.now(timezone.utc)
    edges = [
        TemporalEdge(
            source_id=by_path["design/tokens.json"],
            target_id=by_path["src/HomeScreen.kt"],
            relation="styles",
            event_time=now,
            valid_from=now,
            tx_from=now,
        ),
        TemporalEdge(
            source_id=by_path["src/HomeScreen.kt"],
            target_id=by_path["tests/test_home.py"],
            relation="verified_by",
            event_time=now,
            valid_from=now,
            tx_from=now,
        ),
    ]
    sim = simulate_scenario(
        ScenarioSpec(
            scenario_id="token-update",
            project_scope="shop_ui_app",
            description="Change primary token",
            target_artifacts=[by_path["design/tokens.json"]],
            proposed_changes=["update primary token"],
            fidelity="dependency",
        ),
        current_model=current,
        edges=edges,
    )
    assert sim.mutated_production_state is False
    assert "impacted_artifact:src/HomeScreen.kt" in sim.predicted_effects
    assert "impacted_artifact:tests/test_home.py" in sim.predicted_effects

    fc = forecast_metric_with_baseline([1.0, 2.0, 1.0, 2.0], project_scope="shop_ui_app", target_metric="ui_churn")
    drift_out = evaluate_forecast_outcome(fc, observed_value=50.0)
    assert drift_out.invalidated_by_concept_drift is True


def test_unitie_cli_commands_work_end_to_end(tmp_path: Path) -> None:
    from typer.testing import CliRunner
    from unitie.cli import app

    repo_root = Path(__file__).resolve().parents[3]
    runner = CliRunner()
    res_present = runner.invoke(app, ["present", "--repo", str(repo_root / "packages" / "unitie"), "--json"])
    assert res_present.exit_code == 0
    assert "domain_coverage" in res_present.stdout

    res_rec = runner.invoke(app, ["recommend", "--repo", str(repo_root / "packages" / "unitie"), "--json"])
    assert res_rec.exit_code == 0
    assert '"requires_human_approval": true' in res_rec.stdout
