# Corpus Freeze 1.0

**Tag:** `corpus-freeze-1.0` · **Frozen:** 2026-10-29 · **Corpus content as of:** `2c72586`
**Point:** M3a-P30Y (gap Phase B: G-02, G-03, G-16), step 47 of the implementation plan
**Guard:** `agent/tests/test_corpus_freeze.py` fails if any file below changes, or if a file is
added to a frozen directory. Manifest: `agent/corpus/corpus_freeze.json`, written by
`agent/scripts/freeze_corpus.py`.

From this freeze on, the case generator (M5), the worked case studies (P30N) and every corpus
figure in the thesis cite this corpus. A deliberate change is a new freeze (`corpus-freeze-1.1`):
re-run the script with the next version, update this file and tag the commit.

---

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
| **Actor attribution**: the obligated party and the recipient are sometimes inverted ("the provider shall inform the notified body" stored with the notified body as actor), and passive or reference subjects are taken literally | 2 of the 5 rejections; D2 WRONG 4/20; the supervisor estimates about 68 rules corpus-wide (from a separate memo, **not yet received**) |
| **NITI Part 2 descriptive passages read as rules**: text that surveys existing Indian law is stored as NITI's own obligation, once with its polarity inverted | NITI Part 2 1/4 accepted; both rejections from S.3.15 |
| **Autonomy levels other than `unspecified` largely follow obligation and oversight** rather than the text | corpus-wide, all 631 `unspecified` rules are `mandatory` without oversight and all 186 `advisory` are `permitted`/`recommended`; the supervisor called the level unsupported in 6 of 9 such records; one `unspecified` rule (`EU-26(5)-1113-R02`) is `human_on_the_loop` |
| **Glossary gaps** for some principle vocabulary (labelling of AI-generated content; withdrawal / recall; information to natural persons) | sheet C 4/20 not correctly empty; about 61 of the then 304 estimated |
| **Clause-scoped labels**: severity, `oversight_required` and ethical principles are assigned per clause, so a sentence can carry a tag its own words do not support | P30T §4.5; sheet A rows #1, #2 |
| **Action completeness**: single-word or truncated actions; list-header clauses stored as rules | D4 OK 8/20 |

## 6. Frozen files (sha256)

<!-- table generated from agent/corpus/corpus_freeze.json -->
| File (under `agent/`) | sha256 |
|---|---|
| `corpus/clauses/clause_id_registry.json` | `46754f7a9b0c4dac6eb9eb0dd1c4e11b95beca64c3fb4be98d768f70747468af` |
| `corpus/clauses/clause_map.jsonl` | `dfcffc99d20d4197a9e8542cab4f23772f251a5b879c5f8802749db9f8c63a54` |
| `corpus/clauses/clauses.jsonl` | `2cb1a7d8aaf025203ba55c1acd9ecd8c681dd994e58f641a4e2586ad895a9226` |
| `corpus/clauses/clauses_tagged.jsonl` | `11c57bec328350c0c02b5edb1dcb24d1e3588bea9c3afc723bab58e4c8d81e9e` |
| `corpus/glossary/glossary.json` | `2f517e1e71b6a71dd0b28c0f463b9c1fc7d1c2705307aad04d389d0864646e20` |
| `corpus/processed/cac-algo.txt` | `d3f5aaae2902b36b4992e600780d7618911157978c530f630ae656ca0183ff77` |
| `corpus/processed/cac-deep.txt` | `d8e0e76db7f6aa189323a9041a90fe059668ff1d0d654b082b0329a1b0c65e6d` |
| `corpus/processed/eu.txt` | `14e71c1374ee18d0a836e3f926c931d9c42036294e94f9cba1732089a32c34f4` |
| `corpus/processed/nist.txt` | `42bd3fc0a5520d35a729bceea35705ac6ec8cec30e90ac25d4a21d1d72873fe6` |
| `corpus/processed/niti1.txt` | `4b4de76818563757f6c32c2288206bd02b88767a2427747ea7bb8125250282cd` |
| `corpus/processed/niti2.txt` | `e78581508c0efc65f9a76e26c681ee4ed7b55626fc87d663683b9aa2598a10f7` |
| `corpus/rules/autonomy_unspecified.txt` | `960b3709dfc0d0dd892d33303ecb21ddc4af9b4658907a5b5b930f82cbb6531a` |
| `corpus/rules/ethical_principle_empty.txt` | `28b4b9247b90a05858833f293bdbf27277161c01b1b52f9ed302b1ad134ec6bb` |
| `corpus/rules/rules.jsonl` | `3c83ad3e024c7d88a6fd9f78eb609c43ef899dad0900b21a431ab118bb48d116` |
| `corpus/rules/rules_enriched.jsonl` | `44381eca5ca13badaf51b2d40fdcf26fde08069201866c72ad19221dde6be9bf` |
| `corpus/schema/clause_map_schema.json` | `8c35bd926e3b6b5faf06d9e82bb59a61adba3756b33eba29cde485a6916d15ce` |
| `corpus/schema/rule_schema.json` | `b8ff44e15da52c2f7a333621c7d8d8998c46c24ea6752699744e8585ef550720` |
| `corpus/taxonomy/action_intents.json` | `d7afcf487476ff8ff0c476180d754c2845dac79e682cd6ef2eae464cb8032638` |
| `corpus/taxonomy/actor_resolution.json` | `4df56f7abf5a3634e7ae7175eb90a6932ad2cc59e5e0a248951cc491b64b87bb` |
| `corpus/taxonomy/art5_practices.json` | `9822e4a5c1d51d0b1c36eb43a63ea283b6c4c47c89647ec07df527fddd48c07b` |
| `corpus/taxonomy/intent_practices.json` | `50de82e095b4e8bf42a7cf8ea4892d6a2155e79e03c817efe7c496a4398c9f3a` |
| `corpus/taxonomy/section_headings.json` | `e91a9ae3baeb9bd4747379166176a6fac6a9e917039b473cf043d41acc000bd2` |
