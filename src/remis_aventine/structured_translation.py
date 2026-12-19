"""Versioned request contract for future OpenRouter contestant runs."""

import json

from remis_aventine.exam_execution import canonical_sha256

CONTRACT_REVISION = "openrouter-translation-json-schema-v1"
SYSTEM_PROMPT = (
    "You are a professional translator for game mods. Return a JSON object "
    "with a translations array in input order. This output envelope supersedes "
    "any instruction requesting a bare array; preserve all translation rules."
)


def translation_response_format(expected_count: int) -> dict:
    if type(expected_count) is not int or expected_count < 1:
        raise ValueError("Translation count must be a positive integer")
    return {
        "type": "json_schema",
        "json_schema": {
            "name": "translation_batch_v1",
            "strict": True,
            "schema": {
                "type": "object",
                "properties": {
                    "translations": {
                        "type": "array",
                        "items": {"type": "string"},
                        "minItems": expected_count,
                        "maxItems": expected_count,
                    },
                },
                "required": ["translations"],
                "additionalProperties": False,
            },
        },
    }


def contract_identity() -> dict:
    return {
        "revision": CONTRACT_REVISION,
        "system_prompt_sha256": canonical_sha256(SYSTEM_PROMPT),
        "schema_template_sha256": canonical_sha256(translation_response_format(1)),
        "count_policy": "exact batch count",
        "provider": {"require_parameters": True, "allow_fallbacks": False},
        "response_healing": False,
    }


def validate_translation_response(raw: str, expected_count: int) -> list[str]:
    payload = json.loads(raw)
    if not isinstance(payload, dict) or set(payload) != {"translations"}:
        raise ValueError("Structured translation response must contain only translations")
    values = payload["translations"]
    if (
        not isinstance(values, list)
        or len(values) != expected_count
        or any(not isinstance(value, str) for value in values)
    ):
        raise ValueError("Structured translation response has invalid types or item count")
    return values
