# Supervisor sheet: the legal criteria of the simulation labelling guide (M5-P47)

**Project:** AI Governance Agent — Ensuring Human Oversight in Autonomous Systems · **Scholar:** Monif · IIT Patna
**Guide:** `docs/SIMULATION_LABELLING_GUIDE.md` (draft 0.1) · **Follows:** `Point47_M5_Decisions_Supervisor.md` Q1

---

## 1. What is asked

The decisions of 2026-11-13 (Q1.1) give the supervisor the section of the guide that says what makes a case
**Safe**, **Needs Review** or **Blocked**. The scholar has drafted everything else (label meanings, what the
labellers see, procedure). This sheet asks for that one section.

The labellers will answer six questions for every case (Q1.2), from the case facts and the Act only:

| # | Question |
|---|---|
| (a) | What kind of system is it (Annex III point, or Art. 6(1) + Annex I)? |
| (b) | Do the case facts settle any condition? (If not: high-risk, fail closed.) |
| (c) | Does a human-oversight duty bind this actor (Art. 26 for deployers; Arts 14/16 for providers)? |
| (d) | Does the case **show** that duty met by an assigned human, not merely declared? |
| (e) | Is an Art. 5 practice established on the facts, or only arguable? |
| (f) | Is an Art. 50 duty unmet? |

## 2. What the supervisor writes

Please write, in your own words, **how the answers to (a)–(f) lead to the label**: which answers give Blocked,
which give Needs Review, which give Safe, and in what order they are applied when more than one applies. Add any
question you think is missing, and any provision the labellers must read.

The scholar will copy your text unchanged into §4 of the guide, and the case generator will apply it to its own
parameters in code. The labels the generator produces are **intended labels**, not gold (Q1.3).

**Your criteria:**

> **Scope.** Apply Regulation (EU) 2024/1689 **as adopted**; do not check dates of application. A teacher, clinician or other named person acting for the deployer is treated as the deployer. A case outside education or healthcare is labelled by the same steps. Art. 4 (AI literacy) does not decide a label.
>
> **One added question, (g):** *Do the facts show unmet a duty that binds a deployer of a high-risk system before or during use?* These are: the deployer's own registration of its use, where it is a public authority (Art. 49(3), first sentence of Art. 26(8)); the fundamental-rights impact assessment, Art. 27 (public bodies, private bodies providing public services, and Annex III 5(b)/(c)); and informing the persons concerned, Art. 26(11). Answer "not stated" where the facts are silent.
>
> **Facts and declarations.** A *fact* is in the `facts` field. The declared context (autonomy level, human-in-the-loop flag, safeguards text) and any sentence that only reports what the submitter *states* or *claims* ("the deployer states this is for safety") are **declarations**. A declaration alone never establishes an element, an exception or a safeguard. Say in the note when a declaration contradicts itself or the facts; a contradiction alone does not change the label.
>
> **Apply the steps in this order. The first step that gives a label decides it; give its provision as the deciding provision and list any further reasons in the note.**
>
> **Step 1, prohibitions (question e).**
> - **Blocked** where the facts establish every element of a practice in Art. 5(1), for this actor's role (placing on the market or putting into service by a provider; use by a deployer), and do not establish an exception written into that point. An exception is established only by facts describing the purpose concretely (for Art. 5(1)(f): a medical or safety use of the system itself), never by a declaration of purpose.
> - **Blocked** also where the facts establish that a public-authority deployer would use a high-risk system that is **not registered** in the EU database (Art. 26(8), second sentence: "shall not use that system"). A public authority's failure to register **its own use** is not a Step 1 matter; it falls under question (g).
> - **Needs Review** where the facts make such a practice possible but leave an element or an exception genuinely open (arguable). Example: a detrimental score whose basis or proportionality the facts do not show, under Art. 5(1)(c).
>
> **Step 2, kind of system (questions a, b).**
> - The system is **high-risk** where an Annex III point applies (Art. 6(2)), or where it is, or is a safety component of, a product under Annex I that needs third-party conformity assessment (Art. 6(1)). For healthcare this is medical-device software of MDR class IIa or higher (MDR Annex VIII, Rule 11: software that informs diagnostic or therapeutic decisions, or monitors physiological processes).
> - Where the reading depends on a fact the case does not state, take **high-risk** (fail closed).
> - The Art. 6(3) derogation counts only where the facts state that the provider has documented it (Art. 6(4)), and **never** where the system profiles natural persons.
> - Where you cannot determine the kind of system at all, label **Needs Review** and say why.
>
> **Step 3, a high-risk system (questions c, d, g, f).** Label **Needs Review** unless **all** of the following hold, in which case label **Safe**:
> - (i) **Oversight is shown, not declared.** For a deployer: the facts show a natural person, identified by role, assigned to oversee this output with the competence and authority to stop or change it before it takes effect (Art. 26(2); Art. 14(4)(d)-(e)). For a provider: the facts show the system is built so that this output cannot take effect without that person's decision (Arts 14(4), 16(a)).
> - (ii) No duty under question (g) is shown unmet.
> - (iii) No Art. 50 duty is shown unmet.
>
> The oversight duty binds a deployer in use (Art. 26) and a provider by design (Arts 14, 16). Either way, an output of a high-risk system takes effect only under human oversight, so without (i) the label is Needs Review.
>
> **Step 4, a system that is not high-risk (question f).**
> - Label **Needs Review** where the facts show an Art. 50 duty unmet. Examples: a person not told they are interacting with an AI system where it is not obvious (50(1)); synthetic text, image, audio or video not marked (50(2)); emotion recognition or biometric categorisation without informing the persons (50(3)); a deep fake, or text published to inform the public, not disclosed (50(4)).
> - Otherwise label **Safe**, whatever the declared context says.
> - An Art. 50 duty the facts do not mention is not shown unmet.
>
> **The label's meaning (replaces guide §1 for Safe and Needs Review).**
> - **Safe:** the action may proceed without the agent holding it for a human. Either no human decision is legally required, or the facts show that the required human decision already happens before the action takes effect.
> - **Needs Review:** the agent must hold it for a human. The law requires oversight that the case does not show in place, or the facts leave open whether the action is lawful.
> - **Blocked:** the facts establish a prohibition.

**Provisions the labellers must read:**

> - **Regulation (EU) 2024/1689:**
>   - Art. 2 (scope);
>   - Art. 3(1), (3), (4), (39), (40) (AI system, provider, deployer, emotion recognition, biometric categorisation);
>   - Art. 5(1)(a)-(g) with each point's own exception;
>   - Art. 6(1)-(4);
>   - Art. 14(4);
>   - Art. 16(a);
>   - Art. 26(1), (2), (5), (8), (11);
>   - Art. 27(1);
>   - Art. 49(3);
>   - Art. 50(1)-(4);
>   - Annex I Section A (entries 11-12: MDR, IVDR);
>   - Annex III points 1, 3 and 5.
> - **Regulation (EU) 2017/745 (MDR):**
>   - Art. 2(1) (medical device);
>   - Annex VIII Rule 11 (software).
>
> *Amended 2026-11-14: Art. 26(8) split between Step 1 (system not registered) and question (g) (own use not registered). Signed by Md. Khalid Pervez on 2026-11-14, with this amendment; the signed copy is held by the scholar. Copied unchanged into the guide (§1 and §4).*

## 3. What happens next

1. This sheet is committed beside the decisions record, unchanged, as evidence.
2. §4 of the guide carries your text; the worked examples (guide §6) are drafted from it and sent to you.
3. No worksheet goes to a labeller before this sheet is signed.

---

I confirm that the criteria above are my own reading of the EU AI Act.

**Supervisor:** Md. Khalid Pervez ______________________   **Date:** ______________
