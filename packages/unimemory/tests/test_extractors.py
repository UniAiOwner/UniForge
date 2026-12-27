"""Dedicated unit tests for `unimemory.digital_twin.extractors`."""

from __future__ import annotations

from pathlib import Path

from unimemory.digital_twin.extractors import (
    ReadOnlySqliteRuntimeProvider,
    apply_weights_and_hub_pruning,
    extract_file_structure,
)
from unimemory.digital_twin.models import EntityType, FreshnessState, RelationType, TwinEntity, TwinRelation


def test_extract_file_structure_and_hub_pruning(tmp_path: Path) -> None:
    py_file = tmp_path / "svc.py"
    py_file.write_text(
        "from typing import Protocol\n"
        "class Port(Protocol):\n    def run(self) -> None: ...\n"
        "def helper() -> int:\n    return 1\n",
        encoding="utf-8",
    )
    ents, rels = extract_file_structure("svc.py", py_file, FreshnessState.CURRENT_RECONCILED, "proj:demo")
    eids = {e.entity_id: e for e in ents}
    assert "iface:svc.py:Port" in eids
    assert eids["iface:svc.py:Port"].entity_type == EntityType.Interface
    assert "sym:svc.py:helper" in eids

    # Build hub node with > 64 incoming edges and verify is_hub=True after pruning
    entities = {"hub": TwinEntity(entity_id="hub", entity_type=EntityType.Module, name="hub")}
    relations = []
    for i in range(70):
        fid = f"file:m{i}.py"
        entities[fid] = TwinEntity(entity_id=fid, entity_type=EntityType.File, name=f"m{i}.py")
        relations.append(
            TwinRelation(
                source_id=fid,
                target_id="hub",
                relation_type=RelationType.DEPENDS_ON,
                freshness=FreshnessState.CURRENT_RECONCILED,
            )
        )
    updated, weighted = apply_weights_and_hub_pruning(entities, relations)
    assert updated["hub"].is_hub is True
    assert updated["hub"].in_degree == 70
    assert all(r.effective_weight > 0.0 for r in weighted)

    rt_ents, rt_rels = ReadOnlySqliteRuntimeProvider().collect(tmp_path)
    assert rt_ents == [] and rt_rels == []
