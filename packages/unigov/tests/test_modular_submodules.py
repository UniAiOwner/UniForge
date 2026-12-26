"""Contract tests for modularized UniGov submodules."""

from __future__ import annotations

from pathlib import Path

from unigov.ast_graph_parsers import ProjectASTGraph, SymbolTag, parse_python_file
from unigov.constants import CODE_EXTENSIONS
from unigov.governance_approval_requests import create_approval_request
from unigov.governance_approval_schema import AUTHORIZED_HUMAN_APPROVER_ROLES
from unigov.llm import generate_structured
from unigov.mcp_lifecycle_schema import SUPPORTED_MCP_PROTOCOL_VERSION
from unigov.mcp_lifecycle_sessions import discover_tasks
from unigov.organ_adapters_base import BaseOrganAdapter, _to_json_safe
from unigov.unified_invocation_models import INVOCATION_CONTRACT_VERSION
from unigov.organ_contracts import OrganCapabilitySpec, OrganRegistrationSpec
from unigov.organ_orchestrator_auth import (
    DEFAULT_ALLOWED_ACTORS,
    issue_governance_token,
    verify_governance_token,
)
from unigov.reconciler_discovery import (
    IGNORED_DIRS,
    check_tier1_deterministic_completion,
    find_candidate_files,
)
from unigov.scaffolder_dimensions_core import DIMENSIONS_CORE
from unigov.scaffolder_dimensions_ext import DIMENSIONS_EXT
from unigov.sentinel_invariants import (
    SECRET_SIGNATURES,
    InvariantViolation,
    check_file_invariants,
)
from unigov.system_blueprint_models import (
    BlueprintCriticError,
    Stage0Baseline,
    SystemBlueprintSpec,
    validate_blueprint_pre_lock,
)
from unigov.turn_ledger import AgentTurnLedger
from unigov.turn_ledger_models import (
    GENESIS_HASH,
    MAX_EVENT_PAYLOAD_BYTES,
    TURN_LEDGER_SCHEMA_VERSION,
    VALID_TRANSITIONS,
    EventType,
    TurnLedgerError,
    TurnStatus,
    canonical_json,
    compute_event_hash,
    redact_secrets,
)
from unigov.turn_ledger_queries import TurnLedgerQueryMixin


def test_scaffolder_dimension_submodules_contract() -> None:
    assert len(DIMENSIONS_CORE) == 8
    assert len(DIMENSIONS_EXT) == 7
    assert DIMENSIONS_CORE[0]["index"] == 1
    assert DIMENSIONS_CORE[-1]["index"] == 8
    assert DIMENSIONS_EXT[0]["index"] == 9
    assert DIMENSIONS_EXT[-1]["index"] == 15


def test_turn_ledger_models_and_queries_contract(tmp_path: Path) -> None:
    assert TURN_LEDGER_SCHEMA_VERSION == 1
    assert len(GENESIS_HASH) == 64
    assert MAX_EVENT_PAYLOAD_BYTES == 65536
    assert TurnStatus.COMPLETED in VALID_TRANSITIONS[TurnStatus.RUNNING]
    assert VALID_TRANSITIONS[TurnStatus.COMPLETED] == frozenset()
    assert issubclass(AgentTurnLedger, TurnLedgerQueryMixin)
    assert issubclass(TurnLedgerError, ValueError)

    redacted = redact_secrets({"api_key": "secret-val", "note": "Bearer abcdefghijklmno"})
    assert redacted["api_key"] == "[REDACTED]"
    assert redacted["note"] == "[REDACTED]"

    payload_json = canonical_json({"b": 2, "a": 1})
    assert payload_json == '{"a":1,"b":2}'
    digest = compute_event_hash(GENESIS_HASH, "evt-1", "turn-1", EventType.DECISION.value, payload_json)
    assert len(digest) == 64

    ledger = AgentTurnLedger(tmp_path / "ledger.db", workspace_root=tmp_path)
    turn = ledger.start_turn(task_id="T-1", execution_id="EX-1", agent_id="AG-1")
    ledger.record_decision(
        turn_id=turn["turn_id"],
        decision_id="D-1",
        decision_type="PLAN",
        summary="Modularize cleanly",
    )
    ok, msg = ledger.verify_turn_integrity(turn["turn_id"])
    assert ok is True
    assert "CHAIN_VALID" in msg
    assert ledger.get_turn(turn["turn_id"]) is not None
    assert len(ledger.list_turns(task_id="T-1")) == 1
    assert len(ledger.list_events(turn["turn_id"])) == 1


def test_organ_orchestrator_auth_submodule_contract() -> None:
    assert "orchestrator" in DEFAULT_ALLOWED_ACTORS
    secret = b"test-secret-key"
    token = issue_governance_token(
        secret,
        organ_id="cartography",
        capability="architecture.scan",
        task_id="T-1",
        task_revision="rev-1",
        actor="orchestrator",
    )
    assert verify_governance_token(
        secret,
        token,
        organ_id="cartography",
        capability="architecture.scan",
        task_id="T-1",
        task_revision="rev-1",
        actor="orchestrator",
    )


def test_ast_graph_parsers_submodule_contract(tmp_path: Path) -> None:
    sample = tmp_path / "mod.py"
    sample.write_text("class Alpha:\n    pass\n\ndef beta():\n    return Alpha()\n", encoding="utf-8")
    syms, edges = parse_python_file(sample, "mod.py")
    assert any(s.name == "Alpha" and isinstance(s, SymbolTag) for s in syms)
    assert any(e.caller_symbol == "beta" and e.callee_symbol == "Alpha" for e in edges)
    graph = ProjectASTGraph(tmp_path)
    for s in syms:
        graph.add_symbol(s)
    graph.compute_pagerank()
    assert len(graph.symbols) == len(syms)


def test_sentinel_invariants_submodule_contract(tmp_path: Path) -> None:
    assert "AIzaSy" in SECRET_SIGNATURES
    kt_file = tmp_path / "Clean.kt"
    kt_file.write_text("class Clean { fun ok() = 1 }\n", encoding="utf-8")
    violations = check_file_invariants(kt_file, "Clean.kt", workspace_root=tmp_path)
    assert violations == []
    sample_v = InvariantViolation("LAW-000", "Clean.kt", "ok")
    assert sample_v.to_dict()["rule_id"] == "LAW-000"


def test_system_blueprint_models_submodule_contract(tmp_path: Path) -> None:
    assert issubclass(BlueprintCriticError, ValueError)
    baseline = Stage0Baseline(project_root=str(tmp_path), target_scope=".")
    spec = SystemBlueprintSpec(
        topic="Test Blueprint",
        objective="Verify modular blueprint models",
        stage0_baseline=baseline,
        out_of_scope=["None"],
        invariants=[{"invariant_id": "I1", "title": "Fail closed", "requirement": "Must fail closed"}],
        subsystems=[{"name": "Core", "responsibility": "Run core checks"}],
        threat_model=[{"threat": "Spoof", "defense": "Verify", "adversarial_test": "Test spoof"}],
        workstreams=[
            {
                "ws_id": "WS-1",
                "stage": "Stage 1",
                "title": "Verify contracts",
                "description": "Verify contracts",
                "verify_cmd": "pytest -q",
            }
        ],
        release_gates=[{"gate_id": "G1", "name": "Gate 1", "pass_condition": "All pass"}],
    )
    assert validate_blueprint_pre_lock(spec, tmp_path) == []


def test_reconciler_discovery_submodule_contract(tmp_path: Path) -> None:
    assert ".git" in IGNORED_DIRS
    py_file = tmp_path / "widget_builder.py"
    py_file.write_text("def build_widget():\n    return 1\n", encoding="utf-8")
    candidates = find_candidate_files(tmp_path, ["widget_builder.py"], "Build Widget", "Create widget")
    assert py_file in candidates
    res = check_tier1_deterministic_completion(tmp_path, candidates, ["widget_builder.py"], "Build Widget", "Create widget")
    assert res is not None
    assert res.status == "COMPLETED"


def test_organ_adapters_base_submodule_contract(tmp_path: Path) -> None:
    assert _to_json_safe(tmp_path / "a.py") == str(tmp_path / "a.py")
    spec = OrganRegistrationSpec(
        organ_id="dummy",
        display_name="Dummy Organ",
        version="1.0.0",
        capabilities=(OrganCapabilitySpec(capability_id="dummy.ping", description="Ping"),),
    )
    adapter = BaseOrganAdapter(tmp_path, spec)
    assert adapter.health_check()["organ_id"] == "dummy"


def test_high_blast_core_submodules_direct_contracts() -> None:
    assert ".py" in CODE_EXTENSIONS
    assert "founder" in AUTHORIZED_HUMAN_APPROVER_ROLES
    assert callable(create_approval_request)
    assert callable(generate_structured)
    assert SUPPORTED_MCP_PROTOCOL_VERSION
    assert callable(discover_tasks)
    assert INVOCATION_CONTRACT_VERSION == "1.0"
