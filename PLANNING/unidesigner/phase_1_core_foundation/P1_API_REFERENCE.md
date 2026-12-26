# P1 API Reference

## 1. Package Root (`uniforge.ui_designer`)
- `from uniforge.ui_designer import UniUiDesigner, UniDesignContract`

## 2. Canonical Entrypoint (`UniUiDesigner`)
- `UniUiDesigner(repo_root: Path | None = None, registry: DesignerRegistry | None = None)`
- `validate_contract(source: UniDesignContract | Mapping[str, Any] | Path | str) -> ContractValidationResult`
- `get_capabilities() -> list[CapabilityEntry]`
- `health() -> DesignerStatus`

## 3. UDC & Serialization (`uniforge.ui_designer.core.contracts`)
- `UniDesignContract` (Pydantic v2 `BaseModel`, `ConfigDict(extra="forbid")`)
- `validate_udc(data) -> ContractValidationResult`
- `parse_contract_version(version: str) -> tuple[int, int]`
- `register_contract_migrator(from_major: int, to_major: int, fn)`
- `to_json(contract) -> str` / `from_json(raw: str) -> UniDesignContract`
- `to_yaml(contract) -> str` / `from_yaml(raw: str) -> UniDesignContract` (`yaml.safe_load` / `yaml.safe_dump`)
- `load_contract_file(path: Path) -> UniDesignContract`

## 4. Color Engine (`uniforge.ui_designer.design_system.color_engine`)
- `relative_luminance(hex_color: str) -> float`
- `contrast_ratio(fg_hex: str, bg_hex: str) -> float`
- `ensure_contrast(fg_hex: str, bg_hex: str, min_ratio: float = 4.5) -> str`

## 5. CLI (`uniforge ui`)
- `uniforge ui --help`
- `uniforge ui status [--json]`
- `uniforge ui contract --help`
- `uniforge ui contract validate <contract_file> [--json]`
