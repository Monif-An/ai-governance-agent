# Supervisor Review — Which kind of AI system each action is, and what each part of the Act governs

**Project:** AI Governance Agent — Ensuring Human Oversight in Autonomous Systems
**Scholar:** Monif · **Institution:** Indian Institute of Technology Patna
**Corpus:** `agent/corpus/rules/rules_enriched.jsonl`, frozen as `corpus-freeze-1.1` (1,143 rules)
**Companion sheet:** `Point30AF_SystemKinds_Supervisor.csv` (same folder) · **Follows:** your pre-freeze memo (signed 2026-11-08)

Part 1 explains what this review is for and how to fill it in; Part 2 is the sign-off. Please return the CSV with the same name.

---

# Part 1 — Instructions

## 1.1 Why this review is needed

Your memo fixed **who** a rule binds. After that correction, a second defect remains: the agent treats **every** education and healthcare action as a **high-risk AI system** and applies the whole EU AI Act to it. So the duties that decide a case are often written for another kind of system:

| What decides a case today | Written for |
|---|---|
| Art. 52(1): notify the Commission of a general-purpose model with systemic risk (leads 6 provider cases) | providers of **general-purpose AI models** |
| Art. 50(4): disclose deep fakes / AI-generated text published to inform the public (leads 12 deployer cases) | deployers of **those specific systems** |
| Art. 73(6): serious-incident procedure (leads 6 provider cases) | providers of **high-risk** systems |
| Art. 11(1): technical documentation (leads 15 provider cases) | providers of **high-risk** systems — right only if the action is one |

The fix is to apply a rule only to the kinds of system its part of the Act governs. That needs two readings only you can give: **(A)** which kind of system each of the agent's 20 actions is, and **(B)** which kind of system each part of the Act governs.

## 1.2 What the review achieves

1. **The applicability of the Act**, read by you, for every action the agent decides. The engine applies a rule only where your table says it applies.
2. **Correct deciding provisions.** A high-risk deployer case is decided by Art. 26; a provider's by Chapter III; a system that is not high-risk is not held to high-risk duties.
3. **A large, deliberate verdict change, on your authority.** A prototype on the frozen corpus shows that with these readings many actions become **Safe** because no EU duty requiring human oversight governs them (deployer: 11 of 20 actions; provider: 5 of 20; in every context). That is the Act's design, since most duties bind high-risk systems only. But a wrong "not high-risk" reading would let a fully autonomous action through, so each reading must be yours.
4. **The carve-outs your memo did not list** (it called its 27 a lower bound): a search found 19 more candidate sentences, and you decide which are carve-outs.

## 1.3 What is required

| Section | What | Rows |
|---|---|---|
| **A** (required) | For each of the 20 actions: is it **high-risk** (and on what basis: an Annex III point, or Art. 6(1) with Annex I legislation), an **Art. 50** system (which paragraph), or **neither**? The draft gives the scholar's proposal; rows 1–6 repeat your memo §2.3 | 20 |
| **B** (required) | For each part of the Act: which kind of system do its duties govern (every system / high-risk / an Art. 50 type / general-purpose models / authorities only / none)? The column `rules_in_corpus` says how many rules each part holds | 36 |
| **C** (required) | For each candidate sentence: a **carve-out** (it narrows another rule and imposes no duty) or a **duty**? The draft separates "This … shall not apply / cover" (proposed carve-outs, 6) from "Without prejudice to …, X shall …" (proposed duties, 13) | 19 |
| **D** (required) | Memo row 139 (`EU-5(d)-0101-R01`): your memo marked it a carve-out; the sentence is the **Art. 5(1)(d) prohibition** itself, with its carve-out after the semicolon. The scholar kept it as a prohibition. Agree? | 1 |

**Not needed:** anything already settled by your memo (who a rule binds), rule wording, or paraphrases.

## 1.4 How to fill the CSV

- Edit only the columns whose names start with `Sup_`. Do not change the other columns or the order of rows.
- `Sup_decision`: **AGREE** (the draft reading is right) or **CHANGE** (then give your reading).
- `Sup_reading`, for a CHANGE:
  - section **A**: `high-risk`, `not high-risk`, and/or `Art. 50(1)` / `50(2)` / `50(3)` / `50(4)`; you may write `high-risk where …` for a conditional reading (say the condition);
  - section **B**: `every AI system`, `high-risk`, `Art. 50(n) systems`, `general-purpose AI models`, `authority`, `none`, or a split by article (e.g. `Art. 60-61 high-risk; rest authority`);
  - sections **C** and **D**: `carve-out` or `duty` (D: `prohibition` or `carve-out`).
- `Sup_basis` (section A): the provision that makes it high-risk (e.g. `Annex III 3(b)`, `Art. 6(1) + Annex I MDR`).
- `Sup_note`: anything the scholar should know (an uncertainty, an article to read, a condition).

## 1.5 What happens with your answers

1. The CSV is committed beside your memo, unchanged, as evidence.
2. A script turns it into two curated tables in the corpus (`system_kinds`, `act_scope`); the agent applies a rule only where they say it governs. This is a new corpus version, **`corpus-freeze-1.2`**, with a record of what changed.
3. **Every changed verdict and every changed deciding provision is listed and traced to a row of this sheet**; nothing is tuned to reach a target mix of verdicts.
4. Safety checks stay: Art. 5 prohibitions apply to every action; the proctoring block and the expulsion hold stand; an action outside the agent's taxonomy keeps every rule (never approved by default).

---

# Part 2 — Sign-off

**Summary of changes (optional; one or two sentences):**

> _______________________________________________________________________________

I confirm that my readings in `Point30AF_SystemKinds_Supervisor.csv` are my own reading of the EU AI Act.

**Supervisor:** Md. Khalid Pervez ______________________   **Date:** ______________
