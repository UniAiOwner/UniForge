"""UniForge GitHub Repo Manager: Pre-push secret guard, build-bloat detector, and .gitignore hardener."""

from __future__ import annotations

import fnmatch
import logging
import os
import re
import subprocess
from pathlib import Path
from typing import List, Optional

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


SECRET_FILENAME_PATTERNS = [
    re.compile(r"google-services.*\.json$", re.IGNORECASE),
    re.compile(r"GoogleService-Info\.plist$", re.IGNORECASE),
    re.compile(r"(?:^|/)\.env(?:\..+)?$", re.IGNORECASE),
    re.compile(r"(?:^|/)secrets\.xml$", re.IGNORECASE),
    re.compile(r"\.(?:keystore|jks|p12|p8|pem|key)$", re.IGNORECASE),
]

ALLOWED_ENV_EXAMPLES = (".env.example", ".env.template", ".env.sample")

SECRET_CONTENT_REGEX = re.compile(
    r"AIza[0-9A-Za-z\-_]{35}|ghp_[0-9A-Za-z]{36}|sk-[0-9A-Za-z]{20,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"
)

BUILD_BLOAT_SEGMENTS = (
    "app/build/",
    "build/",
    ".gradle/",
    "node_modules/",
    "__pycache__/",
    ".pytest_cache/",
    "dist/",
    ".unigov/state.db",
)

HARDENED_GITIGNORE_RULES = [
    "# UniForge Repo Manager: Secrets & Firebase Configs",
    "*google-services*.json",
    "**/*google-services*.json",
    "GoogleService-Info.plist",
    "**/GoogleService-Info.plist",
    ".env*",
    "!.env.example",
    "*.keystore",
    "*.jks",
    "*.p12",
    "*.pem",
    "*.key",
    "secrets.xml",
    "",
    "# UniForge Repo Manager: Build & Runtime Artifacts",
    "build/",
    "app/build/",
    ".gradle/",
    "__pycache__/",
    ".pytest_cache/",
    "node_modules/",
    "dist/",
    ".unigov/state.db*",
]

MAX_SAFE_WINDOWS_REL_PATH = 200


class RepoIssue(BaseModel):
    category: str = Field(description="SECRET_FILE, SECRET_CONTENT, BUILD_BLOAT, LONG_PATH")
    severity: str = Field(description="CRITICAL or WARNING")
    path: str
    message: str


class RepoAuditReport(BaseModel):
    repo_root: str
    passed: bool
    tracked_files_count: int = 0
    issues: List[RepoIssue] = Field(default_factory=list)


class GitHubRepoManager:
    """Guards GitHub repositories against secret leaks, build bloat, and Windows clone hazards."""

    def __init__(self, repo_root: Path):
        self.repo_root = Path(repo_root).resolve()

    def _run_git(self, args: List[str], check: bool = False, timeout: int = 30) -> subprocess.CompletedProcess:
        env = dict(os.environ)
        env["GIT_TERMINAL_PROMPT"] = "0"
        env["GCM_INTERACTIVE"] = "never"
        return subprocess.run(
            ["git", "-C", str(self.repo_root), *args],
            capture_output=True,
            text=True,
            env=env,
            timeout=timeout,
            check=check,
        )

    def _get_candidate_files(self) -> List[str]:
        tracked = self._run_git(["ls-files"])
        staged = self._run_git(["diff", "--cached", "--name-only"])
        seen = set()
        files: List[str] = []
        for out in (tracked.stdout, staged.stdout):
            for line in out.splitlines():
                norm = line.strip().replace("\\", "/")
                if norm and norm not in seen:
                    seen.add(norm)
                    files.append(norm)
        return files

    def _load_uniforgeignore(self) -> List[str]:
        ignore_file = self.repo_root / ".uniforgeignore"
        if not ignore_file.is_file():
            return []
        return [
            ln.strip()
            for ln in ignore_file.read_text(encoding="utf-8", errors="ignore").splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]

    def _is_allowlisted(self, rel_path: str, allow_patterns: List[str]) -> bool:
        return any(fnmatch.fnmatch(rel_path, pat) for pat in allow_patterns)

    def _audit_tracked_file(self, rel: str) -> Optional[RepoIssue]:
        """Inspect a single tracked file for bloat, long paths, secret filenames, or secret content."""
        rel_lower = rel.lower()
        if any(rel_lower.startswith(seg) or f"/{seg}" in rel_lower for seg in BUILD_BLOAT_SEGMENTS):
            return RepoIssue(
                category="BUILD_BLOAT",
                severity="CRITICAL",
                path=rel,
                message="Build/runtime artifact is tracked in git; untrack and ignore it.",
            )
        if len(rel) > MAX_SAFE_WINDOWS_REL_PATH:
            return RepoIssue(
                category="LONG_PATH",
                severity="WARNING",
                path=rel,
                message=f"Path length ({len(rel)} chars) exceeds {MAX_SAFE_WINDOWS_REL_PATH} and may fail on Windows clones.",
            )
        if any(p.search(rel) for p in SECRET_FILENAME_PATTERNS) and not rel_lower.endswith(ALLOWED_ENV_EXAMPLES):
            return RepoIssue(
                category="SECRET_FILE",
                severity="CRITICAL",
                path=rel,
                message="Sensitive credential/config file is tracked in git.",
            )
        full_p = self.repo_root / rel
        if not full_p.is_file() or full_p.stat().st_size > 512_000:
            return None
        try:
            lines = full_p.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError as exc:
            logger.warning("Failed to scan tracked file %s for secrets: %s", rel, exc)
            return None
        has_secret = any(
            SECRET_CONTENT_REGEX.search(ln) and "re.compile" not in ln and "SECRET_" not in ln
            for ln in lines
        )
        if has_secret:
            return RepoIssue(
                category="SECRET_CONTENT",
                severity="CRITICAL",
                path=rel,
                message="Hardcoded API key or private key signature detected in tracked file.",
            )
        return None

    def _audit_git_history(self, allow_patterns: List[str], max_history_blob_bytes: int) -> List[RepoIssue]:
        """Scan git object history for committed bloat, secret files, and oversized blobs."""
        issues: List[RepoIssue] = []
        rev = self._run_git(["rev-list", "--objects", "--all"])
        if rev.returncode != 0:
            return issues
        for line in rev.stdout.splitlines():
            parts = line.split(" ", 1)
            if len(parts) != 2:
                continue
            oid, obj_path = parts[0].strip(), parts[1].strip().replace("\\", "/")
            if self._is_allowlisted(obj_path, allow_patterns):
                continue
            obj_lower = obj_path.lower()
            if any(obj_lower.startswith(seg) or f"/{seg}" in obj_lower for seg in BUILD_BLOAT_SEGMENTS):
                issues.append(RepoIssue(category="HISTORY_BLOAT", severity="CRITICAL", path=obj_path, message="Historical git commit contains build/runtime bloat."))
                continue
            if any(p.search(obj_path) for p in SECRET_FILENAME_PATTERNS) and not obj_lower.endswith(ALLOWED_ENV_EXAMPLES):
                issues.append(RepoIssue(category="HISTORY_SECRET", severity="CRITICAL", path=obj_path, message="Historical git commit contains sensitive secret file."))
                continue
            sz_res = self._run_git(["cat-file", "-s", oid])
            if sz_res.returncode == 0 and sz_res.stdout.strip().isdigit():
                blob_sz = int(sz_res.stdout.strip())
                if blob_sz > max_history_blob_bytes:
                    issues.append(RepoIssue(
                        category="HISTORY_LARGE_BLOB",
                        severity="WARNING",
                        path=obj_path,
                        message=f"Historical blob size {blob_sz} bytes exceeds {max_history_blob_bytes} bytes.",
                    ))
        return issues

    def audit(self, scan_history: bool = False, max_history_blob_bytes: int = 5 * 1024 * 1024) -> RepoAuditReport:
        if not (self.repo_root / ".git").exists():
            return RepoAuditReport(
                repo_root=str(self.repo_root),
                passed=False,
                issues=[RepoIssue(
                    category="NOT_A_GIT_REPO",
                    severity="CRITICAL",
                    path=".",
                    message=f"Not a git repository: {self.repo_root}",
                )],
            )

        candidates = self._get_candidate_files()
        allow_patterns = self._load_uniforgeignore()
        issues: List[RepoIssue] = []

        for rel in candidates:
            if self._is_allowlisted(rel, allow_patterns):
                continue
            issue = self._audit_tracked_file(rel)
            if issue is not None:
                issues.append(issue)

        if scan_history:
            issues.extend(self._audit_git_history(allow_patterns, max_history_blob_bytes))

        has_critical = any(i.severity == "CRITICAL" for i in issues)
        return RepoAuditReport(
            repo_root=str(self.repo_root),
            passed=not has_critical,
            tracked_files_count=len(candidates),
            issues=issues,
        )

    def install_hooks(self) -> Path:
        """Install cross-platform .git/hooks/pre-push running uniforge repo audit."""
        hook_dir = self.repo_root / ".git" / "hooks"
        hook_dir.mkdir(parents=True, exist_ok=True)
        hook_path = hook_dir / "pre-push"
        hook_script = (
            "#!/usr/bin/env bash\n"
            "set -e\n"
            "uniforge repo audit .\n"
        )
        hook_path.write_text(hook_script, encoding="utf-8")
        try:
            os.chmod(hook_path, 0o755)
        except OSError as exc:
            logger.warning("Failed to chmod pre-push hook %s: %s", hook_path, exc)
        return hook_path

    def harden(self, fix_tracked: bool = False) -> dict:
        gitignore_path = self.repo_root / ".gitignore"
        existing = gitignore_path.read_text(encoding="utf-8", errors="ignore") if gitignore_path.exists() else ""
        existing_lines = {line.strip() for line in existing.splitlines()}

        to_add = [
            rule for rule in HARDENED_GITIGNORE_RULES
            if rule == "" or (rule not in existing_lines)
        ]
        # Avoid appending only blank lines
        if any(line.strip() for line in to_add):
            prefix = "" if (not existing or existing.endswith("\n")) else "\n"
            gitignore_path.write_text(existing + prefix + "\n".join(to_add) + "\n", encoding="utf-8")

        self._run_git(["config", "core.longpaths", "true"])

        untracked_paths: List[str] = []
        if fix_tracked:
            report = self.audit()
            for issue in report.issues:
                if issue.category in ("SECRET_FILE", "BUILD_BLOAT"):
                    res = self._run_git(["rm", "--cached", "--", issue.path])
                    if res.returncode == 0:
                        untracked_paths.append(issue.path)

        return {
            "gitignore_updated": any(line.strip() for line in to_add),
            "untracked_count": len(untracked_paths),
            "untracked_paths": untracked_paths,
        }

    def safe_push(
        self,
        remote: str = "origin",
        branch: Optional[str] = None,
        force_unsafe: bool = False,
    ) -> dict:
        report = self.audit()
        if not report.passed and not force_unsafe:
            return {
                "pushed": False,
                "blocked": True,
                "reason": f"Pre-push audit blocked push ({len(report.issues)} issue(s) found). Run 'uniforge repo harden --fix' first.",
                "report": report.model_dump(),
            }

        target_branch = branch
        if not target_branch:
            br = self._run_git(["rev-parse", "--abbrev-ref", "HEAD"])
            target_branch = br.stdout.strip() or "main"

        push_res = self._run_git(["push", remote, target_branch])
        return {
            "pushed": push_res.returncode == 0,
            "blocked": False,
            "remote": remote,
            "branch": target_branch,
            "stdout": push_res.stdout.strip(),
            "stderr": push_res.stderr.strip(),
        }
