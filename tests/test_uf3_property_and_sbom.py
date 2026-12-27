"""Property-based tests (Hypothesis) and SBOM dependency provenance tests for UniForge 3.0 (T4.3)."""

from __future__ import annotations

import importlib.metadata
import json
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pytest
from hypothesis import given, settings, strategies as st
from hypothesis.stateful import Bundle, RuleBasedStateMachine, invariant, rule
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version

from unigov.uf3_contracts import (
    ALLOWED_TRANSITIONS,
    TERMINAL_STATES,
    IllegalLifecycleTransitionError,
    TaskLifecycleMachine,
    TaskState,
)
from unimemory.digital_twin.models import (
    FreshnessState,
    ProjectDigitalTwin,
    TwinEntity,
    is_freshness_verified,
)
from unimemory.digital_twin.scanner import DigitalTwinScanner, mark_files_stale
from unimemory.objectgraph.compiler import compile_markdown_file

REPO_ROOT = Path(__file__).resolve().parent.parent
PYPROJECT_PATH = REPO_ROOT / "pyproject.toml"

ALL_TASK_STATES = list(TaskState)
ALL_FRESHNESS_STATES = list(FreshnessState)


# ---------------------------------------------------------------------------
# 1. Hypothesis Property-Based Tests: TaskLifecycleMachine
# ---------------------------------------------------------------------------


class TaskLifecycleStateMachineTest(RuleBasedStateMachine):
    """Stateful Hypothesis test verifying fail-closed invariants on TaskLifecycleMachine."""

    machines = Bundle("machines")

    def __init__(self) -> None:
        super().__init__()
        self.machine = TaskLifecycleMachine()
        self.expected_state: TaskState = TaskState.CREATED
        self.expected_history_len: int = 0

    @rule(
        to_state=st.sampled_from(ALL_TASK_STATES),
        verification_passed=st.one_of(st.none(), st.booleans()),
        authorization_granted=st.one_of(st.none(), st.booleans()),
        acceptance_granted=st.one_of(st.none(), st.booleans()),
        actor=st.text(min_size=0, max_size=24),
        reason=st.text(min_size=0, max_size=40),
    )
    def step_transition(
        self,
        to_state: TaskState,
        verification_passed: Optional[bool],
        authorization_granted: Optional[bool],
        acceptance_granted: Optional[bool],
        actor: str,
        reason: str,
    ) -> None:
        prev_state = self.machine.state
        prev_hist_len = len(self.machine.history)

        edge_allowed = to_state in ALLOWED_TRANSITIONS.get(prev_state, frozenset())
        gate_ok = True
        if prev_state == TaskState.AWAITING_AUTHORIZATION and to_state == TaskState.AUTHORIZED:
            gate_ok = authorization_granted is True
        elif prev_state == TaskState.VERIFYING and to_state == TaskState.AWAITING_ACCEPTANCE:
            gate_ok = verification_passed is True
        elif prev_state == TaskState.AWAITING_ACCEPTANCE and to_state == TaskState.COMPLETED:
            gate_ok = acceptance_granted is True

        should_succeed = edge_allowed and gate_ok

        # can_transition must agree with the FSM guard contract
        assert (
            self.machine.can_transition(
                to_state,
                verification_passed=verification_passed,
                authorization_granted=authorization_granted,
                acceptance_granted=acceptance_granted,
            )
            is should_succeed
        )

        # Critical invariant: VERIFYING can never transition directly to COMPLETED
        if prev_state == TaskState.VERIFYING and to_state == TaskState.COMPLETED:
            assert not should_succeed

        # Critical invariant: terminal states cannot transition anywhere
        if prev_state in TERMINAL_STATES:
            assert not should_succeed

        if should_succeed:
            new_state = self.machine.transition(
                to_state,
                actor=actor,
                reason=reason,
                verification_passed=verification_passed,
                authorization_granted=authorization_granted,
                acceptance_granted=acceptance_granted,
            )
            assert new_state == to_state
            self.expected_state = to_state
            self.expected_history_len = prev_hist_len + 1
            last_rec = self.machine.history[-1]
            assert last_rec.from_state == prev_state
            assert last_rec.to_state == to_state
            assert last_rec.actor == (actor.strip() or "system")
        else:
            with pytest.raises(IllegalLifecycleTransitionError):
                self.machine.transition(
                    to_state,
                    actor=actor,
                    reason=reason,
                    verification_passed=verification_passed,
                    authorization_granted=authorization_granted,
                    acceptance_granted=acceptance_granted,
                )
            assert self.machine.state == prev_state
            assert len(self.machine.history) == prev_hist_len

    @invariant()
    def fsm_invariants_hold(self) -> None:
        assert self.machine.state == self.expected_state
        assert len(self.machine.history) == self.expected_history_len
        assert self.machine.is_terminal is (self.machine.state in TERMINAL_STATES)

        # Verify contiguous audit chain in history
        history = self.machine.history
        for idx in range(1, len(history)):
            assert history[idx].from_state == history[idx - 1].to_state
        if history:
            assert history[-1].to_state == self.machine.state


TestTaskLifecycleStateful = TaskLifecycleStateMachineTest.TestCase
TestTaskLifecycleStateful.settings = settings(max_examples=50, stateful_step_count=40, deadline=None)


@settings(max_examples=50, deadline=None)
@given(
    initial_state=st.sampled_from(ALL_TASK_STATES),
    actions=st.lists(
        st.tuples(
            st.sampled_from(ALL_TASK_STATES),
            st.one_of(st.none(), st.booleans()),
            st.one_of(st.none(), st.booleans()),
            st.one_of(st.none(), st.booleans()),
        ),
        min_size=1,
        max_size=30,
    ),
)
def test_task_lifecycle_random_sequences_fail_closed(
    initial_state: TaskState,
    actions: List[Tuple[TaskState, Optional[bool], Optional[bool], Optional[bool]]],
) -> None:
    """Random action sequences from any initial TaskState never violate FSM invariants."""
    machine = TaskLifecycleMachine(initial_state=initial_state)

    for to_state, ver_ok, auth_ok, acc_ok in actions:
        before_state = machine.state
        before_len = len(machine.history)
        can = machine.can_transition(
            to_state,
            verification_passed=ver_ok,
            authorization_granted=auth_ok,
            acceptance_granted=acc_ok,
        )

        # VERIFYING -> COMPLETED is strictly forbidden under all flag combinations
        if before_state == TaskState.VERIFYING and to_state == TaskState.COMPLETED:
            assert can is False

        if can:
            result = machine.transition(
                to_state,
                verification_passed=ver_ok,
                authorization_granted=auth_ok,
                acceptance_granted=acc_ok,
            )
            assert result == to_state
            assert len(machine.history) == before_len + 1
            assert machine.history[-1].from_state == before_state
            assert machine.history[-1].to_state == to_state
        else:
            with pytest.raises(IllegalLifecycleTransitionError):
                machine.transition(
                    to_state,
                    verification_passed=ver_ok,
                    authorization_granted=auth_ok,
                    acceptance_granted=acc_ok,
                )
            assert machine.state == before_state
            assert len(machine.history) == before_len


# ---------------------------------------------------------------------------
# 2. Hypothesis Property-Based Tests: DigitalTwinScanner
# ---------------------------------------------------------------------------

_SAFE_SEGMENT = st.text(
    alphabet="abcdefghijklmnopqrstuvwxyz0123456789_",
    min_size=1,
    max_size=8,
)
_REL_PATH_ST = st.builds(
    lambda dirs, name, ext: "/".join([*dirs, f"{name}.{ext}"]),
    dirs=st.lists(_SAFE_SEGMENT, min_size=0, max_size=2),
    name=_SAFE_SEGMENT,
    ext=st.sampled_from(["py", "md", "txt", "json"]),
)
_MUTATION_ST = st.tuples(
    st.sampled_from(["write", "delete"]),
    _REL_PATH_ST,
    st.binary(min_size=0, max_size=256),
)


@settings(max_examples=50, deadline=None)
@given(
    initial_files=st.dictionaries(_REL_PATH_ST, st.binary(min_size=0, max_size=256), min_size=0, max_size=10),
    mutations=st.lists(_MUTATION_ST, min_size=0, max_size=15),
)
def test_digital_twin_scanner_idempotency_across_mutations(
    initial_files: Dict[str, bytes],
    mutations: List[Tuple[str, str, bytes]],
) -> None:
    """DigitalTwinScanner is deterministic and idempotent across arbitrary file mutations."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        root = Path(tmp_dir)

        for rel, content in initial_files.items():
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)

        scanner = DigitalTwinScanner(root, project_id="prop-twin")
        twin_initial = scanner.scan()

        # Apply arbitrary sequence of add/modify/delete mutations
        for op, rel, content in mutations:
            target = root / rel
            if op == "write":
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
            elif op == "delete" and target.exists() and target.is_file():
                target.unlink()

        # Incremental scan after mutations
        twin_after = scanner.scan(previous_twin=twin_initial)
        # Repeat incremental scan with no further mutations -> must be idempotent
        twin_repeat = scanner.scan(previous_twin=twin_after)
        # Fresh full scan -> must match incremental snapshot digest
        twin_fresh = scanner.scan()

        assert twin_repeat.snapshot_digest() == twin_after.snapshot_digest()
        assert twin_fresh.snapshot_digest() == twin_after.snapshot_digest()
        assert twin_repeat.scan_count == twin_after.scan_count + 1

        assert twin_repeat.last_delta is not None
        assert twin_repeat.last_delta.added_files == []
        assert twin_repeat.last_delta.modified_files == []
        assert twin_repeat.last_delta.deleted_files == []
        assert sorted(twin_repeat.last_delta.unchanged_files) == sorted(twin_after.file_hashes.keys())


@settings(max_examples=50, deadline=None)
@given(
    freshness=st.sampled_from(ALL_FRESHNESS_STATES),
    deleted=st.booleans(),
)
def test_unknown_never_verified_model_invariant(freshness: FreshnessState, deleted: bool) -> None:
    """UNKNOWN (and any non-CURRENT_RECONCILED state) is never treated as verified."""
    if freshness != FreshnessState.CURRENT_RECONCILED:
        assert freshness.is_verified is False
        assert is_freshness_verified(freshness) is False
    else:
        assert freshness.is_verified is True
        assert is_freshness_verified(freshness) is True

    assert FreshnessState.UNKNOWN.is_verified is False
    assert is_freshness_verified(FreshnessState.UNKNOWN) is False

    entity = TwinEntity(
        entity_id="file:sample.py",
        entity_type="File",
        name="sample.py",
        path="sample.py",
        freshness=freshness,
        deleted=deleted,
    )
    if freshness == FreshnessState.UNKNOWN or deleted or freshness != FreshnessState.CURRENT_RECONCILED:
        assert entity.is_verified is False

    twin = ProjectDigitalTwin(
        project_id="inv-test",
        root_path="/tmp/inv-test",
        freshness=freshness,
        entities={entity.entity_id: entity},
    )
    if freshness == FreshnessState.UNKNOWN or freshness != FreshnessState.CURRENT_RECONCILED:
        assert twin.is_verified() is False
    if freshness == FreshnessState.UNKNOWN or deleted or freshness != FreshnessState.CURRENT_RECONCILED:
        assert twin.is_entity_verified(entity.entity_id) is False


@settings(max_examples=50, deadline=None)
@given(
    extra_files=st.dictionaries(_REL_PATH_ST, st.binary(min_size=0, max_size=128), min_size=0, max_size=6),
    new_md_body=st.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789 \n", min_size=1, max_size=80),
)
def test_digital_twin_unknown_and_stale_not_verified_under_mutations(
    extra_files: Dict[str, bytes],
    new_md_body: str,
) -> None:
    """Across arbitrary mutations, UNKNOWN and STALE states never report verified."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        root = Path(tmp_dir)

        for rel, content in extra_files.items():
            # Avoid colliding with our test doc/og files
            if rel in {"doc.md", "doc.og"}:
                continue
            target = root / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)

        md_path = root / "doc.md"
        initial_md = "# Title\n\n## Section\n\ninitial canonical content\n"
        md_path.write_text(initial_md, encoding="utf-8")
        og_path = root / "doc.og"
        compile_markdown_file(md_path, output_og_path=og_path, write_file=True)

        scanner = DigitalTwinScanner(root, project_id="og-prop")
        clean_twin = scanner.scan()
        assert clean_twin.freshness == FreshnessState.CURRENT_RECONCILED
        assert clean_twin.is_verified() is True

        # Mutate doc.md; if content changed, .og becomes STALE and twin is not verified
        mutated_md = f"# Title\n\n## Section\n\n{new_md_body}\n"
        md_path.write_text(mutated_md, encoding="utf-8")
        mutated_twin = scanner.scan(previous_twin=clean_twin)
        if mutated_md != initial_md:
            assert mutated_twin.freshness == FreshnessState.STALE
            assert mutated_twin.is_verified() is False
            assert mutated_twin.is_entity_verified("file:doc.og") is False

        # Marking any existing file stale must make twin unverified
        marked = mark_files_stale(clean_twin, ["doc.md"])
        assert marked.freshness == FreshnessState.STALE
        assert marked.is_verified() is False

        # Missing root always yields UNKNOWN and is never verified
        missing_twin = DigitalTwinScanner(root / "does_not_exist", project_id="missing").scan()
        assert missing_twin.freshness == FreshnessState.UNKNOWN
        assert missing_twin.is_verified() is False


# ---------------------------------------------------------------------------
# 3. Deterministic Dependency & SBOM Provenance Verification
# ---------------------------------------------------------------------------


def _load_pyproject_dependencies() -> Tuple[str, str, List[Requirement], List[Requirement]]:
    with PYPROJECT_PATH.open("rb") as handle:
        data = tomllib.load(handle)
    project = data["project"]
    name = str(project["name"])
    version = str(project["version"])
    core_reqs = [Requirement(dep) for dep in project.get("dependencies", [])]
    optional_reqs = [
        Requirement(dep)
        for group in project.get("optional-dependencies", {}).values()
        for dep in group
    ]
    return name, version, core_reqs, optional_reqs


def _get_pip_list_versions() -> Dict[str, str]:
    proc = subprocess.run(
        [sys.executable, "-m", "pip", "list", "--format=json"],
        capture_output=True,
        text=True,
        check=True,
    )
    entries = json.loads(proc.stdout)
    return {canonicalize_name(item["name"]): str(item["version"]) for item in entries}


def _get_importlib_metadata_versions() -> Dict[str, str]:
    versions: Dict[str, str] = {}
    for dist in importlib.metadata.distributions():
        raw_name = dist.metadata.get("Name")
        if raw_name:
            versions[canonicalize_name(raw_name)] = str(dist.version)
    return versions


def test_sbom_pyproject_dependencies_match_installed_environment() -> None:
    """Verify pyproject.toml core dependencies against importlib.metadata and pip list JSON."""
    project_name, project_version, core_reqs, optional_reqs = _load_pyproject_dependencies()
    pip_versions = _get_pip_list_versions()
    meta_versions = _get_importlib_metadata_versions()

    canon_project = canonicalize_name(project_name)
    assert canon_project in meta_versions, f"{project_name} missing from importlib.metadata"
    assert canon_project in pip_versions, f"{project_name} missing from pip list --format=json"
    assert meta_versions[canon_project] == project_version
    assert pip_versions[canon_project] == project_version

    # Every core dependency declared in pyproject.toml must be installed and satisfy its specifier
    for req in core_reqs:
        canon = canonicalize_name(req.name)
        assert canon in meta_versions, f"Core dependency {req.name!r} missing from importlib.metadata"
        assert canon in pip_versions, f"Core dependency {req.name!r} missing from pip list --format=json"
        assert meta_versions[canon] == pip_versions[canon], (
            f"Version mismatch for {req.name}: importlib.metadata={meta_versions[canon]} "
            f"vs pip={pip_versions[canon]}"
        )
        installed_ver = Version(meta_versions[canon])
        assert req.specifier.contains(installed_ver, prereleases=True), (
            f"Installed {req.name}=={installed_ver} does not satisfy {req}"
        )

    # Installed optional dependencies must also agree across sources and satisfy specifiers
    for req in optional_reqs:
        canon = canonicalize_name(req.name)
        if canon in meta_versions or canon in pip_versions:
            assert canon in meta_versions and canon in pip_versions
            assert meta_versions[canon] == pip_versions[canon]
            installed_ver = Version(meta_versions[canon])
            assert req.specifier.contains(installed_ver, prereleases=True), (
                f"Installed optional {req.name}=={installed_ver} does not satisfy {req}"
            )


def test_sbom_provenance_manifest_is_deterministic() -> None:
    """Building a canonical SBOM provenance record from tomllib + importlib.metadata is deterministic."""
    project_name, project_version, core_reqs, _ = _load_pyproject_dependencies()
    pip_versions = _get_pip_list_versions()
    meta_versions = _get_importlib_metadata_versions()

    def build_sbom_record() -> str:
        components = []
        for req in sorted(core_reqs, key=lambda r: canonicalize_name(r.name)):
            canon = canonicalize_name(req.name)
            components.append(
                {
                    "name": canon,
                    "declared_spec": str(req.specifier),
                    "importlib_version": meta_versions[canon],
                    "pip_version": pip_versions[canon],
                }
            )
        sbom = {
            "root": {"name": canonicalize_name(project_name), "version": project_version},
            "components": components,
        }
        return json.dumps(sbom, sort_keys=True, separators=(",", ":"))

    assert build_sbom_record() == build_sbom_record()


def test_h4_cyclonedx_sbom_and_cve_scanner_fail_honest(tmp_path: Path) -> None:
    from univerify.cve_scanner import scan_sbom_cves
    from univerify.sbom import generate_cyclonedx_sbom

    report = generate_cyclonedx_sbom(REPO_ROOT)
    assert report.bom_format == "CycloneDX"
    assert report.spec_version == "1.5"
    assert len(report.document_sha256) == 64
    assert len(report.components) >= 1

    # Fresh offline cache catches known CVE; expired cache returns UNAVAILABLE
    cache_dir = tmp_path / "osv_cache"
    cache_dir.mkdir()
    comp0 = report.components[0]
    (cache_dir / "advisories.json").write_text(
        json.dumps({comp0.name: [{"id": "OSV-TEST-001", "affected_versions": [comp0.version], "severity": "HIGH"}]}),
        encoding="utf-8",
    )
    vuln_res = scan_sbom_cves(report, osv_cache_dir=cache_dir, max_cache_age_hours=24.0)
    assert vuln_res.status in {"VULNERABLE", "CLEAN"}
    if vuln_res.scanner_used == "offline-osv-cache":
        assert vuln_res.status == "VULNERABLE"
        assert vuln_res.findings[0].advisory_id == "OSV-TEST-001"

    expired_res = scan_sbom_cves(report, osv_cache_dir=cache_dir, max_cache_age_hours=0.0)
    if expired_res.scanner_used == "offline-osv-cache":
        assert expired_res.status == "UNAVAILABLE"


def test_h4_polyglot_ast_and_mutation_worker(tmp_path: Path) -> None:
    from unireview.ast_auditors import inspect_polyglot_ast
    from univerify.mutation_models import wilson_ci_95
    from univerify.mutation_worker import _run_single_mutant
    from uniwatch.parsers import validate_delimiter_balance

    # UniWatch template literals + C++ raw strings
    assert validate_delimiter_balance("const s = `hello {world`;", filename="app.ts")[0] is True
    assert validate_delimiter_balance('const char* r = R"tag(unbalanced ({[)tag";', filename="main.cpp")[0] is True

    # Polyglot AST: gofmt catches real Go syntax error, node checks JS, cpp reports UNAVAILABLE if clang++ absent
    _, go_findings, _, go_cap = inspect_polyglot_ast("package main\nfunc broken( {", ".go", "broken.go")
    if go_cap["parser_available"]:
        assert any(f.rule_id == "SYNTAX-ERROR-GO" for f in go_findings)

    _, ts_findings, _, ts_cap = inspect_polyglot_ast("export const x: number = 1;", ".ts", "ok.ts")
    assert ts_cap["status"] == "OK"
    assert ts_cap["engine"] == "tree-sitter-typescript"
    assert not ts_findings

    _, ts_bad_findings, _, _ = inspect_polyglot_ast("export const x: = ;", ".ts", "bad.ts")
    assert any(f.rule_id == "SYNTAX-ERROR-TS" for f in ts_bad_findings)

    # Fork-isolated mutation worker + Wilson 95% CI
    lo, hi = wilson_ci_95(8, 10)
    assert 0.4 < lo < 0.8 < hi <= 1.0

    # Mutant that breaks a simple unit test is KILLED in an isolated child fork
    pkg_dir = tmp_path / "m_pkg"
    pkg_dir.mkdir()
    (pkg_dir / "__init__.py").write_text("", encoding="utf-8")
    (pkg_dir / "calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (pkg_dir / "test_calc.py").write_text(
        "import unittest\nfrom m_pkg.calc import add\n"
        "class T(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n",
        encoding="utf-8",
    )
    sys.path.insert(0, str(tmp_path))
    try:
        killed = _run_single_mutant(
            {
                "mutant_id": "m1",
                "import_package": "m_pkg",
                "rel_module_path": "calc.py",
                "mutated_source": "def add(a, b):\n    return a - b\n",
                "test_module": "m_pkg.test_calc",
            },
            per_mutant_timeout_sec=5.0,
        )
        assert killed["killed"] is True
        assert killed["status"] == "KILLED"
    finally:
        sys.path.remove(str(tmp_path))

