"""Unit and adversarial tests for UniDesign Contract (UDC) v1.0."""

from __future__ import annotations

import copy
from typing import Any, Dict

import pytest
from pydantic import ValidationError

from ui_designer.core.contracts import (
    UniDesignContract,
    from_json,
    from_yaml,
    parse_contract_version,
    to_json,
    to_yaml,
    validate_udc,
)
from ui_designer.core.models import LayerId


def _minimal_valid_payload() -> Dict[str, Any]:
    return {
        "contract_version": "1.0",
        "contract_id": "udc.uniretail.pos.v1",
        "product_context": {"project_name": "UniRetail"},
        "architecture": {
            "applicable_layers": [layer.value for layer in LayerId if layer != LayerId.L11],
            "excluded_layers": {"L11": "POS summary screen has no camera hardware."},
        },
        "states": ["loading", "content", "empty", "error"],
    }


def test_valid_minimal_and_complete_udc_round_trip() -> None:
    minimal = UniDesignContract.model_validate(_minimal_valid_payload())
    assert minimal.contract_id == "udc.uniretail.pos.v1"
    assert minimal.architecture.excluded_layers[LayerId.L11].startswith("POS summary")

    complete_payload = _minimal_valid_payload()
    complete_payload["navigation"] = {
        "route": "pos/home",
        "container": "adaptive_rail_or_bottom_bar",
        "deep_links": ["uniretail://pos"],
        "predictive_back": True,
    }
    complete_payload["components"] = [
        {"id": "cart_row", "type": "molecule", "min_touch_target_dp": 48, "states": ["default", "selected"]}
    ]
    complete_payload["extensions"] = {"custom_team_tag": "retail_india"}

    model = UniDesignContract.model_validate(complete_payload)
    json_text = to_json(model)
    assert from_json(json_text) == model

    yaml_text = to_yaml(model)
    assert from_yaml(yaml_text) == model


@pytest.mark.parametrize(
    "mutator",
    [
        lambda p: p.pop("contract_id"),
        lambda p: p.pop("product_context"),
        lambda p: p.update({"extra_top_level": 123}),
        lambda p: p["product_context"].update({"extra_nested": True}),
        lambda p: p.update({"target": {"platform": "symbian"}}),
        lambda p: p["product_context"].update({"domain": "bad domain with spaces"}),
        lambda p: p.update({"contract_version": "2.0"}),
        lambda p: p.update({"contract_version": "v1"}),
        lambda p: p.update({"contract_id": "INVALID ID!"}),
        lambda p: p.update({"components": [{"id": "btn", "type": "atom", "min_touch_target_dp": 24}]}),
        lambda p: p.update({"accessibility": {"touch_target_min_dp": 36}}),
        lambda p: p.update({"verification": {"visual_regression": "sometimes"}}),
        lambda p: p["architecture"]["applicable_layers"].remove("L02"),
        lambda p: p["architecture"]["applicable_layers"].append("L02"),
        lambda p: p["architecture"]["excluded_layers"].update({"L11": "n/a"}),
        lambda p: p["architecture"]["applicable_layers"].append("L11"),
    ],
)
def test_invalid_udc_payloads_fail_closed(mutator: Any) -> None:
    payload = copy.deepcopy(_minimal_valid_payload())
    mutator(payload)
    res = validate_udc(payload)
    assert res.valid is False
    assert len(res.errors) >= 1


def test_version_parser_and_adversarial_inputs() -> None:
    assert parse_contract_version("1.0") == (1, 0)
    with pytest.raises(ValueError):
        parse_contract_version("1.0.0")

    with pytest.raises(ValueError):
        from_json("")
    with pytest.raises(ValueError):
        from_json('{"contract_version": "1.0", "x": NaN}')
    with pytest.raises(ValueError):
        from_json("[" * 200)
    with pytest.raises(ValueError):
        from_yaml("")
    with pytest.raises(ValueError):
        from_yaml("- just_a_list")
    with pytest.raises(Exception):
        from_yaml("!!python/object/apply:os.system ['echo pwned']")

    huge = copy.deepcopy(_minimal_valid_payload())
    huge["product_context"]["project_name"] = "A" * 500
    with pytest.raises(ValidationError):
        UniDesignContract.model_validate(huge)
