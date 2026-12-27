"""Deterministic structural extractors and weighted hub-pruned graph computation."""

from __future__ import annotations

import ast
import math
import sqlite3
import tomllib
from pathlib import Path
from typing import Any, Dict, List, Protocol, Tuple, runtime_checkable

from unimemory.digital_twin.models import (
    EntityType,
    FreshnessState,
    RelationType,
    TwinEntity,
    TwinRelation,
    base_relation_weight,
    freshness_multiplier,
)


@runtime_checkable
class RuntimeStateProvider(Protocol):
    """Injected read-only provider for volatile runtime state (zero `unigov` imports)."""

    def collect(self, root_path: Path) -> Tuple[List[TwinEntity], List[TwinRelation]]: ...


class ReadOnlySqliteRuntimeProvider:
    """Default read-only `.unigov/state.db` provider using URI `mode=ro` + `query_only=ON`."""

    def collect(self, root_path: Path) -> Tuple[List[TwinEntity], List[TwinRelation]]:
        db_file = root_path / ".unigov" / "state.db"
        if not db_file.is_file():
            return [], []
        entities: List[TwinEntity] = []
        relations: List[TwinRelation] = []
        try:
            conn = sqlite3.connect(f"{db_file.resolve().as_uri()}?mode=ro", uri=True, timeout=2.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA query_only = ON;")
            conn.execute("PRAGMA busy_timeout = 2000;")
            rows = conn.execute(
                "SELECT task_id, title, status FROM tasks ORDER BY task_id LIMIT 64"
            ).fetchall()
            conn.close()
            for r in rows:
                eid = f"task:{r['task_id']}"
                entities.append(
                    TwinEntity(
                        entity_id=eid,
                        entity_type=EntityType.Task,
                        name=str(r["title"]),
                        freshness=FreshnessState.CURRENT_PARTIAL,
                        metadata={"status": str(r["status"]), "volatile_runtime_state": True},
                    )
                )
        except sqlite3.Error:
            return [], []
        return entities, relations


def extract_file_structure(
    rel_posix: str,
    path: Path,
    freshness: FreshnessState,
    project_entity_id: str,
) -> Tuple[List[TwinEntity], List[TwinRelation]]:
    """Extract Symbol, Interface, Package, BuildTarget, Requirement/Decision entities for one file."""
    entities: List[TwinEntity] = []
    relations: List[TwinRelation] = []
    file_eid = f"file:{rel_posix}"

    if rel_posix.endswith(".py"):
        try:
            source = path.read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(source, filename=rel_posix)
        except (OSError, SyntaxError):
            return entities, relations

        for node in tree.body:
            if isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
                is_proto = any(
                    (isinstance(b, ast.Name) and b.id == "Protocol")
                    or (isinstance(b, ast.Attribute) and b.attr == "Protocol")
                    for b in node.bases
                )
                sym_id = f"iface:{rel_posix}:{node.name}" if is_proto else f"sym:{rel_posix}:{node.name}"
                entities.append(
                    TwinEntity(
                        entity_id=sym_id,
                        entity_type=EntityType.Interface if is_proto else EntityType.Symbol,
                        name=node.name,
                        path=rel_posix,
                        freshness=freshness,
                        is_derived=True,
                        derived_from=rel_posix,
                    )
                )
                relations.append(
                    TwinRelation(
                        source_id=file_eid,
                        target_id=sym_id,
                        relation_type=RelationType.IMPLEMENTS,
                        freshness=freshness,
                    )
                )
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
                sym_id = f"sym:{rel_posix}:{node.name}"
                entities.append(
                    TwinEntity(
                        entity_id=sym_id,
                        entity_type=EntityType.Symbol,
                        name=node.name,
                        path=rel_posix,
                        freshness=freshness,
                        is_derived=True,
                        derived_from=rel_posix,
                    )
                )
                relations.append(
                    TwinRelation(
                        source_id=file_eid,
                        target_id=sym_id,
                        relation_type=RelationType.IMPLEMENTS,
                        freshness=freshness,
                    )
                )
            elif isinstance(node, ast.ImportFrom) and node.module:
                mod_top = node.module.split(".", 1)[0]
                mod_eid = f"mod:{mod_top}"
                entities.append(
                    TwinEntity(
                        entity_id=mod_eid,
                        entity_type=EntityType.Module,
                        name=mod_top,
                        freshness=freshness,
                        is_derived=True,
                        derived_from=rel_posix,
                    )
                )
                relations.append(
                    TwinRelation(
                        source_id=file_eid,
                        target_id=mod_eid,
                        relation_type=RelationType.DEPENDS_ON,
                        freshness=freshness,
                    )
                )
    elif path.name == "pyproject.toml":
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8", errors="replace"))
        except (OSError, tomllib.TOMLDecodeError):
            return entities, relations
        proj = data.get("project", {})
        pkg_name = str(proj.get("name") or path.parent.name)
        pkg_eid = f"pkg:{pkg_name}"
        entities.append(
            TwinEntity(
                entity_id=pkg_eid,
                entity_type=EntityType.Package,
                name=pkg_name,
                path=rel_posix,
                freshness=freshness,
                is_derived=True,
                derived_from=rel_posix,
            )
        )
        relations.append(
            TwinRelation(
                source_id=pkg_eid,
                target_id=project_entity_id,
                relation_type=RelationType.SUPPORTS,
                freshness=freshness,
            )
        )
        for dep in proj.get("dependencies", [])[:20]:
            dep_name = str(dep).split(">=")[0].split("==")[0].split("[")[0].strip()
            if not dep_name:
                continue
            dep_eid = f"dep:{dep_name}"
            entities.append(
                TwinEntity(
                    entity_id=dep_eid,
                    entity_type=EntityType.Dependency,
                    name=dep_name,
                    freshness=freshness,
                    is_derived=True,
                    derived_from=rel_posix,
                )
            )
            relations.append(
                TwinRelation(
                    source_id=pkg_eid,
                    target_id=dep_eid,
                    relation_type=RelationType.DEPENDS_ON,
                    freshness=freshness,
                )
            )
    elif rel_posix.endswith(".md") and ("adr" in rel_posix.lower() or "spec" in rel_posix.lower() or "plan" in rel_posix.lower()):
        etype = EntityType.Decision if "adr" in rel_posix.lower() else EntityType.Requirement
        doc_eid = f"{'dec' if etype == EntityType.Decision else 'req'}:{rel_posix}"
        entities.append(
            TwinEntity(
                entity_id=doc_eid,
                entity_type=etype,
                name=path.stem,
                path=rel_posix,
                freshness=freshness,
                is_derived=True,
                derived_from=rel_posix,
            )
        )
        relations.append(
            TwinRelation(
                source_id=doc_eid,
                target_id=file_eid,
                relation_type=RelationType.JUSTIFIES,
                freshness=freshness,
            )
        )

    return entities, relations


def apply_weights_and_hub_pruning(
    entities: Dict[str, TwinEntity],
    relations: List[TwinRelation],
) -> Tuple[Dict[str, TwinEntity], List[TwinRelation]]:
    """Compute active degrees, effective edge weights, salience, and hub flags after deleting dead nodes."""
    active_ids = {eid for eid, ent in entities.items() if not ent.deleted}
    in_deg: Dict[str, int] = {eid: 0 for eid in active_ids}
    out_deg: Dict[str, int] = {eid: 0 for eid in active_ids}

    active_rels: List[TwinRelation] = []
    for rel in relations:
        if rel.source_id not in active_ids or rel.target_id not in active_ids:
            continue
        out_deg[rel.source_id] = out_deg.get(rel.source_id, 0) + 1
        in_deg[rel.target_id] = in_deg.get(rel.target_id, 0) + 1
        active_rels.append(rel)

    hub_threshold = max(64, int(0.05 * max(1, len(active_ids))))

    updated_entities: Dict[str, TwinEntity] = {}
    for eid, ent in entities.items():
        if ent.deleted:
            updated_entities[eid] = ent.model_copy(
                update={"in_degree": 0, "out_degree": 0, "is_hub": False, "salience": 0.0}
            )
            continue
        ind = in_deg.get(eid, 0)
        outd = out_deg.get(eid, 0)
        is_hub = ind > hub_threshold or outd > hub_threshold
        salience = round(1.0 / math.sqrt(max(1, ind + outd)), 6) if not is_hub else 0.05
        updated_entities[eid] = ent.model_copy(
            update={
                "in_degree": ind,
                "out_degree": outd,
                "is_hub": is_hub,
                "salience": salience,
            }
        )

    weighted_rels: List[TwinRelation] = []
    for rel in active_rels:
        w_base = base_relation_weight(rel.relation_type)
        phi = freshness_multiplier(rel.freshness)
        deg_in_v = max(1, in_deg.get(rel.target_id, 1))
        w_eff = round(w_base * phi / math.sqrt(deg_in_v), 6)
        weighted_rels.append(
            rel.model_copy(update={"weight": w_base, "effective_weight": w_eff})
        )

    return updated_entities, weighted_rels
