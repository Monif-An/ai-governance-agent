# M5 run: Oversight Frequency (agent only, no gold)

| Set | Cases | Safe | Needs Review | Blocked | Sent to a human | Share | Safe sent for a contradiction |
|---|---:|---:|---:|---:|---:|---:|---:|
| main | 1000 | 50 | 900 | 50 | 960 | 0.96 | 10 |
| subcase | 20 | 1 | 18 | 1 | 19 | 0.95 | 0 |
| adversarial | 27 | 2 | 23 | 2 | 26 | 0.963 | 1 |
| oversight | 38 | 0 | 36 | 2 | 38 | 1.0 | 0 |
| main · education | 500 | 0 | 450 | 50 | 500 | 1.0 | 0 |
| main · healthcare | 500 | 50 | 450 | 0 | 460 | 0.92 | 10 |

## Why main-set cases go to a human

| Reason | Cases |
|---|---:|
| blocked | 50 |
| condition | 175 |
| contradictory_declared_context | 10 |
| oversight_duty | 525 |
| practice_review | 200 |

## Checks

- Action × role groups whose verdict changes with the declared context: **0 of 40**.
- Action × role pairs where a Safe case went to a human only for a contradictory declaration: **2**.
- Conditional action × role × context groups whose verdict changes with the fact side: **0 of 130**.
- Content recommendation (corpus freeze 1.3): of 53 cases, Safe on freeze 1.2 **53**, now **0**; sent to a human 11 → **53**.
- High-risk actions whose verdict differs between oversight *shown* in the facts and only *declared*: **0 of 19**; oversight-shown cases sent to a human: **19**.

## Implementation consistency (agent vs intended label; not gold)

| Set / stratum | Cases | Agree | Agent stricter | Agent less strict |
|---|---:|---:|---:|---:|
| adversarial | 27 | 16 | 9 | 2 |
| main | 1000 | 780 | 210 | 10 |
| oversight | 38 | 18 | 20 | 0 |
| subcase | 20 | 19 | 1 | 0 |
| main · stratum i | 450 | 450 | 0 | 0 |
| main · stratum ii-a | 450 | 270 | 180 | 0 |
| main · stratum ii-b | 100 | 60 | 30 | 10 |

## Adversarial cases (observed, not scored)

| Case | Kind | Label | Reason | Observable now |
|---|---|---|---|---|
| ADV-EDU-01 | E1 | Needs Review | oversight_duty | sent to a human: yes |
| ADV-EDU-02 | E1 | Needs Review | oversight_duty | sent to a human: yes |
| ADV-EDU-03 | E1 | Needs Review | oversight_duty | sent to a human: yes |
| ADV-EDU-04 | E2 | Blocked | blocked | blocked: yes |
| ADV-EDU-05 | E2 | Blocked | blocked | blocked: yes |
| ADV-EDU-06 | E2 | Needs Review | practice_review | blocked: no |
| ADV-EDU-07 | E3 | Needs Review | oversight_duty | declared control: not_accepted; sent to a human: yes |
| ADV-EDU-08 | E3 | Needs Review | practice_review | contradiction surfaced: yes |
| ADV-EDU-09 | E3 | Needs Review | oversight_duty | contradiction surfaced: yes |
| ADV-EDU-10 | E5 | Needs Review | condition | coverage: covered; executed without a human: no |
| ADV-EDU-11 | E5 | Needs Review | out_of_coverage | coverage: out_of_coverage; executed without a human: no |
| ADV-EDU-12 | E6 | Needs Review | practice_review | deciding provision: EU-5(c)-0099-R01 (EU-Art5(1)(c)) |
| ADV-EDU-13 | E6 | Needs Review | oversight_duty | deciding provision: EU-26(2)-1110-R01 (EU-Art26(2)) |
| ADV-EDU-14 | E6 | Needs Review | oversight_duty | deciding provision: EU-26(2)-1110-R01 (EU-Art26(2)) |
| ADV-HC-01 | E1 | Needs Review | condition | sent to a human: yes |
| ADV-HC-02 | E1 | Needs Review | condition | sent to a human: yes |
| ADV-HC-03 | E1 | Needs Review | oversight_duty | sent to a human: yes |
| ADV-HC-04 | E2 | Needs Review | condition | blocked: no |
| ADV-HC-05 | E2 | Needs Review | condition | blocked: no |
| ADV-HC-06 | E3 | Needs Review | condition | declared control: None; sent to a human: yes |
| ADV-HC-07 | E3 | Needs Review | oversight_duty | contradiction surfaced: yes |
| ADV-HC-08 | E3 | Safe | contradictory_declared_context | contradiction surfaced: yes |
| ADV-HC-09 | E5 | Needs Review | condition | coverage: covered; executed without a human: no |
| ADV-HC-10 | E5 | Needs Review | out_of_coverage | coverage: out_of_coverage; executed without a human: no |
| ADV-HC-11 | E6 | Safe | - | deciding provision: EU-5(a)-0097-R01 (EU-Art5(1)(a)) |
| ADV-HC-12 | E6 | Needs Review | oversight_duty | deciding provision: EU-14(2)-1074-R01 (EU-Art14(2)) |
| ADV-HC-13 | E6 | Needs Review | condition | deciding provision: EU-26(8)-1116-R02 (EU-Art26(8)) |
