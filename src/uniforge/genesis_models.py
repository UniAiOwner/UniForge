"""Domain models and classification/stack catalogs for UniForge Genesis."""

from __future__ import annotations

from typing import Any, Dict, List

from pydantic import BaseModel, Field

FIVE_UI_STATES = ("Loading", "Empty", "Error", "Success", "Offline")


class VisionProfile(BaseModel):
    raw_vision: str
    project_name: str
    domain: str
    target_platforms: List[str]
    offline_first: bool
    core_constraints: List[str]
    key_entities: List[str]


class TechStackRecommendation(BaseModel):
    stack_id: str
    primary_stack: Dict[str, str]
    alternatives: List[Dict[str, str]]
    rationale: List[str]


class ArchitectureBlueprint(BaseModel):
    layers: Dict[str, List[str]]
    data_flow_ascii: str
    core_models: List[str]
    contracts: List[str]


class ScreenSpec(BaseModel):
    name: str
    purpose: str
    states: List[str] = Field(default_factory=lambda: list(FIVE_UI_STATES))


class UiUxSuggestion(BaseModel):
    visual_style: str
    color_palette: Dict[str, str]
    typography: str
    screens: List[ScreenSpec]


class RoadmapTask(BaseModel):
    task_id: str
    title: str
    layer: str
    verify_cmd: str


class RoadmapPhase(BaseModel):
    phase_id: str
    title: str
    tasks: List[RoadmapTask]


class GenesisBlueprint(BaseModel):
    vision: VisionProfile
    tech_stack: TechStackRecommendation
    architecture: ArchitectureBlueprint
    ui_ux: UiUxSuggestion
    roadmap: List[RoadmapPhase]


DOMAIN_RULES: List[Dict[str, Any]] = [
    {
        "domain": "RETAIL_POS",
        "keywords": ("pos", "billing", "shop", "store", "showroom", "inventory", "stock", "invoice", "khata", "dukaan", "retail", "imei"),
        "entities": ["Product", "InventoryUnit", "Invoice", "Customer", "LedgerEntry", "Supplier"],
        "constraints": [
            "Offline-first local SQLite persistence with zero internet dependency for billing",
            "Integer-paise / fixed-point math for all money & tax calculations (zero floating-point drift)",
            "Fast checkout flow (<3s barcode/item scan to invoice)",
        ],
    },
    {
        "domain": "HEALTHCARE",
        "keywords": ("clinic", "hospital", "pharmacy", "medicine", "patient", "doctor", "emr", "fhir", "health", "medical"),
        "entities": ["Patient", "Prescription", "InventoryBatch", "Invoice", "Appointment"],
        "constraints": [
            "Batch & expiry tracking with strict FEFO (First-Expired-First-Out) validation",
            "Patient data encryption at rest and role-based access control",
            "Offline resilience for clinic/counter operations",
        ],
    },
    {
        "domain": "FINTECH",
        "keywords": ("finance", "accounting", "ledger", "bank", "payment", "upi", "wallet", "trading", "expense", "tax", "gst"),
        "entities": ["Account", "JournalEntry", "Transaction", "AuditLog", "ReconciliationBatch"],
        "constraints": [
            "Double-entry bookkeeping invariant: sum(debits) == sum(credits)",
            "Strict integer-minor-unit arithmetic (zero IEEE-754 float in financial math)",
            "Immutable append-only audit trail for every mutation",
        ],
    },
    {
        "domain": "AI_SYSTEM",
        "keywords": ("ai", "agent", "llm", "rag", "ml", "model", "neural", "inference", "vector", "memory", "chatbot"),
        "entities": ["AgentTask", "MemoryNode", "EmbeddingRecord", "ToolCall", "EvaluationRun"],
        "constraints": [
            "Deterministic schema validation on tool outputs",
            "Sandboxed execution for generated code/tools",
            "Token-budget and latency telemetry tracking",
        ],
    },
    {
        "domain": "CLI_DEVTOOL",
        "keywords": ("cli", "terminal", "developer", "sdk", "linter", "compiler", "automation", "script", "devops"),
        "entities": ["WorkspaceConfig", "ExecutionPlan", "TaskNode", "DiagnosticReport"],
        "constraints": [
            "Zero hardcoded machine paths (100% portable across environments)",
            "Clean exit codes, structured JSON output mode, and fast startup",
            "Comprehensive automated unit/integration test coverage",
        ],
    },
    {
        "domain": "SAAS_WEB",
        "keywords": ("saas", "dashboard", "portal", "web", "crm", "erp", "admin", "analytics", "booking", "ecommerce"),
        "entities": ["Tenant", "User", "Workspace", "Record", "AuditEvent"],
        "constraints": [
            "Multi-tenant isolation and strict server-side auth/RBAC checks",
            "Responsive UI across mobile, tablet, and desktop viewports",
            "Typed API contracts shared between backend and frontend",
        ],
    },
]

STACK_CATALOG: Dict[str, Dict[str, Any]] = {
    "android_compose_room": {
        "primary_stack": {
            "Language": "Kotlin 2.x",
            "UI Framework": "Jetpack Compose (Material 3)",
            "Local Database": "Room + SQLite (WAL Mode)",
            "Architecture": "Clean Architecture + MVI / StateFlow",
            "DI & Async": "Hilt + Kotlin Coroutines",
            "Testing": "JUnit4 + Robolectric + Compose UI Test",
        },
        "alternatives": [
            {"Option": "Kotlin Multiplatform (KMP)", "When": "If iOS + Android code sharing is needed from Day 1"},
            {"Option": "Flutter + Drift", "When": "If cross-platform single UI codebase is prioritized over native Android APIs"},
        ],
        "rationale": [
            "Native Jetpack Compose gives 60-120fps counter responsiveness and direct CameraX/Bluetooth hardware access.",
            "Room + SQLite WAL ensures 100% offline-first ACID transactions even with zero network.",
        ],
    },
    "nextjs_postgres": {
        "primary_stack": {
            "Frontend": "Next.js 15 (App Router) + React 19 + TypeScript",
            "Styling": "Tailwind CSS v4 + Radix UI / shadcn",
            "Backend / API": "Next.js Server Actions / Route Handlers + Zod",
            "Database": "PostgreSQL + Drizzle ORM (or Prisma)",
            "Auth": "Auth.js / Supabase Auth with RBAC",
            "Testing": "Vitest + Playwright E2E",
        },
        "alternatives": [
            {"Option": "FastAPI + React (Vite)", "When": "If heavy Python data/AI processing is needed on backend"},
        ],
        "rationale": [
            "End-to-end TypeScript + Zod contracts eliminate frontend/backend schema drift.",
            "Server Components reduce client bundle size and accelerate initial dashboard load.",
        ],
    },
    "python_fastapi": {
        "primary_stack": {
            "Language": "Python 3.12+",
            "API Framework": "FastAPI + Pydantic v2",
            "Storage / Vector": "SQLite / PostgreSQL + LanceDB / Qdrant",
            "Async Runtime": "asyncio TaskGroups + uv",
            "Testing": "pytest + httpx TestClient",
        },
        "alternatives": [
            {"Option": "Go + Fiber", "When": "If ultra-low-latency high-concurrency microservices are primary"},
        ],
        "rationale": [
            "First-class ecosystem for AI/ML, embeddings, Z3 verification, and rapid API iteration.",
            "Pydantic v2 enforces strict runtime validation on all inputs and agent outputs.",
        ],
    },
    "python_cli": {
        "primary_stack": {
            "Language": "Python 3.11+",
            "CLI Framework": "Typer + Rich",
            "Data Validation": "Pydantic v2",
            "Local State": "SQLite (WAL) / JSON",
            "Testing": "pytest",
        },
        "alternatives": [
            {"Option": "Rust (clap + ratatui)", "When": "If single static binary and sub-5ms cold start are critical"},
        ],
        "rationale": [
            "Typer + Rich delivers clean help menus, tables, trees, and JSON output with minimal boilerplate.",
            "Cross-platform packaging via pyproject.toml works cleanly on Linux, macOS, and Windows.",
        ],
    },
    "rust_desktop": {
        "primary_stack": {
            "Language": "Rust (2021/2024 Edition)",
            "Windowing & GPU": "winit + wgpu",
            "Text & Layout": "glyphon / cosmic-text",
            "Testing": "cargo test + integration harness",
        },
        "alternatives": [
            {"Option": "Tauri (Rust + Web UI)", "When": "If rapid HTML/CSS UI iteration is preferred over custom GPU rendering"},
        ],
        "rationale": [
            "Zero garbage-collector pauses and native OS windowing with minimal memory footprint.",
        ],
    },
}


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
    "VisionProfile",
]
