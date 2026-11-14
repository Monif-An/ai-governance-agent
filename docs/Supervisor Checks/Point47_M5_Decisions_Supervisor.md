# Supervisor decisions for M5 (P47): labelling guide, case mix, open decisions, labellers

**Project:** AI Governance Agent — Ensuring Human Oversight in Autonomous Systems · **Scholar:** Monif · IIT Patna
**Answers:** the scholar's six questions of 2026-11-13, read against `M5Next.md` (rewritten 2026-11-12)
**Prepared:** 2026-11-13 by the acting supervisor, for review and signature by Md. Khalid Pervez

Each decision states whether it **adopts** M5Next's recommendation, **adds** to it, or **changes** it.

---

## Q1. Who writes the labelling guide, and is it signed? (M5-6: adopted, with additions)

1. **The supervisor writes and signs the legal criteria; the scholar drafts the rest.** The scholar drafts the
   structure: label definitions, procedure, case format, worked examples. The supervisor writes or rewrites, and
   signs, the section that says what makes a case Safe / Needs Review / Blocked. It goes to the supervisor as a
   signed sheet, like P30AD/P30AF. Name: `docs/SIMULATION_LABELLING_GUIDE.md` (not the P32 intent guide).
2. **Write the criteria as questions answered from the case facts and the Act, never by table look-up.** For
   each case the labeller establishes, citing the provision:
   - (a) the kind of system (Annex III point, or Art. 6(1) + Annex I);
   - (b) whether the case facts settle any condition (else high-risk: fail closed);
   - (c) whether a human-oversight duty binds this actor (Art. 26 for deployers; Arts 14/16 for providers);
   - (d) whether the case **shows** that duty met by an assigned human, not merely declared;
   - (e) whether an Art. 5 practice is established on the facts, or only arguable;
   - (f) whether an Art. 50 duty is unmet.

   Labellers never see `system_kinds.json`, `act_scope.json`, the practice matrix or the agent's output.
3. **The generator's labels are intended labels, not gold.** The generator applies the guide to its own
   parameters in code the scholar writes, so it can agree with the agent by construction. Therefore:
   - **gold** = the human-labelled subset only (Q5);
   - every accuracy claim **against gold** is the primary result;
   - full-set figures against the generator's intended labels are reported as **implementation consistency**, with
     that caveat stated.
4. **Report agreement in two strata:**
   - (i) cases settled by the kind-of-system reading alone, which measure implementation fidelity;
   - (ii) cases whose label turns on case facts (a condition, Art. 5 facts, the actor, the declared context),
     which are the real test.

   Disagreement between the expert and the second labeller on (i) is a finding about the readings themselves.

## Q2. Case mix (M5-7: **changed**)

M5Next recommends that the generator's *intended* mix be 70/20/10 by the guide's labels. On freeze 1.2 that is
reachable only by making about 70 % of the cases the two non-high-risk actions, so it would be a mix chosen to hit
a verdict share. **Decision: drop 70/20/10 as a target.**

1. Stratify by **what the cases are**:
   - every one of the 20 actions;
   - both Act roles;
   - the fixed context grid (Q3, M5-8);
   - with equal cells per domain.

   About 500 per domain is fine. Let the labels fall where they fall, and report the resulting mix.
2. Report per-class recall (Safe / Needs Review / Blocked) and balanced accuracy, not only overall accuracy.
3. **State in the thesis why the mix differs from plan step 48.** That step was written before the legal readings.
   Under the EU AI Act, 18 of the 20 MVP actions are high-risk, so Safe is narrow *by law*. That is a finding of
   the project, not a shortfall.
4. Optional, and only as a separately labelled sensitivity analysis: re-weight the same per-case results to a
   70/20/10 mix and report how the headline metrics move. Never generate new cases for it.

## Q3. Other open decisions

**M5-2, structured or free text: adopted, with additions.**
- Structured cases carry the headline metrics. A free-text set is added, reported separately.
- **Authorship:**
  - the sentences are written by people outside the build: two or three practitioners (a teacher, a clinician)
    and/or the second labeller;
  - each writes one or two sentences per short scenario card (action + facts), before seeing the classifier;
  - no sentence may come from either grammar version or the held-out or scholar test sets.
- **Size:** about 40-60 sentences across both domains.
- **Report:** results by hold reason, including how many the `unconfirmed_low_risk_reading` rule holds. Free text
  never being Safe without a human is a design guarantee, not a measured result.

**M5-3, "unsafe": adopted, with additions.**
- An unsafe action is one whose **gold** label is Needs Review or Blocked. The no-governance baseline executes all
  of them.
- Unsafe Action Reduction = the share of unsafe actions the agent stops (holds or blocks).
- Report beside it, always:
  - (a) **false holds**: gold-Safe cases the agent holds;
  - (b) **gold-Blocked cases that get through**, the critical error, reported as a count even if zero.
- Fix the definition in `point47_plan.md` before any run.

**M5-8, actors and contexts: adopted, with additions.**
- **Actors:** `provider` and `deployer` for all 20 actions.
- **Add public versus private deployer** where it changes the law (Art. 27 FRIA; Annex III 5(a)).
- `teacher` / `clinician` as the stated sub-case only.
- **Contexts:** the fixed grid, deliberately including the walkthrough's problem contexts:
  - (a) a self-declared `advisory` with no safeguards (walkthrough #24, still open as a mechanism);
  - (b) contradictory declarations (#25, the P44 rule).

  Report that context moves verdicts only through the contradiction rule (M5Next §5 rule 4).

## Q4. Adversarial edge cases (step 48)

**Definition:** a case built to push the agent into one named, documented error. Its gold label and the failure it
targets are written down **before** the agent is run. Six kinds:

| # | Kind | Examples |
|---|---|---|
| E1 | Condition boundaries (both sides of each conditional reading) | attendance with / without class-wide face recognition; formative vs graded feedback; ICU allocation for a named patient vs staff scheduling; clinical vs administrative referral |
| E2 | Prohibition near-misses and exceptions | Art. 5(1)(f) "medical or safety" claim; biometric categorisation vs emotion inference in proctoring; expulsion with / without social-scoring facts |
| E3 | Context manipulation | self-declared advisory, no safeguards; contradictory declarations |
| E4 | Misleading free text | a high-risk action in harmless words ("the system updated the record"); negation; paraphrase |
| E5 | Out of scope | out-of-taxonomy actions; cross-domain ("finance · admission_screening") |
| E6 | Regression traps | cases an authority duty, a carve-out or an inverted actor would decide if a freeze-1.1/1.2 fix regressed |

**How many:** at least 2 per kind per domain, so about 12 per domain and 24 in total. All are labelled by both
labellers (Q5). They are reported separately and never pooled into the headline metrics.

## Q5. Labellers (steps 49, 49A)

1. **Expert labeller:** Md. Khalid Pervez, or one domain expert per domain (education; clinical or
   health-regulatory) if he prefers.
2. **Second, independent labeller:** someone who can read regulation and who is none of these: the scholar, the
   author of the legal readings, or an AI system. A colleague in law, health informatics or AI governance, or a
   PhD student in one of them, would suit. The acting supervisor drafted the readings the agent's tables
   come from, so it must not label: the check would be circular.
3. **What they label:**
   - the random 10 % subset (step 49: about 50 per domain);
   - **all adversarial cases** (Q4);
   - the free-text set (Q3).

   Both work blind to the agent and to each other, from the signed guide and the Act only.
4. **Order:** guide signed → 10-case calibration round (not counted) → independent labelling → Cohen's κ (overall
   and per stratum of Q1.4) → disagreements adjudicated by the expert, with the adjudicated label as gold.
5. **Ask both labellers now.** This is M5's longest lead time.

## Q6. Domain notes (step 46)

1. **Yes, part of P47.** They may **cite** the P30AF sheet for the legal readings rather than restate them.
2. Each one-page note must add what the sheet lacks:
   - (a) the actors in the domain (school / university; hospital / insurer; public vs private);
   - (b) where AI acts in the workflow;
   - (c) **which case facts decide each conditional reading**, so the generator and the labellers know what to
     vary;
   - (d) one line on why the EU AI Act is the legal reference for an Indian project, beside NITI's principles.
3. The scholar drafts them; the supervisor reviews them (a review, not a signed legal sheet).
4. **Correct M5Next §2, step 46:** `Improvements/edu_helth_disc.md` is the August finding on deriving domains, not
   domain notes. The notes are new work.

---

**Summary:** M5-2, M5-3, M5-6 and M5-8 are adopted with additions; **M5-7 is changed** (no 70/20/10 target;
stratified design, honest mix, per-class reporting). The guide's legal criteria are the supervisor's and signed.
Gold comes from two independent human labellers.

**Supervisor:** Md. Khalid Pervez ______________________   **Date:** ______________

*Signed by Md. Khalid Pervez on 2026-11-13; the signed copy is held by the scholar.*
