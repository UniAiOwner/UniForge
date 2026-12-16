"""Firebase & Firestore Parity Auditor for UniForge."""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

_RULE_MATCH_RE = re.compile(r"\bmatch\s+/([A-Za-z0-9_.\-{}/]+)")
_CODE_COLLECTION_RE = re.compile(r'\.collection\s*\(\s*"([A-Za-z0-9_\-]+)"\s*\)')
_SKIP_DIRS = {".git", "build", ".gradle", "node_modules", "__pycache__", ".venv", "dist", ".next"}


class FirebaseAuditFinding(BaseModel):
    rule_id: str
    severity: str  # CRITICAL | HIGH | MEDIUM | LOW
    file_path: str
    line: int = 0
    message: str
    remediation_hint: str = ""


class FirebaseAuditReport(BaseModel):
    repo_root: str
    project_ids: list[str] = Field(default_factory=list)
    rules_collections: list[str] = Field(default_factory=list)
    code_collections: list[str] = Field(default_factory=list)
    missing_rule_collections: list[str] = Field(default_factory=list)
    indexes_valid: bool = True
    index_count: int = 0
    live_checks: dict[str, Any] = Field(default_factory=dict)
    findings: list[FirebaseAuditFinding] = Field(default_factory=list)
    passed: bool = True


def _extract_rules_collections(rules_text: str) -> set[str]:
    collections: set[str] = set()
    for match in _RULE_MATCH_RE.finditer(rules_text):
        path = match.group(1)
        for seg in path.split("/"):
            if seg and not seg.startswith("{") and seg not in {"databases", "documents", "$(database)"}:
                collections.add(seg)
    return collections


def _iter_source_files(root: Path) -> list[Path]:
    exts = {".kt", ".kts", ".ts", ".tsx", ".js", ".jsx"}
    files: list[Path] = []
    for path in root.rglob("*"):
        if any(part in _SKIP_DIRS for part in path.parts):
            continue
        if path.is_file() and path.suffix.lower() in exts:
            files.append(path)
    return sorted(files)


def _load_firebase_cli_token() -> str | None:
    """Read cached OAuth access token from firebase-tools config if present."""
    cfg = Path(os.path.expanduser("~/.config/configstore/firebase-tools.json"))
    if cfg.is_file():
        try:
            data = json.loads(cfg.read_text(encoding="utf-8"))
            tok = (data.get("tokens") or {}).get("access_token")
            if tok:
                return str(tok)
        except (OSError, json.JSONDecodeError) as exc:
            logger.debug("Failed to read firebase-tools config token: %s", exc)
    return _load_gcloud_token()


def _load_gcloud_token() -> str | None:
    """Fallback to gcloud CLI access token when firebase-tools token is missing or expired."""
    try:
        proc = subprocess.run(["gcloud", "auth", "print-access-token"], capture_output=True, text=True, timeout=10, check=False)
        tok = proc.stdout.strip()
        return tok if proc.returncode == 0 and tok else None
    except (OSError, subprocess.SubprocessError):
        return None


def _firestore_get_json(url: str, token: str) -> dict[str, Any] | None:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _audit_live_store_readiness(
    project_id: str,
    store_id: str,
    findings: list[FirebaseAuditFinding],
) -> dict[str, Any]:
    """Verify live Firestore store has ownerUid or ACTIVE members when rules require it."""
    token = _load_firebase_cli_token()
    if not token:
        return {"status": "SKIPPED_NO_TOKEN", "project_id": project_id, "store_id": store_id}

    base = f"https://firestore.googleapis.com/v1/projects/{project_id}/databases/(default)/documents"
    try:
        try:
            store_doc = _firestore_get_json(f"{base}/stores/{store_id}", token) or {}
        except urllib.error.HTTPError as exc:
            if exc.code == 401 and (fresh_tok := _load_gcloud_token()):
                token = fresh_tok
                store_doc = _firestore_get_json(f"{base}/stores/{store_id}", token) or {}
            else:
                raise
        fields = store_doc.get("fields") or {}
        owner_uid = (fields.get("ownerUid") or {}).get("stringValue", "")

        members_resp = _firestore_get_json(f"{base}/stores/{store_id}/members?pageSize=20", token) or {}
        active_members = [
            d["name"].split("/")[-1]
            for d in members_resp.get("documents", [])
            if ((d.get("fields") or {}).get("status") or {}).get("stringValue") == "ACTIVE"
        ]

        if not owner_uid and not active_members:
            findings.append(
                FirebaseAuditFinding(
                    rule_id="FB-LIVE-001",
                    severity="CRITICAL",
                    file_path="firestore.rules",
                    message=(
                        f"Live Firestore stores/{store_id} has no ownerUid and 0 ACTIVE members; "
                        "app syncs will fail with PERMISSION_DENIED and trip Circuit Breaker."
                    ),
                    remediation_hint=f"Set ownerUid on stores/{store_id} and add ACTIVE owner doc in stores/{store_id}/members.",
                )
            )
        return {
            "status": "CHECKED",
            "project_id": project_id,
            "store_id": store_id,
            "has_owner_uid": bool(owner_uid),
            "active_members_count": len(active_members),
        }
    except urllib.error.HTTPError as exc:
        return {"status": f"HTTP_{exc.code}", "project_id": project_id, "store_id": store_id}
    except (urllib.error.URLError, OSError, json.JSONDecodeError, TimeoutError) as exc:
        return {"status": "SKIPPED_ERROR", "error": str(exc), "project_id": project_id, "store_id": store_id}


def audit_firebase_project(
    repo_root: Path,
    check_live: bool = False,
    store_id: str = "UNIRETAIL-01",
) -> FirebaseAuditReport:
    """Audit Firestore rules, indexes, project config, and source code collection parity."""
    root = repo_root.resolve()
    findings: list[FirebaseAuditFinding] = []
    project_ids: list[str] = []

    for gs_candidate in (root / "app" / "google-services.json", root / "google-services.json"):
        if gs_candidate.is_file():
            try:
                gs_data = json.loads(gs_candidate.read_text(encoding="utf-8"))
                pid = gs_data.get("project_info", {}).get("project_id")
                if isinstance(pid, str) and pid and pid not in project_ids:
                    project_ids.append(pid)
            except (OSError, json.JSONDecodeError) as exc:
                findings.append(
                    FirebaseAuditFinding(
                        rule_id="FB-CFG-001",
                        severity="HIGH",
                        file_path=str(gs_candidate.relative_to(root)),
                        message=f"Invalid google-services.json: {exc}",
                        remediation_hint="Fix malformed JSON in google-services.json.",
                    )
                )

    firebaserc = root / ".firebaserc"
    if firebaserc.is_file():
        try:
            rc_data = json.loads(firebaserc.read_text(encoding="utf-8"))
            for pid in (rc_data.get("projects") or {}).values():
                if isinstance(pid, str) and pid and pid not in project_ids:
                    project_ids.append(pid)
        except (OSError, json.JSONDecodeError) as exc:
            findings.append(
                FirebaseAuditFinding(
                    rule_id="FB-CFG-002",
                    severity="MEDIUM",
                    file_path=".firebaserc",
                    message=f"Invalid .firebaserc JSON: {exc}",
                )
            )

    if len(project_ids) > 1:
        findings.append(
            FirebaseAuditFinding(
                rule_id="FB-CFG-003",
                severity="MEDIUM",
                file_path="app/google-services.json",
                message=f"Multiple Firebase project IDs detected: {', '.join(project_ids)}",
                remediation_hint="Align .firebaserc and google-services.json to one canonical project ID.",
            )
        )

    rules_file = root / "firestore.rules"
    rules_collections: set[str] = set()
    if not rules_file.is_file():
        findings.append(
            FirebaseAuditFinding(
                rule_id="FB-RULE-000",
                severity="HIGH",
                file_path="firestore.rules",
                message="firestore.rules file not found in repository root.",
                remediation_hint="Add firestore.rules or run audit from the Firebase project root.",
            )
        )
    else:
        rules_text = rules_file.read_text(encoding="utf-8", errors="ignore")
        rules_collections = _extract_rules_collections(rules_text)

    indexes_file = root / "firestore.indexes.json"
    indexes_valid = True
    index_count = 0
    if indexes_file.is_file():
        try:
            idx_data = json.loads(indexes_file.read_text(encoding="utf-8"))
            index_count = len(idx_data.get("indexes", []))
        except (OSError, json.JSONDecodeError) as exc:
            indexes_valid = False
            findings.append(
                FirebaseAuditFinding(
                    rule_id="FB-IDX-001",
                    severity="HIGH",
                    file_path="firestore.indexes.json",
                    message=f"Invalid firestore.indexes.json: {exc}",
                    remediation_hint="Fix JSON syntax in firestore.indexes.json.",
                )
            )

    code_collections: dict[str, tuple[str, int]] = {}
    for src_file in _iter_source_files(root):
        rel = str(src_file.relative_to(root)).replace("\\", "/")
        if "/test/" in f"/{rel.lower()}" or "/androidtest/" in f"/{rel.lower()}":
            continue
        text = src_file.read_text(encoding="utf-8", errors="ignore")
        for idx, line in enumerate(text.splitlines(), start=1):
            for match in _CODE_COLLECTION_RE.finditer(line):
                col = match.group(1)
                code_collections.setdefault(col, (rel, idx))

    missing_rule_cols = sorted(c for c in code_collections if rules_file.is_file() and c not in rules_collections)
    for col in missing_rule_cols:
        rel, line_no = code_collections[col]
        findings.append(
            FirebaseAuditFinding(
                rule_id="FB-RULE-001",
                severity="HIGH",
                file_path=rel,
                line=line_no,
                message=f"Collection '{col}' used in source code has no matching rule in firestore.rules.",
                remediation_hint=f"Add an explicit `match /{col}/{{docId}}` rule in firestore.rules.",
            )
        )

    live_checks: dict[str, Any] = {}
    if check_live and project_ids and rules_file.is_file():
        rules_text = rules_file.read_text(encoding="utf-8", errors="ignore")
        if "isStoreMember" in rules_text or "isStoreOwner" in rules_text:
            live_checks = _audit_live_store_readiness(project_ids[0], store_id, findings)

    passed = not any(f.severity in ("CRITICAL", "HIGH") for f in findings)
    return FirebaseAuditReport(
        repo_root=str(root),
        project_ids=project_ids,
        rules_collections=sorted(rules_collections),
        code_collections=sorted(code_collections.keys()),
        missing_rule_collections=missing_rule_cols,
        indexes_valid=indexes_valid,
        index_count=index_count,
        live_checks=live_checks,
        findings=findings,
        passed=passed,
    )
