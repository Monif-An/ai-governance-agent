# Point 21 v2 — Supervisor Re-Audit: Parsing Accuracy Before the Corpus Freeze

**Project:** AI Governance Agent — Ensuring Human Oversight in Autonomous Systems
**Scholar:** Monif ANWAR
**Institution:** Indian Institute of Technology Patna
**Point:** M3a-P30Y (gap Phase B, gap G-16) — the last check before the corpus freeze
**Audit returned:** 2026-10-29
**Corpus audited:** `agent/corpus/rules/rules_enriched.jsonl` (1,156 rules) at commit `8d95f28`
**Sample:** 20 records, `random.seed(2026)` then `random.sample(rules, 20)`, as in step 21
**Sheets:** `Point30Y_PreFreeze_A_reaudit.csv` (this audit), `Point30Y_PreFreeze_B_autonomy.csv`
and `Point30Y_PreFreeze_C_principles.csv` (the two companion checks below); instructions in
`Point30Y_PreFreeze_Supervisor.md`; sheets written by `agent/scripts/make_prefreeze_review.py`

The original audit, `Point21_Parsing_Accuracy_Audit.md` (2026-05-18, 1,185 rules at `3a83dc6`),
is kept unchanged. The corpus has since been re-segmented and re-parsed (P30P–P30W), so the same
seed draws a **different** set of 20 rules. The two audits are compared as rates, not record by
record. The criteria are step 21's, verbatim: a record is **ACCEPTED** if its core fields are
substantially correct and usable downstream without material misinterpretation, and **REJECTED**
if it has at least one material error (wrong actor attribution, missing mandatory action,
critically wrong oversight flag, or a category or principle that directly invalidates a finding).

This time each dimension was graded on an explicit three-level scale (**OK / MINOR / WRONG**).
Step 21 graded in prose, so its dimension figures below count every remark ("minor issue",
"debatable", "gap") as an error. The acceptance rate uses the same rule in both audits.

---

## 1. Result

```
Total sampled:       20 records
Accepted:            15 records
Rejected:             5 records (#4, #10, #14, #18, #20)

Parsing accuracy (v2):     15 / 20  =  75.0 %   (95 % Wilson interval 53.1 – 88.8 %)
Step-21 baseline:          18 / 20  =  90.0 %   (95 % Wilson interval 69.9 – 97.2 %)
Difference:                −15 points; Fisher's exact test, two-sided, p = 0.41
```

**The rate is reported as measured.** It is lower than step 21's. With 20 records per audit the
difference is not statistically significant, and the two samples are different rules, so this
does not show that the pipeline got worse. It does show that the 90 % baseline should not be
quoted for the current corpus: **75 % (15/20) is the parsing-accuracy figure for the corpus that
is frozen.** No record was re-sampled and no field was edited to change the figure.

By framework: EU AI Act 12/14 · NITI Part 2 **1/4** · CAC Algorithmic 1/1 · CAC Deep Synthesis 1/1.

## 2. Dimension-level results

| Dimension | OK | MINOR | WRONG | v2 OK rate | Step 21 (no remark) |
|---|---|---|---|---|---|
| D1 — Framework / anchor | 20 | 0 | 0 | 100 % | 100 % |
| D2 — Actor | 8 | 8 | **4** | 40 % | 85 % |
| D3 — Obligation | 15 | 4 | 1 | 75 % | 95 % |
| D4 — Action | 8 | 10 | 2 | 40 % | 60 % |
| D5 — Condition | 14 | 6 | 0 | 70 % | 95 % |
| D6 — Category | 6 | 14 | 0 | 30 % | 90 % |
| D7 — Severity | 17 | 2 | 1 | 85 % | 100 % |
| D8 — Oversight flag | 12 | 7 | 1 | 60 % | 80 % |
| D9 — Ethical principles | 7 | 12 | 1 | 35 % | 55 % |
| D10 — Data quality | 16 | 4 | 0 | 80 % | 85 % |

D6 is now judged on `category` and the multi-label `categories` together (step 21 judged
`category` alone). D9 was judged on the stated meaning of `prohibited_practice`
(prohibition-like wording, including carve-outs) that the scholar kept in P30Y.

## 3. Rejections

| # | Rule | Framework | Root cause |
|---|---|---|---|
| 4 | `NITI2-3.43-0779-R02` | NITI Part 2 | **Action misses the obligation**: the stored action is "kept" (from "should be kept in mind"), while the mandatory element is "must be setup to guide responsible procurement". Step 21 Record 11's class |
| 10 | `NITI2-3.15-0751-R03` | NITI Part 2 | **Description of existing law stored as a NITI rule**: S.3.15 surveys what other laws require of tribunals; stored as a high-severity mandatory rule with the actor dropped |
| 14 | `EU-25-0232-R01` | EU AI Act | **Wrong actor**: Art. 25(1) makes the distributor, importer, deployer or third party a provider; the stored actor `provider` inverts the point |
| 18 | `EU-AnnexVII(4.7)-1516-R02` | EU AI Act | **Actor inverted**: "The provider shall inform such notified body"; stored actor is the notified body. Step 21 Record 06's class |
| 20 | `NITI2-3.15-0751-R02` | NITI Part 2 | **Polarity lost**: the source says biometrics are *not* deemed electronic evidence; the stored action says they are. Also descriptive of existing law |

Three root causes: **actor attribution** (2, the same class as step 21's Record 06),
**descriptive text in NITI Part 2 stored as a rule** (2, both from S.3.15), and **an action that
misses the obligation** (1, the same class as step 21's Record 11). `NITI2-3.15-0751-R03` is one of
the two rules added by P30W.

## 4. Record-by-record verdicts (the supervisor's notes, verbatim)

| # | Rule | D1 | D2 | D3 | D4 | D5 | D6 | D7 | D8 | D9 | D10 | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `EU-31(5)-1141-R03` | OK | WRONG | OK | MINOR | OK | MINOR | OK | MINOR | OK | OK | ACCEPTED |
| 2 | `EU-74(4)-1343-R02` | OK | MINOR | OK | OK | OK | MINOR | MINOR | OK | MINOR | OK | ACCEPTED |
| 3 | `NITI2-3.36-0772-R01` | OK | MINOR | OK | OK | OK | MINOR | OK | OK | MINOR | OK | ACCEPTED |
| 4 | `NITI2-3.43-0779-R02` | OK | MINOR | MINOR | WRONG | OK | MINOR | OK | OK | MINOR | OK | **REJECTED** |
| 5 | `EU-27(4)-1123-R01` | OK | MINOR | OK | OK | MINOR | OK | OK | MINOR | OK | OK | ACCEPTED |
| 6 | `EU-57-0323-R04` | OK | OK | OK | MINOR | MINOR | MINOR | OK | OK | OK | OK | ACCEPTED |
| 7 | `CAC-DEEP-14-0860-R01` | OK | MINOR | OK | MINOR | OK | MINOR | OK | OK | MINOR | OK | ACCEPTED |
| 8 | `EU-112(2)-1443-R01` | OK | OK | OK | MINOR | OK | MINOR | OK | MINOR | MINOR | MINOR | ACCEPTED |
| 9 | `CAC-ALGO-27-0838-R01` | OK | OK | OK | MINOR | MINOR | MINOR | OK | MINOR | MINOR | OK | ACCEPTED |
| 10 | `NITI2-3.15-0751-R03` | OK | WRONG | WRONG | MINOR | OK | MINOR | WRONG | OK | MINOR | MINOR | **REJECTED** |
| 11 | `EU-AnnexVII(3.4)-1508-R04` | OK | MINOR | OK | OK | OK | MINOR | OK | MINOR | MINOR | OK | ACCEPTED |
| 12 | `EU-57(17)-1261-R01` | OK | OK | OK | MINOR | OK | MINOR | OK | MINOR | MINOR | MINOR | ACCEPTED |
| 13 | `EU-3(1)-0018-R01` | OK | MINOR | MINOR | OK | OK | OK | OK | OK | OK | OK | ACCEPTED |
| 14 | `EU-25-0232-R01` | OK | WRONG | MINOR | MINOR | MINOR | OK | OK | OK | OK | MINOR | **REJECTED** |
| 15 | `EU-29(4)-1133-R02` | OK | OK | OK | OK | MINOR | OK | OK | OK | MINOR | OK | ACCEPTED |
| 16 | `EU-70-0419-R01` | OK | OK | OK | MINOR | OK | OK | OK | WRONG | WRONG | OK | ACCEPTED |
| 17 | `EU-26(10)-1118-R10` | OK | OK | OK | OK | OK | MINOR | OK | OK | OK | OK | ACCEPTED |
| 18 | `EU-AnnexVII(4.7)-1516-R02` | OK | WRONG | OK | OK | OK | OK | OK | OK | OK | OK | **REJECTED** |
| 19 | `EU-5(2)-1029-R03` | OK | MINOR | OK | MINOR | MINOR | MINOR | MINOR | MINOR | MINOR | OK | ACCEPTED |
| 20 | `NITI2-3.15-0751-R02` | OK | OK | MINOR | WRONG | OK | MINOR | OK | OK | MINOR | OK | **REJECTED** |

1. Actor 'this' is an unresolved pronoun; in Art.31(5) it refers to the preceding 'They [notified bodies] shall not engage in any activity...', so the real content is a ban on consultancy by notified bodies. Treated like a null actor (step 21 accepted those), so ACCEPTED. D9 OK on the stated meaning because the sentence extends that prohibition, but the tag comes from the clause, not this sentence (see memo).
2. Applicability rule (lex specialis after 'Articles 79 to 83 shall not apply...'); 'procedures' is not a party, and mandate/high overstate it. prohibited_practice: this sentence has no prohibition wording; it only follows a 'shall not apply' carve-out, so MINOR on the stated meaning.
3. 'These measures' = the NSAI awareness and capacity-building measures within government (S.3.36); the implied actor is government. Usable. Empty principle is defensible because 'responsible AI practices' is an umbrella term.
4. REJECTED: the mandatory element is 'must be setup to guide responsible procurement of AI at project level', but the action stored is 'kept' (from 'should be kept in mind'). A mandatory rule whose action misses the obligation (step-21 Record 11 test). Also contains 'should not lead to', i.e. prohibition-like wording, yet it has no prohibited_practice tag.
5. Same provision as step-21 Record 18 and judged the same way. Condition is cut off mid-phrase ('...through the data'). Deployer implied. FRIA arguably an oversight mechanism.
6. Fields usable; action is one word and the condition is truncated ('...for the par'). autonomy_level='advisory' is wrong: nothing here concerns human control of an AI system.
7. Three duties, only 'comply' captured; 'technical supporters' missing from affected_actors. Category 'transparency' does not fit training-data security (safety/robustness); robustness/safety also apply alongside privacy.
8. List header ending ':' (as step-21 Record 19). Action drops 'and report to the European Parliament and the Council'. oversight True and autonomy 'human_in_the_loop' are both unsupported for a review of the Regulation itself.
9. Action drops its object ('security assessments'); scope condition (providers with public-opinion properties or social-mobilisation capacity) not captured; category 'transparency' should be safety/oversight; safety/accountability apply.
10. REJECTED: S.3.15 is surveying existing Indian law ('The Code of Civil Procedure, 1908 requires...; Similarly, administrative authorities and tribunals are required...'). It is a description of other bodies' duties, not a NITI recommendation, yet it is stored as a high-severity mandatory NITI rule with the explicit actor dropped. This would inflate NITI's mandatory/high counts. Footnote '27' stuck to the text.
11. Actor 'notification' is a document; the obligated party is the notified body (Annex VII 3.4). Reasoned assessment decision supports accountability/transparency and is an oversight step.
12. Action cut at 'Article 62(1 )' (drops 'point (c)') and has tokeniser spacing ('non - binding'). An information portal is not oversight: oversight True, category 'oversight' and autonomy 'human_in_the_loop' all overstate it; transparency fits better than accountability.
13. Definition handled as in step 21 (Record 14); the '?' quote artefact from step 21 is now fixed. autonomy 'advisory' is wrong for a definition.
14. REJECTED: wrong actor attribution. The parties made subject to provider obligations are the distributor, importer, deployer or other third party; storing actor='provider' attributes the burden to the existing provider, which inverts the point of Art.25(1). (The circumstances are in the sub-points; header clause.)
15. Clean apart from 'whenever relevant changes occur' sitting in action instead of condition; accountability could be added. autonomy 'human_in_the_loop' is unsupported.
16. ACCEPTED on step-21 precedent (Record 20 kept with a wrong oversight flag), but flagged: designating the notifying and market-surveillance authorities is the core institutional oversight mechanism, so oversight=False is wrong; 'bias' has no textual basis (accountability/human_oversight). Action drops 'or designate' and the market surveillance authority.
17. Correct. autonomy 'advisory' is wrong (a Member-State legislative permission).
18. REJECTED: actor inverted. 'The provider shall inform such notified body...': the provider is obligated, the notified body receives. This is the same defect that caused step-21 Record 06's rejection, and it is still present corpus-wide (about 68 rules; see memo).
19. Urgency derogation for real-time RBI (Art.5(2)): condition misses 'in duly justified cases of urgency'; severity 'low' understates a derogation from a safeguard; privacy is the primary principle. Usable but weak.
20. REJECTED: the polarity is lost. Source: biometrics/predictive-policing algorithms are NOT deemed 'electronic evidence' and may require amendments or bespoke legislation. The stored action 'deem to be electronic evidence' with obligation 'permitted' says the opposite. Also descriptive of existing law, not a recommendation.

## 5. Companion check B — autonomy level `unspecified`

631 of 1,156 rules carry `autonomy_level = unspecified`. 20 were drawn at random
(`random.Random(2026)` over that population, file order).

```
Correctly unspecified:   19 / 20  =  95.0 %   (95 % Wilson interval 76.4 – 99.1 %)
Estimated misses in 631: about 32  (interval about 6 – 149)
```

The one miss is `EU-26(5)-1113-R02` (deployers monitor use and, on spotting a risk, suspend the
system and inform the provider and the authority), which the supervisor reads as
**`human_on_the_loop`**: "a clear miss on the thesis topic". The supervisor also noted that the
actor of `EU-82(5)-1387-R01` is stored as `member states` although the Commission is the subject.

## 6. Companion check C — no ethical principle and no glossary term

304 rules have an empty `ethical_principle` and a clause that matches no glossary term. 20 were
drawn at random (`random.Random(2026)`, file order).

```
Correctly empty:         16 / 20  =  80.0 %   (95 % Wilson interval 58.4 – 91.9 %)
Estimated glossary gaps in 304: about 61  (interval about 25 – 126)
```

| # | Rule | Principle(s) the supervisor assigns | Cause named |
|---|---|---|---|
| 5 | `EU-50(7)-1216-R01` | transparency | glossary gap: labelling / artificially generated / manipulated content |
| 18 | `EU-81(2)-1382-R01` | safety | glossary gap: withdrawal / recall / restrictive measures |
| 19 | `EU-50(5)-1214-R01` | transparency | glossary gap: information provided to natural persons / first interaction |
| 20 | `NIST-MAP 5.2-0680-R01` | robustness; safety | **extraction defect**, not only a gap: the text is garbled column text from the MEASURE-function introduction (p. 33), so the anchor is wrong as well; all three `NIST-MAP 5.2-0680` rules are affected. The supervisor asks for it to be fixed before the freeze |

The 16 correctly empty rules are procedural, definitional, institutional or umbrella provisions
("responsible AI practices", application dates, list headers, consultation procedures).

## 7. Observations beyond the rejections

1. **Actor attribution is still the main material error.** Two of five rejections, and D2 has
   the most WRONG grades (4). The supervisor estimates the provider/notified-body inversion at
   about 68 rules corpus-wide (in a separate memo).
2. **NITI Part 2 accepts 1 of 4.** Two of its rejections come from S.3.15, a passage that
   describes existing Indian law; the pipeline reads such description as recommendation.
3. **Non-`unspecified` autonomy levels look derived, not read.** In this sample every
   `permitted` rule is `advisory` and every `oversight_required = True` rule is
   `human_in_the_loop`. The supervisor called the level unsupported in 6 of those 9 records
   (#6, #8, #12, #13, #15, #17). The level is not one of the ten dimensions and did not affect
   any verdict, but it bears on any finding drawn from the autonomy views.
4. **`prohibited_practice` is clause-scoped.** On the kept alias set, the supervisor judged
   D9 by the stated meaning and did not object to the decision itself. They noted that the tag
   comes from the clause rather than the sentence (#1, #2), and that `should not` is not an alias
   (#4).
5. **Fixed since step 21:** the smart-quote `?` artefact (#13; step 21 Records 14 and 20) and the
   Official Journal page furniture (step 21 Record 15) are gone.
6. **Still present since step 21:** single-word or truncated actions (D4 OK in 8 of 20),
   list-header clauses stored as rules (#8; step 21 Record 19), and an oversight flag that misses
   institutional oversight (#16; step 21 Records 02, 05, 11, 20).

## 8. Supervisor sign-off

| Field | Value |
|-------|-------|
| Auditor | Supervisor |
| Audit method | Manual review of 20 records on 10 dimensions (OK / MINOR / WRONG), plus two 20-record companion checks |
| Sample selection | `random.seed(2026)`, `random.sample(rules, 20)`, reproducible by `agent/scripts/make_prefreeze_review.py` |
| Corpus version | `rules_enriched.jsonl`: 1,156 rules, as committed at `8d95f28` |
| Acceptance rate | **75.0 % (15 / 20)**; step-21 baseline 90.0 % (18 / 20), kept in `Point21_Parsing_Accuracy_Audit.md` |
| Companion checks | autonomy `unspecified` correct 19/20; empty principle correct 16/20 |
| Date returned | 2026-10-29 |
