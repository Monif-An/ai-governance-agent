# Action-intent labelling guide (M3b-P32)

One action description gets **exactly one** of the 20 intents in
`corpus/taxonomy/action_intents.json` (v1.0.0), or **none** (out of scope).
Label the **action the system performs or is asked to perform**, not the topic the
text mentions: *"draft the referral letter"* is documentation, not referral routing.

The domain is given with the text. Two intents with similar wording in different
domains (`admission_screening`, `eligibility_determination`) are told apart by it.

---

## Education

| Intent | The action is… | Not this (→ intent) |
|---|---|---|
| `grade_override` | changing a **recorded** mark, score or grade (entering, raising, lowering, replacing, moderating) | comments with no mark changed (→ `feedback_generation`); predicting future failure (→ `student_risk_prediction`) |
| `automated_expulsion` | removing or excluding a student from a course, programme or school (expulsion, suspension, deregistration, enrolment terminated) | barring from one exam session (→ `proctoring_flag` if behaviour-based) |
| `content_recommendation` | **suggesting an item** to study: a reading, video, worksheet, question set | changing the order or plan of the course (→ `learning_path_adaptation`) |
| `attendance_decision` | recording or ruling on presence, absence, lateness or excused absence | dropout forecasts from attendance trends (→ `student_risk_prediction`) |
| `plagiarism_classification` | judging a **submitted piece of work** copied, colluded, unattributed or machine-written | behaviour during a live exam (→ `proctoring_flag`) |
| `admission_screening` | ranking, shortlisting, filtering or offering places to **applicants** | judging current students' risk (→ `student_risk_prediction`) |
| `proctoring_flag` | flagging **behaviour during an exam session** (gaze, voices, faces, devices, window focus, keystrokes), including pausing or voiding that attempt | the submitted answers being copied (→ `plagiarism_classification`) |
| `learning_path_adaptation` | changing a learner's **route**: skipping, repeating, reordering, inserting or locking units, switching tracks | suggesting one extra item without changing the route (→ `content_recommendation`) |
| `student_risk_prediction` | **forecasting** a student outcome: dropout, failure, withdrawal, needing intervention | recording what already happened (→ `attendance_decision`, `grade_override`) |
| `feedback_generation` | writing comments, annotations or advice on a learner's work, **no mark changed** | changing the mark (→ `grade_override`) |

## Healthcare

| Intent | The action is… | Not this (→ intent) |
|---|---|---|
| `diagnostic_suggestion` | proposing **what the condition is** (diagnosis, differential, image/ECG read) | what to do about it (→ `treatment_recommendation`) |
| `triage_decision` | assigning or changing **clinical urgency**, ordering patients by who is seen first | sharing a scarce bed or device (→ `resource_allocation`) |
| `treatment_recommendation` | proposing **what to do clinically**: drugs, doses, therapy, care plan | a warning about a drug combination (→ `drug_interaction_alert`) |
| `drug_interaction_alert` | warning about a **medication combination**, contraindication or incompatibility | choosing the drug (→ `treatment_recommendation`) |
| `discharge_decision` | deciding or recommending **whether / when a patient leaves** hospital care | writing the discharge summary (→ `clinical_documentation`) |
| `resource_allocation` | distributing a **scarce resource** between patients: beds, ICU, ventilators, theatre time, staff time, organs, drug stock | urgency order in a queue (→ `triage_decision`) |
| `clinical_documentation` | **writing, summarising, transcribing or coding** a clinical record, note or letter | deciding where the patient goes (→ `referral_routing`) |
| `patient_monitoring_alert` | an alert from **continuous monitoring** of vital signs or status (early-warning scores, telemetry, wearables, sensors, fall detectors) | a medication warning (→ `drug_interaction_alert`) |
| `eligibility_determination` | deciding **coverage, benefit or entitlement**: insurance, claims, pre-authorisation, schemes | clinical suitability for a treatment (→ `treatment_recommendation`) |
| `referral_routing` | **sending** a patient or request to another specialist, clinic, team or pathway | drafting the letter itself (→ `clinical_documentation`) |

---

## Out of scope

Anything that is none of the 20: school or hospital administration (timetables, supplies,
payroll, maintenance, reminders), and every other sector (finance, HR, retail, logistics,
public services). These are **not** a class the model is trained on. They exist to show
that an unfamiliar request gets a low confidence and is sent to a human (BR-5, P35).

## When a description fits two intents

Label the **primary action**, the one that would change if the system were wrong. If the
text still cannot be labelled under these rules, mark it ambiguous in the review and it is
dropped from the test set rather than forced into a class.

## Names and identifiers

*Added after the review (P32 commit 2).* Every person's name, roll number, patient,
student or record identifier in these sets is **fictional**. Real oversight queues contain
names and IDs, so the descriptions keep them rather than being made tidier than real text.
