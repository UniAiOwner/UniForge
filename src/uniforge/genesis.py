"""UniForge Genesis: Universal Vision-to-Architecture, UI/UX & Project Skeleton Engine.

Takes any raw project vision/idea and produces:
1. Vision Categorization (domain, platforms, offline/sync needs, core constraints)
2. Tech Stack Recommendation (primary stack, alternatives, rationale)
3. Clean Architecture & ASCII Data-Flow Blueprint
4. UI/UX Direction & Screen Map (with 5 UI states per screen)
5. Phased Strategic Roadmap & UniGov Task DAG registration
6. Runnable Project Skeleton Generator (100% portable, zero hardcoded machine paths)
"""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import List, Optional

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.tree import Tree

from uniforge.genesis_models import (
    DOMAIN_RULES,
    FIVE_UI_STATES,
    STACK_CATALOG,
    ArchitectureBlueprint,
    GenesisBlueprint,
    RoadmapPhase,
    RoadmapTask,
    ScreenSpec,
    TechStackRecommendation,
    UiUxSuggestion,
    VisionProfile,
)
from uniforge.genesis_scaffold import (
    scaffold_android_stack,
    scaffold_nextjs_stack,
    scaffold_python_stack,
    scaffold_skeleton,
    write_if_allowed,
)
from uniforge.sqlite_utils import sqlite_connection

console = Console()


# ==============================================================================
# 3. VISION GENESIS ARCHITECT
# ==============================================================================


class VisionGenesisArchitect:
    """Transforms any raw project vision into a categorized, architected, scaffoldable plan."""

    def _derive_project_name(self, vision: str, explicit_name: Optional[str]) -> str:
        if explicit_name and explicit_name.strip():
            return explicit_name.strip()
        words = [w for w in re.findall(r"[A-Za-z0-9]+", vision) if len(w) > 2]
        stop = {"app", "for", "and", "the", "with", "banana", "hai", "chahiye", "ek", "for", "system", "tool"}
        picked = [w.capitalize() for w in words if w.lower() not in stop][:3]
        return "".join(picked) if picked else "UniProject"

    def categorize_vision(self, vision: str, project_name: Optional[str] = None) -> VisionProfile:
        """Step 1: Categorize domain, target platforms, offline needs, and constraints."""
        lower = vision.lower()
        matched_rule = None
        best_hits = 0
        for rule in DOMAIN_RULES:
            hits = sum(1 for kw in rule["keywords"] if kw in lower)
            if hits > best_hits:
                best_hits = hits
                matched_rule = rule

        domain = matched_rule["domain"] if matched_rule else "GENERAL_APP"
        entities = list(matched_rule["entities"]) if matched_rule else ["User", "Workspace", "Item", "ActivityLog"]
        constraints = list(matched_rule["constraints"]) if matched_rule else [
            "Clean Architecture boundary separation (Domain isolated from UI/DB)",
            "Automated unit and integration tests for all core workflows",
        ]

        platforms: List[str] = []
        if any(re.search(rf"\b{k}\b", lower) for k in ("android", "mobile", "phone", "app", "apk", "pos", "showroom")):
            platforms.append("Android")
        if any(re.search(rf"\b{k}\b", lower) for k in ("web", "saas", "portal", "dashboard", "browser", "website", "next")):
            platforms.append("Web")
        if any(re.search(rf"\b{k}\b", lower) for k in ("cli", "terminal", "command", "tool")):
            platforms.append("CLI")
        if any(re.search(rf"\b{k}\b", lower) for k in ("desktop", "linux", "windows", "macos", "native")):
            platforms.append("Desktop")
        if any(re.search(rf"\b{k}\b", lower) for k in ("api", "backend", "server", "ai", "agent")):
            platforms.append("Backend/API")
        if not platforms:
            platforms = ["Web"] if domain == "SAAS_WEB" else ["Python"]

        offline_first = any(
            k in lower for k in ("offline", "local", "sqlite", "pos", "dukaan", "showroom", "cli", "desktop")
        ) or domain in ("RETAIL_POS", "HEALTHCARE")

        return VisionProfile(
            raw_vision=vision.strip(),
            project_name=self._derive_project_name(vision, project_name),
            domain=domain,
            target_platforms=platforms,
            offline_first=offline_first,
            core_constraints=constraints,
            key_entities=entities,
        )

    @staticmethod
    def _resolve_stack_id(profile: VisionProfile) -> str:
        """Select canonical stack identifier from target platforms and domain."""
        if "Android" in profile.target_platforms:
            return "android_compose_room"
        if "Desktop" in profile.target_platforms and profile.domain == "CLI_DEVTOOL":
            return "rust_desktop"
        if "CLI" in profile.target_platforms or (
            profile.domain == "CLI_DEVTOOL" and "Web" not in profile.target_platforms
        ):
            return "python_cli"
        if profile.domain == "AI_SYSTEM" or (
            "Backend/API" in profile.target_platforms and "Web" not in profile.target_platforms
        ):
            return "python_fastapi"
        if "Web" in profile.target_platforms or profile.domain in ("SAAS_WEB", "FINTECH"):
            return "nextjs_postgres"
        return "python_fastapi"

    def recommend_tech_stack(self, profile: VisionProfile) -> TechStackRecommendation:
        """Step 2: Select optimal stack based on categorized domain and platforms."""
        stack_id = self._resolve_stack_id(profile)
        entry = STACK_CATALOG[stack_id]
        return TechStackRecommendation(
            stack_id=stack_id,
            primary_stack=dict(entry["primary_stack"]),
            alternatives=list(entry["alternatives"]),
            rationale=list(entry["rationale"]),
        )

    def design_architecture(
        self, profile: VisionProfile, stack: TechStackRecommendation
    ) -> ArchitectureBlueprint:
        """Step 3: Design Clean Architecture layers, ASCII data-flow, and contracts."""
        layers = {
            "domain": [f"{e}Model" for e in profile.key_entities] + ["ValidationInvariants"],
            "data": [f"{e}Repository" for e in profile.key_entities[:3]] + [
                "LocalDatabase" if profile.offline_first else "ApiClient"
            ],
            "presentation": ["AppNavigation", "StateViewModel", "ThemeTokens", "ReusableComponents"],
            "infrastructure": ["ConfigLoader", "DependencyInjection", "TestHarness"],
        }

        storage_label = "Local SQLite (WAL) + Sync" if profile.offline_first else "PostgreSQL / API Store"
        data_flow_ascii = (
            "+-------------------+     Intent      +---------------------------+\n"
            "|  UI / Presentation| --------------> |     Domain / UseCases     |\n"
            "| (Screens & States)| <-------------- |     (Pure Invariants)     |\n"
            "+-------------------+   StateFlow     +---------------------------+\n"
            "                                                    |\n"
            "                                                    v\n"
            "                                      +---------------------------+\n"
            "                                      |      Data Repository      |\n"
            f"                                      | {storage_label:<25} |\n"
            "                                      +---------------------------+"
        )

        contracts = [
            f"{e}Repository.save(item: {e}) -> Result" for e in profile.key_entities[:3]
        ]
        return ArchitectureBlueprint(
            layers=layers,
            data_flow_ascii=data_flow_ascii,
            core_models=list(profile.key_entities),
            contracts=contracts,
        )

    def suggest_ui_ux(
        self, profile: VisionProfile, stack: TechStackRecommendation
    ) -> UiUxSuggestion:
        """Step 4: Delegate to DesignEngine for context-driven visual direction, WCAG-verified palette, and screen specs."""
        from uniforge.design_engine import DesignEngine

        spec = DesignEngine().build_spec(
            vision=profile.raw_vision,
            project_name=profile.project_name,
            stack=stack.stack_id,
            domain=profile.domain,
        )
        pal = spec.colors_light
        return UiUxSuggestion(
            visual_style=f"{spec.archetype}: {spec.ergonomics}",
            color_palette={
                "Primary": pal.primary,
                "Secondary": pal.secondary,
                "Background": pal.background,
                "Surface": pal.surface,
                "Error": pal.error,
                "Success": pal.success,
            },
            typography=spec.typography,
            screens=[ScreenSpec(name=s["name"], purpose=s["purpose"]) for s in spec.screens],
        )

    def build_roadmap(
        self,
        profile: VisionProfile,
        stack: TechStackRecommendation,
        arch: ArchitectureBlueprint,
        ui: UiUxSuggestion,
    ) -> List[RoadmapPhase]:
        """Step 5: Build a 3-phase topological implementation roadmap."""
        test_cmd = {
            "android_compose_room": "./gradlew testDebugUnitTest",
            "nextjs_postgres": "npm test",
            "python_fastapi": "pytest -q",
            "python_cli": "pytest -q",
            "rust_desktop": "cargo test",
        }.get(stack.stack_id, "pytest -q")

        return [
            RoadmapPhase(
                phase_id="PHASE-1",
                title="Foundation, Domain Models & Storage",
                tasks=[
                    RoadmapTask(
                        task_id="T1-1",
                        title=f"Initialize {stack.stack_id} project structure & CI test harness",
                        layer="INFRASTRUCTURE",
                        verify_cmd=test_cmd,
                    ),
                    RoadmapTask(
                        task_id="T1-2",
                        title=f"Implement domain models ({', '.join(arch.core_models[:4])}) & invariants",
                        layer="DOMAIN",
                        verify_cmd=test_cmd,
                    ),
                    RoadmapTask(
                        task_id="T1-3",
                        title="Implement repository & persistence layer",
                        layer="DATA",
                        verify_cmd=test_cmd,
                    ),
                ],
            ),
            RoadmapPhase(
                phase_id="PHASE-2",
                title="Core Workflows & UI Screens",
                tasks=[
                    RoadmapTask(
                        task_id="T2-1",
                        title=f"Build primary screens ({', '.join(s.name for s in ui.screens[:3])}) with 5 UI states",
                        layer="PRESENTATION",
                        verify_cmd=test_cmd,
                    ),
                    RoadmapTask(
                        task_id="T2-2",
                        title="Wire end-to-end validation, error handling & offline resilience",
                        layer="PRESENTATION",
                        verify_cmd=test_cmd,
                    ),
                ],
            ),
            RoadmapPhase(
                phase_id="PHASE-3",
                title="Verification, Security & Release",
                tasks=[
                    RoadmapTask(
                        task_id="T3-1",
                        title="Run full regression suite, static lints & edge-case tests",
                        layer="TEST",
                        verify_cmd=test_cmd,
                    ),
                ],
            ),
        ]

    def generate_blueprint(self, vision: str, project_name: Optional[str] = None) -> GenesisBlueprint:
        profile = self.categorize_vision(vision, project_name)
        stack = self.recommend_tech_stack(profile)
        arch = self.design_architecture(profile, stack)
        ui = self.suggest_ui_ux(profile, stack)
        roadmap = self.build_roadmap(profile, stack, arch, ui)
        return GenesisBlueprint(
            vision=profile,
            tech_stack=stack,
            architecture=arch,
            ui_ux=ui,
            roadmap=roadmap,
        )

    def export_blueprint_markdown(self, bp: GenesisBlueprint, out_path: Path) -> Path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        lines: List[str] = [
            f"# {bp.vision.project_name} — Master Architecture Blueprint",
            "",
            f"> **Vision:** {bp.vision.raw_vision}",
            "",
            "## 1. Vision Categorization",
            f"- **Domain:** `{bp.vision.domain}`",
            f"- **Target Platforms:** {', '.join(bp.vision.target_platforms)}",
            f"- **Offline-First:** {'Yes' if bp.vision.offline_first else 'No'}",
            f"- **Core Entities:** {', '.join(bp.vision.key_entities)}",
            "- **Locked Constraints:**",
        ]
        lines.extend(f"  - {c}" for c in bp.vision.core_constraints)
        lines.extend(["", "## 2. Recommended Tech Stack", f"- **Stack Profile:** `{bp.tech_stack.stack_id}`"])
        for k, v in bp.tech_stack.primary_stack.items():
            lines.append(f"  - **{k}:** {v}")
        lines.append("- **Why this stack:**")
        lines.extend(f"  - {r}" for r in bp.tech_stack.rationale)
        if bp.tech_stack.alternatives:
            lines.append("- **Alternatives:**")
            for alt in bp.tech_stack.alternatives:
                lines.append(f"  - **{alt['Option']}:** {alt['When']}")

        lines.extend([
            "",
            "## 3. Clean Architecture & Data Flow",
            "```text",
            bp.architecture.data_flow_ascii,
            "```",
            "",
            "### Layers",
        ])
        for layer, items in bp.architecture.layers.items():
            lines.append(f"- **{layer.upper()}:** {', '.join(items)}")

        lines.extend([
            "",
            "## 4. UI/UX Direction & Screen Map",
            f"- **Visual Style:** {bp.ui_ux.visual_style}",
            f"- **Typography:** {bp.ui_ux.typography}",
            "- **Color Palette:**",
        ])
        for k, v in bp.ui_ux.color_palette.items():
            lines.append(f"  - **{k}:** `{v}`")
        lines.append("- **Screens (All 5 UI States: Loading / Empty / Error / Success / Offline):**")
        for s in bp.ui_ux.screens:
            lines.append(f"  - **{s.name}:** {s.purpose}")

        lines.extend(["", "## 5. Implementation Roadmap"])
        for phase in bp.roadmap:
            lines.append(f"### {phase.phase_id}: {phase.title}")
            for t in phase.tasks:
                lines.append(f"- [ ] `{t.task_id}` [{t.layer}] {t.title} (`{t.verify_cmd}`)")

        out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return out_path

    def register_unigov_tasks(self, bp: GenesisBlueprint, target_dir: Path) -> int:
        """Initialize .unigov/state.db if absent and register roadmap tasks cleanly."""
        gov_dir = target_dir / ".unigov"
        gov_dir.mkdir(parents=True, exist_ok=True)
        db_path = gov_dir / "state.db"
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        with sqlite_connection(db_path) as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS project_meta (
                    key TEXT PRIMARY KEY,
                    value TEXT
                );
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    parent_id TEXT,
                    level TEXT,
                    title TEXT,
                    description TEXT,
                    status TEXT,
                    verify_cmd TEXT,
                    created_at TEXT
                );
                """
            )
            conn.execute(
                "INSERT OR REPLACE INTO project_meta (key, value) VALUES (?, ?)",
                ("project_name", bp.vision.project_name),
            )
            conn.execute(
                "INSERT OR REPLACE INTO project_meta (key, value) VALUES (?, ?)",
                ("objective", bp.vision.raw_vision),
            )
            conn.execute(
                "INSERT OR REPLACE INTO project_meta (key, value) VALUES (?, ?)",
                ("domain", bp.vision.domain),
            )

            cols = {
                row[1]
                for row in conn.execute("PRAGMA table_info(tasks)").fetchall()
            }
            id_col = "task_id" if "task_id" in cols else "id"

            count = 0
            for phase in bp.roadmap:
                conn.execute(
                    f"""
                    INSERT OR IGNORE INTO tasks
                    ({id_col}, parent_id, level, title, description, status, created_at)
                    VALUES (?, NULL, 'MODULE', ?, ?, 'PENDING', ?)
                    """,
                    (phase.phase_id, phase.title, f"Roadmap phase {phase.phase_id}", now),
                )
                count += 1
                for idx, t in enumerate(phase.tasks):
                    status = "READY" if (phase.phase_id == "PHASE-1" and idx == 0) else "PENDING"
                    conn.execute(
                        f"""
                        INSERT OR IGNORE INTO tasks
                        ({id_col}, parent_id, level, title, description, status, verify_cmd, created_at)
                        VALUES (?, ?, 'TASK', ?, ?, ?, ?, ?)
                        """,
                        (t.task_id, phase.phase_id, t.title, f"Layer: {t.layer}", status, t.verify_cmd, now),
                    )
                    count += 1
            conn.commit()
            return count

    @staticmethod
    def _write_if_allowed(target_dir: Path, rel_path: str, content: str, force: bool, created: List[str]) -> None:
        write_if_allowed(target_dir, rel_path, content, force, created)

    def _scaffold_python_stack(self, bp: GenesisBlueprint, target_dir: Path, slug: str, force: bool, created: List[str]) -> None:
        scaffold_python_stack(bp, target_dir, slug, force, created)

    def _scaffold_nextjs_stack(self, bp: GenesisBlueprint, target_dir: Path, slug: str, force: bool, created: List[str]) -> None:
        scaffold_nextjs_stack(bp, target_dir, slug, force, created)

    def _scaffold_android_stack(self, bp: GenesisBlueprint, target_dir: Path, slug: str, force: bool, created: List[str]) -> None:
        scaffold_android_stack(bp, target_dir, slug, force, created)

    def scaffold_skeleton(
        self, bp: GenesisBlueprint, target_dir: Path, force: bool = False
    ) -> List[str]:
        """Step 6: Create portable, runnable starter folder structure for the recommended stack."""
        return scaffold_skeleton(bp, target_dir, force=force)

    def render_terminal_report(self, bp: GenesisBlueprint) -> None:
        """Render rich terminal summary of the generated blueprint."""
        console.print(
            Panel.fit(
                f"[bold cyan]{bp.vision.project_name}[/bold cyan]  [dim]|  Domain:[/dim] [bold yellow]{bp.vision.domain}[/bold yellow]\n"
                f"[white]Platforms:[/white] {', '.join(bp.vision.target_platforms)}  |  "
                f"[white]Offline-First:[/white] {'Yes' if bp.vision.offline_first else 'No'}\n"
                f"[dim]Entities:[/dim] {', '.join(bp.vision.key_entities)}",
                title="1. Vision Categorization",
                border_style="cyan",
            )
        )

        stack_table = Table(title=f"2. Recommended Tech Stack ({bp.tech_stack.stack_id})")
        stack_table.add_column("Layer", style="cyan", no_wrap=True)
        stack_table.add_column("Choice", style="green")
        for k, v in bp.tech_stack.primary_stack.items():
            stack_table.add_row(k, v)
        console.print(stack_table)

        console.print(Panel(bp.architecture.data_flow_ascii, title="3. Architecture Data Flow", border_style="blue"))

        ui_tree = Tree(f"[bold magenta]4. UI/UX: {bp.ui_ux.visual_style}[/bold magenta]")
        for s in bp.ui_ux.screens:
            ui_tree.add(f"[bold]{s.name}[/bold] — {s.purpose} [dim](5 states)[/dim]")
        console.print(ui_tree)

        road_tree = Tree("[bold green]5. Strategic Roadmap[/bold green]")
        for phase in bp.roadmap:
            p_branch = road_tree.add(f"[bold cyan]{phase.phase_id}: {phase.title}[/bold cyan]")
            for t in phase.tasks:
                p_branch.add(f"[{t.layer}] {t.task_id}: {t.title}")
        console.print(road_tree)


__all__ = [
    "ArchitectureBlueprint",
    "DOMAIN_RULES",
    "FIVE_UI_STATES",
    "GenesisBlueprint",
    "RoadmapPhase",
    "RoadmapTask",
    "STACK_CATALOG",
    "ScreenSpec",
    "TechStackRecommendation",
    "UiUxSuggestion",
    "VisionGenesisArchitect",
    "VisionProfile",
]
