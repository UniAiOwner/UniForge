"""Deterministic foundational registry for UniUiDesigner P1."""

from __future__ import annotations

from typing import Dict, List


class DesignerRegistry:
    """In-memory deterministic registry for supported versions, platforms, and archetypes."""

    def __init__(self, seed_defaults: bool = True) -> None:
        self._contract_versions: Dict[str, str] = {}
        self._platforms: Dict[str, str] = {}
        self._archetypes: Dict[str, str] = {}
        if seed_defaults:
            self._seed_defaults()

    def _seed_defaults(self) -> None:
        self.register_contract_version("1.0", "Canonical UniDesign Contract v1.0")
        for pid, desc in (
            ("android", "Kotlin + Jetpack Compose (primary target)"),
            ("web", "Next.js / React / CSS tokens (secondary target)"),
            ("desktop", "Native desktop target"),
            ("cli", "High-contrast terminal UI target"),
        ):
            self.register_platform(pid, desc)
        for aid, desc in (
            ("TACTILE_SHOP_POS", "Offline-first retail POS & showroom billing"),
            ("PHARMACY_PRECISION", "Clinical pharmacy ERP, batch & expiry clarity"),
            ("FINTECH_LEDGER", "Accounting, double-entry ledger & invoices"),
            ("LINEAR_MINIMAL_WORKSPACE", "Structured workspace & master-detail UI"),
            ("HIGH_CONTRAST_CLI", "Accessible terminal & developer dashboard UI"),
        ):
            self.register_archetype(aid, desc)

    def register_contract_version(self, version: str, description: str) -> None:
        if version in self._contract_versions:
            raise ValueError(f"Duplicate contract version registration: {version}")
        self._contract_versions[version] = description

    def register_platform(self, platform_id: str, description: str) -> None:
        if platform_id in self._platforms:
            raise ValueError(f"Duplicate platform registration: {platform_id}")
        self._platforms[platform_id] = description

    def register_archetype(self, archetype_id: str, description: str) -> None:
        if archetype_id in self._archetypes:
            raise ValueError(f"Duplicate archetype registration: {archetype_id}")
        self._archetypes[archetype_id] = description

    def list_contract_versions(self) -> List[str]:
        return sorted(self._contract_versions.keys())

    def list_platforms(self) -> List[str]:
        return sorted(self._platforms.keys())

    def list_archetypes(self) -> List[str]:
        return sorted(self._archetypes.keys())

    def has_platform(self, platform_id: str) -> bool:
        return platform_id in self._platforms

    def has_archetype(self, archetype_id: str) -> bool:
        return archetype_id in self._archetypes
