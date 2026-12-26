"""UniDesign Contract (UDC) v1.0 schema, strict validator, and safe serializers."""

from __future__ import annotations

import importlib
import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field, StrictStr, ValidationError, field_validator, model_validator

from ui_designer.core.models import (
    AccessibilityConfiguration,
    ArchitectureConfiguration,
    ComponentContract,
    ContractGovernance,
    ContractProvenance,
    ContractValidationResult,
    DesignTokenConfiguration,
    LayerId,
    NavigationConfiguration,
    ProductContext,
    SecurityPrivacyConfiguration,
    TargetConfiguration,
    VerificationConfiguration,
)

SUPPORTED_MAJOR_VERSION = 1
_VERSION_RE = re.compile(r"^(\d+)\.(\d+)$")
_CONTRACT_ID_RE = re.compile(r"^[a-z][a-z0-9_.-]{2,127}$")
_ALL_CANONICAL_LAYERS: Tuple[LayerId, ...] = tuple(LayerId)
_MIGRATORS: Dict[Tuple[int, int], Callable[[Dict[str, Any]], Dict[str, Any]]] = {}


def parse_contract_version(version: str) -> Tuple[int, int]:
    """Parse a strict MAJOR.MINOR contract version string."""
    if not isinstance(version, str):
        raise ValueError("contract_version must be a string in MAJOR.MINOR format")
    match = _VERSION_RE.fullmatch(version.strip())
    if not match:
        raise ValueError(f"Invalid contract_version '{version}'; expected MAJOR.MINOR (e.g. '1.0')")
    return int(match.group(1)), int(match.group(2))


def register_contract_migrator(
    from_major: int,
    to_major: int,
    fn: Callable[[Dict[str, Any]], Dict[str, Any]],
) -> None:
    """Register an explicit major-version contract migrator."""
    _MIGRATORS[(from_major, to_major)] = fn


class UniDesignContract(BaseModel):
    """Canonical machine-readable UniDesign Contract (UDC) v1.0."""

    model_config = ConfigDict(extra="forbid")

    contract_version: StrictStr = "1.0"
    contract_id: StrictStr = Field(min_length=3, max_length=128)
    product_context: ProductContext
    target: TargetConfiguration = Field(default_factory=TargetConfiguration)
    design_tokens: DesignTokenConfiguration = Field(default_factory=DesignTokenConfiguration)
    architecture: ArchitectureConfiguration
    navigation: Optional[NavigationConfiguration] = None
    states: List[StrictStr] = Field(min_length=1)
    components: List[ComponentContract] = Field(default_factory=list)
    accessibility: AccessibilityConfiguration = Field(default_factory=AccessibilityConfiguration)
    security_privacy: SecurityPrivacyConfiguration = Field(default_factory=SecurityPrivacyConfiguration)
    verification: VerificationConfiguration = Field(default_factory=VerificationConfiguration)
    governance: ContractGovernance = Field(default_factory=ContractGovernance)
    provenance: ContractProvenance = Field(default_factory=ContractProvenance)
    extensions: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("contract_version", mode="after")
    @classmethod
    def _validate_version(cls, v: str) -> str:
        major, _minor = parse_contract_version(v)
        if major != SUPPORTED_MAJOR_VERSION:
            raise ValueError(
                f"Unsupported contract_version '{v}'; major version {major} is not supported "
                f"(supported major: {SUPPORTED_MAJOR_VERSION})"
            )
        return v

    @field_validator("contract_id", mode="after")
    @classmethod
    def _validate_contract_id(cls, v: str) -> str:
        if not _CONTRACT_ID_RE.fullmatch(v):
            raise ValueError(
                f"Invalid contract_id '{v}'; must start with lowercase ASCII letter and match ^[a-z][a-z0-9_.-]{{2,127}}$"
            )
        return v

    @field_validator("states", mode="after")
    @classmethod
    def _validate_states(cls, v: List[str]) -> List[str]:
        seen: set[str] = set()
        for st in v:
            cleaned = st.strip()
            if not cleaned:
                raise ValueError("states cannot contain blank strings")
            if cleaned in seen:
                raise ValueError(f"Duplicate state '{cleaned}' in states")
            seen.add(cleaned)
        return v

    @model_validator(mode="after")
    def _validate_layer_accounting(self) -> "UniDesignContract":
        app = self.architecture.applicable_layers
        exc = self.architecture.excluded_layers

        if len(set(app)) != len(app):
            raise ValueError("architecture.applicable_layers contains duplicate layer identifiers")

        overlap = set(app) & set(exc.keys())
        if overlap:
            names = ", ".join(sorted(layer.value for layer in overlap))
            raise ValueError(f"Layers cannot appear in both applicable_layers and excluded_layers: {names}")

        accounted = set(app) | set(exc.keys())
        missing = [layer.value for layer in _ALL_CANONICAL_LAYERS if layer not in accounted]
        if missing:
            raise ValueError(f"Missing canonical layer accounting for: {', '.join(missing)}")

        for layer, reason in exc.items():
            if len(reason.strip()) < 8:
                raise ValueError(
                    f"Excluded layer {layer.value} requires a meaningful justification (min 8 non-whitespace chars)"
                )
        return self


def _reject_json_constant(token: str) -> Any:
    raise ValueError(f"Non-standard JSON numeric constant '{token}' is not allowed")


def validate_udc(data: Mapping[str, Any] | UniDesignContract) -> ContractValidationResult:
    """Validate raw mapping or contract instance into a structured ContractValidationResult."""
    if isinstance(data, UniDesignContract):
        return ContractValidationResult(
            valid=True,
            contract_id=data.contract_id,
            contract_version=data.contract_version,
        )
    if not isinstance(data, Mapping):
        return ContractValidationResult(
            valid=False,
            errors=["Contract payload must be a mapping/object"],
        )
    try:
        model = UniDesignContract.model_validate(dict(data))
        return ContractValidationResult(
            valid=True,
            contract_id=model.contract_id,
            contract_version=model.contract_version,
        )
    except ValidationError as exc:
        errs = [
            f"{'.'.join(str(part) for part in err['loc']) or 'root'}: {err['msg']}"
            for err in exc.errors()
        ]
        return ContractValidationResult(
            valid=False,
            contract_id=str(data.get("contract_id")) if isinstance(data.get("contract_id"), str) else None,
            contract_version=str(data.get("contract_version")) if isinstance(data.get("contract_version"), str) else None,
            errors=errs,
        )


def to_json(contract: UniDesignContract) -> str:
    """Serialize a validated UDC model deterministically to JSON."""
    payload = contract.model_dump(mode="json")
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


_MAX_CONTRACT_BYTES = 512_000


def from_json(raw: str) -> UniDesignContract:
    """Strictly parse JSON text into a validated UniDesignContract."""
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("JSON contract input is empty")
    if len(raw.encode("utf-8")) > _MAX_CONTRACT_BYTES:
        raise ValueError(f"JSON contract exceeds {_MAX_CONTRACT_BYTES} byte limit")
    parsed = json.loads(raw, parse_constant=_reject_json_constant)
    if not isinstance(parsed, dict):
        raise ValueError("JSON contract root must be an object")
    return UniDesignContract.model_validate(parsed)


def is_yaml_available() -> bool:
    """Return True when PyYAML is importable in the current environment."""
    try:
        importlib.import_module("yaml")
        return True
    except ImportError:
        return False


def to_yaml(contract: UniDesignContract) -> str:
    """Serialize a validated UDC model deterministically to YAML."""
    try:
        import yaml
    except ImportError as exc:
        raise RuntimeError("PyYAML is not installed; YAML serialization is unavailable") from exc
    payload = contract.model_dump(mode="json")
    return yaml.safe_dump(payload, sort_keys=True, allow_unicode=False, default_flow_style=False)


def from_yaml(raw: str) -> UniDesignContract:
    """Safely parse YAML text (`safe_load` only) and validate as UniDesignContract."""
    try:
        import yaml
    except ImportError as exc:
        raise RuntimeError("PyYAML is not installed; YAML parsing is unavailable") from exc
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("YAML contract input is empty")
    if len(raw.encode("utf-8")) > _MAX_CONTRACT_BYTES:
        raise ValueError(f"YAML contract exceeds {_MAX_CONTRACT_BYTES} byte limit")
    parsed = yaml.safe_load(raw)
    if not isinstance(parsed, dict):
        raise ValueError("YAML contract root must be a mapping/object")
    return UniDesignContract.model_validate(parsed)


def load_contract_file(path: Path) -> UniDesignContract:
    """Safely load and validate a `.json`, `.yaml`, or `.yml` UDC file without mutating it."""
    target = Path(path)
    if not target.is_file():
        raise FileNotFoundError(f"Contract file not found: {target}")
    if target.stat().st_size > _MAX_CONTRACT_BYTES:
        raise ValueError(f"Contract file exceeds {_MAX_CONTRACT_BYTES} byte limit: {target}")
    suffix = target.suffix.lower()
    raw = target.read_text(encoding="utf-8")
    if suffix == ".json":
        return from_json(raw)
    if suffix in {".yaml", ".yml"}:
        return from_yaml(raw)
    raise ValueError(f"Unsupported contract extension '{suffix}'; expected .json, .yaml, or .yml")
