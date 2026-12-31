"""Tests for Kotlin security rules, unwired permissions, and @Entity blast-radius analysis."""

from __future__ import annotations

from pathlib import Path

from unireview.ast_auditors import detect_unwired_permissions, inspect_kotlin_source
from unireview.diff_blast import compute_blast_radius
from unireview.engine import UniReviewEngine


def test_kotlin_security_failopen_actor_and_intent_rules(tmp_path: Path) -> None:
    screen_code = """
package com.example.billing

import androidx.compose.runtime.Composable
import androidx.compose.ui.tooling.preview.Preview

@Composable
fun BillingScreen(
    canDelete: Boolean = true,
    actorId: String? = null,
) {
    val resolvedActor = actorId ?: "OWNER-01"
    onDeleteInvoice()
}

@Preview
@Composable
fun BillingScreenPreview(canEdit: Boolean = true) {
    val previewActor = "ADMIN-01"
    onVoidSale()
}
"""
    _ded, findings, _hints = inspect_kotlin_source(screen_code, "app/src/main/java/BillingScreen.kt")
    rule_ids = {f.rule_id for f in findings}
    assert "UR-SEC-FAILOPEN-001" in rule_ids
    assert "UR-SEC-ACTOR-001" in rule_ids
    assert "UR-SEC-INTENT-001" in rule_ids

    # Preview-only violations and test directories must be excluded
    preview_only = """
@Preview
@Composable
fun PreviewOnlyScreen(canEdit: Boolean = true) {
    val actor = "SYSTEM"
    OpenEditModal()
}
"""
    _d2, f2, _h2 = inspect_kotlin_source(preview_only, "app/src/main/java/BillingScreen.kt")
    assert not ({"UR-SEC-FAILOPEN-001", "UR-SEC-ACTOR-001", "UR-SEC-INTENT-001"} & {f.rule_id for f in f2})

    _d3, f3, _h3 = inspect_kotlin_source(screen_code, "app/src/test/java/BillingScreenTest.kt")
    assert not ({"UR-SEC-FAILOPEN-001", "UR-SEC-ACTOR-001", "UR-SEC-INTENT-001"} & {f.rule_id for f in f3})

    _d4, f4, _h4 = inspect_kotlin_source(screen_code, "app/src/androidTest/java/BillingUiTest.kt")
    assert not ({"UR-SEC-FAILOPEN-001", "UR-SEC-ACTOR-001", "UR-SEC-INTENT-001"} & {f.rule_id for f in f4})


def test_kotlin_intent_one_hop_usecase_guard(tmp_path: Path) -> None:
    screen_file = tmp_path / "app/src/main/java/InvoiceScreen.kt"
    usecase_file = tmp_path / "app/src/main/java/VoidInvoiceUseCase.kt"
    screen_file.parent.mkdir(parents=True, exist_ok=True)

    screen_file.write_text(
        """
package com.example.billing

class InvoiceScreen(private val voidInvoiceUseCase: VoidInvoiceUseCase) {
    fun onVoidAction(id: String) {
        voidInvoiceUseCase.execute(id)
    }
}
""",
        encoding="utf-8",
    )
    usecase_file.write_text(
        """
package com.example.billing

class VoidInvoiceUseCase {
    fun execute(id: String) {
        requirePermission("VOID_BILL")
    }
}
""",
        encoding="utf-8",
    )

    rep = UniReviewEngine().review_repo(tmp_path)
    screen_rep = next(r for r in rep.file_reports if r.file_path.endswith("InvoiceScreen.kt"))
    assert "UR-SEC-INTENT-001" not in {f.rule_id for f in screen_rep.findings}


def test_detect_unwired_permissions_and_dynamic_enum_iteration(tmp_path: Path) -> None:
    perm_file = tmp_path / "app/src/main/java/RolePermission.kt"
    usage_file = tmp_path / "app/src/main/java/AuthGuard.kt"
    perm_file.parent.mkdir(parents=True, exist_ok=True)

    perm_file.write_text(
        """
package com.example.auth

enum class RolePermission {
    VIEW_SALES,
    DEAD_PERMISSION,
}
""",
        encoding="utf-8",
    )
    usage_file.write_text(
        """
package com.example.auth

class AuthGuard {
    fun check(p: RolePermission) = p == RolePermission.VIEW_SALES
}
""",
        encoding="utf-8",
    )

    rep = UniReviewEngine().review_repo(tmp_path)
    perm_rep = next(r for r in rep.file_reports if r.file_path.endswith("RolePermission.kt"))
    unwired = [f for f in perm_rep.findings if f.rule_id == "UR-WIRE-PERM-001"]
    assert len(unwired) == 1
    assert "DEAD_PERMISSION" in unwired[0].message

    # Using .entries / .values() / enumValues treats all entries as wired
    usage_file.write_text(
        """
package com.example.auth

class AuthGuard {
    fun all() = RolePermission.entries
}
""",
        encoding="utf-8",
    )
    assert detect_unwired_permissions([perm_file, usage_file], tmp_path) == []


def test_kotlin_entity_blast_radius_avoids_unrelated_false_positives(tmp_path: Path) -> None:
    entity = tmp_path / "app/src/main/java/InvoiceEntity.kt"
    mapper = tmp_path / "app/src/main/java/InvoiceMapper.kt"
    sync = tmp_path / "app/src/main/java/CloudSyncWorker.kt"
    unrelated_dao = tmp_path / "app/src/main/java/CustomerDao.kt"
    entity.parent.mkdir(parents=True, exist_ok=True)

    entity.write_text(
        """
package com.example.db

@Entity(tableName = "invoices")
data class InvoiceEntity(val id: String)
""",
        encoding="utf-8",
    )
    mapper.write_text(
        """
package com.example.mapper
import com.example.db.InvoiceEntity

class InvoiceMapper { fun map(e: InvoiceEntity) = e.id }
""",
        encoding="utf-8",
    )
    sync.write_text(
        """
package com.example.sync
class CloudSyncWorker { fun sync(row: InvoiceEntity) = row.id }
""",
        encoding="utf-8",
    )
    unrelated_dao.write_text(
        """
package com.example.db
interface CustomerDao { fun listAll(): List<String> }
""",
        encoding="utf-8",
    )

    blast = compute_blast_radius(tmp_path, changed_files=["app/src/main/java/InvoiceEntity.kt"])
    assert "InvoiceEntity" in blast.modified_symbols
    assert "app/src/main/java/InvoiceMapper.kt" in blast.affected_dependents
    assert "app/src/main/java/CloudSyncWorker.kt" in blast.affected_dependents
    assert "app/src/main/java/CustomerDao.kt" not in blast.affected_dependents
