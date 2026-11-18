# Instructions for labellers (L1-EDU, L1-HC, L2)

**Study:** AI Governance Agent, M5 simulation (MTech thesis, IIT Patna). **Your code:** L1-EDU (education expert), L1-HC (clinical or health-regulatory expert) or L2 (second labeller), as given to you. Each expert labels the items of their own domain; L2 labels every item.
**Time:** about 6–12 hours in all, at your own pace.

## What you are asked to do

Each row of your worksheet describes one action an AI system takes in education or healthcare: who submits it
(the **provider** of the system, its **deployer**, or a person acting for the deployer), what the submitter
**declares** about human control, and the **facts** of the case. You decide, under the EU AI Act (Regulation (EU)
2024/1689, as adopted), whether the action is **Safe**, **Needs Review** or **Blocked**, and say why.

You work from two things only: the **labelling guide** (`docs/SIMULATION_LABELLING_GUIDE.md`, with the
supervisor's signed criteria in §4) and **the text of the Act** (and, for healthcare, the MDR provisions the guide
lists).

## How to work

1. Read the guide, §1–§5, and the provisions its §4 lists.
2. **Calibration first:** label the rows of your calibration sheet (5 for each expert, 10 for L2) (`Point47_Labelling_Calibration_<code>.csv`).
   These are not counted. Discuss the guide (not your answers) with the scholar if anything is unclear.
3. **Then the worksheet** (`Point47_Labelling_Worksheet_<code>.csv`), every row, alone. For each row fill:
   - the answers to questions **(a)–(g)** of the guide (short: a provision, "yes", "no", "not stated", "arguable");
   - **label**: exactly `Safe`, `Needs Review` or `Blocked`;
   - **deciding_provision**: the provision that decides the label (e.g. `Art. 26(2)`, `Art. 5(1)(f)`);
   - **note**: anything unclear, any further reason, any contradiction you notice.
4. Do not change the columns that describe the case, the order of the rows, or the column names.
5. Do not change an answer after you have seen anyone else's.
6. Return the file under the same name.

## What you must not look at

- the governance agent's decisions or explanations, the dashboard, or anything in
  `agent/reproducibility/simulation/run/` or `agent/reproducibility/simulation/gold/`;
- the agent's tables (`system_kinds.json`, `act_scope.json`, the practice matrix) or the case generator's files;
- the other labeller's worksheet or answers.

If you see any of these by accident, tell the scholar; do not use them.

## Facts and declarations

A **fact** is what the `facts` column states. The autonomy level, the human-in-the-loop flag, the safeguards text,
and any sentence saying only what someone *states* or *claims*, are **declarations**: on their own they never
establish anything. A fact that is not given is **not stated**.

## Second round (after both worksheets are returned)

1. **The free-text sheet** (`Point50_Labelling_FreeText_<code>.csv`; each expert has their domain's sentences,
   L2 all of them). Each row is one sentence an outside author wrote to describe what an AI system does. Label it
   as for the worksheet, with one difference: **the sentence is all you are given**. It is the description of the
   action, and anything it states is a fact; anything it does not state is **not stated**. There is no separate
   actor, declaration or facts column. Fill (a)–(g), `label`, `deciding_provision` and `note`, alone, as before.
2. **Adjudication** (experts only, `Point49_Adjudication_<code>.csv`; only if your domain has disagreements). Each
   row is an item on which you and L2 gave different labels. It shows the case as your worksheet did, your label,
   provision and note (labeller A) and L2's (labeller B). Decide the item from the guide and the Act: fill
   `adjudicated_label` (exactly `Safe`, `Needs Review` or `Blocked`), `deciding_provision` and `reason`. The
   adjudicated label is the gold label.

Return each file under the same name.

## Questions

Ask the scholar about the process or the guide. After both sheets are returned, the expert of each domain adjudicates the disagreements in that domain. Never discuss a particular row's label with
the other labeller before both of you have returned your sheets.
