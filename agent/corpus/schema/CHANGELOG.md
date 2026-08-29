# Rule Schema — Changelog

> Note: `action_intent_schema.json` (v1, M3b-P31) is a **separate** schema for the action-intent
> taxonomy (`corpus/taxonomy/action_intents.json`) — it does not affect the rule schema below.

## v1.2.0
- Added optional `categories` (array of: safety, oversight, autonomy, transparency, ethics; `uniqueItems`).
  All governance dimensions a rule implicates, in priority order. `category` is retained as the
  primary (highest-priority) value == `categories[0]` (or null when empty) — backward compatible.
- Not in `required[]`; records without it remain valid (default `[]` at the model layer).
- `v1.0.0.json` and `v1.1.0.json` remain locked historical baselines and are unchanged.
- `rule_schema.json` tracks the current schema (== v1.2.0).

## v1.1.0
- Added optional `autonomy_level` (enum: advisory, human_in_the_loop, human_on_the_loop, fully_autonomous, unspecified).
  Not in `required[]`; records without it are valid and default to `unspecified` at the model layer.
- `v1.0.0.json` remains the locked historical baseline and is unchanged.
- `rule_schema.json` tracks the current schema (== v1.1.0).

## v1.0.0
- Initial locked schema (P16 / M2b).
