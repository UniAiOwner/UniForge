"""Stack blueprint builders and markdown exporters for UniForge SpecArchitect."""

from __future__ import annotations

import re

from uniforge.spec_architect_models import (
    FileGraphAuditReport,
    FileGraphBlueprint,
    FileNode,
)


def build_android_clean_graph(project_name: str) -> FileGraphBlueprint:
    slug = re.sub(r"[^a-z0-9]+", "", project_name.lower()) or "app"
    pkg = f"app/src/main/java/com/{slug}/app"
    nodes = [
        # --- DOMAIN LAYER (Zero external layer dependencies) ---
        FileNode(file_id="domain_models", path=f"{pkg}/domain/model/Models.kt", layer="domain", responsibility="Core domain models (Workspace, Party, LedgerTransaction, DashboardSummary in Long paise)", depends_on=[], wired_to=["domain_repo_ledger", "domain_repo_auth", "uc_parse_paise", "uc_format_rupees", "uc_calc_balance", "uc_wa_reminder"]),
        FileNode(file_id="domain_repo_ledger", path=f"{pkg}/domain/repository/LedgerRepository.kt", layer="domain", responsibility="Pure repository contract for workspaces, parties, transactions & sync", depends_on=["domain_models"], wired_to=["data_repo_ledger", "vm_dashboard", "vm_parties", "vm_party_detail", "vm_quick_entry", "vm_reports", "vm_settings"]),
        FileNode(file_id="domain_repo_auth", path=f"{pkg}/domain/repository/AuthRepository.kt", layer="domain", responsibility="Pure auth & session contract (1-tap Gmail Sign-In, sign-out, current UID)", depends_on=["domain_models"], wired_to=["data_auth_firebase", "vm_auth", "vm_settings"]),
        FileNode(file_id="uc_parse_paise", path=f"{pkg}/domain/usecase/ParsePaiseAmountUseCase.kt", layer="domain", responsibility="Exact BigDecimal string-to-Long paise parser (Law ACC-001)", depends_on=[], wired_to=["vm_quick_entry", "test_domain"]),
        FileNode(file_id="uc_format_rupees", path=f"{pkg}/domain/usecase/FormatRupeesUseCase.kt", layer="domain", responsibility="Indian numbering formatter for Long paise without float drift", depends_on=[], wired_to=["uc_wa_reminder", "comp_hero_card", "vm_dashboard", "vm_party_detail", "test_domain"]),
        FileNode(file_id="uc_calc_balance", path=f"{pkg}/domain/usecase/CalculatePartyBalanceUseCase.kt", layer="domain", responsibility="Unified Party Lena-Dena net balance calculator ignoring superseded rows", depends_on=["domain_models"], wired_to=["data_dao", "test_domain"]),
        FileNode(file_id="uc_wa_reminder", path=f"{pkg}/domain/usecase/BuildWhatsAppReminderUseCase.kt", layer="domain", responsibility="Polite Hinglish/English WhatsApp reminder + dynamic UPI deep link builder", depends_on=["uc_format_rupees"], wired_to=["vm_party_detail", "vm_dashboard", "test_domain"]),

        # --- DATA LAYER ---
        FileNode(file_id="data_entities", path=f"{pkg}/data/local/entity/Entities.kt", layer="data", responsibility="Room SQLite tables (workspaces, parties, ledger_transactions)", depends_on=[], wired_to=["data_dao", "data_db"]),
        FileNode(file_id="data_dao", path=f"{pkg}/data/local/dao/LedgerDaos.kt", layer="data", responsibility="Atomic @Transaction inserts, append-only supersede, & Flow queries", depends_on=["data_entities", "domain_models", "uc_calc_balance"], wired_to=["data_db", "data_repo_ledger", "data_sync_firestore", "data_sync_drive"]),
        FileNode(file_id="data_migrations", path=f"{pkg}/data/local/migrations/DatabaseMigrations.kt", layer="data", responsibility="Explicit Room Migration(vN, vN+1) definitions (zero destructive fallback)", depends_on=[], wired_to=["data_db", "test_migrations"]),
        FileNode(file_id="data_db", path=f"{pkg}/data/local/AppDatabase.kt", layer="data", responsibility="RoomDatabase WAL mode + exportSchema=true + explicit migrations", depends_on=["data_entities", "data_dao", "data_migrations"], wired_to=["di_container", "test_migrations"]),
        FileNode(file_id="data_auth_firebase", path=f"{pkg}/data/remote/FirebaseAuthManager.kt", layer="data", responsibility="Android Credential Manager 1-Tap Google Sign-In + FirebaseAuth", depends_on=["domain_repo_auth", "domain_models"], wired_to=["di_container"]),
        FileNode(file_id="data_sync_firestore", path=f"{pkg}/data/remote/FirestoreSyncDataSource.kt", layer="data", responsibility="Batched 50-doc append-only Firestore upload & multi-device restore", depends_on=["data_dao", "domain_models"], wired_to=["data_worker_sync", "data_repo_ledger"]),
        FileNode(file_id="data_sync_drive", path=f"{pkg}/data/remote/GoogleDriveBackupManager.kt", layer="data", responsibility="WhatsApp-style hidden drive.appdata JSON snapshot backup & restore", depends_on=["data_dao", "domain_models"], wired_to=["data_worker_sync", "data_repo_ledger"]),
        FileNode(file_id="data_worker_sync", path=f"{pkg}/data/worker/CloudSyncWorker.kt", layer="data", responsibility="WorkManager background job coordinating Firestore + Drive backup", depends_on=["data_sync_firestore", "data_sync_drive"], wired_to=["data_repo_ledger", "di_container"]),
        FileNode(file_id="data_repo_ledger", path=f"{pkg}/data/repository/OfflineFirstLedgerRepository.kt", layer="data", responsibility="Single source of truth bridging Room WAL + CloudSyncWorker", depends_on=["domain_repo_ledger", "domain_models", "data_dao", "data_sync_firestore", "data_sync_drive", "data_worker_sync"], wired_to=["di_container"]),
        FileNode(file_id="data_pin_security", path=f"{pkg}/data/security/PinSecurityManager.kt", layer="data", responsibility="PBKDF2-600k PIN hashing, EncryptedSharedPreferences & 30s lockout", depends_on=[], wired_to=["di_container", "vm_pin_gate", "vm_settings"]),
        FileNode(file_id="data_pdf_export", path=f"{pkg}/data/export/PdfStatementGenerator.kt", layer="data", responsibility="Offline A4 PdfDocument passbook generator via FileProvider", depends_on=["domain_models", "uc_format_rupees"], wired_to=["di_container", "vm_party_detail", "vm_reports"]),
        FileNode(file_id="data_csv_export", path=f"{pkg}/data/export/CsvExportManager.kt", layer="data", responsibility="UTF-8 CSV ledger exporter into cacheDir/reports", depends_on=["domain_models", "uc_format_rupees"], wired_to=["di_container", "vm_reports"]),

        # --- PRESENTATION LAYER (Theme & Reusable Components) ---
        FileNode(file_id="ui_theme", path=f"{pkg}/presentation/theme/Theme.kt", layer="presentation", responsibility="Hybrid 3D Neumorphism tokens, crisp 1dp borders & Daylight toggle", depends_on=[], wired_to=["comp_neu", "comp_hero_card", "comp_keypad", "comp_nav", "scr_dashboard", "scr_parties", "scr_party_detail", "scr_quick_entry", "scr_reports", "scr_settings", "scr_auth", "scr_onboarding", "scr_pin", "app_entry"]),
        FileNode(file_id="comp_neu", path=f"{pkg}/presentation/components/NeuComponents.kt", layer="presentation", responsibility="NeuCard, NeuRecessedInput, SyncStatusPill, WorkspaceSwitcherPill", depends_on=["ui_theme"], wired_to=["scr_dashboard", "scr_parties", "scr_party_detail", "scr_reports", "scr_settings"]),
        FileNode(file_id="comp_hero_card", path=f"{pkg}/presentation/components/HeroNetBalanceCard.kt", layer="presentation", responsibility="Emerald/Coral To Receive vs To Pay summary card with tabular numerals", depends_on=["ui_theme", "uc_format_rupees"], wired_to=["scr_dashboard"]),
        FileNode(file_id="comp_keypad", path=f"{pkg}/presentation/components/DebossedNumericKeypad.kt", layer="presentation", responsibility="Zero-lag 56dp debossed numeric keypad + applyKeypadInput reducer", depends_on=["ui_theme"], wired_to=["scr_quick_entry", "test_domain"]),
        FileNode(file_id="comp_nav", path=f"{pkg}/presentation/components/FloatingCapsuleNavBar.kt", layer="presentation", responsibility="Thumb-zone 4-tab capsule nav + ThumbActionPair (+LENA / -DENA)", depends_on=["ui_theme"], wired_to=["ui_navhost"]),

        # --- PRESENTATION LAYER (MVI ViewModels & Screens — 1 Concern Per File) ---
        FileNode(file_id="vm_auth", path=f"{pkg}/presentation/screens/auth/AuthViewModel.kt", layer="presentation", responsibility="MVI ViewModel for 1-tap Gmail Sign-In & cloud restore check", depends_on=["domain_repo_auth", "domain_repo_ledger", "domain_models"], wired_to=["scr_auth", "di_container"]),
        FileNode(file_id="scr_auth", path=f"{pkg}/presentation/screens/auth/GoogleSignInScreen.kt", layer="presentation", responsibility="1-Tap Gmail login screen with Credential Manager trigger", depends_on=["ui_theme", "vm_auth"], wired_to=["ui_navhost"]),
        FileNode(file_id="scr_onboarding", path=f"{pkg}/presentation/screens/onboarding/OnboardingModeScreen.kt", layer="presentation", responsibility="4 Adaptive Mode picker (Simple, Personal, Business, Both) + dynamic Workspace name", depends_on=["ui_theme", "domain_models", "vm_dashboard"], wired_to=["ui_navhost"]),
        FileNode(file_id="vm_pin_gate", path=f"{pkg}/presentation/screens/gate/PinGateViewModel.kt", layer="presentation", responsibility="4-digit PIN verification, lockout countdown & BiometricPrompt state", depends_on=["domain_models"], wired_to=["scr_pin", "di_container"]),
        FileNode(file_id="scr_pin", path=f"{pkg}/presentation/screens/gate/PinGateScreen.kt", layer="presentation", responsibility="PIN pad with error shake animation & biometric unlock button", depends_on=["ui_theme", "vm_pin_gate"], wired_to=["ui_navhost"]),
        FileNode(file_id="vm_dashboard", path=f"{pkg}/presentation/screens/dashboard/DashboardViewModel.kt", layer="presentation", responsibility="DashboardUiState Flow: Hero totals, overdue >7d, recent entries, sync pill", depends_on=["domain_repo_ledger", "domain_models", "uc_format_rupees", "uc_wa_reminder"], wired_to=["scr_dashboard", "scr_onboarding", "di_container"]),
        FileNode(file_id="scr_dashboard", path=f"{pkg}/presentation/screens/dashboard/DashboardScreen.kt", layer="presentation", responsibility="Home screen with Workspace switcher, Hero Card, Overdue strip & +Lena/-Dena", depends_on=["ui_theme", "comp_neu", "comp_hero_card", "vm_dashboard", "domain_models"], wired_to=["ui_navhost"]),
        FileNode(file_id="vm_parties", path=f"{pkg}/presentation/screens/parties/PartiesViewModel.kt", layer="presentation", responsibility="Search, filter (All/Lena/Dena/Settled) & add-party state", depends_on=["domain_repo_ledger", "domain_models"], wired_to=["scr_parties", "di_container"]),
        FileNode(file_id="scr_parties", path=f"{pkg}/presentation/screens/parties/PartiesScreen.kt", layer="presentation", responsibility="60fps LazyColumn party directory with search & filter chips", depends_on=["ui_theme", "comp_neu", "vm_parties", "domain_models"], wired_to=["ui_navhost"]),
        FileNode(file_id="vm_party_detail", path=f"{pkg}/presentation/screens/party_detail/PartyDetailViewModel.kt", layer="presentation", responsibility="Passbook timeline, running balance, WhatsApp reminder & PDF trigger", depends_on=["domain_repo_ledger", "domain_models", "uc_format_rupees", "uc_wa_reminder"], wired_to=["scr_party_detail", "di_container"]),
        FileNode(file_id="scr_party_detail", path=f"{pkg}/presentation/screens/party_detail/PartyDetailScreen.kt", layer="presentation", responsibility="Passbook screen with Net breakdown, Remind/PDF/Settle strip & timeline", depends_on=["ui_theme", "comp_neu", "vm_party_detail", "domain_models"], wired_to=["ui_navhost"]),
        FileNode(file_id="vm_quick_entry", path=f"{pkg}/presentation/screens/entry/QuickEntryViewModel.kt", layer="presentation", responsibility="Sub-2s entry MVI state, double-tap save guard & BigDecimal validation", depends_on=["domain_repo_ledger", "domain_models", "uc_parse_paise"], wired_to=["scr_quick_entry", "di_container", "test_quick_entry"]),
        FileNode(file_id="scr_quick_entry", path=f"{pkg}/presentation/screens/entry/QuickEntrySheet.kt", layer="presentation", responsibility="ModalBottomSheet with DebossedNumericKeypad & instant Saved ✓ overlay", depends_on=["ui_theme", "comp_keypad", "vm_quick_entry", "domain_models"], wired_to=["ui_navhost"]),
        FileNode(file_id="vm_reports", path=f"{pkg}/presentation/screens/reports/ReportsViewModel.kt", layer="presentation", responsibility="Date-range summary, overdue aging & PDF/CSV export triggers", depends_on=["domain_repo_ledger", "domain_models"], wired_to=["scr_reports", "di_container"]),
        FileNode(file_id="scr_reports", path=f"{pkg}/presentation/screens/reports/ReportsScreen.kt", layer="presentation", responsibility="Reports screen with date filters, aging list & export actions", depends_on=["ui_theme", "comp_neu", "vm_reports", "domain_models"], wired_to=["ui_navhost"]),
        FileNode(file_id="vm_settings", path=f"{pkg}/presentation/screens/settings/SettingsViewModel.kt", layer="presentation", responsibility="Mode switching, Daylight toggle, PIN lock, Drive Backup Now & Sign Out", depends_on=["domain_repo_ledger", "domain_repo_auth", "domain_models"], wired_to=["scr_settings", "di_container"]),
        FileNode(file_id="scr_settings", path=f"{pkg}/presentation/screens/settings/SettingsScreen.kt", layer="presentation", responsibility="Vault & Preferences UI with Google Drive backup status & Daylight toggle", depends_on=["ui_theme", "comp_neu", "vm_settings", "domain_models"], wired_to=["ui_navhost"]),
        FileNode(file_id="ui_navhost", path=f"{pkg}/presentation/navigation/UniLedgerNavHost.kt", layer="presentation", responsibility="Typed Compose NavHost connecting all 9 screens, Bottom Capsule & QuickEntrySheet", depends_on=["comp_nav", "scr_auth", "scr_onboarding", "scr_pin", "scr_dashboard", "scr_parties", "scr_party_detail", "scr_quick_entry", "scr_reports", "scr_settings"], wired_to=["app_entry"]),

        # --- DI, APP ENTRY & TESTS ---
        FileNode(file_id="di_container", path=f"{pkg}/di/AppContainer.kt", layer="di", responsibility="Manual DI container wiring DB, Auth, Exports, PinSecurity, UseCases & ViewModelFactory", depends_on=["data_db", "data_auth_firebase", "data_repo_ledger", "data_worker_sync", "data_pin_security", "data_pdf_export", "data_csv_export", "vm_auth", "vm_pin_gate", "vm_dashboard", "vm_parties", "vm_party_detail", "vm_quick_entry", "vm_reports", "vm_settings"], wired_to=["app_class", "app_entry"]),
        FileNode(file_id="app_class", path=f"{pkg}/UniLedgerApp.kt", layer="app", responsibility="Application class initializing AppContainer & WorkManager", depends_on=["di_container"], wired_to=[]),
        FileNode(file_id="app_entry", path=f"{pkg}/MainActivity.kt", layer="app", responsibility="Edge-to-Edge FragmentActivity hosting UniLedgerTheme + UniLedgerNavHost", depends_on=["di_container", "ui_navhost", "ui_theme"], wired_to=[]),
        FileNode(file_id="test_domain", path=f"app/src/test/java/com/{slug}/app/domain/usecase/DomainUseCasesTest.kt", layer="test", responsibility="JUnit4 proofs for ParsePaise, FormatRupees, BalanceNetting, WhatsApp & Keypad", depends_on=["uc_parse_paise", "uc_format_rupees", "uc_calc_balance", "uc_wa_reminder", "comp_keypad", "domain_models"], wired_to=[]),
        FileNode(file_id="test_quick_entry", path=f"app/src/test/java/com/{slug}/app/presentation/QuickEntryViewModelTest.kt", layer="test", responsibility="JUnit4 test verifying double-tap save guard & state transitions", depends_on=["vm_quick_entry"], wired_to=[]),
        FileNode(file_id="test_migrations", path=f"app/src/androidTest/java/com/{slug}/app/data/MigrationContractTest.kt", layer="test", responsibility="Room MigrationTestHelper proving zero data loss on schema upgrades", depends_on=["data_db", "data_migrations"], wired_to=[]),
    ]
    return FileGraphBlueprint(project_name=project_name, stack="android_compose_room", nodes=nodes)


def export_file_graph_markdown(graph: FileGraphBlueprint, audit: FileGraphAuditReport) -> str:
    mermaid_lines = ["flowchart TD"]
    for n in graph.nodes:
        mermaid_lines.append(f'    {n.file_id}["{n.file_id} ({n.layer})"]')
    for n in graph.nodes:
        for dep in n.depends_on:
            mermaid_lines.append(f"    {dep} --> {n.file_id}")

    rows = []
    for n in graph.nodes:
        deps = ", ".join(n.depends_on) if n.depends_on else "*(root / none)*"
        wired = ", ".join(n.wired_to) if n.wired_to else "*(entrypoint / leaf)*"
        rows.append(f"| `{n.layer}` | `{n.path}` | {n.responsibility} | {deps} | {wired} |")

    wave_lines = [
        f"- **Wave {idx}:** " + ", ".join(f"`{fid}`" for fid in wave)
        for idx, wave in enumerate(audit.build_waves)
    ]

    status_txt = "PASSED (0 cycles, 0 layer violations, 0 orphans)" if audit.passed else "FAILED"
    return (
        f"# Architecture File-Level Dependency Blueprint — {graph.project_name}\n\n"
        f"> **Stack:** `{graph.stack}` | **Total Planned Files:** `{audit.total_files}` | **DAG Audit:** `{status_txt}`\n\n"
        f"---\n\n"
        f"## 1. Visual Module & File Wiring Graph (Mermaid DAG)\n\n"
        f"```mermaid\n" + "\n".join(mermaid_lines) + "\n```\n\n"
        "---\n\n"
        "## 2. Topological Build Order (Zero-Error Coding Sequence)\n\n"
        + "\n".join(wave_lines) + "\n\n"
        "---\n\n"
        "## 3. Pre-Code File Dependency & Responsibility Matrix\n\n"
        "| Layer | File Path | Single Responsibility | Depends On | Wired To |\n"
        "|---|---|---|---|---|\n" + "\n".join(rows) + "\n"
    )


def build_python_cli_graph(project_name: str) -> FileGraphBlueprint:
    slug = re.sub(r"[^a-z0-9_]+", "_", project_name.lower()).strip("_") or "app"
    nodes = [
        FileNode(file_id="domain_models", path=f"src/{slug}/models.py", layer="domain", responsibility="Pydantic domain models", depends_on=[], wired_to=["domain_core", "cli_entry", "unit_tests"]),
        FileNode(file_id="domain_core", path=f"src/{slug}/engine.py", layer="domain", responsibility="Pure core business engine", depends_on=["domain_models"], wired_to=["cli_entry", "unit_tests"]),
        FileNode(file_id="data_store", path=f"src/{slug}/storage.py", layer="data", responsibility="SQLite WAL / JSON persistence", depends_on=["domain_models"], wired_to=["cli_entry"]),
        FileNode(file_id="cli_entry", path=f"src/{slug}/cli.py", layer="app", responsibility="Typer CLI entrypoint wiring engine & storage", depends_on=["domain_models", "domain_core", "data_store"], wired_to=["unit_tests"]),
        FileNode(file_id="unit_tests", path=f"tests/test_{slug}.py", layer="test", responsibility="Pytest regression suite", depends_on=["domain_models", "domain_core", "cli_entry"], wired_to=[]),
    ]
    return FileGraphBlueprint(project_name=project_name, stack="python_cli", nodes=nodes)


def build_nextjs_graph(project_name: str) -> FileGraphBlueprint:
    nodes = [
        FileNode(file_id="domain_types", path="src/domain/types.ts", layer="domain", responsibility="TypeScript domain models & Zod schemas", depends_on=[], wired_to=["data_db", "ui_page"]),
        FileNode(file_id="data_db", path="src/data/db.ts", layer="data", responsibility="Postgres / Prisma repository client", depends_on=["domain_types"], wired_to=["api_route"]),
        FileNode(file_id="api_route", path="src/app/api/health/route.ts", layer="di", responsibility="Next.js App Router API handler", depends_on=["data_db"], wired_to=["ui_page"]),
        FileNode(file_id="ui_page", path="src/app/page.tsx", layer="presentation", responsibility="Primary React Server/Client page", depends_on=["domain_types", "api_route"], wired_to=["e2e_test"]),
        FileNode(file_id="e2e_test", path="tests/app.test.ts", layer="test", responsibility="Integration & contract tests", depends_on=["ui_page"], wired_to=[]),
    ]
    return FileGraphBlueprint(project_name=project_name, stack="nextjs_postgres", nodes=nodes)


__all__ = [
    "build_android_clean_graph",
    "build_nextjs_graph",
    "build_python_cli_graph",
    "export_file_graph_markdown",
]
