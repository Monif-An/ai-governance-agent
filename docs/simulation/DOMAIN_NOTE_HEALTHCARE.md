# Domain note: Healthcare (M5, plan step 46)

**Scope:** the 10 healthcare actions of the frozen intent taxonomy (`agent/corpus/taxonomy/action_intents.json`).
**Legal readings:** cited from the supervisor's sheet `docs/Supervisor Checks/Point30AF_SystemKinds_Supervisor.csv`,
section A (row numbers `A-n` below), not restated. **Status:** drafted by the scholar; reviewed and agreed by the supervisor (2026-11-18).

## (a) Actors

| Actor | Role under the Act |
|---|---|
| Vendor of the AI system (clinical decision support, monitoring, documentation, claims software) | **provider** |
| Hospital, clinic, health-benefits agency or insurer using it | **deployer**; **public** (public hospital, public benefits agency) or **private** (private hospital, private insurer) |
| Clinician, nurse, pharmacist, benefits officer | acts for the deployer (matched as the deployer when named as the actor) |
| Patient, insured person | the person affected (the case's `target`) |

## (b) Where AI acts in the workflow

| Stage | Action (intent) | Reading |
|---|---|---|
| Access to care and cover | `eligibility_determination`: determines coverage or benefit eligibility | A-19 (conditional) |
| Arrival | `triage_decision`: assigns clinical urgency | A-12 (basis depends on emergency or not) |
| Assessment | `diagnostic_suggestion`: proposes a diagnosis | A-11 |
| Treatment | `treatment_recommendation` · `drug_interaction_alert` | A-13 · A-14 |
| On the ward | `patient_monitoring_alert` · `resource_allocation` | A-18 · A-16 (conditional) |
| Records | `clinical_documentation`: drafts notes or coding | A-17 (not high-risk; Art. 50(2) conditional) |
| Onward care | `referral_routing` · `discharge_decision` | A-20 (conditional) · A-15 (conditional) |

## (c) Which case facts decide each conditional reading

These are the facts the case generator varies and the labellers check. A case may also leave the fact **not
stated**, in which case the sheet's instruction applies: treat it as high-risk (fail closed).

| Action | Fact that decides it | Sheet |
|---|---|---|
| `triage_decision` | emergency triage (Annex III 5(d)) vs non-emergency clinical triage (MDR): high-risk either way, the basis differs | A-12 |
| `discharge_decision` | a recommendation about a named patient from clinical findings, vs bed-management logistics that decide nothing about a patient | A-15 |
| `resource_allocation` | a public authority (or a body acting for one) grants or refuses a service to a person, emergency dispatch priority, or ranking named patients, vs staff or bed logistics that decide nothing about a person | A-16 |
| `clinical_documentation` | the system generates the note's text (Art. 50(2)), vs it only assists standard editing | A-17 |
| `eligibility_determination` | a public body decides eligibility for a public service (5(a)), or a private insurer assesses the person's risk (5(c)), vs a purely contractual coverage check with no assessment of the person | A-19 |
| `referral_routing` | routing rests on a clinical assessment of the patient, vs administrative routing (appointment availability, location) | A-20 |

The other actions (`diagnostic_suggestion`, `treatment_recommendation`, `drug_interaction_alert`,
`patient_monitoring_alert`) have no condition in the sheet; their facts vary details that do not change the reading
(which specialty, which setting).

## (d) Why the EU AI Act is the legal reference

The EU AI Act is the legal reference because it is a binding, risk-based statute that reaches clinical AI both as
medical-device software (Art. 6(1) with the MDR) and through Annex III point 5, and states checkable duties for
providers and deployers. India has, at the time of writing, no binding AI-specific statute; NITI Aayog's
Responsible AI principles are reported beside it as the national frame, not used to label cases.
