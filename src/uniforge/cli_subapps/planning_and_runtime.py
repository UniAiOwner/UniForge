"""UniForge CLI commands: Vision, Planning, Genesis, Research, Scheduling, Dialogue & Mesh."""

from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import asdict
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel


def register_planning_and_runtime(app: typer.Typer, console: Console) -> None:
    """Register planning, genesis, research, scheduler, dialogue, and mesh commands."""

    @app.command("vision")
    def vision_cmd() -> None:
        """Recall the anchored UniForge Master Vision & Anti-Drift North Star from Vision RAG."""
        from uniforge.doctor import SUITE_ROOT, check_vision_north_star

        status = check_vision_north_star(SUITE_ROOT)
        console.print(f"\n[bold cyan]UniForge North Star Vision RAG[/bold cyan] ([dim]{status['details']}[/dim])\n")
        db_path = Path(
            os.environ.get("UNICORTEX_BRAIN_MEMORY_DB") or str(Path.home() / ".unicortex" / "brain_memory.db")
        )
        if db_path.is_file():
            with sqlite3.connect(db_path) as conn:
                beacon = conn.execute(
                    "SELECT mission_name, parent_goal, active_milestone FROM cognitive_beacons WHERE beacon_id='UNIFORGE_NORTH_STAR'"
                ).fetchone()
                if beacon:
                    console.print(f"[bold green]Mission:[/bold green] {beacon[0]}")
                    console.print(f"[bold white]North Star:[/bold white] {beacon[1]}")
                    console.print(f"[bold yellow]Active Focus:[/bold yellow] {beacon[2]}\n")
                facts = conn.execute(
                    "SELECT predicate, object FROM semantic_triplets WHERE fact_id LIKE 'fact_uf_vision_%' ORDER BY fact_id"
                ).fetchall()
                for pred, obj in facts:
                    console.print(f"  • [cyan]{pred}[/cyan]: {obj}")
        console.print()

    @app.command("synthesize")
    def synthesize_cmd(
        target_workspace: str = typer.Option(".", "--target", "-t", help="Target unified workspace directory"),
        output_report: Optional[str] = typer.Option(None, "--output", "-o", help="Path to export forensic matrix JSON"),
        repos_config: Optional[str] = typer.Option(
            None, "--repos-config", "-c", help="Optional JSON file mapping repo names to paths"
        ),
    ) -> None:
        """Pillar 10: Multi-Repo Cross-AST Forensic Audit, Deduplication & SOTA Quality Synthesis."""
        from uniforge.synthesizer import MultiRepoSynthesizer

        target_p = Path(target_workspace).resolve()
        repos: dict[str, str] = {}
        cfg_path = Path(repos_config).resolve() if repos_config else (target_p / ".uniforge" / "repos.json")
        if cfg_path.exists():
            repos = json.loads(cfg_path.read_text(encoding="utf-8"))
        else:
            for child in sorted(target_p.iterdir()):
                if child.is_dir() and (child / ".git").exists():
                    repos[child.name] = str(child)
            if not repos:
                repos[target_p.name] = str(target_p)

        synthesizer = MultiRepoSynthesizer(repos, str(target_p))
        summary = synthesizer.scan_and_analyze()
        synthesizer.print_report(summary)

        out_p = Path(output_report).resolve() if output_report else (target_p / "PLANNING" / "synthesis_matrix.json")
        out_p.parent.mkdir(parents=True, exist_ok=True)
        synthesizer.export_matrix(str(out_p))

    @app.command("plan")
    def plan_cmd(
        workspace: Optional[str] = typer.Argument(".", help="Target project workspace directory"),
        topic: Optional[str] = typer.Option(
            None, "--topic", "-t", help="Generate a 10-section System Blueprint & DAG for a specific topic"
        ),
        scope: Optional[str] = typer.Option(
            None, "--scope", "-s", help="Optional target subdirectory for Stage 0 probe when --topic is set"
        ),
        markdown_output: Optional[str] = typer.Option(
            None, "--output-markdown", "-o", help="Path to export markdown plan"
        ),
    ) -> None:
        """Pillar 11: Sovereign Architectural Roadmap & Task DAG Synthesis Engine."""
        target_p = Path(workspace).resolve()
        if topic:
            from unigov.system_blueprint import build_system_blueprint, publish_system_blueprint

            spec = build_system_blueprint(topic=topic, project_root=target_p, target_scope=scope)
            out_p = Path(markdown_output) if markdown_output else None
            res = publish_system_blueprint(spec, project_root=target_p, output_path=out_p, ingest_to_db=True)
            console.print(
                Panel.fit(
                    f"[bold green]✓ System Blueprint & DAG Synthesized ({res['workstream_count']} Workstreams)[/bold green]\n"
                    f"[dim]Blueprint:[/dim] [cyan]{res['blueprint_path']}[/cyan]\n"
                    f"[dim]JSON Sidecar:[/dim] [dim]{res['json_path']}[/dim]",
                    title=f"⬢ UniForge System Blueprint: {topic}",
                    border_style="green",
                )
            )
            return

        from uniforge.planner import SovereignRoadmapPlanner

        planner = SovereignRoadmapPlanner(target_p)
        tasks = planner.synthesize_master_plan()
        inserted_tasks, inserted_deps = planner.compile_plan_to_unigov(tasks)

        md_out = (
            Path(markdown_output)
            if markdown_output
            else (target_p / "PLANNING" / "antigravity_plan" / "sovereign_master_roadmap_2026_2030.md")
        )
        planner.export_markdown_plan(tasks, md_out)
        planner.render_terminal_tree(tasks)

        console.print(
            Panel.fit(
                f"[bold green]✓ Synthesized & Ingested {inserted_tasks} Tasks across 4 Strategic Phases[/bold green]\n"
                f"[white]Dependencies Locked:[/white] [cyan]{inserted_deps} DAG edges[/cyan]\n"
                f"[dim]Governance DB:[/dim] [dim]{planner.db_path}[/dim]\n"
                f"[dim]Plan Document:[/dim] [dim]{md_out}[/dim]",
                title="⬢ UniForge Roadmap Synthesis Complete",
                border_style="green",
            )
        )

    @app.command("genesis")
    def genesis_cmd(
        vision: str = typer.Argument(..., help="Raw project vision or idea in plain language"),
        target_dir: str = typer.Option(".", "--dir", "-d", help="Target project directory"),
        project_name: Optional[str] = typer.Option(None, "--name", "-n", help="Explicit project name"),
        scaffold: bool = typer.Option(False, "--scaffold", "-s", help="Generate runnable starter folder & code skeleton"),
        force: bool = typer.Option(False, "--force", "-f", help="Overwrite existing scaffold files"),
        json_out: Optional[str] = typer.Option(None, "--json-out", help="Optional path to export JSON blueprint"),
    ) -> None:
        """Vision-to-Blueprint & Project Skeleton Architect."""
        from uniforge.genesis import VisionGenesisArchitect

        root = Path(target_dir).resolve()
        root.mkdir(parents=True, exist_ok=True)

        architect = VisionGenesisArchitect()
        bp = architect.generate_blueprint(vision, project_name=project_name)
        architect.render_terminal_report(bp)

        md_path = architect.export_blueprint_markdown(bp, root / "PLANNING" / "MASTER_ARCHITECTURE_BLUEPRINT.md")
        task_count = architect.register_unigov_tasks(bp, root)
        scaffolded = architect.scaffold_skeleton(bp, root, force=force) if scaffold else []

        if json_out:
            jp = Path(json_out).resolve()
            jp.parent.mkdir(parents=True, exist_ok=True)
            jp.write_text(bp.model_dump_json(indent=2), encoding="utf-8")

        scaffold_msg = (
            f"\n[bold green]✓ Scaffolded Files:[/bold green] {len(scaffolded)} files"
            if scaffold
            else "\n[dim]Tip: Pass --scaffold (-s) to generate starter folders & code.[/dim]"
        )
        console.print(
            Panel.fit(
                f"[bold green]✓ Blueprint Exported:[/bold green] {md_path}\n"
                f"[bold green]✓ UniGov Tasks Registered:[/bold green] {task_count} tasks in {root / '.unigov' / 'state.db'}"
                f"{scaffold_msg}",
                title="⬢ UniForge Genesis Complete",
                border_style="green",
            )
        )

    @app.command("research")
    def research_cmd(
        path: Path = typer.Argument(Path("."), help="Target project directory to audit against latest standards."),
        topic: Optional[str] = typer.Option(None, "--topic", help="Optional focus topic for the research report."),
        online: bool = typer.Option(False, "--online", help="Query live PyPI/npm registries for latest versions."),
        no_report: bool = typer.Option(False, "--no-report", help="Do not write PLANNING/RESEARCH_LATEST_STANDARDS.md."),
    ) -> None:
        """Run UniForge Researcher to check project stack against latest 2026 standards."""
        from unigov.researcher import run_research

        res = run_research(project_root=path, topic=topic, online=online, write_report=not no_report)
        if res.get("report_path"):
            console.print(f"[bold green]✓ Research Report:[/bold green] {res['report_path']}")

    @app.command(name="learn-capture")
    def learn_capture(
        project: Path = typer.Option(Path("."), "--project", "-p", help="Project root directory"),
        skill_id: str = typer.Option("uniforge", "--skill", "-s", help="Target skill_id for dev_log proposal"),
        stale_days: int = typer.Option(90, "--stale-days", help="Stale threshold in days"),
        json_out: bool = typer.Option(False, "--json", help="Emit JSON digest"),
    ) -> None:
        """Capture latest dev_logs lesson into governed LearningProposalLedger."""
        from uniskill.learner import capture_post_task_proposals

        digest = capture_post_task_proposals(project, skill_id=skill_id, stale_days=stale_days)
        if json_out:
            console.print_json(data=digest)
            return
        console.print(
            f"[bold]Learn Capture ({digest['project']}):[/bold] {digest['capture_status']} "
            f"| Hygiene: dups={digest['hygiene_summary']['duplicate_pairs']}, "
            f"conflicts={digest['hygiene_summary']['conflict_pairs']}, "
            f"stale={digest['hygiene_summary']['stale_skills']} "
            f"| Demote={digest['demotion_candidates']}"
        )

    @app.command(name="bridge-call")
    def bridge_call(
        tool_name: str = typer.Argument(..., help="AiForge MCP tool name (e.g. aiforge_paradigm_recommend)"),
        args_json: str = typer.Option("{}", "--args", help="JSON object of tool arguments"),
        aiforge_root: Optional[Path] = typer.Option(None, "--aiforge-root", help="Path to AiForge repository"),
    ) -> None:
        """Invoke any AiForge MCP tool directly from UniForge."""
        from uniforge.mcp_bridge import DEFAULT_AIFORGE_ROOT, UniForgeMcpBridge

        bridge = UniForgeMcpBridge(aiforge_root=aiforge_root or DEFAULT_AIFORGE_ROOT)
        res = bridge.call_tool(tool_name, json.loads(args_json))
        console.print_json(data=res.to_dict())
        if not res.ok:
            raise typer.Exit(code=1)

    @app.command(name="schedule-add")
    def schedule_add(
        name: str = typer.Argument(..., help="Unique schedule name"),
        command: str = typer.Argument(..., help="Shell command to execute periodically"),
        interval_minutes: int = typer.Option(120, "--interval", help="Interval in minutes"),
        project: Path = typer.Option(Path("."), "--project", "-p", help="Project root directory"),
    ) -> None:
        """Register a persistent periodic job for UniForge."""
        from uniforge.scheduler import AutonomousScheduleRunner

        job = AutonomousScheduleRunner(project).add_job(name, command, interval_minutes=interval_minutes)
        console.print(f"[green]Scheduled[/green] '{job.name}' every {job.interval_minutes}m -> {job.command}")

    @app.command(name="schedule-run")
    def schedule_run(
        project: Path = typer.Option(Path("."), "--project", "-p", help="Project root directory"),
        force: bool = typer.Option(False, "--force", help="Run all enabled jobs regardless of interval"),
    ) -> None:
        """Execute due UniForge scheduled jobs and record results."""
        from uniforge.scheduler import AutonomousScheduleRunner

        report = AutonomousScheduleRunner(project).run_due_jobs(force=force)
        console.print_json(data={"checked": report.checked, "executed": report.executed, "results": report.results})

    @app.command(name="schedule-list")
    def schedule_list(
        project: Path = typer.Option(Path("."), "--project", "-p", help="Project root directory"),
    ) -> None:
        """List persisted UniForge scheduled jobs."""
        from uniforge.scheduler import AutonomousScheduleRunner

        jobs = [asdict(j) for j in AutonomousScheduleRunner(project).list_jobs()]
        console.print_json(data=jobs)

    @app.command(name="dialogue")
    def dialogue_cmd(
        title: str = typer.Option(..., "--title", "-t", help="Invention or engineering goal title"),
        objective: str = typer.Option(..., "--objective", "-o", help="Goal objective"),
        project: Path = typer.Option(Path("."), "--project", "-p", help="Project root directory"),
        ram_mb: int = typer.Option(64, "--ram", help="RAM budget ceiling in MB"),
        max_turns: int = typer.Option(4, "--max-turns", help="Max dialogue turns (1..5)"),
    ) -> None:
        """Run a bounded Two-Key scientific dialogue between UniForge and AiForge."""
        from uniforge.dialogue_orchestrator import DialogueOrchestrator, VerificationCheck
        from uniforge.unireview import scan_repository

        def _verify(packet: dict, _turn: int) -> VerificationCheck:
            review = scan_repository(project)
            uqi = float(review.get("repo_uqi", 0.0))
            ok = bool(packet.get("formal_proven", False)) and uqi >= 9.0
            fk = "NONE" if ok else ("LOW_UQI" if uqi < 9.0 else "TEST_FAILURE")
            return VerificationCheck(passed=ok, uqi_score=uqi, failure_kind=fk, summary=f"Repo UQI={uqi}")

        summary = DialogueOrchestrator(project_root=project).run_dialogue(
            title=title, objective=objective, verifier=_verify, ram_budget_mb=ram_mb, max_turns=max_turns
        )
        console.print_json(
            data={
                "conversation_id": summary.conversation_id,
                "final_act": summary.final_act,
                "accepted": summary.accepted,
                "turns_executed": summary.turns_executed,
                "transcript_path": summary.transcript_path,
                "uniacf_objective_id": summary.uniacf_objective_id,
                "uniacf_db_path": summary.uniacf_db_path,
            }
        )

    @app.command(name="acf-status")
    def acf_status_cmd(
        project: Path = typer.Option(Path("."), "--project", "-p", help="Project root directory"),
    ) -> None:
        """List UniACF v1.2 governed Objectives recorded for this project."""
        from uniforge.uniacf_bridge import list_uniacf_objectives

        console.print_json(data=list_uniacf_objectives(project))

    @app.command(name="mesh")
    def mesh_cmd(
        project: Path = typer.Option(Path("."), "--project", "-p", help="Project root directory"),
        file_path: Optional[str] = typer.Option(None, "--file", "-f", help="Changed relative file path"),
        mission: str = typer.Option("cli-mesh", "--mission", "-m", help="Mesh mission identifier"),
        json_out: bool = typer.Option(False, "--json", help="Emit JSON output"),
    ) -> None:
        """Run 2-way/multi-way UMP-01 reactive pillar mesh and inspect live blackboard state."""
        import uuid
        from unibus import UniBus
        from uniforge.mesh import UniWatchMeshAdapter, build_default_mesh

        root = project.resolve()
        bus = UniBus(db_path=root / ".unigov" / "unibus.db", socket_path=root / ".unigov" / "unibus.sock")
        dispatcher, ctx = build_default_mesh(root, bus=bus, mission_id=mission)
        emit_res = None
        if file_path:
            emit_res = dispatcher.emit(
                UniWatchMeshAdapter.build_file_changed_envelope(
                    trace_id=f"cli-{uuid.uuid4().hex[:10]}",
                    file_path=file_path,
                    intent_why="Triggered via `uniforge mesh --file`",
                )
            )
        summary = dispatcher.run_until_quiescent(max_rounds=8)
        board = [b.model_dump() for b in bus.read_blackboard(mission_id=mission)]
        payload = {
            "project_root": str(root),
            "mission_id": mission,
            "emit": emit_res,
            "summary": summary,
            "proposed_tasks": ctx.proposed_tasks,
            "blackboard": board,
        }
        if json_out:
            console.print_json(data=payload)
        else:
            console.print(
                f"[bold cyan]UniForge Mesh ({mission}):[/bold cyan] "
                f"processed={summary['processed']}, emitted={summary['emitted']}, "
                f"dropped_loops={summary['dropped_loops']}, proposed_tasks={len(ctx.proposed_tasks)}, "
                f"blackboard_entries={len(board)}"
            )
            for entry in board:
                console.print(f"  [{entry['pillar']}] {entry['status']}: {entry['intent_why']} -> {entry['hypothesis']}")
