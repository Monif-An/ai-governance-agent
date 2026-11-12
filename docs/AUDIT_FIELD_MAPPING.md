# Audit field mapping

How every field of the oversight audit trail traces back to where it is stored and to the
part of the governance agent that produced it, so that a recorded decision can be followed
from the **verdict** to the **matched rule**, the **article** it comes from and the
**framework** that article belongs to, and from there to the verbatim source text.

The trail is served by the oversight API (`agent/governance_api/`): `GET /audit-events`
lists it, `GET /audit-events/export?format=json|csv` downloads it. A test
(`agent/tests/test_audit_field_mapping.py`) fails if a column of the export is missing from
the table in §3, or if the table names a column the export does not have.

---

## 1. What is recorded, and where

The case store is one SQLite database (`agent/var/cases.db` by default; a PostgreSQL URL
switches the backend). Four tables:

| Table | One row per | Written by | Changed afterwards |
|---|---|---|---|
| `cases` | action submitted to the agent (`POST /cases`) | the agent's own pipeline: rule engine → decision engine → explainer | never: append-only |
| `reviewers` | reviewer of the fixed reviewer table | the API at start-up | no |
| `reviews` | human review (at most one per case) | `POST /cases/{id}/review`, after the API's review rules accept it | never: append-only |
| `audit_events` | state change: `case_created`, `review_recorded` | the same transaction as the `cases` or `reviews` row | never: append-only |

`cases`, `reviews` and `audit_events` have no update or delete path in the store, and on
SQLite database triggers refuse any `UPDATE` or `DELETE`. A case's state (`pending`,
`reviewed`, `not_required`) is derived from `cases` + `reviews`, never stored. A review is
recorded **beside** the agent's decision and never rewrites it.

An `audit_events` row holds `id`, `timestamp`, `event`, `case_id`, `reviewer_id` and a
`payload`:

- `case_created`: `status`, `status_label`, `coverage`, `cited_rules_count`;
- `review_refused`: `verdict` and `notes` as attempted, `reviewer_role` (empty for an unknown reviewer, whose given id is kept as `reviewer_id_given`), `status`, `reason`. Written for every refused attempt on an existing case; not for a case that does not exist, nor for a request refused by validation before the service runs (a malformed body). If writing it fails, the refusal still holds, the reviewer is told, the failure is logged at error level and counted in `/health` as `audit_write_failures`. An *accepted* review whose record cannot be written does not take effect;
- `review_recorded`: `verdict`, `agent_status_label`, `agrees_with_agent`, `reviewer_role`,
  `override_policy` (`OVERRIDE-POLICY:<id>` or null), `override_policy_version`.

The rule, article and framework are **not repeated** in the event: they belong to the case.
The API joins each event with its case (and, for `review_recorded`, its review) when it is
read. The join adds only fields that never change, so exporting twice gives the same rows,
plus any events written in between.

## 2. The chain: verdict → rule → article → framework → source text

| Step | Field in an exported row | Then look up |
|---|---|---|
| 1. Verdict | `agent_status_label` (Safe / Needs Review / Blocked) | — |
| 2. Matched rule | `deciding_rule_id`: the explanation's first citation, the most restrictive rule (or `LOCAL-POLICY:<id>` when the organisation's local policy decided). The complete list is `cases.cited_rules` (`GET /cases/{id}`); `cited_rules_count` is its length | `agent/corpus/rules/rules_enriched.jsonl`, record with that `rule_id` |
| 3. Article | `deciding_anchor`: the rule's `source_anchor` (e.g. `EU-Art5(1)(f)` = Art. 5(1)(f)) | the rule record's `clause_id` |
| 4. Framework | `deciding_framework`: the rule's `framework` (`EU_AI_ACT`, `NIST_AI_RMF`, `NITI_PART1`, `NITI_PART2`, `CAC_ALGO`, `CAC_DEEP`) | — |
| 5. Source text | — | `agent/corpus/clauses/clauses.jsonl`, record with that `clause_id`: `raw_text` is the verbatim clause; the rule's `raw_sentence` is the sentence the rule was extracted from. The source documents and their checksums are listed in `policies/README.md` |
| 6. Corpus version | `corpus_freeze`: the frozen corpus the decision was made on | `docs/CORPUS_FREEZE.md`, `agent/corpus/corpus_freeze.json` (hash of every corpus file) |

For a review, the chain continues: **reviewer** (`reviewer_id`, `reviewer_role`) →
**verdict** (`verdict`, `agrees_with_agent`) → for an override, the **organisation rule**
that permitted it (`override_policy` = `OVERRIDE-POLICY:<id>`, a rule of
`agent/config/override_policy.json` at `override_policy_version`) → the **justification**
(`notes`).

## 3. Export columns

The JSON export carries these fields per event (with `exported_at`, `filters`, `count`,
`columns` and `labels` around them); the CSV export has these columns, in this order. The CSV is UTF-8
with a byte-order mark, so Excel opens it with the notes intact.

| Column | Stored at | Produced by | Meaning |
|---|---|---|---|
| `event_id` | `audit_events.id` | the store | position of the event in the append-only trail |
| `timestamp_utc` | `audit_events.timestamp` | the store, UTC ISO 8601 (`+00:00`) | when the state changed; the dashboard shows the same moment in the viewer's local time, with its offset |
| `event` | `audit_events.event` | the store | `case_created` or `review_recorded` |
| `case_id` | `audit_events.case_id` | the store | the case (`C-<id>` on the dashboard) |
| `domain` | `cases.domain` | the submitted action (`Action.domain`) | education, healthcare, or a domain outside coverage |
| `intent` | `cases.intent` | the submitted action, or the intent classifier for free text (`Action.intent`) | which of the 20 action intents |
| `actor` | `cases.actor` | the submitted action (`Action.actor`) | provider, deployer, … |
| `target` | `cases.target` | the submitted action (`Action.target`) | the affected party (student, patient …) as given; the dashboard flags a placeholder such as `x` |
| `description` | `cases.description` | the submitter (`ActionRequest.description`, optional, at most 2,000 characters); **never read by the agent** | what the action is, in the submitter's words, so the reviewer has the facts; empty when none was supplied (for free text, the text itself is `cases.source_text`) |
| `agent_status_label` | `cases.status_label` (= `case_created` payload `status_label`) | `PUBLIC_LABELS[Decision.status]` | the verdict in the thesis vocabulary: Safe, Needs Review, Blocked. The export carries this label only; the engine's internal value (`approved` / `escalated` / `denied`) is in `GET /cases`, and the JSON export's `labels` gives the mapping |
| `coverage` | `cases.coverage` (= `case_created` payload `coverage`) | the decision engine's `governance_decision` audit record | `covered`, `no_rule_coverage`, `out_of_coverage` |
| `submitted_autonomy_level` | `cases.submitted_context.autonomy_level` | the submitter (`ActionRequest.autonomy_level`) | the autonomy level as stated; empty when not stated |
| `submitted_human_in_the_loop` | `cases.submitted_context.human_in_the_loop` | the submitter (`ActionRequest.human_in_the_loop`, `true` / `false` / not stated) | whether a human approves before the action takes effect, as stated; empty when not stated. Only `true` is passed to the agent |
| `read_autonomy_level` | `cases.context.autonomy_level` | `ActionContext.from_payload` (the agent) | the autonomy level the agent decided on (`unspecified` when none) |
| `read_human_in_the_loop` | `cases.context.human_in_the_loop` | `ActionContext.from_payload` (the agent) | what the agent read; `advisory` and `human_in_the_loop` levels imply `true` |
| `context_contradiction` | computed when read: a stated value the agent read otherwise | the API | `true` when the declared context contradicts itself (e.g. `advisory` with `human_in_the_loop = false`) |
| `case_review_reason` | computed when read | the API | `contradictory_declared_context` when the contradiction sends the case to a human; the agent's decision is unchanged (a Safe case stays Safe, but waits for a review) |
| `review_reason` | `cases.review_reason` | `Decision.review_reason` | why a case was raised by something other than a rule: `low_confidence`, `out_of_coverage` |
| `hold_reason` | `cases.hold_reason` | `Decision.hold_reason` | why a would-be block was held for review: `practice_review`, `condition`, `actor_unresolved` |
| `declared_control` | `cases.agent_record` (`declared_control`) | `Decision.declared_control` | a declared human control the agent `accepted` (an advisory intent: Safe on the declaration, not verified) or recorded and did `not_accepted` (an intent that acts on a person: a reviewer confirms it); empty when no declaration met the intent's expectation, or for a case stored before the agent recorded it |
| `exception` | `cases.agent_record` (`exception`) | `Decision.exception` | on a block: the exception the deciding provision makes, in full (e.g. Art. 5(1)(f) "where the use of the AI system is intended to be put in place or into the market for medical or safety reasons"); the action record does not establish it, so the block stands. Empty otherwise, or for a case stored before the agent recorded it |
| `cited_rules_count` | length of `cases.cited_rules` (= `case_created` payload `cited_rules_count`) | `Decision.cited_rules` | how many rules the decision cites |
| `cited_rule_ids` | `cases.cited_rules` | `Decision.cited_rules` | every rule the decision cites, in the engine's order; CSV joins them with `; ` |
| `deciding_rule_id` | `cases.explanation.citations[0].rule_id` | `Explanation.citations[0]` (`CitedRuleExplanation.rule_id`), from the rule schema's `rule_id` | the matched rule that decided the case |
| `deciding_anchor` | `cases.explanation.citations[0].source_anchor` | rule schema `source_anchor` | the article (provision) the rule comes from |
| `deciding_framework` | `cases.explanation.citations[0].framework` | rule schema `framework` | the framework of that article |
| `reviewer_id` | `audit_events.reviewer_id` (= `reviews.reviewer_id`) | `ReviewRequest.reviewer_id` | who reviewed; empty on `case_created` |
| `reviewer_role` | `review_recorded` payload `reviewer_role` | `reviewers.role` at the time of the review | `supervisor` or `domain_reviewer` |
| `verdict` | `review_recorded` payload `verdict` (= `reviews.verdict`) | `ReviewRequest.verdict`, accepted by the API's review rules | `approve`, `reject` or `override` |
| `agrees_with_agent` | computed when read from `verdict` and `agent_status_label` (the `review_recorded` payload keeps the value written at the time) | the API | defined only where the agent decided: for a **Blocked** case `true` when the block is upheld (`reject`), `false` for an `override`; **empty for a Needs Review case**, where the agent asked for a human decision and made none to agree with |
| `override_policy` | `review_recorded` payload `override_policy` (= `reviews.policy_rule_id` with the `OVERRIDE-POLICY:` prefix) | the override policy rule that permitted the override | the organisation rule behind an override; empty otherwise |
| `override_policy_version` | `review_recorded` payload `override_policy_version` | `config/override_policy.json` `policy_version` | which version of the override policy was in force |
| `notes` | `reviews.notes` | `ReviewRequest.notes` (mandatory to stop an action, to uphold or override a block, and to approve an action whose intent was classified below the confidence threshold; the case says which in `notes_required_for`) | the reviewer's justification; in CSV a note starting with `= + - @` or a tab is prefixed with `'` so a spreadsheet shows it as text |
| `refusal_status` | `review_refused` payload `status` | the API | for a refused review attempt: the status it was answered with (403 not permitted, 404 unknown reviewer, 409 not possible, 422 missing or invalid); empty for other events |
| `refusal_reason` | `review_refused` payload `reason` | the API | the API's reason for the refusal, in words; the attempted verdict is in `verdict` and the attempted notes in `notes` |
| `corpus_freeze` | `cases.agent_versions.corpus_freeze` | `agent/corpus/corpus_freeze.json` `version` | the frozen corpus the decision was made on, as its git tag (`corpus-freeze-1.1`), so a spreadsheet keeps it as text |

Further case fields not in the trail, available from `GET /cases/{id}`:
`cases.explanation` (the explanation exactly as shown to the reviewer: summary, up to five
citations with category, severity, obligation and verbatim sentence, `total_cited`),
`cases.agent_record` (the agent's whole `governance_decision` record: declared context,
classifier confidence and threshold, `below_threshold`), `cases.agent_versions`
(taxonomy, matrix, practices, precedence policy, τ, overlay, classifier on/off),
`cases.rationale`, `cases.recommended_human_action`, `cases.source_text`,
`cases.intent_confidence`.

## 4. Worked example

The seed case `proctoring_flag` (education; exam software flagging candidates' emotional
state), as exported:

| Column | Value |
|---|---|
| `event` | `case_created` |
| `agent_status_label` | **Blocked** (the engine's `denied`) |
| `deciding_rule_id` | `EU-5(f)-0103-R01` |
| `deciding_anchor` | `EU-Art5(1)(f)` |
| `deciding_framework` | `EU_AI_ACT` |
| `cited_rules_count` | 1 |
| `corpus_freeze` | `corpus-freeze-1.1` |

Following the chain: `EU-5(f)-0103-R01` in `rules_enriched.jsonl` has `obligation`
`prohibited`, `severity` `critical`, `clause_id` `EU-5(f)-0103`; that clause in
`clauses.jsonl` is anchored `EU-Art5(1)(f)` under the heading "Prohibited AI practices",
and its `raw_text` is Art. 5(1)(f) of the EU AI Act: the use of AI systems to infer the
emotions of a natural person in workplace and education institutions, except for medical
or safety reasons.

If a supervisor then overrides the block under an override-policy rule that invokes that
medical-or-safety exception (say `emotion-recognition-medical`), the trail gains a
`review_recorded` row for the same case: the same verdict and chain, plus
`reviewer_id` `rev-supervisor`, `reviewer_role` `supervisor`, `verdict` `override`,
`agrees_with_agent` `false`, `override_policy` `OVERRIDE-POLICY:emotion-recognition-medical`
and the supervisor's `notes`. The agent's Blocked verdict stays in both rows.

## 5. The dashboard's figures, computed from the store

`GET /stats` reports, over all cases (or one `domain`):

| Figure | From the store |
|---|---|
| total; by label; by domain | count of `cases`, grouped by `status_label`, `domain` |
| by state | `not_required` = Safe cases whose declared context does not contradict itself; every other case needs a human: `reviewed` with a `reviews` row, `pending` without |
| needs review by reason | why each Needs Review case waits for a human: `oversight_duty` (the law requires oversight), a hold on a prohibition (`practice_review`, `condition`, `actor_unresolved`), or a reason that the reading is uncertain (`low_confidence`, `out_of_coverage`, `unconfirmed_low_risk_reading`: a free-text action read as an intent that is not high-risk); counted apart so reviewer load from uncertainty is reported separately |
| flagged share; blocked share | (Needs Review + Blocked) / total; Blocked / total |
| **oversight compliance** | (cases that need no human decision + cases reviewed) / all cases, i.e. (Safe cases without a contradictory context + reviewed cases) / all cases: the share of cases for which every human decision the agent's verdict requires has been taken. A pending case counts as open, not as a breach: its action has not proceeded |
| reviews by verdict; agreement rate; decisions by label | `reviews.verdict`; Blocked reviews that uphold the block / all Blocked reviews (Needs Review reviews have no agreement); `needs_review_decisions` = approve / reject on Needs Review cases, `blocked_decisions` = reject (uphold) / override on Blocked cases |
| overrides; per override-policy rule | `reviews` with verdict `override`, grouped by `policy_rule_id` |

Every figure is recomputed from the raw tables with SQL in
`agent/tests/test_api_stats.py`. None of them is a measure of correctness against expert
labels: those are evaluation results reported separately.
