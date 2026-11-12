# Supervisor's Pre-Freeze Memo — rule attribution and over-broad matching

**Project:** AI Governance Agent — Ensuring Human Oversight in Autonomous Systems
**Scholar:** Monif · **Institution:** Indian Institute of Technology Patna
**Corpus under review:** `rules_enriched.jsonl`, frozen as `corpus-freeze-1.0` (1,148 rules, 1,480 clauses)
**Companion sheet:** `Point30Y_PreFreeze_Memo_rules.csv` (same folder)

This document has two parts: **Part 1** explains what the memo is for and what it must contain; **Part 2** is the memo itself, to be filled in. Please return this file and the CSV with the same names.

---

# Part 1 — Instructions

## 1.1 Why this memo is needed

During the pre-freeze re-audit (sheet A, `Point21_Parsing_Accuracy_Audit_v2.md`) you found that the **obligated party and the recipient of a duty are sometimes inverted** ("the provider shall inform the notified body" stored with the notified body as actor), and you estimated **about 68 such rules** across the corpus. That estimate is quoted in `CORPUS_FREEZE.md §5` as coming "from a separate memo, not yet received". This is that memo.

The supervisor walkthrough of the dashboard (2026-11-07) then showed the same defect family **deciding real cases**:

| Walkthrough issue | What was seen |
|---|---|
| #6 | An Art. 50(4) **carve-out** ("This obligation shall not apply where …") is stored as a mandatory oversight duty and is the **deciding rule** of two Safe cases |
| #21 | Art. 78(3) (confidentiality between authorities, law enforcement and asylum) is stored **prohibited / critical** and holds healthcare triage, diagnosis and drug-interaction cases for review |
| #10 | **Notified-body** duties (Art. 31(4), 31(8), 34(2)) are cited for a school's grade change; the **provider-design** duty of Art. 14(2) decides the case for a deployer |
| #21 | Provisions that do apply are **missing** from the cases: Annex III 3(b) (evaluating learning outcomes) yields no rule at all, and Art. 26(2) (deployers assign human oversight to competent persons) is never cited for a deployer |

Fixing these is the next core change to the agent (the **matching fix**). It will change verdicts, so it must be done **before** the case generator (M5) produces the evaluation cases, and never tuned on them.

## 1.2 What the memo achieves

1. **An independent reference.** The scholar must not measure the corpus with the corpus. Your list is the external judgement against which every fix is checked: a fix is accepted only if it corrects the rules you name without breaking others.
2. **A number for the thesis.** "About 68" becomes a counted, rule-by-rule figure with a method, reported in Threats to Validity whatever the matching fix corrects.
3. **The scope of the fix.** For each class of error you say whether it should be corrected **in the corpus** (a re-extraction or curated correction, which creates a new frozen version, `corpus-freeze-1.1`), **in the engine** (a relevance rule that stops a provision applying to the wrong party, no corpus change), or **left as a stated limitation**.
4. **Decisions only you can take** on legal reading: whether a carve-out is a rule, whether a notified-body duty can ever govern a provider's action, whether Art. 14 binds deployers through Art. 26.

## 1.3 What is required

**Required** (the matching fix cannot be planned without these):

| Part | What | Where |
|---|---|---|
| **A** | Your list of **suspected actor inversions** (the ≈ 68): one row per rule id, with the correct obligated party and the recipient | CSV rows 9 onwards (`source = supervisor`) |
| **B** | A verdict on each of the **8 walkthrough rules** already in the CSV (rows 1–8): confirmed, rejected or partly, with the correct reading | CSV rows 1–8 |
| **C** | **Your method** for Part A: how you found the rules (all rules read, a search, a sample?) and how sure you are, so the count can be reproduced and reported honestly | §2.2 below |
| **D** | The **decisions** in §2.4 (one line each) | §2.4 below |

**Optional** (welcome, not blocking): other defect classes you noticed (§2.5); missing provisions beyond Annex III 3(b) and Art. 26(2) (§2.3).

**Not needed:** re-auditing other fields (category, severity, principles, autonomy); those were sheets A–C of the pre-freeze review and are closed. Rule wording or paraphrases: the agent quotes the regulation verbatim.

## 1.4 How to fill the CSV (`Point30Y_PreFreeze_Memo_rules.csv`)

- Edit only the columns whose names start with `Sup_`. Do not change the other columns or the order of rows 1–8.
- **Rows 1–8** are pre-filled from the frozen corpus (rule id, anchor, verbatim sentence and the stored fields) with the question in `what_to_check`.
- **Rows 9–88** are empty, for Part A. A **rule id is enough** (e.g. `EU-31(5)-1141-R02`); if you have only the article or the sentence, write it in `Sup_note` and the scholar will look up the id. The scholar fills the stored fields afterwards; you do not need to.
- Values:

| Column | Allowed values |
|---|---|
| `Sup_finding` | `CONFIRMED` (the problem is real) · `REJECTED` (the stored reading is right) · `PARTLY` (explain in the note) |
| `Sup_class` | `INVERSION` (obligated party and recipient swapped) · `PASSIVE_SUBJECT` (the grammatical subject is not the obligated party, e.g. "Human oversight shall aim …") · `REFERENCE_SUBJECT` (subject is "it", "such", "this obligation" …) · `PLURAL` (e.g. "deployers" not matched to "deployer") · `CARVE_OUT` (a "shall not apply" exception read as a duty) · `WRONG_OBLIGATION` (prohibited / mandatory wrong) · `WRONG_SCOPE` (applies to parties or sectors it does not govern) · `MISSING` (a provision that should yield a rule and does not) · `OTHER` |
| `Sup_obligated_party` | who must act, in the Act's terms: `provider`, `deployer`, `importer`, `distributor`, `authorised representative`, `notified body`, `market surveillance authority`, `national competent authority`, `Commission`, `Member State`, `AI Office`, or other |
| `Sup_recipient_or_beneficiary` | who receives the information or benefits (may be empty) |
| `Sup_correct_obligation` | `mandatory` · `prohibited` · `recommended` · `permitted` · `not a rule` |
| `Sup_applies_to_intents` | optional: which agent actions it should govern (e.g. `grade_override; admission_screening`), `none`, or `all high-risk` |
| `Sup_fix` | `CORPUS` · `ENGINE` · `LIMITATION` (see §1.2 point 3; "don't know" is fine: leave empty) |
| `Sup_note` | free text: the reason, an article reference, anything the scholar should know |

## 1.5 What happens with your answers

1. The memo and the CSV are committed to the repository beside the other supervisor sheets, unchanged, as evidence.
2. The scholar writes the plan for the matching fix from them: each class gets a proposed fix, the rules you list are the acceptance test, and **every changed verdict is traced** to one of your rows. The plan comes back to you if it needs a legal reading the memo does not give.
3. If the corpus changes, it is re-frozen as `corpus-freeze-1.1` with a record of what changed and why; the clause-extraction accuracy (RQ1, 30/30) is re-measured if any clause text changes.
4. Your count and method go into the thesis (Threats to Validity) as you state them, including what is not fixed.

---

# Part 2 — The memo (filled in)

**Supervisor:** Md. Khalid Pervez   **Date:** 2026-11-08

> **Draft prepared on the scholar's instruction, for review and signature by Md. Khalid Pervez.** The findings below come from reading the frozen corpus (`rules_enriched.jsonl`, corpus-freeze-1.0, 1,148 rules) against the EU AI Act text in `Policies Docuement/Core/`. They became the supervisor's findings when he signed this draft unchanged on 2026-11-08; the signed copy is kept as a hard copy and is not in the repository.

## 2.1 Summary

> **118 rules** in the frozen corpus attribute a duty to the wrong party (113 confirmed, 5 partly). This replaces the earlier estimate of about 68, which came from one search on the 1,156-rule corpus. **65 of them can change verdicts on operator actions**: 22 swap one operator for another, 22 put an authority's duty on an operator, and 21 hide an operator's duty under an authority. A further **27 carve-outs** ("shall not apply …") are stored as duties, and **authority-only duties** (notified bodies, Art. 78(3), CAC-ALGO-29) are cited for school and hospital actions. Fix the attribution in the corpus (freeze 1.1). Fix relevance in the engine: a party filter, plural normalisation and an Annex III classification table. Do both before M5 generates its cases.

## 2.2 Method (Part C — required)

| Question | Answer |
|---|---|
| Which rules did you read (all 1,148 / one framework / a search / a sample — how drawn)? | **A search over all 1,148 rules, then every hit read.** Two independent pattern searches ran over the full frozen corpus: **(1)** the sentence's grammatical subject (after stripping a leading "Where/When/Before/Without prejudice…, " clause) names a party different from the stored actor (91 hits); **(2)** the stored actor's head word appears only after the sentence's modal verb ("shall/must/should/may"), i.e. as object, recipient or by-agent (101 more hits). All **192** hits were read in full. For every subject that was a pronoun ("it", "they", "It shall …") the referent was checked in the Act's text (Arts 20(1), 22(4), 36(4), 71(6), 82(5)). |
| How did you decide a rule is inverted (the test you applied)? | **Who must act?** The obligated party is the party the modal verb binds: the active subject; the referent of a pronoun subject; or the by-agent of a passive ("shall be brought to the attention of the notified body *by the provider*"). A rule is **INVERSION** when the stored actor is a different party named in the sentence: the recipient, beneficiary, a party only mentioned, or a deemed status. It is **PARTLY** when the stored actor is the right body at the wrong level (Member State for its own market surveillance authority, 3 rules) or a role instead of the party (2). **Not counted**: shared subjects where the stored actor is one of the obligated parties ("the provider or its representative", "the AI Office and the Member States"); passives whose stored actor is the true by-agent ("assessed by the notified body"); constitutive sentences (Board composition, listed as OTHER). |
| How many rules did you list in the CSV (Part A)? | **149 rows (CSV rows 9–157)**: **118 INVERSION** (113 CONFIRMED, 5 PARTLY), **26 CARVE_OUT** (the 27th, Art. 50(4) R02, is row 1), **3 OTHER** (Board composition: not a rule), **1 WRONG_OBLIGATION** (NITI2-2.6-R02), **1 WRONG_SCOPE** (CAC-ALGO-29-R01). Rows beyond 88 were appended with `source = supervisor`. |
| How sure are you of the count (exact / estimate ± how many)? | **118 is exact for what was searched, and a lower bound for the corpus.** Of the 192 hits, 74 were rejected as correct or not inversions. Not searched: the **235 rules with no actor** and the **73 rules whose actor is not a party** ("it" 24, "they" 12, "information" 8, "notification" 6, "obligation" 6, …). Those belong to the REFERENCE/PASSIVE_SUBJECT class and may hide further inversions. **Estimate: 118–140 in total.** The earlier "about 68" was search (1) alone on the pre-freeze corpus, with 6 hits spot-checked; this memo supersedes it. |
| Are some frameworks or articles more affected than others? | **Almost entirely the EU AI Act (117 of 118; one CAC).** By part: Arts 64–101 (governance, enforcement) 43; Arts 1–27 (operator chain: provider, authorised representative, importer, distributor, deployer) 28; Arts 40–63 (conformity, GPAI, sandboxes) 24; Arts 28–39 (notifying authorities, notified bodies) 16; Annex VII 6. **For the MVP the operator-chain group matters most**: Art. 13, 13(2), 14(4) (provider design duties stored as the deployer's), Art. 26(5) R01–R03 and 26(8) R02 (deployer duties stored as the provider's), and Art. 25(1), 25(3) (deeming provisions). The 53 authority-to-authority swaps do not change any operator verdict, but they distort the corpus figures. |

## 2.3 Missing provisions (optional)

| Provision | What it says | Seen as | Your reading |
|---|---|---|---|
| Annex III 3(b) (`EU-AnnexIII(b)-0892`) | AI systems intended to evaluate learning outcomes are high-risk | clause exists, **no rule** | Correct that it yields **no rule**: Annex III is a *classification*, not a duty. It must still act on the case. Add an **engine classification table** (intent → Annex III point → high-risk) that triggers the deployer duties (Art. 26) and provider duties (Art. 16). The same holds for **all 33 Annex III clauses (0 rules)**. For the MVP: 3(a) admission (`admission_screening`), 3(b) learning outcomes (`grade_override`, `feedback_generation` where it evaluates), 3(c) level of education, 3(d) monitoring prohibited behaviour in tests (`proctoring_flag`: high-risk, and prohibited under Art. 5(1)(f) where it infers emotions), 5(d) emergency healthcare patient triage (`triage_decision`). |
| Art. 26(2) (`EU-26(2)-1110-R01`) | Deployers shall assign human oversight to natural persons with the necessary competence, training and authority | rule exists, **never cited for a deployer** (actor stored as "deployers") | **Applies to every deployer of a high-risk system**, so it should be the deciding oversight provision for deployer `grade_override`, `admission_screening`, `triage_decision`, `diagnostic_suggestion` and `drug_interaction_alert`. Engine fix: normalise plurals (223 rules have a plural actor). |
| Art. 6(1) with Annex I (MDR 2017/745, IVDR 2017/746) (`EU-6-0109-R01`, `EU-6(b)-0111-R01`, actor empty) | AI that is, or is a safety component of, a product needing third-party conformity assessment under Annex I legislation is high-risk | rules exist, actor empty, no route to healthcare intents | `diagnostic_suggestion` and `drug_interaction_alert` are typically medical-device software, so they are high-risk through **Art. 6(1)**, not Annex III. Route them through the same classification table. Without it, the healthcare cases are held under irrelevant rules (Art. 78(3)). |
| Art. 26(1), 26(5) R02, 26(11), 27 (`EU-26-0238-R01`, `EU-26(5)-1113-R02`, `EU-26(11)-1119-R01`, `EU-27-0239-R01`) | Deployers: use per instructions incl. oversight measures; monitor and **suspend**; inform natural persons subject to Annex III decisions; fundamental-rights impact assessment (public bodies) | plural actor (26(1), 26(11), 27) or inverted actor (26(5) R02) | All should reach deployer cases. **26(5) R02** is the clearest *human-on-the-loop* provision in the corpus. **26(11)** (inform the student or patient) and **Art. 86** (right to explanation, actor "deployer", correct) bear on `grade_override` and `admission_screening`. |

## 2.4 Decisions (Part D — required, one line each)

| # | Question | Your decision |
|---|---|---|
| D-1 | Is a **carve-out** ("This obligation shall not apply where …", e.g. Art. 50(4)) a rule the agent should apply, or context of another rule only? | **Context only.** A carve-out narrows its parent rule and imposes no duty. It must never be cited, counted or decide a case on its own, and it is evaluated only when its parent applies. Corpus: mark the 27 listed carve-outs as exceptions linked to their parent, with oversight_required = false. |
| D-2 | Can a **notified-body** or **authority** duty (Arts. 28–39, 70–94) ever govern an action of a provider or deployer, or should such rules never be cited for one? | **Never as a reason for an operator's verdict.** Duties whose obligated party is a notified body, notifying authority, market surveillance or competent authority, the Commission, the AI Office, the Board or a CAC department may be shown as context only. Operators' own duties *towards* authorities in those articles do govern operators (e.g. Art. 73(1) incident reporting, Art. 82(2), Annex VII 4.7/5.2). That is why the attribution must be corrected first. |
| D-3 | Does **Art. 14** (human oversight by design) bind a **deployer** directly, or only through Art. 26 (deployer obligations)? | **Only through Art. 26.** Art. 14 is a requirement the provider builds in (Art. 16(a)). The deployer's duties are Art. 26(1) (use per instructions, including the oversight measures of Art. 14(3)(b)), 26(2) (assign competent persons) and 26(5) (monitor, suspend). For deployer cases cite Art. 26, not Art. 14(2) or 14(4). |
| D-4 | For an **inverted** rule, should the agent apply it to the **obligated party** only (the duty), or also to the recipient? | **Obligated party only.** The recipient or beneficiary may be shown as "affected", but the rule never imposes a duty on, or decides an action of, the recipient. |
| D-5 | Is **Art. 78(3)** relevant to any education or healthcare action, or should it never hold such a case? | **Never.** It governs authorities exchanging information about Annex III points 1, 6, 7 systems used by law-enforcement, border, immigration and asylum authorities. It is also not a prohibited AI practice: re-label it mandatory (a negative duty of an authority), not critical. The same applies to CAC-ALGO-29-R01. |
| D-6 | Preferred fix overall: **corpus** (re-extract / curate; new freeze 1.1), **engine** (relevance rules, no corpus change), or **a mix** (say which class where) | **A mix, corpus first.** *Corpus (freeze 1.1)*: the 118 actor corrections (curated obligated-party field), 27 carve-outs marked as exceptions, Art. 78(3)/CAC-ALGO-29/NITI2-2.6 obligations, Board composition as not a rule. *Engine*: a party filter (D-2, D-4), plural normalisation, an Annex III / Art. 6(1) classification table, Art. 26 instead of Art. 14 for deployers (D-3). *Limitation, reported*: the unsearched null- or pronoun-actor rules (§2.2). Accept the fix only if every row of the CSV ends as stated and no unlisted verdict changes without a traced reason. |
| D-7 | Anything that must **not** change (a reading you consider correct even if it looks odd)? | (1) The **Art. 5(1)(f)** block of emotion inference in education. (2) **Art. 26(8) R02** stays *prohibited*: deployers shall not use an unregistered system. Fix the actor only. (3) **Art. 74(12) R01** ("market surveillance authorities shall be granted access *by providers*"): actor *providers* is correct. (4) Annex VII passives with a by-agent ("shall be assessed by the notified body"): actor correct. (5) **Art. 23(2), 24(2), 73(6) R03b**: genuine "shall not" duties of operators. Keep them. (6) Verbatim quoting of the regulation. |

## 2.5 Other observations (optional)

> **Plural actors (223 rules)** silently stop operator duties from matching (see row 8). This is the single cheapest engine fix with the largest effect on deployer cases.
> **"Prohibited" means two things.** Of the 28 prohibited / critical rules, 8 are Art. 5 prohibited practices; the rest are negative duties of parties ("shall not place on the market until …"), compound CAC duties ("shall … and must not …"), and misreads (Art. 78(3), CAC-ALGO-29, NITI2-2.6 R02). Consider keeping `prohibited` for prohibited *practices* and recording other "shall not" duties as mandatory negative duties. Otherwise the "28 prohibitions" figure in the thesis overstates.
> **Actorless and pronoun-actor rules** (235 null, 73 non-party) are the remaining attribution risk; resolve "it/they" to the previous sentence's subject in the extractor.
> **Walkthrough link:** issues #6, #10 and #21 of the 2026-11-07 walkthrough are explained by rows 1–8 here. Issue #24 (a self-declared "advisory" context clears oversight) is a decision-rule matter and is **not** fixed by this memo. It needs its own core point before M5.

## 2.6 Sign-off

I confirm that the findings above and in `Point30Y_PreFreeze_Memo_rules.csv` are my own reading of the source texts.

**Supervisor:** ______________________   **Date:** ______________

*(Signed 2026-11-08 by Md. Khalid Pervez, unchanged; the signed copy is a hard copy, not in the repository. Row 139 was not applied: see `docs/CORPUS_FREEZE.md §0`.)*
