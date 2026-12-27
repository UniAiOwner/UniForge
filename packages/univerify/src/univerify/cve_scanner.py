"""Fail-honest local CVE scanner with TTL-checked offline OSV cache support."""

from __future__ import annotations

import json
import shutil
import subprocess
import time
from pathlib import Path
from typing import List, Optional

from univerify.sbom_models import CveFinding, CveScanReport, SbomReport

DEFAULT_OSV_CACHE_DIR = Path.home() / ".uniforge" / "osv_cache"


def scan_sbom_cves(
    sbom: SbomReport,
    *,
    osv_cache_dir: Optional[Path] = None,
    max_cache_age_hours: float = 168.0,
) -> CveScanReport:
    """Scan a CycloneDX SBOM via osv-scanner, pip-audit, or fresh local OSV cache; fail honest if absent."""
    osv_bin = shutil.which("osv-scanner")
    if osv_bin:
        try:
            proc = subprocess.run(
                [osv_bin, "--sbom=-", "--format=json"],
                input=json.dumps(sbom.raw_document),
                capture_output=True,
                text=True,
                timeout=30,
            )
            if proc.returncode in (0, 1) and proc.stdout.strip():
                data = json.loads(proc.stdout)
                findings: List[CveFinding] = []
                for res in data.get("results", []):
                    for pkg in res.get("packages", []):
                        pinfo = pkg.get("package", {})
                        for vuln in pkg.get("vulnerabilities", []):
                            findings.append(
                                CveFinding(
                                    package_name=str(pinfo.get("name", "")),
                                    version=str(pinfo.get("version", "")),
                                    advisory_id=str(vuln.get("id", "")),
                                    summary=str(vuln.get("summary", ""))[:200],
                                )
                            )
                return CveScanReport(
                    status="VULNERABLE" if findings else "CLEAN",
                    scanner_used="osv-scanner",
                    cache_fresh=True,
                    findings=findings,
                )
        except Exception as exc:
            return CveScanReport(
                status="UNAVAILABLE",
                scanner_used="osv-scanner",
                reason=f"osv-scanner execution failed: {exc}",
            )

    cache_dir = Path(osv_cache_dir) if osv_cache_dir is not None else DEFAULT_OSV_CACHE_DIR
    cache_index = cache_dir / "advisories.json"
    if cache_index.is_file():
        age_hours = (time.time() - cache_index.stat().st_mtime) / 3600.0
        if age_hours > max_cache_age_hours:
            return CveScanReport(
                status="UNAVAILABLE",
                scanner_used="offline-osv-cache",
                cache_fresh=False,
                reason=f"Offline OSV cache expired ({age_hours:.1f}h > {max_cache_age_hours:.1f}h TTL).",
            )
        try:
            advisories = json.loads(cache_index.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            return CveScanReport(
                status="UNAVAILABLE",
                scanner_used="offline-osv-cache",
                cache_fresh=False,
                reason=f"Offline OSV cache unreadable: {exc}",
            )
        findings = []
        for comp in sbom.components:
            for adv in advisories.get(comp.name, []):
                if comp.version in adv.get("affected_versions", []):
                    findings.append(
                        CveFinding(
                            package_name=comp.name,
                            version=comp.version,
                            advisory_id=str(adv.get("id", "OSV-UNKNOWN")),
                            severity=str(adv.get("severity", "UNKNOWN")),
                            summary=str(adv.get("summary", "")),
                        )
                    )
        return CveScanReport(
            status="VULNERABLE" if findings else "CLEAN",
            scanner_used="offline-osv-cache",
            cache_fresh=True,
            findings=findings,
        )

    pip_audit_bin = shutil.which("pip-audit")
    if pip_audit_bin:
        return CveScanReport(
            status="UNAVAILABLE",
            scanner_used="pip-audit",
            cache_fresh=False,
            reason="pip-audit requires network/PyPI index and offline OSV cache is absent.",
        )

    return CveScanReport(
        status="UNAVAILABLE",
        scanner_used="none",
        cache_fresh=False,
        reason="UNAVAILABLE: neither osv-scanner nor fresh offline OSV cache (~/.uniforge/osv_cache/advisories.json) is present.",
    )


__all__ = ["DEFAULT_OSV_CACHE_DIR", "scan_sbom_cves", "sync_osv_cache"]


def sync_osv_cache(
    sbom: SbomReport,
    *,
    osv_cache_dir: Optional[Path] = None,
    timeout_sec: float = 15.0,
) -> Path:
    """Fetch real PyPI advisories from api.osv.dev/v1/querybatch into offline OSV cache."""
    import urllib.request

    cache_dir = Path(osv_cache_dir) if osv_cache_dir is not None else DEFAULT_OSV_CACHE_DIR
    cache_dir.mkdir(parents=True, exist_ok=True)
    queries = [
        {"package": {"name": c.name, "ecosystem": "PyPI"}, "version": c.version}
        for c in sbom.components
        if c.version and c.version != "0.0.0-uninstalled"
    ]
    advisories: dict[str, list[dict[str, object]]] = {}
    if queries:
        req = urllib.request.Request(
            "https://api.osv.dev/v1/querybatch",
            data=json.dumps({"queries": queries}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            batch = json.loads(resp.read().decode("utf-8"))
        for comp, res in zip(
            [c for c in sbom.components if c.version and c.version != "0.0.0-uninstalled"],
            batch.get("results", []),
        ):
            vulns = res.get("vulns") or []
            if vulns:
                advisories[comp.name] = [
                    {
                        "id": str(v.get("id", "OSV-UNKNOWN")),
                        "severity": "HIGH",
                        "summary": str(v.get("summary", ""))[:200],
                        "affected_versions": [comp.version],
                    }
                    for v in vulns
                ]
    out_file = cache_dir / "advisories.json"
    out_file.write_text(json.dumps(advisories, indent=2, sort_keys=True), encoding="utf-8")
    return out_file
