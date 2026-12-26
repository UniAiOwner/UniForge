from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest

from unimemory.graph_intelligence.contracts import ScopeKind
from unimemory.graph_intelligence.projection.builder import GraphProjectionBuilder
from unimemory.project_intelligence.global_intelligence import GlobalGovernanceError
from unimemory.project_intelligence.registry import ProjectRegistry


def _authorize_sharing_with_test_credential(
    layer, project_id: str, governance_db: Path, request_id: str
) -> None:
    scope = layer.project_sharing_scope(project_id, decision="AUTHORIZE")
    _insert_verified_approval(
        governance_db, layer, request_id=request_id, scope=scope,
        operation_type="GLOBAL_PROJECT_SHARING_AUTHORIZE",
    )
    layer.authorize_project_sharing(
        project_id=project_id,
        governance_db_path=governance_db,
        approval_request_id=request_id,
    )


def _approve_contribution_with_test_credential(
    layer, contribution_id: str, governance_db: Path, request_id: str
) -> None:
    scope = layer.contribution_approval_scope(contribution_id)
    _insert_verified_approval(
        governance_db, layer, request_id=request_id, scope=scope,
        operation_type="GLOBAL_CONTRIBUTION_APPROVAL",
    )
    layer.approve_and_aggregate(
        contribution_id=contribution_id,
        governance_db_path=governance_db,
        approval_request_id=request_id,
    )


def _approved_registry(tmp_path: Path, contributor_count: int = 3) -> ProjectRegistry:
    registry = ProjectRegistry(tmp_path / "storage")
    layer = registry.get_global_intelligence(min_contributors=3)
    governance_db = tmp_path / "unigov-state.db"
    _create_governance_db(governance_db)
    for index in range(contributor_count):
        project_id = f"project-{index}"
        registry.register_project(project_id, tmp_path / f"root-{index}")
        _authorize_sharing_with_test_credential(
            layer, project_id, governance_db, f"consent-{index}"
        )
        contribution = layer.submit_candidate(
            project_id=project_id,
            category="ARCHITECTURAL_PATTERN",
            title="Layered service boundary",
            description=(
                "A layered service boundary separates responsibilities and "
                "keeps cross-component dependencies explicit."
            ),
            pattern_key="safe-pattern-001",
        )
        _approve_contribution_with_test_credential(
            layer, contribution.contribution_id, governance_db, f"contribution-{index}"
        )
    return registry


def _create_governance_db(path: Path) -> None:
    with sqlite3.connect(path) as conn:
        conn.executescript(
            """
            CREATE TABLE governance_human_approvals (
                approval_request_id TEXT PRIMARY KEY, operation_id TEXT NOT NULL,
                operation_type TEXT NOT NULL, scope_hash TEXT NOT NULL, scope_json TEXT NOT NULL,
                human_status TEXT NOT NULL, approver_id TEXT, approver_role TEXT,
                credential_id TEXT, key_id TEXT, authentication_method TEXT,
                credential_sha256 TEXT, expires_at TEXT, revoked_at TEXT
            );
            CREATE TABLE governance_consumed_nonces (
                nonce TEXT PRIMARY KEY, credential_id TEXT UNIQUE, approval_request_id TEXT
            );
            CREATE TABLE governance_revoked_keys (
                key_id TEXT PRIMARY KEY, principal_id TEXT, reason TEXT, revoked_at TEXT
            );
            """
        )


def _insert_verified_approval(path: Path, layer, *, request_id: str, scope: dict[str, str], operation_type: str) -> None:
    import hashlib
    import json
    from datetime import UTC, datetime, timedelta

    operation_id = layer.aggregate_approval_operation_id(scope, operation_type=operation_type)
    canonical = json.dumps(scope, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    scope_hash = hashlib.sha256(f"{operation_id}|{canonical}".encode()).hexdigest()
    credential_id = f"cred-{request_id}"
    with sqlite3.connect(path) as conn:
        conn.execute(
            """INSERT INTO governance_human_approvals (
                approval_request_id, operation_id, operation_type, scope_hash, scope_json,
                human_status, approver_id, approver_role, credential_id, key_id,
                authentication_method, credential_sha256, expires_at, revoked_at
            ) VALUES (?, ?, ?, ?, ?, 'HUMAN_APPROVED', 'test-founder', 'founder', ?, 'test-key',
                      'ed25519_tty_pkcs8', ?, ?, NULL)""",
            (
                request_id, operation_id, operation_type, scope_hash, canonical,
                credential_id, "a" * 64, (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
            ),
        )
        conn.execute(
            "INSERT INTO governance_consumed_nonces (nonce, credential_id, approval_request_id) VALUES (?, ?, ?)",
            (f"nonce-{request_id}", credential_id, request_id),
        )


def _issue_approval(registry: ProjectRegistry, tmp_path: Path, aggregate_id: str = "architecture-patterns") -> tuple[str, Path]:
    layer = registry.get_global_intelligence(min_contributors=3)
    revision = layer.get_aggregate_source_revision()
    scope = layer.aggregate_approval_scope(aggregate_id, revision)
    governance_db = tmp_path / "unigov-state.db"
    if not governance_db.exists():
        _create_governance_db(governance_db)
    request_id = f"apr-{aggregate_id}-{revision[:8]}"
    _insert_verified_approval(
        governance_db, layer, request_id=request_id, scope=scope,
        operation_type="GLOBAL_AGGREGATE_PROJECTION",
    )
    approval_reference = layer.approve_aggregate_projection(
        aggregate_id=aggregate_id,
        expected_source_revision=revision,
        governance_db_path=governance_db,
        approval_request_id=request_id,
    )
    return approval_reference, governance_db


def _issue_revocation(registry: ProjectRegistry, approval_reference: str, governance_db: Path) -> str:
    layer = registry.get_global_intelligence(min_contributors=3)
    with layer._connect() as conn:
        row = conn.execute(
            "SELECT aggregate_id, source_revision FROM global_aggregate_approvals WHERE approval_reference = ?",
            (approval_reference,),
        ).fetchone()
    scope = layer.aggregate_approval_scope(
        str(row["aggregate_id"]), str(row["source_revision"]),
        decision="REVOKE", approval_reference=approval_reference,
    )
    request_id = f"revoke-{approval_reference}"
    _insert_verified_approval(
        governance_db, layer, request_id=request_id, scope=scope,
        operation_type="GLOBAL_AGGREGATE_PROJECTION_REVOKE",
    )
    return request_id


def test_aggregate_approval_requires_human_actor_and_current_revision(tmp_path: Path) -> None:
    writer = _approved_registry(tmp_path)
    layer = writer.get_global_intelligence(min_contributors=3)
    revision = layer.get_aggregate_source_revision()
    governance_db = tmp_path / "unigov-state.db"
    if not governance_db.exists():
        _create_governance_db(governance_db)

    with pytest.raises(TypeError):
        layer.approve_aggregate_projection(
            aggregate_id="architecture-patterns",
            expected_source_revision=revision,
            actor_id="founder-1",
            actor_type="founder",
        )

    stale_scope = layer.aggregate_approval_scope("architecture-patterns", "stale-revision")
    _insert_verified_approval(
        governance_db, layer, request_id="apr-stale", scope=stale_scope,
        operation_type="GLOBAL_AGGREGATE_PROJECTION",
    )
    with pytest.raises(GlobalGovernanceError, match="source revision changed"):
        layer.approve_aggregate_projection(
            aggregate_id="architecture-patterns",
            expected_source_revision="stale-revision",
            governance_db_path=governance_db,
            approval_request_id="apr-stale",
        )


def test_aggregate_projection_requires_authoritative_approval_and_honors_revocation(tmp_path: Path) -> None:
    writer = _approved_registry(tmp_path)
    reader = ProjectRegistry(writer.storage_root, read_only=True)
    layer = reader.get_global_intelligence(min_contributors=3)
    governance_db = tmp_path / "unigov-state.db"
    if not governance_db.exists():
        _create_governance_db(governance_db)

    with pytest.raises(GlobalGovernanceError, match="missing, revoked, stale"):
        GraphProjectionBuilder.build_approved_aggregate(
            layer,
            reader,
            aggregate_id="architecture-patterns",
            approval_reference="gapp-not-issued",
            governance_db_path=governance_db,
        )

    approval_reference, governance_db = _issue_approval(writer, tmp_path)
    writer.get_global_intelligence(min_contributors=3).revoke_aggregate_projection_approval(
        approval_reference=approval_reference,
        governance_db_path=governance_db,
        revocation_request_id=_issue_revocation(writer, approval_reference, governance_db),
    )
    with pytest.raises(GlobalGovernanceError, match="missing, revoked, stale"):
        GraphProjectionBuilder.build_approved_aggregate(
            layer,
            reader,
            aggregate_id="architecture-patterns",
            approval_reference=approval_reference,
            governance_db_path=governance_db,
        )


def test_approved_aggregate_projection_is_scoped_deterministic_and_private(tmp_path: Path) -> None:
    writer = _approved_registry(tmp_path)
    approval_reference, governance_db = _issue_approval(writer, tmp_path)
    reader = ProjectRegistry(writer.storage_root, read_only=True)
    layer = reader.get_global_intelligence(min_contributors=3)

    before = sqlite3.connect(f"{reader.global_db_path.as_uri()}?mode=ro", uri=True)
    before_count = before.execute("SELECT count(*) FROM global_intelligence_contributions").fetchone()[0]
    before.close()

    first = GraphProjectionBuilder.build_approved_aggregate(
        layer,
        reader,
        aggregate_id="architecture-patterns",
        approval_reference=approval_reference,
        governance_db_path=governance_db,
    )
    second = GraphProjectionBuilder.build_approved_aggregate(
        layer,
        reader,
        aggregate_id="architecture-patterns",
        approval_reference=approval_reference,
        governance_db_path=governance_db,
    )

    after = sqlite3.connect(f"{reader.global_db_path.as_uri()}?mode=ro", uri=True)
    after_count = after.execute("SELECT count(*) FROM global_intelligence_contributions").fetchone()[0]
    after.close()

    assert first.manifest.scope.kind == ScopeKind.APPROVED_AGGREGATE
    assert first.manifest.scope.aggregate_id == "architecture-patterns"
    assert first.manifest.scope.approval_reference == approval_reference
    assert len(first.nodes) == 1
    assert first.nodes[0].attributes["contributor_count"] == 3
    assert first.manifest.snapshot_id == second.manifest.snapshot_id
    assert first.manifest.content_digest == second.manifest.content_digest
    assert before_count == after_count == 3
    serialized = first.model_dump_json()
    assert "project-0" not in serialized
    assert "project-1" not in serialized
    assert "project-2" not in serialized


def test_aggregate_approval_is_invalidated_by_consent_or_source_revision_change(tmp_path: Path) -> None:
    writer = _approved_registry(tmp_path)
    approval_reference, governance_db = _issue_approval(writer, tmp_path)
    writer.register_project("project-extra", tmp_path / "root-extra")
    _authorize_sharing_with_test_credential(
        writer.get_global_intelligence(min_contributors=3),
        "project-extra",
        governance_db,
        "consent-project-extra",
    )

    reader = ProjectRegistry(writer.storage_root, read_only=True)
    layer = reader.get_global_intelligence(min_contributors=3)
    with pytest.raises(GlobalGovernanceError, match="missing, revoked, stale"):
        GraphProjectionBuilder.build_approved_aggregate(
            layer,
            reader,
            aggregate_id="architecture-patterns",
            approval_reference=approval_reference,
            governance_db_path=governance_db,
        )


def test_aggregate_projection_rejects_revoked_consent_even_if_pattern_row_is_stale(tmp_path: Path) -> None:
    writer = _approved_registry(tmp_path)
    approval_reference, governance_db = _issue_approval(writer, tmp_path)
    with sqlite3.connect(writer.global_db_path) as conn:
        conn.execute(
            "UPDATE global_sharing_policies SET authorized = 0, withdrawn_at = ? WHERE project_id = ?",
            ("2026-12-19T00:00:00Z", "project-0"),
        )
        conn.commit()

    reader = ProjectRegistry(writer.storage_root, read_only=True)
    layer = reader.get_global_intelligence(min_contributors=3)
    with pytest.raises(GlobalGovernanceError, match="live consent/contributor threshold"):
        GraphProjectionBuilder.build_approved_aggregate(
            layer,
            reader,
            aggregate_id="architecture-patterns",
            approval_reference=approval_reference,
            governance_db_path=governance_db,
        )


def test_aggregate_projection_rejects_writable_sources_and_scope_mismatch(tmp_path: Path) -> None:
    writer = _approved_registry(tmp_path)
    writable_layer = writer.get_global_intelligence(min_contributors=3)
    readonly_registry = ProjectRegistry(writer.storage_root, read_only=True)

    with pytest.raises(ValueError, match="read-only GlobalIntelligenceLayer"):
        GraphProjectionBuilder.build_approved_aggregate(
            writable_layer,
            readonly_registry,
            aggregate_id="architecture-patterns",
            approval_reference="gapp-not-issued",
            governance_db_path=tmp_path / "unigov-state.db",
        )

    readonly_layer = readonly_registry.get_global_intelligence(min_contributors=3)
    with pytest.raises(ValueError, match="must share the same global database"):
        GraphProjectionBuilder.build_approved_aggregate(
            readonly_layer,
            ProjectRegistry(tmp_path / "other-storage", read_only=True),
            aggregate_id="architecture-patterns",
            approval_reference="gapp-not-issued",
            governance_db_path=tmp_path / "unigov-state.db",
        )


def test_aggregate_approval_event_history_is_append_only(tmp_path: Path) -> None:
    writer = _approved_registry(tmp_path)
    approval_reference, governance_db = _issue_approval(writer, tmp_path)
    writer.get_global_intelligence(min_contributors=3).revoke_aggregate_projection_approval(
        approval_reference=approval_reference,
        governance_db_path=governance_db,
        revocation_request_id=_issue_revocation(writer, approval_reference, governance_db),
    )

    with sqlite3.connect(writer.global_db_path) as conn:
        events = conn.execute(
            "SELECT event_type FROM global_aggregate_approval_events WHERE approval_reference = ? ORDER BY created_at",
            (approval_reference,),
        ).fetchall()
        assert [row[0] for row in events] == ["APPROVED", "REVOKED"]
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute(
                "DELETE FROM global_aggregate_approval_events WHERE approval_reference = ?",
                (approval_reference,),
            )



def test_global_pattern_query_fails_closed_when_source_key_is_revoked(tmp_path: Path) -> None:
    writer = _approved_registry(tmp_path)
    governance_db = tmp_path / "unigov-state.db"
    layer = writer.get_global_intelligence(min_contributors=3)

    assert layer.query_global_patterns(governance_db_path=governance_db)

    with sqlite3.connect(governance_db) as conn:
        conn.execute(
            "INSERT INTO governance_revoked_keys (key_id, principal_id, reason, revoked_at) VALUES (?, ?, ?, ?)",
            ("test-key", "test-founder", "test revocation", datetime.now(UTC).isoformat()),
        )
        conn.commit()

    assert layer.query_global_patterns(governance_db_path=governance_db) == []


def test_legacy_actor_label_sharing_policy_is_disabled_on_migration(tmp_path: Path) -> None:
    registry = ProjectRegistry(tmp_path / "storage")
    layer = registry.get_global_intelligence(min_contributors=3)
    now = datetime.now(UTC).isoformat()
    legacy_digest = layer._contributor_digest("legacy-project")
    with layer._connect() as conn:
        conn.execute(
            """
            INSERT INTO global_sharing_policies (
                project_id, authorized, authorized_by, authorized_at,
                withdrawn_at, retention_policy, contributor_digest
            ) VALUES ('legacy-project', 1, 'legacy-founder', ?, '', 'REVOKE_UNPUBLISHED_AND_DECREMENT', ?)
            """,
            (now, legacy_digest),
        )
        conn.execute(
            """
            INSERT INTO global_intelligence_contributions (
                contribution_id, contributor_digest, pattern_key, category, title, description,
                lifecycle_status, sanitization_passed, rejection_reasons_json, approved_by,
                approved_at, audit_provenance_json, created_at, updated_at
            ) VALUES (
                'legacy-contribution', ?, 'legacy-pattern', 'ARCHITECTURAL_PATTERN',
                'Legacy pattern', 'Legacy actor-label pattern', 'INDEXED', 1, '[]',
                'legacy-founder', ?, '{}', ?, ?
            )
            """,
            (legacy_digest, now, now, now),
        )
        conn.execute(
            """
            INSERT INTO global_architectural_patterns (
                pattern_key, category, title, description, contributor_count,
                min_required_contributors, aggregation_revision, status, updated_at
            ) VALUES (
                'legacy-pattern', 'ARCHITECTURAL_PATTERN', 'Legacy pattern',
                'Legacy actor-label pattern', 3, 3, 1, 'INDEXED', ?
            )
            """,
            (now,),
        )
        conn.commit()

    migrated = registry.get_global_intelligence(min_contributors=3)
    policy = migrated.get_sharing_policy("legacy-project")
    with migrated._connect() as conn:
        contribution = conn.execute(
            "SELECT lifecycle_status FROM global_intelligence_contributions WHERE contribution_id = 'legacy-contribution'"
        ).fetchone()
        pattern = conn.execute(
            "SELECT status, contributor_count FROM global_architectural_patterns WHERE pattern_key = 'legacy-pattern'"
        ).fetchone()
    assert policy.authorized is False
    assert policy.governance_provenance_present is False
    assert policy.withdrawn_at == "LEGACY_UNVERIFIED"
    assert contribution["lifecycle_status"] == "WITHDRAWN"
    assert pattern["status"] == "WITHDRAWN"
    assert pattern["contributor_count"] == 0
