# Rule Schema — Changelog

## v1.1.0
- Added optional `autonomy_level` (enum: advisory, human_in_the_loop, human_on_the_loop, fully_autonomous, unspecified).
  Not in `required[]`; records without it are valid and default to `unspecified` at the model layer.
- `v1.0.0.json` remains the locked historical baseline and is unchanged.
- `rule_schema.json` tracks the current schema (== v1.1.0).

## v1.0.0
- Initial locked schema (P16 / M2b).
