"""UniForge SpecArchitect: Principal Product & Systems Document Designer Persona.

Enforces zero-guesswork engineering specifications:
- Rejects shallow 1-page summaries and TBD/placeholder stubs.
- Requires concrete contracts (schemas, state machines, tokens, wireframes, or test inputs).
- Requires failure-mode / edge-case matrices and verifiable acceptance criteria.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Dict, List, Optional, Set

from pydantic import BaseModel, Field


PLACEHOLDER_RE = re.compile(r"\b(?:TODO|TBD|FIXME|coming soon|to be decided)\b", re.IGNORECASE)


class SpecAuditItem(BaseModel):
    file_path: str
    size_bytes: int
    word_count: int
    has_concrete_artifacts: bool
    has_edge_cases: bool
    has_acceptance_criteria: bool
    has_placeholders: bool
    passed: bool
    gaps: List[str] = Field(default_factory=list)
    missing_sections: List[str] = Field(default_factory=list)


class SpecDirectoryReport(BaseModel):
    plan_dir: str
    total_docs: int
    passed_docs: int
    failed_docs: int
    passed: bool
    items: List[SpecAuditItem] = Field(default_factory=list)


class FileNode(BaseModel):
    file_id: str
    path: str
    layer: str  # domain | data | presentation | di | app | test
    responsibility: str
    depends_on: List[str] = Field(default_factory=list)
    wired_to: List[str] = Field(default_factory=list)
    exports: List[str] = Field(default_factory=list)


class FileGraphBlueprint(BaseModel):
    project_name: str
    stack: str
    nodes: List[FileNode] = Field(default_factory=list)


class FileGraphAuditReport(BaseModel):
    project_name: str
    total_files: int
    passed: bool
    cycles: List[str] = Field(default_factory=list)
    layer_violations: List[str] = Field(default_factory=list)
    dangling_deps: List[str] = Field(default_factory=list)
    orphan_files: List[str] = Field(default_factory=list)
    build_waves: List[List[str]] = Field(default_factory=list)


class WiringVerificationReport(BaseModel):
    project_name: str
    repo_root: str
    total_planned: int
    existing_count: int
    missing_files: List[str] = Field(default_factory=list)
    layer_import_violations: List[str] = Field(default_factory=list)
    unwired_entrypoints: List[str] = Field(default_factory=list)
    missing_exports: List[str] = Field(default_factory=list)
    passed: bool


class SpecArchitect:
    """Principal Engineering Doc Designer persona for UniForge."""

    ROLE_SUMMARY = (
        "Principal Product & Systems Spec Architect — produces zero-guesswork blueprints "
        "with exact schemas, MVI state contracts, edge-case matrices, and test criteria."
    )

    def audit_spec_file(
        self, path: Path, min_bytes: int = 4096, strict_sections: bool = False
    ) -> SpecAuditItem:
        p = Path(path)
        if not p.exists() or not p.is_file():
            return SpecAuditItem(
                file_path=str(p),
                size_bytes=0,
                word_count=0,
                has_concrete_artifacts=False,
                has_edge_cases=False,
                has_acceptance_criteria=False,
                has_placeholders=False,
                passed=False,
                gaps=[f"File not found: {p}"],
            )

        text = p.read_text(encoding="utf-8", errors="ignore")
        size_bytes = len(text.encode("utf-8"))
        words = len(text.split())

        has_code_or_table = ("```" in text) or ("|---" in text) or ("| :---" in text)
        has_edge_cases = bool(re.search(r"(?:edge\s*case|failure\s*mode|offline|error\s*state|rollback|lockout)", text, re.IGNORECASE))
        has_acceptance = bool(re.search(r"(?:acceptance|test|verify|sla|criteria|contract|assert)", text, re.IGNORECASE))
        has_placeholders = bool(PLACEHOLDER_RE.search(text))

        gaps: List[str] = []
        if size_bytes < min_bytes:
            gaps.append(f"Document too shallow ({size_bytes} bytes < {min_bytes} bytes minimum for Principal spec).")
        if not has_code_or_table:
            gaps.append("Missing concrete artifacts (no code/schema blocks, wireframes, or structured tables).")
        if not has_edge_cases:
            gaps.append("Missing explicit edge-case or failure-mode analysis.")
        if not has_acceptance:
            gaps.append("Missing verifiable acceptance criteria / test contracts.")
        if has_placeholders:
            gaps.append("Contains unresolved placeholder markers (TODO/TBD/FIXME).")

        missing_sections: List[str] = []
        if strict_sections:
            for req in ("Architecture", "Invariants", "Verification"):
                if not re.search(rf"^#+\s+.*{req}", text, re.IGNORECASE | re.MULTILINE):
                    missing_sections.append(req)
            if missing_sections:
                gaps.append(f"Missing required headings: {', '.join(missing_sections)}.")

        return SpecAuditItem(
            file_path=str(p),
            size_bytes=size_bytes,
            word_count=words,
            has_concrete_artifacts=has_code_or_table,
            has_edge_cases=has_edge_cases,
            has_acceptance_criteria=has_acceptance,
            has_placeholders=has_placeholders,
            passed=(len(gaps) == 0),
            gaps=gaps,
            missing_sections=missing_sections,
        )

    def audit_spec_dir(self, plan_dir: Path, min_bytes: int = 4096) -> SpecDirectoryReport:
        root = Path(plan_dir).resolve()
        if not root.exists() or not root.is_dir():
            return SpecDirectoryReport(
                plan_dir=str(root),
                total_docs=0,
                passed_docs=0,
                failed_docs=1,
                passed=False,
                items=[SpecAuditItem(
                    file_path=str(root),
                    size_bytes=0,
                    word_count=0,
                    has_concrete_artifacts=False,
                    has_edge_cases=False,
                    has_acceptance_criteria=False,
                    has_placeholders=False,
                    passed=False,
                    gaps=[f"Plan directory not found: {root}"],
                )],
            )

        md_files = sorted(
            f for f in root.rglob("*.md")
            if f.name.upper() not in ("00_MASTER_INDEX.MD", "MASTER_ARCHITECTURE_BLUEPRINT.MD")
        )
        items = [self.audit_spec_file(f, min_bytes=min_bytes) for f in md_files]
        passed_count = sum(1 for i in items if i.passed)
        failed_count = len(items) - passed_count
        return SpecDirectoryReport(
            plan_dir=str(root),
            total_docs=len(items),
            passed_docs=passed_count,
            failed_docs=failed_count,
            passed=(len(items) > 0 and failed_count == 0),
            items=items,
        )

    def build_domain_invariants(self, domain: str) -> List[str]:
        d = domain.lower()
        invariants = [
            "Zero-Guesswork Contracts: Define exact field types, nullability, and error states.",
            "Fail-Closed Boundaries: Every I/O, network, and user-input boundary must validate and recover cleanly.",
        ]
        if any(k in d for k in ("ledger", "fintech", "finance", "payment", "khata", "pos")):
            invariants.extend([
                "Law ACC-001 (64-bit Integer Paise): All monetary values stored/computed as Long/Int minor units; BigDecimal for string parsing; zero Double/Float.",
                "Append-Only Financial Integrity: Never silently overwrite ledger entries; use is_superseded + reversal records.",
            ])
        if any(k in d for k in ("android", "kotlin", "mobile")):
            invariants.extend([
                "Safe Room Migrations: exportSchema=true + explicit Migration(from, to); fallbackToDestructiveMigration strictly banned.",
                "Security: android:allowBackup=false; PBKDF2-600k/Argon2id PIN + Android Keystore biometrics.",
                "Ergonomics & Sunlight UI: >=48dp touch targets, >=4.5:1 text contrast, 60fps LazyColumn without heavy blur shaders.",
            ])
        return invariants

    def scaffold_step_blueprint(
        self,
        step_title: str,
        project_name: str,
        domain: str,
        vision: str,
    ) -> str:
        invariants = self.build_domain_invariants(domain)
        inv_md = "\n".join(f"- {inv}" for inv in invariants)
        return f"""# {step_title} — {project_name}

> **Persona:** UniForge `SpecArchitect` (Zero-Guesswork Engineering Blueprint)  
> **Domain:** `{domain}`  
> **Core Vision:** {vision}

---

## 1. Context, User Psychology & Design Intent
- Explain *why* this layer exists, what human friction it removes, and what happens if it is designed poorly.

---

## 2. Locked Domain Invariants
{inv_md}

---

## 3. Concrete Contracts, Schemas & Flows
```text
Define exact Kotlin/Python models, MVI UiState/UiIntent/UiEffect, Room DDL, or ASCII wireframes here.
```

| Dimension | Specification | Constraint / SLA |
|---|---|---|
| Primary Contract | Exact typed model / API | Strict validation |
| Latency / FPS | Target response budget | Measurable SLA |

---

## 4. Failure Modes & Edge-Case Matrix

| ID | Failure / Edge Scenario | Trigger | Deterministic Recovery Behavior |
|---|---|---|---|
| **EC-01** | Offline / Network Drop | Airplane mode or timeout | Persist locally; queue background retry |
| **EC-02** | Invalid / Boundary Input | Negative, overflow, or malformed input | Fail-closed validation with human message |
| **EC-03** | Mid-Operation Process Kill | OS kills process mid-write | Atomic DB transaction rollback; zero partial state |

---

## 5. Verifiable Acceptance Criteria & Test Contracts
1. **Unit Contract:** Exact function/usecase + exact input/output assertions.
2. **Integration / Migration Contract:** Real DB/API lifecycle verification.
3. **UniForge Gate:** Must pass `uniforge spec audit`, `uniwatch check`, and `uniforge repo audit`.
"""

    def audit_file_graph(self, graph: FileGraphBlueprint) -> FileGraphAuditReport:
        node_map: Dict[str, FileNode] = {n.file_id: n for n in graph.nodes}
        dangling: List[str] = []
        layer_violations: List[str] = []
        cycles: List[str] = []

        forbidden_layer_deps = {
            "domain": {"data", "presentation", "di", "app"},
            "data": {"presentation", "app"},
            "presentation": {"data", "app"},
        }

        for node in graph.nodes:
            for dep_id in node.depends_on:
                if dep_id not in node_map:
                    dangling.append(f"{node.file_id} -> missing '{dep_id}'")
                    continue
                dep_node = node_map[dep_id]
                if dep_node.layer in forbidden_layer_deps.get(node.layer, set()):
                    layer_violations.append(
                        f"Layer violation: {node.file_id} ({node.layer}) cannot depend on {dep_id} ({dep_node.layer})"
                    )

        # DFS cycle detection
        state: Dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=visited

        def _dfs(curr: str, stack: List[str]):
            state[curr] = 1
            for dep in node_map[curr].depends_on:
                if dep not in node_map:
                    continue
                st = state.get(dep, 0)
                if st == 1:
                    cycle_path = " -> ".join(stack[stack.index(dep):] + [dep])
                    cycles.append(cycle_path)
                elif st == 0:
                    _dfs(dep, stack + [dep])
            state[curr] = 2

        for fid in node_map:
            if state.get(fid, 0) == 0:
                _dfs(fid, [fid])

        # Orphan detection (non-app, non-test files with zero consumers in depends_on)
        referenced_ids = {dep for n in graph.nodes for dep in n.depends_on}
        orphan_files = [
            f"{n.file_id} ({n.path})"
            for n in graph.nodes
            if n.layer not in ("app", "test") and n.file_id not in referenced_ids
        ]

        # Compute topological build waves if acyclic and no dangling deps
        build_waves: List[List[str]] = []
        if not cycles and not dangling:
            remaining = {n.file_id: set(n.depends_on) for n in graph.nodes}
            built = set()
            while remaining:
                wave = sorted(fid for fid, deps in remaining.items() if deps.issubset(built))
                if not wave:
                    break
                build_waves.append(wave)
                built.update(wave)
                for fid in wave:
                    del remaining[fid]

        passed = (
            len(dangling) == 0
            and len(layer_violations) == 0
            and len(cycles) == 0
            and len(orphan_files) == 0
        )
        return FileGraphAuditReport(
            project_name=graph.project_name,
            total_files=len(graph.nodes),
            passed=passed,
            cycles=cycles,
            layer_violations=layer_violations,
            dangling_deps=dangling,
            orphan_files=orphan_files,
            build_waves=build_waves,
        )

    def build_android_clean_graph(self, project_name: str) -> FileGraphBlueprint:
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

    def export_file_graph_markdown(self, graph: FileGraphBlueprint, audit: FileGraphAuditReport) -> str:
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
            f"---\n\n"
            f"## 2. Topological Build Order (Zero-Error Coding Sequence)\n\n"
            + "\n".join(wave_lines) + "\n\n"
            f"---\n\n"
            f"## 3. Pre-Code File Dependency & Responsibility Matrix\n\n"
            f"| Layer | File Path | Single Responsibility | Depends On | Wired To |\n"
            f"|---|---|---|---|---|\n" + "\n".join(rows) + "\n"
        )

    def build_python_cli_graph(self, project_name: str) -> FileGraphBlueprint:
        slug = re.sub(r"[^a-z0-9_]+", "_", project_name.lower()).strip("_") or "app"
        nodes = [
            FileNode(file_id="domain_models", path=f"src/{slug}/models.py", layer="domain", responsibility="Pydantic domain models", depends_on=[], wired_to=["domain_core", "cli_entry", "unit_tests"]),
            FileNode(file_id="domain_core", path=f"src/{slug}/engine.py", layer="domain", responsibility="Pure core business engine", depends_on=["domain_models"], wired_to=["cli_entry", "unit_tests"]),
            FileNode(file_id="data_store", path=f"src/{slug}/storage.py", layer="data", responsibility="SQLite WAL / JSON persistence", depends_on=["domain_models"], wired_to=["cli_entry"]),
            FileNode(file_id="cli_entry", path=f"src/{slug}/cli.py", layer="app", responsibility="Typer CLI entrypoint wiring engine & storage", depends_on=["domain_models", "domain_core", "data_store"], wired_to=["unit_tests"]),
            FileNode(file_id="unit_tests", path=f"tests/test_{slug}.py", layer="test", responsibility="Pytest regression suite", depends_on=["domain_models", "domain_core", "cli_entry"], wired_to=[]),
        ]
        return FileGraphBlueprint(project_name=project_name, stack="python_cli", nodes=nodes)

    def build_nextjs_graph(self, project_name: str) -> FileGraphBlueprint:
        nodes = [
            FileNode(file_id="domain_types", path="src/domain/types.ts", layer="domain", responsibility="TypeScript domain models & Zod schemas", depends_on=[], wired_to=["data_db", "ui_page"]),
            FileNode(file_id="data_db", path="src/data/db.ts", layer="data", responsibility="Postgres / Prisma repository client", depends_on=["domain_types"], wired_to=["api_route"]),
            FileNode(file_id="api_route", path="src/app/api/health/route.ts", layer="di", responsibility="Next.js App Router API handler", depends_on=["data_db"], wired_to=["ui_page"]),
            FileNode(file_id="ui_page", path="src/app/page.tsx", layer="presentation", responsibility="Primary React Server/Client page", depends_on=["domain_types", "api_route"], wired_to=["e2e_test"]),
            FileNode(file_id="e2e_test", path="tests/app.test.ts", layer="test", responsibility="Integration & contract tests", depends_on=["ui_page"], wired_to=[]),
        ]
        return FileGraphBlueprint(project_name=project_name, stack="nextjs_postgres", nodes=nodes)

    @staticmethod
    def _extract_imports_and_symbols(text: str, ext: str) -> tuple[List[str], Set[str]]:
        """Extract imports and declared symbol names using Python AST or Kotlin/TS patterns."""
        imports: List[str] = []
        symbols: Set[str] = set()
        if ext == ".py":
            try:
                tree = ast.parse(text)
                for stmt in ast.walk(tree):
                    if isinstance(stmt, ast.Import):
                        imports.extend(alias.name for alias in stmt.names)
                    elif isinstance(stmt, ast.ImportFrom) and stmt.module:
                        imports.append(stmt.module)
                    elif isinstance(stmt, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                        symbols.add(stmt.name)
                return imports, symbols
            except SyntaxError:
                pass

        for m in re.finditer(r"^\s*(?:import|from)\s+([A-Za-z0-9_.\/*{},\s'\"]+)", text, re.MULTILINE):
            imports.append(m.group(1).strip())
        for m in re.finditer(
            r"\b(?:class|interface|object|fun|function|const|type|enum)\s+([A-Za-z_][A-Za-z0-9_]*)",
            text,
        ):
            symbols.add(m.group(1))
        return imports, symbols

    def verify_wiring(
        self, graph: FileGraphBlueprint, repo_root: Path, strict_ast: bool = False
    ) -> WiringVerificationReport:
        root = Path(repo_root).resolve()
        missing: List[str] = []
        existing_count = 0
        import_violations: List[str] = []
        unwired_entrypoints: List[str] = []
        missing_exports: List[str] = []
        node_by_id = {n.file_id: n for n in graph.nodes}

        for node in graph.nodes:
            target = root / node.path
            if not target.is_file():
                missing.append(node.path)
                continue
            existing_count += 1
            text = target.read_text(encoding="utf-8", errors="ignore")
            imports, symbols = self._extract_imports_and_symbols(text, target.suffix.lower())
            import_blob = "\n".join(imports) + "\n" + text

            if node.layer == "domain":
                if re.search(r"(?:\bfrom|\bimport)\s+[^\n]*(?:\.data\.|\.presentation\.|\.di\.|/data/|/presentation/|/di/)", import_blob):
                    import_violations.append(f"{node.path} (domain) imports forbidden data/presentation/di layer")
            elif node.layer == "presentation":
                if re.search(r"(?:\bfrom|\bimport)\s+[^\n]*(?:\.data\.|/data/)", import_blob):
                    import_violations.append(f"{node.path} (presentation) directly imports data layer")

            if strict_ast:
                for exp in node.exports:
                    if exp not in symbols:
                        missing_exports.append(f"{node.path} missing expected export '{exp}'")

                is_entrypoint = node.layer == "app" or Path(node.path).name in {
                    "MainActivity.kt",
                    "main.py",
                    "layout.tsx",
                    "App.kt",
                }
                if is_entrypoint and (node.depends_on or node.wired_to):
                    expected_refs = [node_by_id[ref] for ref in (node.depends_on + node.wired_to) if ref in node_by_id]
                    referenced = False
                    for ref_node in expected_refs:
                        stem = Path(ref_node.path).stem
                        if stem in text or any(exp in text for exp in ref_node.exports):
                            referenced = True
                            break
                    if expected_refs and not referenced:
                        unwired_entrypoints.append(
                            f"{node.path} entrypoint does not reference any planned dependency/navigation target"
                        )

        passed = (
            len(missing) == 0
            and len(import_violations) == 0
            and len(unwired_entrypoints) == 0
            and len(missing_exports) == 0
        )
        return WiringVerificationReport(
            project_name=graph.project_name,
            repo_root=str(root),
            total_planned=len(graph.nodes),
            existing_count=existing_count,
            missing_files=missing,
            layer_import_violations=import_violations,
            unwired_entrypoints=unwired_entrypoints,
            missing_exports=missing_exports,
            passed=passed,
        )

    def scaffold_graph_stubs(
        self,
        graph: FileGraphBlueprint,
        repo_root: Path,
        force: bool = False,
    ) -> List[str]:
        root = Path(repo_root).resolve()
        created: List[str] = []
        for node in graph.nodes:
            target = root / node.path
            if target.exists() and not force:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            if node.path.endswith(".kt"):
                # Derive package from java/<pkg>/...
                parts = node.path.replace("\\", "/").split("/java/")
                pkg_line = ""
                if len(parts) == 2:
                    pkg_dir = parts[1].rsplit("/", 1)[0].replace("/", ".")
                    pkg_line = f"package {pkg_dir}\n\n"
                content = f"{pkg_line}// Responsibility: {node.responsibility}\n// Layer: {node.layer}\n"
            elif node.path.endswith(".py"):
                content = f'"""{node.responsibility} (Layer: {node.layer})."""\n'
            else:
                content = f"// {node.responsibility} (Layer: {node.layer})\n"
            target.write_text(content, encoding="utf-8")
            created.append(node.path)
        return created
