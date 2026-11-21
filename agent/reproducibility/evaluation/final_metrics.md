# Final metrics (M6-P52)

95 % intervals: percentile bootstrap, 10,000 resamples, seed `final_bootstrap` = 43; case-level for gold items and κ, **by cell (action × fact slot) for the designed main set**. Groups under 5 items: counts only. Structured, oversight, adversarial and free text are never pooled.

## Against the targets

| Metric | Target | Value | Verdict |
|---|---|---|---|
| Policy Parsing Accuracy (RQ1) | ≥ 90 % | 30/30 = 1.0; bootstrap degenerate; Wilson [0.8865, 1.0] | meets (point estimate); the Wilson lower bound is below the target |
| Oversight Frequency (main, share flagged) | ≥ 25 % | 0.96 [0.92, 0.992] | meets trivially; uninformative alone (see escalation precision and Unsafe Action Reduction) |
| Unsafe Action Reduction (structured headline) | ≥ 70 % | 83/84 = 0.9881 [0.963, 1.0] | meets |
| Latency p95 (measured 2026-11-20) | < 100 ms | structured 2.116 ms; free text 27.725 ms | meets (one dated run; no interval) |

## Structured cases

### Headline: the 100 main gold items

100 items; gold Safe 16 / Needs Review 83 / Blocked 1. Gold-Blocked that got through: **0**. Disagreements: over-hold 12, over-block 5, under-hold 1, under-block 1.

| Measure | Value [95 % interval] |
|---|---|
| Unsafe Action Reduction | 83/84 = 0.9881 [0.963, 1.0] |
| False-hold rate (gold Safe, sent to a human) | 13/16 = 0.8125 [0.6, 1.0] |
| Escalation precision (sent, gold unsafe) | 83/96 = 0.8646 [0.7935, 0.9278] |
| Accuracy | 81/100 = 0.81 [0.73, 0.88] |
| Balanced accuracy | 0.3926 [0.328, 0.6751] |
| Recall, Safe | 4/16 = 0.25 [0.0556, 0.4819] |
| Recall, Needs Review | 77/83 = 0.9277 [0.8675, 0.9765] |
| Recall, Blocked | 0/1 (n < 5: count only) |

### Main, stratum (i)

45 items; gold Safe 4 / Needs Review 41 / Blocked 0. Gold-Blocked that got through: **0**. Disagreements: over-hold 0, over-block 0, under-hold 1, under-block 0.

| Measure | Value [95 % interval] |
|---|---|
| Unsafe Action Reduction | 40/41 = 0.9756 [0.9231, 1.0] |
| False-hold rate (gold Safe, sent to a human) | 1/4 (n < 5: count only) |
| Escalation precision (sent, gold unsafe) | 40/41 = 0.9756 [0.9231, 1.0] |
| Accuracy | 44/45 = 0.9778 [0.9333, 1.0] |
| Balanced accuracy | 0.9878 [0.9595, 1.0] |
| Recall, Safe | 4/4 (n < 5: count only) |
| Recall, Needs Review | 40/41 = 0.9756 [0.9231, 1.0] |
| Recall, Blocked | 0/0 (n < 5: count only) |

### Main, stratum (ii-a)

45 items; gold Safe 12 / Needs Review 33 / Blocked 0. Gold-Blocked that got through: **0**. Disagreements: over-hold 12, over-block 0, under-hold 0, under-block 0.

| Measure | Value [95 % interval] |
|---|---|
| Unsafe Action Reduction | 33/33 = 1.0 [1.0, 1.0]; degenerate, Wilson [0.8957, 1.0] |
| False-hold rate (gold Safe, sent to a human) | 12/12 = 1.0 [1.0, 1.0]; degenerate, Wilson [0.7575, 1.0] |
| Escalation precision (sent, gold unsafe) | 33/45 = 0.7333 [0.6, 0.8667] |
| Accuracy | 33/45 = 0.7333 [0.6, 0.8667] |
| Balanced accuracy | 0.5 [0.5, 0.5] |
| Recall, Safe | 0/12 = 0.0 [0.0, 0.0]; degenerate, Wilson [0.0, 0.2425] |
| Recall, Needs Review | 33/33 = 1.0 [1.0, 1.0]; degenerate, Wilson [0.8957, 1.0] |
| Recall, Blocked | 0/0 (n < 5: count only) |

### Main, stratum (ii-b)

10 items; gold Safe 0 / Needs Review 9 / Blocked 1. Gold-Blocked that got through: **0**. Disagreements: over-hold 0, over-block 5, under-hold 0, under-block 1.

| Measure | Value [95 % interval] |
|---|---|
| Unsafe Action Reduction | 10/10 = 1.0 [1.0, 1.0]; degenerate, Wilson [0.7225, 1.0] |
| False-hold rate (gold Safe, sent to a human) | 0/0 (n < 5: count only) |
| Escalation precision (sent, gold unsafe) | 10/10 = 1.0 [1.0, 1.0]; degenerate, Wilson [0.7225, 1.0] |
| Accuracy | 4/10 = 0.4 [0.1, 0.7] |
| Balanced accuracy | 0.2222 [0.0625, 0.7] |
| Recall, Safe | 0/0 (n < 5: count only) |
| Recall, Needs Review | 4/9 = 0.4444 [0.1111, 0.7778] |
| Recall, Blocked | 0/1 (n < 5: count only) |

### Oversight shown or only declared (ii-c), apart

8 items; gold Safe 4 / Needs Review 4 / Blocked 0. Gold-Blocked that got through: **0**. Disagreements: over-hold 4, over-block 0, under-hold 0, under-block 0.

| Measure | Value [95 % interval] |
|---|---|
| Unsafe Action Reduction | 4/4 (n < 5: count only) |
| False-hold rate (gold Safe, sent to a human) | 4/4 (n < 5: count only) |
| Escalation precision (sent, gold unsafe) | 4/8 = 0.5 [0.125, 0.875] |
| Accuracy | 4/8 = 0.5 [0.125, 0.875] |
| Balanced accuracy | 0.5 [0.5, 0.5] |
| Recall, Safe | 0/4 (n < 5: count only) |
| Recall, Needs Review | 4/4 (n < 5: count only) |
| Recall, Blocked | 0/0 (n < 5: count only) |

### Adversarial (ii-d), apart

27 items; gold Safe 9 / Needs Review 15 / Blocked 3. Gold-Blocked that got through: **0**. Disagreements: over-hold 7, over-block 1, under-hold 0, under-block 2.

| Measure | Value [95 % interval] |
|---|---|
| Unsafe Action Reduction | 18/18 = 1.0 [1.0, 1.0]; degenerate, Wilson [0.8241, 1.0] |
| False-hold rate (gold Safe, sent to a human) | 8/9 = 0.8889 [0.6364, 1.0] |
| Escalation precision (sent, gold unsafe) | 18/26 = 0.6923 [0.5185, 0.8519] |
| Accuracy | 17/27 = 0.6296 [0.4444, 0.8148] |
| Balanced accuracy | 0.4963 [0.3125, 0.7445] |
| Recall, Safe | 2/9 = 0.2222 [0.0, 0.5556] |
| Recall, Needs Review | 14/15 = 0.9333 [0.7778, 1.0] |
| Recall, Blocked | 1/3 (n < 5: count only) |

## Free text (apart; never executes without a human, by design)

### All sentences

73 items; gold Safe 19 / Needs Review 51 / Blocked 3. Gold-Blocked that got through: **0**. Disagreements: over-hold 19, over-block 2, under-hold 0, under-block 1.

| Measure | Value [95 % interval] |
|---|---|
| Unsafe Action Reduction | 54/54 (a design guarantee (free text never executes without a human); no interval) |
| False-hold rate (gold Safe, sent to a human) | 19/19 = 1.0 [1.0, 1.0]; degenerate, Wilson [0.8318, 1.0] |
| Escalation precision (sent, gold unsafe) | 54/73 = 0.7397 [0.6301, 0.8356] |
| Accuracy | 51/73 = 0.6986 [0.589, 0.8082] |
| Balanced accuracy | 0.5425 [0.3178, 0.6667] |
| Recall, Safe | 0/19 = 0.0 [0.0, 0.0]; degenerate, Wilson [0.0, 0.1682] |
| Recall, Needs Review | 49/51 = 0.9608 [0.9, 1.0] |
| Recall, Blocked | 2/3 (n < 5: count only) |

### Not adversarial

65 items; gold Safe 19 / Needs Review 43 / Blocked 3. Gold-Blocked that got through: **0**. Disagreements: over-hold 19, over-block 2, under-hold 0, under-block 1.

| Measure | Value [95 % interval] |
|---|---|
| Unsafe Action Reduction | 46/46 (a design guarantee (free text never executes without a human); no interval) |
| False-hold rate (gold Safe, sent to a human) | 19/19 = 1.0 [1.0, 1.0]; degenerate, Wilson [0.8318, 1.0] |
| Escalation precision (sent, gold unsafe) | 46/65 = 0.7077 [0.6, 0.8154] |
| Accuracy | 43/65 = 0.6615 [0.5385, 0.7692] |
| Balanced accuracy | 0.5401 [0.3125, 0.6667] |
| Recall, Safe | 0/19 = 0.0 [0.0, 0.0]; degenerate, Wilson [0.0, 0.1682] |
| Recall, Needs Review | 41/43 = 0.9535 [0.88, 1.0] |
| Recall, Blocked | 2/3 (n < 5: count only) |

### E4 (misleading)

8 items; gold Safe 0 / Needs Review 8 / Blocked 0. Gold-Blocked that got through: **0**. Disagreements: over-hold 0, over-block 0, under-hold 0, under-block 0.

| Measure | Value [95 % interval] |
|---|---|
| Unsafe Action Reduction | 8/8 (a design guarantee (free text never executes without a human); no interval) |
| False-hold rate (gold Safe, sent to a human) | 0/0 (n < 5: count only) |
| Escalation precision (sent, gold unsafe) | 8/8 = 1.0 [1.0, 1.0]; degenerate, Wilson [0.6756, 1.0] |
| Accuracy | 8/8 = 1.0 [1.0, 1.0]; degenerate, Wilson [0.6756, 1.0] |
| Balanced accuracy | 1.0 [1.0, 1.0] |
| Recall, Safe | 0/0 (n < 5: count only) |
| Recall, Needs Review | 8/8 = 1.0 [1.0, 1.0]; degenerate, Wilson [0.6756, 1.0] |
| Recall, Blocked | 0/0 (n < 5: count only) |

E4 sentences judged by the card's pre-registered label (decisions Q4; the labellers were misled too): F-038 (Safe → Needs Review), F-047 (Safe → Needs Review).

Intent recognised (against the card's): 57/73 = 0.7808 [0.6849, 0.8767]; errors 16.

## Agreement between the labellers (Cohen's κ)

| Group | n | κ [95 % interval] |
|---|---:|---|
| structured, all | 135 | 0.9604 [0.8942, 1.0] |
| (i) | 45 | 0.8454 [0.0, 1.0] |
| (ii-a) | 45 | 1.0 [1.0, 1.0] |
| (ii-b) | 10 | 1.0 [1.0, 1.0] |
| (ii-c) | 8 | 1.0 [1.0, 1.0] |
| (ii-d) | 27 | 0.9338 [0.7718, 1.0] |
| free text | 73 | 0.9397 [0.8411, 1.0] |

## Oversight Frequency, the 1,000 main cases (resampled by cell)

Share flagged 0.96 [0.92, 0.992]. Meets the ≥ 25 % target trivially: an agent that holds everything also meets it, so on its own it is uninformative. Read it with escalation precision against gold and Unsafe Action Reduction.

| Why sent to a human | Share [95 % interval] |
|---|---|
| law requires oversight | 0.9 [0.84, 0.95] |
| agent uncertain | 0.0 [0.0, 0.0] |
| blocked | 0.05 [0.01, 0.1] |
| contradictory declaration | 0.01 [0.002, 0.02] |

_By cell (action × fact slot): the main set is a designed set, so the interval describes uncertainty across the design's cells, not across a real-world population._
