"""Tenant and workspace isolation contracts for UniGov."""

from __future__ import annotations

import re
from pathlib import Path

from pydantic import BaseModel, field_validator

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")


class TenantContext(BaseModel):
    """Validated tenant and workspace identity for isolated state routing."""

    tenant_id: str
    workspace_id: str = "default"

    @field_validator("tenant_id", "workspace_id")
    @classmethod
    def _validate_slug(cls, value: str) -> str:
        if not isinstance(value, str) or not _SLUG_RE.fullmatch(value):
            raise ValueError(
                f"Invalid tenant/workspace slug {value!r}; must match ^[a-z0-9][a-z0-9_-]{{0,63}}$"
            )
        return value

    def relative_state_dir(self) -> Path:
        return Path("tenants") / self.tenant_id / self.workspace_id


__all__ = ["TenantContext"]
