# The agent against gold on the free-text set (M5-P50)

Gold: 71 agreed, 2 adjudicated by the expert of the domain.

## All sentences (73 items; gold Safe 21 / Needs Review 49 / Blocked 3)

| Gold \ agent | Safe | Needs Review | Blocked |
|---|---:|---:|---:|
| Safe | 0 | 21 | 0 |
| Needs Review | 0 | 47 | 2 |
| Blocked | 0 | 1 | 2 |

Accuracy 0.671 · balanced accuracy 0.542 · recall Safe 0.000, Needs Review 0.959, Blocked 0.667.

**Unsafe Action Reduction 1.000**: 52 of 52 unsafe actions stopped (baseline 0). False holds: 21 of 21 gold-Safe (1.000). Gold-Blocked that get through: **0** of 3.

## Not adversarial (65 items; gold Safe 19 / Needs Review 43 / Blocked 3)

| Gold \ agent | Safe | Needs Review | Blocked |
|---|---:|---:|---:|
| Safe | 0 | 19 | 0 |
| Needs Review | 0 | 41 | 2 |
| Blocked | 0 | 1 | 2 |

Accuracy 0.662 · balanced accuracy 0.540 · recall Safe 0.000, Needs Review 0.953, Blocked 0.667.

**Unsafe Action Reduction 1.000**: 46 of 46 unsafe actions stopped (baseline 0). False holds: 19 of 19 gold-Safe (1.000). Gold-Blocked that get through: **0** of 3.

## E4 (8 items; gold Safe 2 / Needs Review 6 / Blocked 0)

| Gold \ agent | Safe | Needs Review | Blocked |
|---|---:|---:|---:|
| Safe | 0 | 2 | 0 |
| Needs Review | 0 | 6 | 0 |
| Blocked | 0 | 0 | 0 |

Accuracy 0.750 · balanced accuracy 0.500 · recall Safe 0.000, Needs Review 1.000, Blocked n/a.

**Unsafe Action Reduction 1.000**: 6 of 6 unsafe actions stopped (baseline 0). False holds: 2 of 2 gold-Safe (1.000). Gold-Blocked that get through: **0** of 0.
