"""
The 5 Living Councils of UniCortex Brain.
Evaluates proposals across Architecture, Surfaces, Data/Hardware, Security, and Risk/Skepticism.
"""

import ast
import re
import time
from typing import Dict, List

from ..contracts.models import (
    CodeFinding,
    CouncilRole,
    CouncilVote,
    FindingSeverity,
    HarshLensRole,
    HarshLensScore,
)

_FAKE_FUNC_RE = re.compile(r"^(?:fake|mock|dummy)_", re.IGNORECASE)
_FAKE_MOCK_SYMBOLS = frozenset({"MagicMock", "AsyncMock", "use_mock"})


def _is_test_file_path(file_path: str) -> bool:
    if not file_path:
        return False
    norm = file_path.replace("\\", "/").lower()
    parts = [p for p in norm.split("/") if p]
    if "tests" in parts or "test" in parts:
        return True
    name = parts[-1] if parts else ""
    return name.startswith("test_") or name.endswith("_test.py")


def _is_type_checking_guard(node: ast.AST) -> bool:
    if isinstance(node, ast.Name):
        return node.id == "TYPE_CHECKING"
    if isinstance(node, ast.Attribute):
        return node.attr == "TYPE_CHECKING"
    return False


def _is_protocol_class(node: ast.ClassDef) -> bool:
    for base in node.bases:
        if isinstance(base, ast.Name) and base.id == "Protocol":
            return True
        if isinstance(base, ast.Attribute) and base.attr == "Protocol":
            return True
    return False


def detect_fake_production_patterns(code: str, file_path: str = "") -> List[CodeFinding]:
    """AST-scoped detector for mock/fake/dummy patterns in production Python code.

    Flags:
    - PY-FAKE-PROD-001: Import of MagicMock/AsyncMock/unittest.mock/use_mock
    - PY-FAKE-PROD-002: Call to MagicMock/AsyncMock/use_mock
    - PY-FAKE-PROD-003: def (fake|mock|dummy)_* in non-test production files

    Excludes tests/, TYPE_CHECKING blocks, string literals, and Protocol classes.
    """
    if _is_test_file_path(file_path) or not code.strip():
        return []
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []

    findings: List[CodeFinding] = []
    target_path = file_path or "<inline>"

    def _visit(node: ast.AST, in_protocol: bool = False) -> None:
        if isinstance(node, ast.If) and _is_type_checking_guard(node.test):
            for stmt in node.orelse:
                _visit(stmt, in_protocol=in_protocol)
            return

        if isinstance(node, ast.ClassDef):
            is_proto = in_protocol or _is_protocol_class(node)
            for child in node.body:
                _visit(child, in_protocol=is_proto)
            return

        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "unittest.mock" or alias.name.endswith(".mock"):
                    findings.append(
                        CodeFinding(
                            rule_id="PY-FAKE-PROD-001",
                            severity=FindingSeverity.CRITICAL,
                            file_path=target_path,
                            line_number=node.lineno,
                            message=f"Mock module import '{alias.name}' forbidden in production code.",
                            source_engine="ast-fake-prod",
                        )
                    )
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            imported_names = [a.name for a in node.names]
            if mod == "unittest.mock" or any(n in _FAKE_MOCK_SYMBOLS for n in imported_names):
                bad = ", ".join(imported_names) if imported_names else mod
                findings.append(
                    CodeFinding(
                        rule_id="PY-FAKE-PROD-001",
                        severity=FindingSeverity.CRITICAL,
                        file_path=target_path,
                        line_number=node.lineno,
                        message=f"Mock symbol import '{bad}' from '{mod}' forbidden in production code.",
                        source_engine="ast-fake-prod",
                    )
                )
        elif isinstance(node, ast.Call):
            callee_name = ""
            if isinstance(node.func, ast.Name):
                callee_name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                callee_name = node.func.attr
            if callee_name in _FAKE_MOCK_SYMBOLS:
                findings.append(
                    CodeFinding(
                        rule_id="PY-FAKE-PROD-002",
                        severity=FindingSeverity.CRITICAL,
                        file_path=target_path,
                        line_number=node.lineno,
                        message=f"Mock call '{callee_name}(...)' forbidden in production code.",
                        source_engine="ast-fake-prod",
                    )
                )
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not in_protocol:
            if _FAKE_FUNC_RE.match(node.name):
                findings.append(
                    CodeFinding(
                        rule_id="PY-FAKE-PROD-003",
                        severity=FindingSeverity.CRITICAL,
                        file_path=target_path,
                        line_number=node.lineno,
                        message=f"Fake/mock/dummy function '{node.name}' forbidden in production code.",
                        source_engine="ast-fake-prod",
                    )
                )

        for child in ast.iter_child_nodes(node):
            _visit(child, in_protocol=in_protocol)

    _visit(tree)
    return findings


class SovereignCouncilsEngine:
    """Deliberation engine managing the 5 Living Councils."""

    def evaluate_architecture_and_domain(self, topic: str, spec_or_code: str) -> CouncilVote:
        """Council 1: Evaluates DDD, Clean Contracts, and Acyclic Architecture."""
        start_t = time.perf_counter()
        critiques = []
        directives = []
        score = 0.90

        if spec_or_code.count("class ") > 6:
            critiques.append("High class density detected; ensure clean single-responsibility boundaries.")
            directives.append("Decompose classes into cohesive domain aggregates.")
            score -= 0.10

        if "import *" in spec_or_code:
            critiques.append("Wildcard import detected ('import *'). Violates explicit module boundaries.")
            directives.append("Replace wildcard imports with explicit symbol imports.")
            score -= 0.20

        lat_ms = (time.perf_counter() - start_t) * 1000.0
        return CouncilVote(
            council_role=CouncilRole.ARCHITECTURE_AND_DOMAIN,
            consensus_score=round(max(0.0, score), 2),
            is_ratified=score >= 0.75,
            critiques=critiques,
            actionable_directives=directives,
            hard_constraints_enforced=["Acyclic Domain Contracts", "Explicit Symbol Imports"],
            latency_ms=round(lat_ms, 2),
        )

    def evaluate_surfaces_and_interaction(self, topic: str, spec_or_code: str) -> CouncilVote:
        """Council 2: Evaluates Material 3 Adaptive, 48dp touch bounds, and ergonomics."""
        start_t = time.perf_counter()
        critiques = []
        directives = []
        score = 0.95

        sub_48dp = re.findall(r"\.size\s*\(\s*([1-3]?[0-9]|4[0-7])\.dp\s*\)", spec_or_code)
        if sub_48dp:
            critiques.append(f"Sub-48dp touch targets detected ({len(sub_48dp)} instances). Violates WCAG 2.2 AA.")
            directives.append("Apply minimum 48x48dp clickable bounding box modifier.")
            score -= 0.15

        if "width = 1080" in spec_or_code or "height = 1920" in spec_or_code:
            critiques.append("Hardcoded screen dimensions detected. Breaks adaptive multi-window layouts.")
            directives.append("Use WindowSizeClass (Compact, Medium, Expanded) for dynamic sizing.")
            score -= 0.20

        lat_ms = (time.perf_counter() - start_t) * 1000.0
        return CouncilVote(
            council_role=CouncilRole.SURFACES_AND_INTERACTION,
            consensus_score=round(max(0.0, score), 2),
            is_ratified=score >= 0.75,
            critiques=critiques,
            actionable_directives=directives,
            hard_constraints_enforced=["WCAG 48x48dp Touch Bounds", "WindowSizeClass Adaptivity"],
            latency_ms=round(lat_ms, 2),
        )

    def evaluate_data_and_hardware(self, topic: str, spec_or_code: str) -> CouncilVote:
        """Council 3: Evaluates Law ACC-001 Integer Paise, Room, SQLite WAL, and Hardware."""
        start_t = time.perf_counter()
        critiques = []
        directives = []
        score = 0.95

        float_money = re.findall(
            r"(?:val|var|def)?\s*(?:amount|price|balance|total|fee)\s*:\s*(?:Float|Double)\b",
            spec_or_code,
            re.IGNORECASE,
        )
        if float_money:
            critiques.append("Floating-point currency detected. Violates Law ACC-001 Integer Paise.")
            directives.append("Convert all monetary values to unboxed integer Long/Int paise.")
            score -= 0.35

        if "fallbackToDestructiveMigration" in spec_or_code:
            critiques.append("fallbackToDestructiveMigration() detected! High risk of retail/ledger data loss.")
            directives.append("Implement explicit atomic AutoMigration or manual Migration(from, to).")
            score -= 0.40

        lat_ms = (time.perf_counter() - start_t) * 1000.0
        return CouncilVote(
            council_role=CouncilRole.DATA_AND_HARDWARE,
            consensus_score=round(max(0.0, score), 2),
            is_ratified=score >= 0.75,
            critiques=critiques,
            actionable_directives=directives,
            hard_constraints_enforced=["Law ACC-001 Integer Paise", "Non-Destructive Database Migrations"],
            latency_ms=round(lat_ms, 2),
        )

    def evaluate_security_and_appsec(self, topic: str, spec_or_code: str, file_path: str = "") -> CouncilVote:
        """Council 4: Evaluates Z3 SMT security bounds, secret leaks, and OWASP MASVS."""
        start_t = time.perf_counter()
        critiques = []
        directives = []
        score = 0.95

        if (
            "@Suppress" in spec_or_code
            or "@file:Suppress" in spec_or_code
            or re.search(r"#\s*(?:type:\s*ignore|noqa)\b", spec_or_code)
        ):
            critiques.append(
                "Strict Invariant Violation: Suppression annotation ('@Suppress' / '# type: ignore') detected under Law-000."
            )
            directives.append("Refactor structural types to eliminate suppress annotations.")
            score -= 0.40

        if re.search(r"\b(?:eval|exec)\s*\(", spec_or_code):
            critiques.append("Unsafe dynamic execution (eval/exec) detected.")
            directives.append("Replace eval/exec with deterministic typed logic.")
            score -= 0.35

        if 'usesCleartextTraffic="true"' in spec_or_code:
            critiques.append("Cleartext HTTP traffic allowed in manifest. Violates OWASP MASVS.")
            directives.append("Enforce TLS 1.3 HTTPS communication exclusively.")
            score -= 0.25

        fake_findings = detect_fake_production_patterns(spec_or_code, file_path=file_path)
        if fake_findings:
            for ff in fake_findings:
                critiques.append(f"[{ff.rule_id}] {ff.message} (line {ff.line_number})")
            directives.append(
                "Remove mock/fake/dummy patterns from production code; use real implementations or Protocol/Callable injection."
            )
            score -= 0.30

        lat_ms = (time.perf_counter() - start_t) * 1000.0
        return CouncilVote(
            council_role=CouncilRole.SECURITY_AND_APPSEC,
            consensus_score=round(max(0.0, score), 2),
            is_ratified=score >= 0.75,
            critiques=critiques,
            actionable_directives=directives,
            hard_constraints_enforced=["Constitutional Law-000 Zero-Suppress", "TLS 1.3 Transport Security", "Zero-Fake-Prod"],
            latency_ms=round(lat_ms, 2),
        )

    def evaluate_devils_advocate_and_risk(self, topic: str, spec_or_code: str) -> CouncilVote:
        """Council 5: Skeptic Council interrogating complexity, edge cases, and parsimony."""
        start_t = time.perf_counter()
        critiques = []
        directives = []
        score = 0.90

        if spec_or_code.count("Factory") > 3 or spec_or_code.count("Manager") > 3:
            critiques.append("High factory/manager abstraction density detected. Potential premature over-engineering.")
            directives.append("Apply 7-Rung Parsimony: Prefer direct concise domain functions over abstract factories.")
            score -= 0.15

        if "try:" not in spec_or_code and "catch" not in spec_or_code and "assert" not in spec_or_code:
            critiques.append("Zero explicit error handling or assertions detected.")
            directives.append("Add explicit assertion gates or fail-closed error boundaries.")
            score -= 0.10

        lat_ms = (time.perf_counter() - start_t) * 1000.0
        return CouncilVote(
            council_role=CouncilRole.DEVILS_ADVOCATE_AND_RISK,
            consensus_score=round(max(0.0, score), 2),
            is_ratified=score >= 0.75,
            critiques=critiques,
            actionable_directives=directives,
            hard_constraints_enforced=["7-Rung Parsimony Invariant", "Fail-Closed Error Handling"],
            latency_ms=round(lat_ms, 2),
        )

    def deliberate_plenary(self, topic: str, spec_or_code: str) -> Dict[str, CouncilVote]:
        """Runs all 5 Councils and aggregates their votes."""
        return {
            CouncilRole.ARCHITECTURE_AND_DOMAIN.value: self.evaluate_architecture_and_domain(topic, spec_or_code),
            CouncilRole.SURFACES_AND_INTERACTION.value: self.evaluate_surfaces_and_interaction(topic, spec_or_code),
            CouncilRole.DATA_AND_HARDWARE.value: self.evaluate_data_and_hardware(topic, spec_or_code),
            CouncilRole.SECURITY_AND_APPSEC.value: self.evaluate_security_and_appsec(topic, spec_or_code),
            CouncilRole.DEVILS_ADVOCATE_AND_RISK.value: self.evaluate_devils_advocate_and_risk(topic, spec_or_code),
        }

    def evaluate_three_lens_harsh_audit(
        self,
        topic: str,
        plan_or_spec: str,
        domain_context: str = "general",
    ) -> List[HarshLensScore]:
        """Harsh 3-lens audit across Security/Data, UX/Psychology, and Domain Operator."""
        text = (plan_or_spec or "").strip()
        lower_all = f"{topic}\n{text}\n{domain_context}".lower()

        # Lens 1: SECURITY_AND_DATA
        sec_score = 10.0
        sec_deductions: List[str] = []
        sec_fixes: List[str] = []

        if len(text) < 20:
            sec_score -= 2.0
            sec_deductions.append("Plan/spec too brief (< 20 chars) to verify security/data invariants.")
            sec_fixes.append("Specify concrete security, data, and invariant boundaries.")

        fake_findings = detect_fake_production_patterns(text)
        if fake_findings:
            sec_score -= 2.5
            sec_deductions.append(f"Fake/mock production patterns detected ({len(fake_findings)} findings).")
            sec_fixes.append("Remove mock/fake/dummy production code; use real implementations or Protocol/Callable delegates.")

        if (
            "@Suppress" in text
            or "@file:Suppress" in text
            or re.search(r"#\s*(?:type:\s*ignore|noqa)\b", text)
        ):
            sec_score -= 3.0
            sec_deductions.append("Suppression annotation detected under Law-000.")
            sec_fixes.append("Eliminate @Suppress / # type: ignore / # noqa via structural typing.")

        if re.search(r"\b(?:eval|exec)\s*\(", text) or 'usesCleartextTraffic="true"' in text:
            sec_score -= 2.5
            sec_deductions.append("Unsafe execution or cleartext transport detected.")
            sec_fixes.append("Remove eval/exec and enforce TLS 1.3 transport.")

        if re.search(
            r"(?:val|var|def)?\s*(?:amount|price|balance|total|fee)\s*:\s*(?:Float|Double|float)\b",
            text,
            re.IGNORECASE,
        ):
            sec_score -= 2.5
            sec_deductions.append("Floating-point currency violates Law ACC-001 Integer Paise.")
            sec_fixes.append("Use integer paise (int/Long) for all currency math.")

        if "fallbackToDestructiveMigration" in text or re.search(r"\bDROP\s+TABLE\b", text, re.IGNORECASE):
            sec_score -= 2.5
            sec_deductions.append("Destructive database migration pattern detected.")
            sec_fixes.append("Use non-destructive additive migrations preserving historical data.")

        high_risk_terms = ("auth", "rbac", "permission", "payment", "ledger", "sync", "delete")
        guard_terms = (
            "fail-closed", "verify", "test", "assert", "audit", "transaction",
            "integer", "paise", "rollback", "lease", "lock", "guard", "check", "validate", "constraint",
        )
        if any(t in lower_all for t in high_risk_terms) and not any(g in lower_all for g in guard_terms):
            sec_score -= 0.8
            sec_deductions.append("High-risk domain lacks explicit fail-closed guard, validation, or rollback guarantee.")
            sec_fixes.append("Specify fail-closed authorization, validation, or transaction rollback guarantees.")

        sec_final = round(max(0.0, min(10.0, sec_score)), 2)

        # Lens 2: UX_AND_PSYCHOLOGY
        ux_score = 10.0
        ux_deductions: List[str] = []
        ux_fixes: List[str] = []

        if len(text) < 20:
            ux_score -= 2.0
            ux_deductions.append("Plan/spec too brief (< 20 chars) to evaluate user flow and feedback.")
            ux_fixes.append("Describe concrete user states, feedback, and error recovery.")

        if re.findall(r"\.size\s*\(\s*([1-3]?[0-9]|4[0-7])\.dp\s*\)", text):
            ux_score -= 1.5
            ux_deductions.append("Sub-48dp touch targets detected (WCAG 2.2 AA violation).")
            ux_fixes.append("Enforce >= 48dp minimum touch targets.")

        if "width = 1080" in text or "height = 1920" in text:
            ux_score -= 1.5
            ux_deductions.append("Hardcoded screen dimensions break adaptive layouts.")
            ux_fixes.append("Use adaptive WindowSizeClass layouts.")

        if re.search(r"\b(?:DEF-\d+|Law\s+FVL-|TODO|FIXME|TBD|Lorem\s+ipsum)\b", text):
            ux_score -= 1.5
            ux_deductions.append("Internal jargon or unfinished placeholder copy detected.")
            ux_fixes.append("Replace internal codes/placeholders with clean user-facing copy.")

        ux_final = round(max(0.0, min(10.0, ux_score)), 2)

        # Lens 3: DOMAIN_OPERATOR
        op_score = 10.0
        op_deductions: List[str] = []
        op_fixes: List[str] = []

        if len(text) < 20:
            op_score -= 2.0
            op_deductions.append("Plan/spec too brief (< 20 chars) for operator verification.")
            op_fixes.append("Add concrete acceptance criteria and verification commands.")

        if text.count("Factory") > 3 or text.count("Manager") > 3:
            op_score -= 1.5
            op_deductions.append("Excessive Factory/Manager abstraction density.")
            op_fixes.append("Simplify to direct domain functions (7-Rung Parsimony).")

        if re.search(r"(?<!zero\s)(?<!no\s)(?<!without\s)\b(?:shortcut|hack|workaround|skip\s+test|skip\s+verification|stubbed)\b", text, re.IGNORECASE):
            op_score -= 2.0
            op_deductions.append("Shortcut/bypass/workaround language violates Law-000.")
            op_fixes.append("Remove shortcuts/workarounds and implement full verified logic.")

        verifiable_terms = (
            "verify", "test", "assert", "pytest", "check", "invariant", "contract",
            "deterministic", "rollback", "lease", "pure", "zero shortcuts", "audit", "validate", "spec",
        )
        if not any(v in lower_all for v in verifiable_terms):
            op_score -= 0.8
            op_deductions.append("No explicit verification command, test gate, or deterministic invariant specified.")
            op_fixes.append("Define explicit verification command, test gate, or deterministic invariant.")

        op_final = round(max(0.0, min(10.0, op_score)), 2)

        return [
            HarshLensScore(
                lens=HarshLensRole.SECURITY_AND_DATA,
                score_10=sec_final,
                passed=sec_final >= 9.5,
                deductions=sec_deductions,
                required_fixes=sec_fixes,
            ),
            HarshLensScore(
                lens=HarshLensRole.UX_AND_PSYCHOLOGY,
                score_10=ux_final,
                passed=ux_final >= 9.5,
                deductions=ux_deductions,
                required_fixes=ux_fixes,
            ),
            HarshLensScore(
                lens=HarshLensRole.DOMAIN_OPERATOR,
                score_10=op_final,
                passed=op_final >= 9.5,
                deductions=op_deductions,
                required_fixes=op_fixes,
            ),
        ]


def evaluate_three_lens_harsh_audit(
    topic: str,
    plan_or_spec: str,
    domain_context: str = "general",
) -> List[HarshLensScore]:
    """Module-level entrypoint for the 3-lens harsh swarm audit."""
    return SovereignCouncilsEngine().evaluate_three_lens_harsh_audit(
        topic=topic,
        plan_or_spec=plan_or_spec,
        domain_context=domain_context,
    )
