import json

import pytest
from jsonschema import Draft202012Validator

from remis_aventine.structured_translation import (
    contract_identity,
    translation_response_format,
    validate_translation_response,
)


def test_batch_contract_enforces_types_count_and_no_extra_fields():
    schema = translation_response_format(2)["json_schema"]["schema"]
    validator = Draft202012Validator(schema)
    validator.validate({"translations": ["译文一", "[Root.GetName] $VALUE$"]})
    assert validate_translation_response('{"translations":["a","b"]}', 2) == ["a", "b"]
    for value in (
        [],
        {"translations": ["a"]},
        {"translations": [1, "b"]},
        {"translations": ["a", "b"], "extra": True},
    ):
        assert not validator.is_valid(value)
        with pytest.raises(ValueError):
            validate_translation_response(json.dumps(value), 2)


@pytest.mark.parametrize("count", [0, -1, True, 1.5])
def test_invalid_batch_count_is_rejected(count):
    with pytest.raises(ValueError):
        translation_response_format(count)


def test_code_fence_is_not_silently_repaired_and_identity_is_versioned():
    with pytest.raises(ValueError):
        validate_translation_response('```json\n{"translations":["a"]}\n```', 1)
    identity = contract_identity()
    assert identity["provider"] == {"require_parameters": True, "allow_fallbacks": False}
    assert len(identity["schema_template_sha256"]) == 64
    assert identity["response_healing"] is False
