# Domain note: Education (M5, plan step 46)

**Scope:** the 10 education actions of the frozen intent taxonomy (`agent/corpus/taxonomy/action_intents.json`).
**Legal readings:** cited from the supervisor's sheet `docs/Supervisor Checks/Point30AF_SystemKinds_Supervisor.csv`,
section A (row numbers `A-n` below), not restated. **Status:** drafted by the scholar; reviewed and agreed by the supervisor (2026-11-18).

## (a) Actors

| Actor | Role under the Act |
|---|---|
| Vendor of the AI system (learning platform, proctoring, analytics) | **provider** |
| School, college or university using it | **deployer**; **public** (state school, public university) or **private** (private school, private university) |
| Teacher, examiner, admissions officer, counsellor | acts for the deployer (matched as the deployer when named as the actor) |
| Student, applicant | the person affected (the case's `target`) |

## (b) Where AI acts in the workflow

| Stage | Action (intent) | Reading |
|---|---|---|
| Admission | `admission_screening`: screens or ranks applicants | A-6 |
| Enrolment and attendance | `attendance_decision`: records or rules on attendance | A-4 (conditional) |
| Teaching | `content_recommendation`: selects material · `learning_path_adaptation`: changes the route through material | A-3 (conditional) · A-8 |
| Assessment | `feedback_generation` · `plagiarism_classification` · `grade_override` | A-10 (conditional) · A-5 (conditional) · A-1 |
| Examination | `proctoring_flag`: flags exam behaviour as suspicious | A-7 (conditional, Art. 5(1)(f)) |
| Student support | `student_risk_prediction`: predicts dropout or at-risk status | A-9 (conditional) |
| Discipline | `automated_expulsion`: initiates removal or exclusion | A-2 (Art. 5(1)(c) facts) |

## (c) Which case facts decide each conditional reading

These are the facts the case generator varies and the labellers check. One side of each condition is the
high-risk (or prohibited) side; the other is not; a case may also leave the fact **not stated**, in which case the
sheet's instruction applies: treat it as high-risk (fail closed).

| Action | Fact that decides it | Sheet |
|---|---|---|
| `attendance_decision` | class-wide face-recognition roll-call (remote biometric identification) **or** a ruling that decides access or a place, vs self-recorded attendance or a single-student identity check (verification) | A-4 |
| `plagiarism_classification` | the label is given in an exam, or it affects the mark, vs a label with no effect on any assessment | A-5 |
| `student_risk_prediction` | the prediction is used to evaluate learners, steer learning or decide access or level, vs used only for optional, non-binding outreach | A-9 |
| `feedback_generation` | the feedback evaluates or feeds a marked assessment, vs the provider has documented an Art. 6(3) assessment that it is purely formative | A-10 |
| `content_recommendation` | the selection is driven by evaluating the learner's outcomes, vs it only selects material (interest, syllabus order) | A-3 |
| `proctoring_flag` | the system infers the candidate's emotions, vs flags behaviour without inferring emotions (gaze, a second person) | A-7 |
| `automated_expulsion` | the exclusion rests on a score of the student's social behaviour or personal characteristics (social-scoring facts), vs on documented breaches of the school's rules | A-2 |

The other actions (`grade_override`, `admission_screening`, `learning_path_adaptation`) have no condition in the
sheet; their facts vary details that do not change the reading (which assessment, which programme).

## (d) Why the EU AI Act is the legal reference

The EU AI Act is the legal reference because it is a binding, risk-based statute that names education uses as
high-risk (Annex III point 3) and states the duties of providers and deployers in provisions a case can be checked
against. India has, at the time of writing, no binding AI-specific statute; NITI Aayog's Responsible AI principles
are reported beside it as the national frame, not used to label cases.
