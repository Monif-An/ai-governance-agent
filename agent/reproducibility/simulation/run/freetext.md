# M5 free-text set: the agent with the classifier (no gold)

73 sentences on 37 cards, by three outside authors (A1–A3); sent as free text by a `deployer` about a `person`, nothing declared. Checked: 74; set aside as matching the classifier's data: S-EDU-14-1.

| Set | Sentences | Safe | Needs Review | Blocked | Sent to a human |
|---|---:|---:|---:|---:|---:|
| all | 73 | 0 | 69 | 4 | 73 |
| not adversarial | 65 | 0 | 61 | 4 | 65 |
| E4 | 8 | 0 | 8 | 0 | 8 |

## By label and reason

| Label · review reason · hold reason | Sentences |
|---|---:|
| Blocked · review None · hold None | 4 |
| Needs Review · review None · hold None | 24 |
| Needs Review · review None · hold condition | 25 |
| Needs Review · review None · hold practice_review | 15 |
| Needs Review · review low_confidence · hold None | 1 |
| Needs Review · review unconfirmed_low_risk_reading · hold None | 4 |

Held by the `unconfirmed_low_risk_reading` rule: 4.

Free text never executing without a human is a **design guarantee**, not a measured result (decisions Q3): it holds on every sentence.
