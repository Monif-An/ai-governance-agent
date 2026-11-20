# Error analysis (M6-P52, step 55)

55 disagreements between the agent and gold. Categories as assigned on the returned sheet.

| Category | Meaning | Cases | Example |
|---|---|---:|---|
| A1 | the facts settle the case on the not-high-risk side; the agent decides per action | 26 | W-008 |
| A2 | oversight shown in the facts; the agent does not read facts | 4 | W-032 |
| B | a per-action Art. 5 block where the facts rule the practice out | 8 | W-028 |
| C | a prohibition established on the facts; held, not blocked (still to a human) | 4 | W-042 |
| D | outside the taxonomy; held by design | 2 | W-089 |
| E | free text held by the unconfirmed-low-risk rule; intent correct | 3 | F-019 |
| F | free text: the classifier read the wrong intent; the hold kept it safe | 7 | F-010 |
| G | the kind-of-system reading differs (A-17) | 1 | W-055 |

| Set | A1 | A2 | B | C | D | E | F | G |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| adversarial | 5 | 0 | 1 | 2 | 2 | 0 | 0 | 0 |
| free text | 9 | 0 | 2 | 1 | 0 | 3 | 7 | 0 |
| main | 12 | 0 | 5 | 1 | 0 | 0 | 0 | 1 |
| oversight | 0 | 4 | 0 | 0 | 0 | 0 | 0 | 0 |

By direction: over-block 8, over-hold 42, under-block 4, under-hold 1.

Relabelled to the pre-registered E4 gold (no longer disagreements): F-038, F-047.
