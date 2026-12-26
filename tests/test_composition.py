"""Unit tests for UniForge Composition Layer."""

from __future__ import annotations

import pytest

from uniforge.composition import (
    build_composed_host_actions,
    verify_code_gate_with_univerify,
    wire_execution_verification_bridge,
)


def test_wire_and_build_composed_host_actions() -> None:
    handler = wire_execution_verification_bridge()
    assert callable(handler)
    actions = build_composed_host_actions()
    assert len(actions) == 13


def test_verify_code_gate_with_univerify_validates_inputs() -> None:
    bad_args: dict[str, object] = {"code_text": 123}
    with pytest.raises(TypeError):
        verify_code_gate_with_univerify(bad_args)

    summary = verify_code_gate_with_univerify(
        {"code_text": "def add(a: int, b: int) -> int:\n    return a + b\n", "filename": "math_ops.py"}
    )
    assert isinstance(summary, str)
    assert len(summary) > 0


def test_project_scoped_memory_bridge_fails_closed_without_registry() -> None:
    from uniforge.composition import _build_memory_handlers

    recall, store_fact, _, _ = _build_memory_handlers()
    with pytest.raises(PermissionError, match="explicitly configured ProjectRegistry"):
        recall({"query": "scope isolation", "project_scope": "project-a", "top_k": 5})
    with pytest.raises(PermissionError, match="explicitly configured ProjectRegistry"):
        store_fact({
            "subject": "A",
            "predicate": "RELATES_TO",
            "target_object": "B",
            "project_scope": "project-a",
        })


def test_project_scoped_memory_bridge_uses_registered_project_database(tmp_path) -> None:
    from unimemory.project_intelligence.registry import ProjectRegistry
    from uniforge.composition import _build_memory_handlers

    registry = ProjectRegistry(storage_root=tmp_path / ".uniforge")
    registry.register_project("project-a", tmp_path / "project-a")
    registry.register_project("project-b", tmp_path / "project-b")

    _, store_fact, _, _ = _build_memory_handlers(registry)
    result = store_fact({
        "subject": "ScopedSubject",
        "predicate": "RELATES_TO",
        "target_object": "ProjectAObject",
        "confidence": 0.9,
        "project_scope": "project-a",
    })
    assert result["subject"] == "ScopedSubject"

    project_a = registry.open_project_engine("project-a")
    project_b = registry.open_project_engine("project-b")
    try:
        assert project_a.semantic.get_local_neighborhood(["ScopedSubject"]) == [
            ("ScopedSubject", "ProjectAObject", 0.9)
        ]
        assert project_b.semantic.get_local_neighborhood(["ScopedSubject"]) == []
    finally:
        project_a.close()
        project_b.close()


def test_project_scoped_memory_bridge_rejects_empty_scope() -> None:
    from uniforge.composition import _build_memory_handlers

    recall, _, _, _ = _build_memory_handlers()
    with pytest.raises(ValueError, match="project_scope must be a non-empty"):
        recall({"query": "invalid scope", "project_scope": "   ", "top_k": 5})
