"""UniForge GitHub Repo Manager: Pre-push secret guard, build-bloat detector, and .gitignore hardener."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import List, Optional

from pydantic import BaseModel, Field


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

    def _run_git(self, args: List[str], check: bool = False) -> subprocess.CompletedProcess:
        env = dict(os.environ)
        env["GIT_TERMINAL_PROMPT"] = "0"
        env["GCM_INTERACTIVE"] = "never"
        return subprocess.run(
            ["git", "-C", str(self.repo_root), *args],
            capture_output=True,
            text=True,
            env=env,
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

    def audit(self) -> RepoAuditReport:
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
        issues: List[RepoIssue] = []

        for rel in candidates:
            rel_lower = rel.lower()
            is_bloat = any(rel_lower.startswith(seg) or f"/{seg}" in rel_lower for seg in BUILD_BLOAT_SEGMENTS)
            if is_bloat:
                issues.append(RepoIssue(
                    category="BUILD_BLOAT",
                    severity="CRITICAL",
                    path=rel,
                    message="Build/runtime artifact is tracked in git; untrack and ignore it.",
                ))
                continue

            if len(rel) > MAX_SAFE_WINDOWS_REL_PATH:
                issues.append(RepoIssue(
                    category="LONG_PATH",
                    severity="WARNING",
                    path=rel,
                    message=f"Path length ({len(rel)} chars) exceeds {MAX_SAFE_WINDOWS_REL_PATH} and may fail on Windows clones.",
                ))

            is_secret_file = any(p.search(rel) for p in SECRET_FILENAME_PATTERNS) and not rel_lower.endswith(ALLOWED_ENV_EXAMPLES)
            if is_secret_file:
                issues.append(RepoIssue(
                    category="SECRET_FILE",
                    severity="CRITICAL",
                    path=rel,
                    message="Sensitive credential/config file is tracked in git.",
                ))
                continue

            full_p = self.repo_root / rel
            if full_p.is_file() and full_p.stat().st_size <= 512_000:
                try:
                    lines = full_p.read_text(encoding="utf-8", errors="ignore").splitlines()
                    has_secret = any(
                        SECRET_CONTENT_REGEX.search(ln)
                        and "re.compile" not in ln
                        and "SECRET_" not in ln
                        for ln in lines
                    )
                    if has_secret:
                        issues.append(RepoIssue(
                            category="SECRET_CONTENT",
                            severity="CRITICAL",
                            path=rel,
                            message="Hardcoded API key or private key signature detected in tracked file.",
                        ))
                except OSError:
                    pass

        has_critical = any(i.severity == "CRITICAL" for i in issues)
        return RepoAuditReport(
            repo_root=str(self.repo_root),
            passed=not has_critical,
            tracked_files_count=len(candidates),
            issues=issues,
        )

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
