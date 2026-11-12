# Rule Schema — Changelog

> Note: `action_intent_schema.json` (v1, M3b-P31) is a **separate** schema for the action-intent
> taxonomy (`corpus/taxonomy/action_intents.json`) — it does not affect the rule schema below.

## v1.4.0
- Added optional `obligated_party` (enum: provider, deployer, importer, distributor,
  authorised_representative, operator, authority, or null) and `rule_kind` (enum: duty, exception):
  M3a-P30AD, from the supervisor's pre-freeze memo. `obligated_party` is the party the rule binds
  (curated correction where the memo gives one, else the extracted actor in canonical form); the
  engine matches on it. `rule_kind = exception` marks a carve-out that is never matched on its own.
- Neither is in `required[]`; v1.3.0 records remain valid (model defaults: `None`, `duty`).
- `v1.0.0.json` … `v1.3.0.json` remain locked historical baselines and are unchanged.
- `rule_schema.json` tracks the current schema (== v1.4.0).

## v1.3.0
- Added optional `residue` (string or null) and `manual_review_required` (boolean): FR-PP-8, gap G-01.
  `residue` holds, verbatim, the sentences of a rule's clause that produced no rule; it is the same on
  every rule from that clause. `manual_review_required` is true when the rule's own extraction was
  incomplete (`confidence < 1.0`) or its clause left residue. A clause that produced no rule at all is
  not in the rule corpus; `clause_map.jsonl` records it.
- Added optional `principle_source` (enum: direct, derived, none): gap G-15. Says whether
  `ethical_principle` came from an ethical glossary term, from the four-term derived map, or is empty.
- None of the three is in `required[]`; v1.2.0 records remain valid (model defaults: `None`, `False`,
  `none`).
- `v1.0.0.json`, `v1.1.0.json` and `v1.2.0.json` remain locked historical baselines and are unchanged.
- `rule_schema.json` tracks the current schema (== v1.3.0).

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
