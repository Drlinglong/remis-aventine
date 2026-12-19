# OpenRouter structured output policy — 2026-10-09

Future OpenRouter translation recipes must request `response_format.type=json_schema`
with `strict=true`. The batch envelope is `{ "translations": ["..."] }`, with
string items, the exact input item count, required translations, and no extra fields.
Use `provider.require_parameters=true` and `allow_fallbacks=false`; unsupported
endpoints fail rather than receiving a second request without the schema.

`remis_aventine.structured_translation` owns the versioned contestant contract.
The private corpus entry point is `scripts/run_structured_candidates.py`, requiring
a new `--run-id` and writing exclusively under `runs/structured-output-v1/`.
It preserves raw responses before validation, logs malformed output as a failure,
and binds the system instruction, schema template, routing policy and request-body
hash to provenance. No response-healing plugin is enabled in benchmark generation.

The question texts remain frozen. The output envelope/system instruction changed,
so this is a new recipe revision, not a replacement for prompt-only results.
Previously published Haiku/Sol scores and sealed runs remain immutable. New results
must receive a separate score version before publication; no automatic merge into
the historical identity is allowed.

Priority judges already request strict schemas. The older Luna judge now also
requires its schema, under a new profile revision; endpoint incompatibility must
be surfaced instead of removing `response_format`.

Schema compliance is not translation correctness. Token/placeholder parity,
terminology, fidelity and soft preference still require independent validation.
Capabilities are endpoint-specific; re-qualify routes for schema support and the
existing minimum judge throughput before any new paid run.

Source: https://openrouter.ai/docs/guides/features/structured-outputs
