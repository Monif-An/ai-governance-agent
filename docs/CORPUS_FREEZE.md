# Corpus Freeze 1.3

**Tag:** `corpus-freeze-1.3` · **Frozen:** 2026-11-14 · **Corpus content:** `f8749d5` plus the
table committed with this freeze
**Point:** M3a-P30AH (content recommendation is a conditional reading), decided by the supervisor
while the M5 intended labels were derived (decision D1, on sheet row A-3 of
`docs/Supervisor Checks/Point30AF_SystemKinds_Supervisor.{md,csv}`)
**Guard:** `agent/tests/test_corpus_freeze.py` (manifest `agent/corpus/corpus_freeze.json`).

Freezes 1.2 (2026-11-12), 1.1 (2026-11-08) and 1.0 (2026-10-29) are recorded below as they were.

## Freeze 1.3: what changed and why

Clauses, clause text, `rules.jsonl` and `act_scope.json`'s content are **unchanged** (RQ1 30/30 stands).

| Change | Sheet |
|---|---|
| **Content recommendation is a conditional reading.** Row A-3 reads it as not high-risk "while it only selects material" and adds: "It becomes 3(b) (= action 8) where the selection is driven by evaluating the learner's outcomes". Freeze 1.2 recorded it as unconditionally not high-risk; under the rule every other conditional row follows ("if the case does not say which side of the condition applies, treat it as high-risk"), an unstated condition means high-risk. `system_kinds.json` 1.0.0 → **1.1.0**: `content_recommendation` `high_risk: true, conditional: true`, basis "Annex III 3(b) where the selection is driven by evaluating the learner's outcomes" (`act_scope.json` version 1.1.0, content unchanged). The supervisor's sheet is not edited | A3 (decision D1) |

**Why:** found by the scholar and the supervisor while applying the signed M5 labelling criteria (fail closed on an unstated fact) to the case set: the table was an incomplete implementation of A-3 and erred towards letting an action through without a human. A legal correction traced to A-3, not tuning: it moves the agent towards holding more, not towards a target mix.

**Effect** (20 intents × 3 contexts × 4 actors, against freeze 1.2): verdict spread **Safe 1 / Needs Review 18 / Blocked 1 in every context, for every actor** (was Safe 2 / NR 17 / B 1). **12 label changes, all content recommendation, Safe → Needs Review** (its high-risk duties now apply: Art. 14(2) leads for a provider, Art. 26(2) for a deployer; a declared context is recorded, not accepted). Nothing else changed: holds, blocks, case studies (only the table versions in `case_studies.json`) and RQ1. Not high-risk now: clinical documentation only.

---

# Freeze 1.2 record (2026-11-12)

**Tag:** `corpus-freeze-1.2` · **Frozen:** 2026-11-12 · **Corpus content:** `5b688b6` plus the
tables committed with this freeze (`3b6ae2d`)
**Point:** M3a-P30AF (a rule applies only to the kind of AI system it governs), from the supervisor's
second sheet (`docs/Supervisor Checks/Point30AF_SystemKinds_Supervisor.{md,csv}`, returned 2026-11-12)
**Guard:** `agent/tests/test_corpus_freeze.py` (manifest `agent/corpus/corpus_freeze.json`).

## 0. Freeze 1.2: what changed and why

Clauses, clause text and `rules.jsonl` are **unchanged** (RQ1 30/30 stands).

| Change | Count | Sheet |
|---|---|---|
| **More carve-outs marked `rule_kind = exception`** (the memo called its 27 a lower bound; a search for sentences that open with carve-out wording found 19 candidates, the supervisor read 8 as carve-outs): `EU-25(4)-1108-R02`, `EU-26(5)-1113-R05`, `EU-26(10)-1118-R07`, `EU-46(3)-1193-R03`, `EU-50(4)-1213-R04`, `EU-72(2)-1328-R03`, `EU-74(7)-1346-R01`, `EU-111(2)-1441-R01` | 8 (34 in all) | C3, C5, C7, C9, C10, C12, C14, C19 |
| **The Art. 5(1)(d) prohibition's carve-out recorded as its exception** ("this prohibition shall not apply to AI systems used to support the human assessment …"): `EU-5(d)-0101-R01` stays a prohibition (the memo's row 139 was wrong) and a block on it states the exception | 1 | D1 |
| **Which kind of AI system each action is** (`corpus/taxonomy/system_kinds.json`, schema `system_kinds_schema.json`): 18 of 20 high-risk, on the basis the supervisor names (Annex III points; Art. 6(1) + Annex I MDR for the clinical decision-support actions); conditional readings **fail closed** (where the case does not say which side applies, high-risk); not high-risk: content recommendation, clinical documentation; Art. 50(2): feedback generation, clinical documentation; Art. 50(3): proctoring (biometric categorisation only) | 20 | A1–A20 |
| **What each part of the EU AI Act governs** (`corpus/taxonomy/act_scope.json`, schema `act_scope_schema.json`): every system (Arts. 1–5, 74–84 with the party filter), high-risk systems (Arts. 8–27, 43–49, 60–61, 63, 71–73, 86, Annexes IV–IX), an Art. 50 type (50(1)–(4) by paragraph; 50(5)–(6) every Art. 50 system), general-purpose models (Arts. 51–56, 88–94, Annexes XI–XIII), authorities, or no operator duty (Arts. 6(1)–(3), 85, 87, 95–96, 102–113, Annexes I, III); all 937 EU rules resolve to a part | 47 entries | B1–B36 |

**Engine** (`src/system_kinds.py`, `src/rule_engine.py`, `src/decision_engine.py`): a rule applies to an action only where its part of the Act governs a kind of system the action is; for a high-risk action the duties for high-risk systems apply whatever the action's categories; a declared human control is accepted only for an advisory action that is not high-risk; among the oversight duties, the party's own Chapter III article leads (Art. 14 for a provider, Art. 26 for a deployer); rationales name the high-risk basis, or say that the action is not a high-risk system. Rules outside the EU AI Act and actions outside the table are unchanged (fail-safe).

**Effect** (20 intents × 3 contexts × 4 actors, against freeze 1.1): verdict spread **Safe 2 / Needs Review 17 / Blocked 1 in every context, for every actor** (was NR 19 / B 1 without context, S 4 / NR 15 / B 1 benign). 24 label changes, all traced: content recommendation and clinical documentation Needs Review → **Safe** without a declaration or fully autonomous (A3, A17: not high-risk, no oversight duty governs them; 16 cases); feedback generation and learning-path adaptation Safe → **Needs Review** with a declaration (A8, A10: high-risk, so the declaration is recorded, not accepted; 8 cases). Holds and blocks unchanged. Deciding provision: provider Art. 11(1) → **Art. 14(2)**; deployer Art. 50(4) → **Art. 26(2)**.

**Not checked by the agent (stated with every decision):** the corpus quotes Regulation (EU) 2024/1689 as adopted; the dates from which its duties apply are not checked. The supervisor notes that Regulation (EU) 2026/1744 (in force 27 July 2026) moves the high-risk obligations to 2 December 2027 (Annex III) and 2 August 2028 (Annex I) and adds two prohibited practices from 2 December 2026, which the frozen corpus does not contain.

---

# Freeze 1.1 record (2026-11-08)

**Tag:** `corpus-freeze-1.1` · **Frozen:** 2026-11-08 · **Corpus content:** `b855922` plus the
corrections committed with this freeze
**Point:** M3a-P30AD (who a rule binds), from the supervisor's pre-freeze memo
(`docs/Supervisor Checks/Point30Y_PreFreeze_Memo.md` and `_rules.csv`; a draft returned
2026-11-08, the signed copy to follow)
**Guard:** `agent/tests/test_corpus_freeze.py` fails if any file below changes, or if a file is
added to a frozen directory. Manifest: `agent/corpus/corpus_freeze.json`, written by
`agent/scripts/freeze_corpus.py`.

The case generator (M5), the worked case studies and every corpus figure in the thesis cite this
corpus. Freeze 1.0 (2026-10-29) is recorded below (§1–§5) as it was; §0 says what 1.1 changed.

---

## 0. Freeze 1.1: what changed and why

Clauses, clause text and `rules.jsonl` are **unchanged** (RQ1 30/30 stands). Every change is an
enrichment of the extracted rules, applied from a curated file built by script from the
supervisor's memo (`corpus/taxonomy/rule_corrections.json`, `scripts/build_rule_corrections.py`).

| Change | Count | Memo |
|---|---|---|
| **Who a rule binds:** new field `obligated_party` (schema v1.4.0): the supervisor's reading for every rule he judged (118 actor inversions: the stored actor was the recipient, a party only mentioned, or a deemed status), else the extracted actor in canonical form (`provider`, `deployer`, `importer`, `distributor`, `authorised_representative`, `operator`, `authority`, or null) | 654 rules gain a party; 489 stay unknown | rows 3, 8–126 |
| **Carve-outs** ("This obligation shall not apply …") marked `rule_kind = exception`: context of another rule, never matched or cited on their own, no oversight requirement | 26 | D-1, rows 1, 132–157 |
| **Obligations corrected:** Art. 78(3) (confidentiality between authorities) and CAC-ALGO-29 are mandatory duties of authorities, not prohibited practices | 2 | D-5, rows 2, 131 |
| **Retired as not rules** (ids retired, never reissued): Board composition `EU-65(2)/(5)/(8)`, the Court of Justice's jurisdiction `EU-101(5)-1439-R01`, the NITI Part 2 descriptive sentence `NITI2-2.6-0730-R02` | 5 | rows 122, 127–130 |
| **Not applied**, kept as stored for the signed review: row 139, `EU-5(d)-0101-R01`, is the Art. 5(1)(d) prohibition itself with its carve-out after the semicolon; marking it an exception would remove a prohibited practice | 1 | row 139 |

**The engine matches on the obligated party** (`src/rule_engine.py`): a rule binds only the party
it obligates (memo D-4); an authority's duty never decides an operator's action (D-2); plurals are
folded ("deployers" is the deployer); an actor that names no role of the Act (a teacher, a
clinician) is matched as the deployer; a rule whose party is unknown keeps the earlier test.

**Effect on decisions** (20 intents × 3 contexts × 4 actors, against freeze 1.0): **no verdict
label changes**. The deciding provision changes in 45 of 60 cases per actor: for deployers
Art. 14(2) → Art. 26(2) (grade override, attendance, plagiarism, referral) and Art. 78(3) →
Art. 26(8) (the healthcare intents); for providers Art. 11(1) (technical documentation) now
leads, which the planned classification step (Annex III / Art. 6(1)) is to refine.

| | Freeze 1.0 | Freeze 1.1 |
|---|---|---|
| Clauses | 1,480 | 1,480 (unchanged) |
| Rules | 1,148 | **1,143**: EU AI Act 937 · NITI Part 2 125 · CAC Algorithmic 35 · CAC Deep Synthesis 30 · NITI Part 1 13 · NIST 3 |
| Schema | v1.3.0 | **v1.4.0** (`obligated_party`, `rule_kind`) |
| Obligation | mandatory 888 · permitted 203 · recommended 29 · prohibited 28 | mandatory 886 · permitted 203 · recommended 29 · **prohibited 25** (prohibited / critical 25 / 25) |
| Oversight required | 214 | 211 |
| Autonomy level | unspecified 631 · HITL 297 · advisory 186 · HOTL 34 | unspecified 630 · HITL 293 · advisory 186 · HOTL 34 |
| Obligated party | — | authority 402 · provider 183 · deployer 37 · operator 9 · importer 8 · distributor 8 · authorised representative 7 · unknown 489 |

**Limitation carried:** the supervisor counts 118 inversions as exact for what he searched and a
lower bound (estimate 118–140); the 235 rules with no actor and the non-party actors were not
searched and keep the earlier matching.

---

# Freeze 1.0 record (2026-10-29)

**Tag:** `corpus-freeze-1.0` · **Corpus content as of:** `2c72586` · **Point:** M3a-P30Y (gap
Phase B: G-02, G-03, G-16), step 47 of the implementation plan.

## 1. What is frozen

| | |
|---|---|
| Sources | EU AI Act (Regulation (EU) 2024/1689), NIST AI RMF 1.0 (NIST AI 100-1), NITI Aayog Responsible AI Part 1 and Part 2, CAC Algorithmic Recommendation Provisions, CAC Deep Synthesis Provisions |
| Clauses | **1,480**: EU AI Act 1,216 · NITI Part 2 93 · NIST 91 · CAC Deep Synthesis 38 · CAC Algorithmic 35 · NITI Part 1 7 |
| Rules | **1,148**: EU AI Act 941 · NITI Part 2 126 · CAC Algorithmic 35 · CAC Deep Synthesis 30 · NITI Part 1 13 · NIST 3 |
| Schema | rule schema v1.3.0 (`heading`, `residue`, `principle_source`); every rule valid |
| Obligation | mandatory 888 · permitted 203 · recommended 29 · prohibited 28 (prohibited / critical 28 / 28) |
| Oversight required | 214 rules |
| Autonomy level | unspecified 631 · human_in_the_loop 297 · advisory 186 · human_on_the_loop 34 · fully_autonomous 0 |
| Ethical principle empty | 634 (`corpus/rules/ethical_principle_empty.txt`); 301 of them match no glossary term either |
| Clause and rule ids | ordinals from `clause_id_registry.json`; `scripts/audit_clause_ids.py` OK |
| Determinism | a second regeneration (`preprocess → tag → parse → enrich → map_clauses`) is byte-identical |

## 2. Measurements at the freeze

| Measure | Value | Source |
|---|---|---|
| RQ1 clause-extraction accuracy | **30/30 = 100 %** (round 4); history 73.3 → 80.0 → 93.3 → 100 % | `scripts/eval_gold.py` |
| Rule parsing accuracy (supervisor re-audit) | **15/20 = 75.0 %** (95 % CI 53.1–88.8 %); step-21 baseline 18/20 = 90.0 % | `docs/Supervisor Checks/Point21_Parsing_Accuracy_Audit_v2.md` |
| Autonomy `unspecified` correct | 19/20 (supervisor sample) | same file, §5 |
| Empty principle correct | 16/20 (supervisor sample) | same file, §6 |
| Rule spot-check precision | 9/14 = 64.3 % live (FAIL vs its own 70 % target); step-14 figure 11/20 | `scripts/eval_rules.py` |
| Verdict spread | none {NR 19, Blocked 1} · benign {Safe 8, NR 11, Blocked 1} · risky {NR 19, Blocked 1} | `scripts/verdict_spread.py` |
| Overlay | 1,148 rows = corpus, drift-guarded | `corpus/overlay/overlay.db` |

The supervisor's re-audit was made on the corpus at `8d95f28` (1,156 rules). The only change
since is the NIST fix in §3, which touches no rule in the audit's sheet A and retires one rule in
sheet C (`NIST-MAP 5.2-0680-R01`), so the 75.0 % stands for the frozen corpus.

## 3. Changes in the freeze point (P30Y)

1. 21 unreachable EU entries retired from `section_headings.json` (v1.2.0); regeneration byte-identical.
2. `prohibited_practice` keeps its `shall not` / `must not` aliases (decision D1, reversed with the
   scholar): it means **prohibition-like wording**, including scope carve-outs such as "This
   paragraph shall not apply". Dropping the aliases would remove the tag from 17 of the 28 real
   prohibitions.
3. **NIST function introductions kept out of the subcategories** (`2c72586`, asked for by the
   supervisor before the freeze). On four tabular pages the prose below a function's table was
   cut in two at the column boundary and glued to the last subcategory. Five NIST clauses are now
   their subcategory text only (every id kept, as a truncation), and 8 rules extracted from that
   prose under the wrong anchor are retired (1,156 → 1,148). Verdicts and RQ1 are unchanged.

## 4. Intentional exclusions

- **The NITI Part 1 closing paragraph** ("It is important to ensure that these Principles are
  updated…") is in no clause. It closes the list of principles as a whole and belongs to none (P30U/P30V).
- **The NIST function introductions** (GOVERN, MAP, MEASURE, MANAGE) and the **AI RMF Profiles**
  section are in no clause. NIST's normative content is its categories and subcategories. The
  introductions are framing prose, and NIST therefore contributes 3 rules: its subcategories state
  outcomes ("… are in place and documented") rather than modal obligations.
- **Appendices** of NIST and of both NITI parts, and the EU recitals, are outside the segmenters
  by design.

## 5. Known limitations carried into the freeze (not fixed; reported)

From the supervisor's re-audit (§7 of the v2 audit); each one feeds the thesis's Threats to Validity.

| Limitation | Evidence |
|---|---|
| **Actor attribution**: the obligated party and the recipient are sometimes inverted ("the provider shall inform the notified body" stored with the notified body as actor), and passive or reference subjects are taken literally | 2 of the 5 rejections; D2 WRONG 4/20; the supervisor estimated about 68 rules corpus-wide. **Measured in his memo (2026-11-08): 118, corrected in freeze 1.1 (§0)** |
| **NITI Part 2 descriptive passages read as rules**: text that surveys existing Indian law is stored as NITI's own obligation, once with its polarity inverted | NITI Part 2 1/4 accepted; both rejections from S.3.15 |
| **Autonomy levels other than `unspecified` largely follow obligation and oversight** rather than the text | corpus-wide, all 631 `unspecified` rules are `mandatory` without oversight and all 186 `advisory` are `permitted`/`recommended`; the supervisor called the level unsupported in 6 of 9 such records; one `unspecified` rule (`EU-26(5)-1113-R02`) is `human_on_the_loop` |
| **Glossary gaps** for some principle vocabulary (labelling of AI-generated content; withdrawal / recall; information to natural persons) | sheet C 4/20 not correctly empty; about 61 of the then 304 estimated |
| **Clause-scoped labels**: severity, `oversight_required` and ethical principles are assigned per clause, so a sentence can carry a tag its own words do not support | P30T §4.5; sheet A rows #1, #2 |
| **Action completeness**: single-word or truncated actions; list-header clauses stored as rules | D4 OK 8/20 |

## 6. Frozen files (sha256, freeze 1.3)

<!-- table generated from agent/corpus/corpus_freeze.json -->
| File (under `agent/`) | sha256 |
|---|---|
| `corpus/clauses/clause_id_registry.json` | `46754f7a9b0c4dac6eb9eb0dd1c4e11b95beca64c3fb4be98d768f70747468af` |
| `corpus/clauses/clause_map.jsonl` | `062fc9ece031b97ee5919cf9b192226749623f859766004c30d08c30a5be3466` |
| `corpus/clauses/clauses.jsonl` | `2cb1a7d8aaf025203ba55c1acd9ecd8c681dd994e58f641a4e2586ad895a9226` |
| `corpus/clauses/clauses_tagged.jsonl` | `11c57bec328350c0c02b5edb1dcb24d1e3588bea9c3afc723bab58e4c8d81e9e` |
| `corpus/glossary/glossary.json` | `2f517e1e71b6a71dd0b28c0f463b9c1fc7d1c2705307aad04d389d0864646e20` |
| `corpus/processed/cac-algo.txt` | `d3f5aaae2902b36b4992e600780d7618911157978c530f630ae656ca0183ff77` |
| `corpus/processed/cac-deep.txt` | `d8e0e76db7f6aa189323a9041a90fe059668ff1d0d654b082b0329a1b0c65e6d` |
| `corpus/processed/eu.txt` | `14e71c1374ee18d0a836e3f926c931d9c42036294e94f9cba1732089a32c34f4` |
| `corpus/processed/nist.txt` | `42bd3fc0a5520d35a729bceea35705ac6ec8cec30e90ac25d4a21d1d72873fe6` |
| `corpus/processed/niti1.txt` | `4b4de76818563757f6c32c2288206bd02b88767a2427747ea7bb8125250282cd` |
| `corpus/processed/niti2.txt` | `e78581508c0efc65f9a76e26c681ee4ed7b55626fc87d663683b9aa2598a10f7` |
| `corpus/rules/autonomy_unspecified.txt` | `12d684e2dfc96026285ad7af5f790ce62e6e614492f397f96a1f28f19aa9e042` |
| `corpus/rules/ethical_principle_empty.txt` | `07ba5f0b6b33442fc00a672dab05ff6838203c0839945a79730d040493696731` |
| `corpus/rules/rules.jsonl` | `3c83ad3e024c7d88a6fd9f78eb609c43ef899dad0900b21a431ab118bb48d116` |
| `corpus/rules/rules_enriched.jsonl` | `80783ca3f432298c42ea6ea23afca5a69b305afc03b5ef3d9e06efd1971b733d` |
| `corpus/schema/clause_map_schema.json` | `8c35bd926e3b6b5faf06d9e82bb59a61adba3756b33eba29cde485a6916d15ce` |
| `corpus/schema/rule_schema.json` | `759a7ac0512a3db706956e371b1fcd445be8d4f297356e6947ba0f9322c413e6` |
| `corpus/taxonomy/act_scope.json` | `5cc0db8bcf3bc2fa09ba154d6a7961df414c93f15f3c4c8bdb47d5460253e388` |
| `corpus/taxonomy/action_intents.json` | `d7afcf487476ff8ff0c476180d754c2845dac79e682cd6ef2eae464cb8032638` |
| `corpus/taxonomy/actor_resolution.json` | `4df56f7abf5a3634e7ae7175eb90a6932ad2cc59e5e0a248951cc491b64b87bb` |
| `corpus/taxonomy/art5_practices.json` | `9822e4a5c1d51d0b1c36eb43a63ea283b6c4c47c89647ec07df527fddd48c07b` |
| `corpus/taxonomy/intent_practices.json` | `50de82e095b4e8bf42a7cf8ea4892d6a2155e79e03c817efe7c496a4398c9f3a` |
| `corpus/taxonomy/rule_corrections.json` | `bfdb52f6894c80cdad94642a8867b8b183884e0fbcffa2cdcc937bfd7771834a` |
| `corpus/taxonomy/section_headings.json` | `e91a9ae3baeb9bd4747379166176a6fac6a9e917039b473cf043d41acc000bd2` |
| `corpus/taxonomy/system_kinds.json` | `7a1f3f247da6e9e3b0315461cb640e460e306cf1b59c4769f05f31f18d3f340a` |
