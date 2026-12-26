"""Runnable starter code template renderers for UniForge SpecArchitect."""

from __future__ import annotations

from pathlib import Path

from uniforge.spec_architect_models import FileNode


def render_python_cli_file(
    node: FileNode,
    slug: str,
    project_name: str,
) -> str:
    """Render runnable, Law-000-compliant starter modules for python_cli blueprints."""
    if node.file_id == "domain_models":
        return (
            f'"""Domain models for {project_name} (integer paise, zero float currency)."""\n\n'
            "from __future__ import annotations\n\n"
            "from pydantic import BaseModel, Field, field_validator\n\n\n"
            "class LedgerEntry(BaseModel):\n"
            "    label: str = Field(..., min_length=1)\n"
            "    amount_paise: int = Field(..., ge=0)\n\n"
            "    @field_validator(\"label\")\n"
            "    @classmethod\n"
            "    def _strip_label(cls, value: str) -> str:\n"
            "        cleaned = value.strip()\n"
            "        if not cleaned:\n"
            "            raise ValueError(\"label must not be blank\")\n"
            "        return cleaned\n\n\n"
            "class LedgerSummary(BaseModel):\n"
            "    count: int = 0\n"
            "    total_paise: int = 0\n"
        )
    if node.file_id == "domain_core":
        return (
            f'"""Core domain engine for {project_name}."""\n\n'
            "from __future__ import annotations\n\n"
            "from typing import Sequence\n\n"
            f"from {slug}.models import LedgerEntry, LedgerSummary\n\n\n"
            "class DomainEngine:\n"
            "    def build_entry(self, label: str, amount_paise: int) -> LedgerEntry:\n"
            "        if isinstance(amount_paise, bool) or not isinstance(amount_paise, int):\n"
            "            raise TypeError(\"amount_paise must be an int\")\n"
            "        return LedgerEntry(label=label, amount_paise=amount_paise)\n\n"
            "    def summarize(self, entries: Sequence[LedgerEntry]) -> LedgerSummary:\n"
            "        return LedgerSummary(\n"
            "            count=len(entries),\n"
            "            total_paise=sum(item.amount_paise for item in entries),\n"
            "        )\n"
        )
    if node.file_id == "data_store":
        return (
            f'"""SQLite WAL persistence for {project_name}."""\n\n'
            "from __future__ import annotations\n\n"
            "import sqlite3\n"
            "from pathlib import Path\n"
            "from typing import List\n\n"
            f"from {slug}.models import LedgerEntry\n\n\n"
            "class SQLiteStore:\n"
            "    def __init__(self, db_path: Path) -> None:\n"
            "        self.db_path = Path(db_path)\n"
            "        self.db_path.parent.mkdir(parents=True, exist_ok=True)\n"
            "        with self._connect() as conn:\n"
            "            conn.execute(\n"
            "                \"CREATE TABLE IF NOT EXISTS entries (\"\n"
            "                \"id INTEGER PRIMARY KEY AUTOINCREMENT, \"\n"
            "                \"label TEXT NOT NULL, \"\n"
            "                \"amount_paise INTEGER NOT NULL CHECK(amount_paise >= 0))\"\n"
            "            )\n"
            "            conn.commit()\n\n"
            "    def _connect(self) -> sqlite3.Connection:\n"
            "        conn = sqlite3.connect(self.db_path, timeout=10.0)\n"
            "        conn.execute(\"PRAGMA journal_mode=WAL;\")\n"
            "        conn.execute(\"PRAGMA synchronous=NORMAL;\")\n"
            "        return conn\n\n"
            "    def add(self, entry: LedgerEntry) -> int:\n"
            "        with self._connect() as conn:\n"
            "            cur = conn.execute(\n"
            "                \"INSERT INTO entries (label, amount_paise) VALUES (?, ?)\",\n"
            "                (entry.label, entry.amount_paise),\n"
            "            )\n"
            "            conn.commit()\n"
            "            return int(cur.lastrowid or 0)\n\n"
            "    def list_all(self) -> List[LedgerEntry]:\n"
            "        with self._connect() as conn:\n"
            "            rows = conn.execute(\"SELECT label, amount_paise FROM entries ORDER BY id ASC\").fetchall()\n"
            "        return [LedgerEntry(label=row[0], amount_paise=int(row[1])) for row in rows]\n"
        )
    if node.file_id == "cli_entry":
        return (
            f'"""Typer CLI entrypoint for {project_name}."""\n\n'
            "from __future__ import annotations\n\n"
            "from pathlib import Path\n"
            "import typer\n\n"
            f"from {slug}.engine import DomainEngine\n"
            f"from {slug}.models import LedgerSummary\n"
            f"from {slug}.storage import SQLiteStore\n\n"
            f'app = typer.Typer(help="{project_name} CLI")\n\n\n'
            "@app.command(\"add\")\n"
            "def add_cmd(\n"
            "    label: str = typer.Argument(..., help=\"Entry label\"),\n"
            "    amount_paise: int = typer.Argument(..., help=\"Amount in integer paise\"),\n"
            f'    db: Path = typer.Option(Path(".{slug}.db"), "--db", help="SQLite DB path"),\n'
            ") -> None:\n"
            "    engine = DomainEngine()\n"
            "    entry = engine.build_entry(label=label, amount_paise=amount_paise)\n"
            "    row_id = SQLiteStore(db).add(entry)\n"
            "    typer.echo(f\"Added #{row_id}: {entry.label} ({entry.amount_paise} paise)\")\n\n\n"
            "@app.command(\"summary\")\n"
            "def summary_cmd(\n"
            f'    db: Path = typer.Option(Path(".{slug}.db"), "--db", help="SQLite DB path"),\n'
            ") -> None:\n"
            "    entries = SQLiteStore(db).list_all()\n"
            "    snap: LedgerSummary = DomainEngine().summarize(entries)\n"
            "    typer.echo(f\"count={snap.count} total_paise={snap.total_paise}\")\n"
        )
    if node.file_id == "unit_tests":
        return (
            f'"""Regression tests for {project_name}."""\n\n'
            "from __future__ import annotations\n\n"
            "from pathlib import Path\n"
            "from typing import Any\n"
            "import pytest\n"
            "from typer.testing import CliRunner\n\n"
            f"from {slug}.cli import app\n"
            f"from {slug}.engine import DomainEngine\n"
            f"from {slug}.models import LedgerEntry\n"
            f"from {slug}.storage import SQLiteStore\n\n\n"
            "def test_engine_and_wal_store_roundtrip(tmp_path: Path) -> None:\n"
            "    engine = DomainEngine()\n"
            "    entry = engine.build_entry(\"Invoice #1\", 12500)\n"
            "    assert isinstance(entry, LedgerEntry)\n"
            "    store = SQLiteStore(tmp_path / \"ledger.db\")\n"
            "    store.add(entry)\n"
            "    items = store.list_all()\n"
            "    assert len(items) == 1\n"
            "    assert engine.summarize(items).total_paise == 12500\n\n\n"
            "def test_engine_rejects_bool_amount() -> None:\n"
            "    bad_amount: Any = True\n"
            "    with pytest.raises(TypeError):\n"
            "        DomainEngine().build_entry(\"bad\", bad_amount)\n\n\n"
            "def test_cli_add_and_summary(tmp_path: Path) -> None:\n"
            "    db_path = tmp_path / \"cli.db\"\n"
            "    runner = CliRunner()\n"
            "    res_add = runner.invoke(app, [\"add\", \"Sale\", \"5000\", \"--db\", str(db_path)])\n"
            "    assert res_add.exit_code == 0, res_add.output\n"
            "    res_sum = runner.invoke(app, [\"summary\", \"--db\", str(db_path)])\n"
            "    assert res_sum.exit_code == 0, res_sum.output\n"
            "    assert \"count=1 total_paise=5000\" in res_sum.output\n"
        )
    return f'"""{node.responsibility} (Layer: {node.layer})."""\n'


def render_nextjs_file(node: FileNode, project_name: str) -> str:
    """Render runnable starter TypeScript/Next.js modules matching FileGraphBlueprint."""
    if node.file_id == "domain_types":
        return (
            f"// Domain types for {project_name} (integer paise currency, zero float).\n"
            "export interface LedgerEntry {\n"
            "  readonly id: string;\n"
            "  readonly label: string;\n"
            "  readonly amountPaise: number;\n"
            "}\n\n"
            "export function assertIntegerPaise(amountPaise: number): number {\n"
            "  if (!Number.isInteger(amountPaise) || amountPaise < 0) {\n"
            "    throw new RangeError('amountPaise must be a non-negative integer');\n"
            "  }\n"
            "  return amountPaise;\n"
            "}\n"
        )
    if node.file_id == "data_db":
        return (
            f"// Repository store for {project_name}.\n"
            "import { assertIntegerPaise, type LedgerEntry } from '../domain/types';\n\n"
            "export class InMemoryLedgerStore {\n"
            "  private readonly rows: LedgerEntry[] = [];\n\n"
            "  add(entry: LedgerEntry): LedgerEntry {\n"
            "    assertIntegerPaise(entry.amountPaise);\n"
            "    this.rows.push(entry);\n"
            "    return entry;\n"
            "  }\n\n"
            "  list(): readonly LedgerEntry[] {\n"
            "    return [...this.rows];\n"
            "  }\n"
            "}\n"
        )
    if node.file_id == "api_route":
        return (
            f"// App Router health endpoint for {project_name}.\n"
            "import { InMemoryLedgerStore } from '../../../data/db';\n\n"
            "export async function GET(): Promise<Response> {\n"
            "  const store = new InMemoryLedgerStore();\n"
            "  return Response.json({ ok: true, count: store.list().length });\n"
            "}\n"
        )
    if node.file_id == "ui_page":
        return (
            f"// Primary page component for {project_name}.\n"
            "import type { LedgerEntry } from '../domain/types';\n"
            "import { GET as getHealth } from './api/health/route';\n\n"
            "export interface PageProps {\n"
            "  entries?: readonly LedgerEntry[];\n"
            "}\n\n"
            "export async function getInitialStatus(): Promise<Response> {\n"
            "  return getHealth();\n"
            "}\n"
        )
    if node.file_id == "e2e_test":
        return (
            f"// Contract smoke test for {project_name}.\n"
            "import assert from 'node:assert/strict';\n"
            "import { getInitialStatus } from '../src/app/page';\n\n"
            "export async function runSmoke(): Promise<void> {\n"
            "  const res = await getInitialStatus();\n"
            "  assert.equal(res.status, 200);\n"
            "}\n"
        )
    return f"// {node.responsibility} (Layer: {node.layer})\n"


def render_kotlin_file(node: FileNode, pkg_line: str) -> str:
    """Render clean Kotlin structural starter respecting Zero-@Suppress and Long paise."""
    cls_name = Path(node.path).stem
    header = f"{pkg_line}// Responsibility: {node.responsibility}\n// Layer: {node.layer}\n\n"
    if node.layer == "test":
        return (
            f"{header}"
            f"class {cls_name} {{\n"
            "    fun verifyLongPaiseInvariant(): Boolean {\n"
            "        val amountPaise: Long = 1000L\n"
            "        return amountPaise >= 0L\n"
            "    }\n"
            "}\n"
        )
    if "Repository" in cls_name and node.layer == "domain":
        return f"{header}interface {cls_name} {{\n    suspend fun countRecords(): Int\n}}\n"
    return f"{header}class {cls_name} {{\n    fun healthCheck(): Boolean = true\n}}\n"


__all__ = [
    "render_kotlin_file",
    "render_nextjs_file",
    "render_python_cli_file",
]
