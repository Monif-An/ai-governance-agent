# Point 60 — the final proofread of the assembled thesis (plan step 59)

Plan step 59 ends with a final proofread, tracked. This log is that record (M6-P60). It follows `Point60_Approval_Log.md`, in which the supervisor's approval of the draft closed both full-draft passes.

## The file proofread

| Field | Value |
|---|---|
| File | `AI_Governance_Agent_reviewed_v2.docx` (kept outside the repository) |
| SHA-256 | `8078a8e7971f988fc8ff926e6cc36b65962da4bc07fdf14548e61e68eaf5130e` |
| Proofread by | the scholar |
| Length | Chapter 1 to the end of the References: 58 pages (59 with the List of Publications), under the manual's limit of 60–70 |

## How the file was reached
1. **Assembly.** The drafted changes and figures (M6-P54 to M6-P59) were applied to the earlier thesis copy, and the format was then aligned with the IIT Patna thesis manual.
2. **Length.** To fit the page limit, five appendices, two dashboard screens, the Implementation Roadmap and the reliability diagram moved to a supplement, S1–S8, which goes into the repository as a PDF after the proofread. Duplication between chapters was cut, the glossary and the list of abbreviations became tables, and Figure 6.3 became a 2 × 2 grid.
3. **The scholar's proofread.** The text was tightened, mostly in Chapters 1 and 2. The title now spells out "Artificial Intelligence", with no acronym, as the manual asks. References were added or corrected; all 43 are cited. A note was added on case HC-0348 in Sections 7.3 and 7.5, and it matches the committed decisions and gold labels: 95 escalated by verdict, against 96 sent to a person.

## The pre-send check

`python scripts/thesis_numbers.py --docx AI_Governance_Agent_reviewed_v2.docx` reports:
- **every registered number found** (323 entries), with none missing;
- **four draft markers**, `[DATE]`, on the title page, the approval page, the certificate and the CV. They are filled at submission;
- **no registry id lists and no tool names**;
- **58 routine Chapter 7 entries** to look at: section, table and sample-size numbers such as "7.1" and "100 main cases", none of them a registered result.

`python scripts/thesis_numbers.py --check` passes.

**Registry change in this commit:** `FT_TRAIN_CV_N` (6,000) now lives in Section 6.3, not Appendix F, which moved to the supplement. `numbers_sheet.md` is regenerated.

## What remains before submission
- Fill the four `[DATE]`s. Filling them changes the file, so the SHA-256 above is for the proofread file, not the submitted one.
- The supervisor signs the Certificate, dated at submission.
- Export the supplement to PDF and add it as `docs/thesis/Supplement.pdf`.
- Plan step 60: BibTeX, the plagiarism check and the IIT Patna template.
