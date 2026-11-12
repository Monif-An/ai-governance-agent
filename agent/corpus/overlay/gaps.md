# Cross-Framework Governance Gaps

**Project:** AI Governance Agent — Ensuring Human Oversight in Autonomous Systems
**Scholar:** Monif | **Institution:** IIT Patna | **Milestones:** M2b, re-read in M3a-P30Y

13 gaps across 6 frameworks (EU AI Act, NIST AI RMF, NITI Aayog Part 1 & 2, CAC Algorithmic Recommendations, CAC Deep Synthesis), re-verified against the 1,143-rule corpus. Counts are multi-label (a rule counts under every category it carries); the primary-category count is in brackets.

| Status | Gaps |
|---|---|
| holds | GAP-02, GAP-05 |
| moved | GAP-01, GAP-03, GAP-07, GAP-09, GAP-11 |
| closed | GAP-04, GAP-06, GAP-08, GAP-10, GAP-12 |
| new | GAP-13 |

---

## GAP-01 — Mandatory human oversight: EU AI Act = 218 rules, NIST AI RMF = 0, CAC Deep Synthesis = 2

**Status:** moved | **Category:** oversight | **Gap type:** `mandatory_vs_absent`

*EU mandatory oversight rules grew from 98 to 218 as the EU text was segmented at paragraph level; NIST still has none, but CAC Deep Synthesis now has 2.*

| Framework | Obligation | Rule count [primary] |
|-----------|-----------|------------|
| EU_AI_ACT | mandatory | **218** [149] |
| NIST_AI_RMF | mandatory | 0 [0] |
| CAC_DEEP | mandatory | 2 [0] |

**M2b:** Mandatory human oversight: EU AI Act = 98 rules, NIST AI RMF = 0

**Example rules (EU_AI_ACT):**
- `EU-Art2(5)` (EU-2(5)-1014-R01): "This Regulation shall not affect the application of the provisions on the liability of providers of intermediary service"
- `EU-Art3(48)` (EU-3(48)-0067-R01): "‘national competent authority’ means a notifying authority or a market surveillance authority; as regards AI systems
put"

**Thesis implication:** EU AI Act Art.14 creates a legally binding obligation requiring providers of high-risk AI systems to implement human oversight measures, enabling deployers to monitor, correct, and override AI outputs; the corpus holds 218 mandatory oversight rules for it. NIST AI RMF contains no mandatory oversight requirement and CAC Deep Synthesis only 2, so oversight elsewhere remains largely discretionary. EU-deployed AI systems face enforceable oversight duties while US-framework-aligned systems may deploy without binding human-in-the-loop guarantees.

---

## GAP-02 — Safety prohibitions: EU AI Act = 4 rules, all other frameworks = 0

**Status:** holds | **Category:** safety | **Gap type:** `prohibited_vs_absent`

*Still EU-only, but 4 safety prohibitions, not 36: the M2b count included mandates the parser later read as obligations (P30E/P30F) and rules P30Q-T re-segmented; freeze 1.1 (P30AD) relabelled Art. 78(3) (authorities' confidentiality) as a mandatory duty, 5 -> 4. The shape of the gap (EU alone prohibits) is unchanged.*

| Framework | Obligation | Rule count [primary] |
|-----------|-----------|------------|
| EU_AI_ACT | prohibited | **4** [4] |
| NIST_AI_RMF | prohibited | 0 [0] |
| NITI_PART1 | prohibited | 0 [0] |
| NITI_PART2 | prohibited | 0 [0] |
| CAC_ALGO | prohibited | 0 [0] |
| CAC_DEEP | prohibited | 0 [0] |

**M2b:** Safety prohibitions: EU AI Act = 36 rules, all other frameworks = 0

**Example rules (EU_AI_ACT):**
- `EU-Art5(1)(f)` (EU-5(f)-0103-R01): "the placing on the market, the putting into service for this specific purpose, or the use of AI systems to infer emotion"
- `EU-Art23(2)` (EU-23(2)-1095-R01): "Where an importer has sufficient reason to consider that a high-risk AI system is not in conformity with this
Regulation"

**Thesis implication:** The EU AI Act is the only framework among the six studied to contain explicit safety-category prohibitions (4 rules). No other framework (NIST AI RMF, NITI Aayog, CAC Algorithmic Recommendations, or CAC Deep Synthesis) contains a safety-specific prohibition. The EU treats certain AI safety risks as categorically impermissible, while the other frameworks treat similar risks as hazards to be managed or mitigated rather than banned.

---

## GAP-03 — Safety obligations: EU mandates 219 rules, NIST AI RMF only recommends

**Status:** moved | **Category:** safety | **Gap type:** `mandatory_vs_recommended`

*EU mandatory safety rules fall from 523 to 219 (the M2b count included rules re-categorised by P30H and re-segmented by P30Q-T); NIST still mandates none and now carries 1 recommended safety rule, not 10.*

| Framework | Obligation | Rule count [primary] |
|-----------|-----------|------------|
| EU_AI_ACT | mandatory | **219** [219] |
| NIST_AI_RMF | mandatory | 0 [0] |

**M2b:** Safety obligations: EU mandates 523 rules, NIST AI RMF only recommends

**Example rules (EU_AI_ACT):**
- `EU-Art5(2)-after(b)` (EU-5(2)-1029-R01): "In addition, the use of ‘real-time’ remote biometric identification systems in publicly accessible spaces for the purpos"
- `EU-Art6(1)` (EU-6-0109-R01): "Irrespective of whether an AI system is placed on the market or put into service independently of the products
referred "

**Thesis implication:** The EU AI Act's 219 mandatory safety rules create binding legal obligations for AI providers. NIST AI RMF, by contrast, produces no mandatory safety rule; its safety content is voluntary guidance. The EU employs command-and-control regulation while NIST employs a voluntary framework, so AI systems that follow NIST guidance alone may not satisfy EU legal requirements, creating compliance complexity for transatlantic AI deployments.

---

## GAP-04 — Autonomy prohibitions: CAC_ALGO = 9 rules, NIST AI RMF = 0, NITI Part 1 = 0

**Status:** closed | **Category:** autonomy | **Gap type:** `prohibited_vs_absent`

*Closed by a change of method, not of the frameworks: P30H retired the `autonomy` category (its terms are empty), so no rule carries it. The nine CAC Algorithmic Recommendations prohibitions are now counted under transparency and ethics; their story continues as GAP-13. Autonomy is read from autonomy_level (corpus/overlay/autonomy_by_framework.csv).*

| Framework | Obligation | Rule count [primary] |
|-----------|-----------|------------|
| CAC_ALGO | prohibited | **0** [0] |
| NIST_AI_RMF | prohibited | 0 [0] |
| NITI_PART1 | prohibited | 0 [0] |

**M2b:** Autonomy prohibitions: CAC_ALGO = 9 rules, NIST AI RMF = 0, NITI Part 1 = 0

**Thesis implication:** M2b reading, kept as history: CAC Algorithmic Recommendations (China) contains 9 explicit prohibitions targeting algorithmic manipulation, addiction-inducing recommendation loops, and discriminatory content amplification, while NIST AI RMF and NITI Aayog Part 1 contain none.

---

## GAP-05 — Transparency mandatory: CAC Deep Synthesis = 23 rules, NIST AI RMF = 0

**Status:** holds | **Category:** transparency | **Gap type:** `mandatory_vs_absent`

*CAC Deep Synthesis transparency mandates 21 -> 23; NIST still 0.*

| Framework | Obligation | Rule count [primary] |
|-----------|-----------|------------|
| CAC_DEEP | mandatory | **23** [21] |
| NIST_AI_RMF | mandatory | 0 [0] |

**M2b:** Transparency mandatory: CAC Deep Synthesis = 21 rules, NIST AI RMF = 0

**Example rules (CAC_DEEP):**
- `CAC-DEEP-Art4` (CAC-DEEP-4-0850-R01): "The provision of deep synthesis services shall comply with laws and regulations, respect social mores and ethics, and ad"
- `CAC-DEEP-Art7` (CAC-DEEP-7-0853-R01): "Deep synthesis service providers shall implement primary responsibility for information security, establishing and compl"

**Thesis implication:** CAC Deep Synthesis Regulation (China) mandates 23 transparency-related obligations for deep synthesis service providers, including mandatory content labelling, user disclosure requirements, and consent mechanisms. NIST AI RMF contains no mandatory transparency rule. Chinese platforms face strict statutory disclosure duties for AI-generated content while NIST-aligned systems choose their own transparency approach, giving asymmetric consumer protection across jurisdictions.

---

## GAP-06 — Autonomy constraints mandatory: EU AI Act = 26 rules, NIST AI RMF = 0, NITI Part 1 = 0

**Status:** closed | **Category:** autonomy | **Gap type:** `mandatory_vs_absent`

*Closed by a change of method: P30H retired the `autonomy` category, so no rule carries it. Autonomy is read from autonomy_level instead, where no framework contemplates fully autonomous operation (corpus/overlay/autonomy_by_framework.csv).*

| Framework | Obligation | Rule count [primary] |
|-----------|-----------|------------|
| EU_AI_ACT | mandatory | **0** [0] |
| NIST_AI_RMF | mandatory | 0 [0] |
| NITI_PART1 | mandatory | 0 [0] |

**M2b:** Autonomy constraints mandatory: EU AI Act = 26 rules, NIST AI RMF = 0, NITI Part 1 = 0

**Thesis implication:** M2b reading, kept as history: the EU AI Act imposed 26 mandatory rules constraining AI system autonomy, while NIST AI RMF and NITI Aayog Part 1 contained none.

---

## GAP-07 — Ethics framed as recommendation: NITI Aayog = 3+3 rules, EU AI Act = 0, CAC = 0

**Status:** moved | **Category:** ethics | **Gap type:** `recommended_vs_absent`

*NITI Aayog still alone in framing ethics as recommendation: Part 1 = 3, Part 2 = 3 (M2b: 4 and 5); EU AI Act and CAC still 0.*

| Framework | Obligation | Rule count [primary] |
|-----------|-----------|------------|
| NITI_PART2 | recommended | **3** [3] |
| EU_AI_ACT | recommended | 0 [0] |
| CAC_ALGO | recommended | 0 [0] |
| CAC_DEEP | recommended | 0 [0] |

**M2b:** Ethics framed as recommendation: NITI Aayog = 4+5 rules, EU AI Act = 0, CAC = 0

**Example rules (NITI_PART2):**
- `NITI2-S1.3` (NITI2-1.3-0721-R03): "It should also strive
to ensure that an unfair exclusion of services or benefits does
not happen."
- `NITI2-S1.3` (NITI2-1.3-0721-R04): "Principle of Privacy and Security AI should maintain privacy and security of data - of individuals
or entities that is u"

**Thesis implication:** NITI Aayog's AI strategy documents uniquely frame ethics as recommended practice: 3 recommended ethics rules in Part 1 and 3 in Part 2. The EU AI Act and the CAC frameworks contain no recommended ethics rule, relying instead on mandatory provisions or silence. This reflects India's principles-based approach, promoting ethical AI through guidance rather than enforcement.

---

## GAP-08 — Ethics mandatory: EU AI Act = 8, NITI Part 2 = 8, NIST AI RMF = 0, CAC = 0

**Status:** closed | **Category:** ethics | **Gap type:** `mandatory_vs_absent`

*The M2b claim (EU and NITI Part 2 mandate ethics, NIST and CAC are silent) no longer holds: NIST, CAC Algorithmic Recommendations and CAC Deep Synthesis each carry 1 mandatory ethics rule, and the EU now carries 34 against NITI Part 2's 4. The EU-heavy distribution remains visible in the overlay, but not as an absence.*

| Framework | Obligation | Rule count [primary] |
|-----------|-----------|------------|
| EU_AI_ACT | mandatory | **34** [12] |
| NIST_AI_RMF | mandatory | 1 [1] |
| CAC_ALGO | mandatory | 2 [0] |

**M2b:** Ethics mandatory: EU AI Act = 8, NITI Part 2 = 8, NIST AI RMF = 0, CAC = 0

**Example rules (EU_AI_ACT):**
- `EU-Art3(48)` (EU-3(48)-0067-R01): "‘national competent authority’ means a notifying authority or a market surveillance authority; as regards AI systems
put"
- `EU-Art5(4)` (EU-5(4)-1031-R01): "Without prejudice to paragraph 3, each use of a ‘real-time’ remote biometric identification system in publicly
accessibl"

**Thesis implication:** M2b reading, kept as history: both the EU AI Act and NITI Aayog Part 2 mandated ethics-related obligations (8 rules each) while NIST AI RMF and the CAC frameworks contained none.

---

## GAP-09 — Safety mandate scale: EU AI Act = 219 rules, CAC_ALGO = 1, CAC_DEEP = 2

**Status:** moved | **Category:** safety | **Gap type:** `mandatory_vs_sparse`

*Scale differential still holds: EU 219 mandatory safety rules (M2b: 523) against CAC Algorithmic Recommendations 1 and CAC Deep Synthesis 2.*

| Framework | Obligation | Rule count [primary] |
|-----------|-----------|------------|
| EU_AI_ACT | mandatory | **219** [219] |
| CAC_ALGO | mandatory | 1 [1] |
| CAC_DEEP | mandatory | 2 [2] |

**M2b:** Safety mandate scale: EU AI Act = 523 rules, CAC_ALGO = 1, CAC_DEEP = 2

**Example rules (EU_AI_ACT):**
- `EU-Art5(2)-after(b)` (EU-5(2)-1029-R01): "In addition, the use of ‘real-time’ remote biometric identification systems in publicly accessible spaces for the purpos"
- `EU-Art6(1)` (EU-6-0109-R01): "Irrespective of whether an AI system is placed on the market or put into service independently of the products
referred "

**Thesis implication:** The EU AI Act generates 219 mandatory safety rules, against 1 in CAC Algorithmic Recommendations and 2 in CAC Deep Synthesis. Even accounting for document length, comprehensive safety regulation is not a shared priority: the EU treats safety as an extensive obligation spanning risk management, conformity assessment and post-market monitoring, while the Chinese regulations concentrate their mandates on transparency and content integrity rather than systemic safety.

---

## GAP-10 — Intra-CAC oversight split: CAC_ALGO = 6 mandatory oversight rules, CAC_DEEP = 0

**Status:** closed | **Category:** oversight | **Gap type:** `mandatory_vs_absent`

*Closed: CAC Algorithmic Recommendations and CAC Deep Synthesis now carry 2 mandatory oversight rules each (M2b: 6 and 0), so the intra-CAC split is gone.*

| Framework | Obligation | Rule count [primary] |
|-----------|-----------|------------|
| CAC_ALGO | mandatory | **2** [2] |
| CAC_DEEP | mandatory | 2 [0] |

**M2b:** Intra-CAC oversight split: CAC_ALGO = 6 mandatory oversight rules, CAC_DEEP = 0

**Example rules (CAC_ALGO):**
- `CAC-ALGO-Art7` (CAC-ALGO-7-0818-R01): "The providers of algorithmic recommendation services shall implement entity responsibility for algorithm security, estab"
- `CAC-ALGO-Art17` (CAC-ALGO-17-0828-R04): "Where algorithmic recommendation service providers' use of algorithms causes a major impact on users' rights and interes"

**Thesis implication:** M2b reading, kept as history: within China's two studied AI regulations, CAC Algorithmic Recommendations mandated 6 oversight rules while CAC Deep Synthesis mandated none.

---

## GAP-11 — Transparency mandatory: EU AI Act = 53, CAC = 19–23, NIST AI RMF = 0

**Status:** moved | **Category:** transparency | **Gap type:** `mandatory_vs_absent`

*EU transparency mandates 23 -> 53 (paragraph-level EU segmentation and multi-label categories); CAC 19 and 23; NIST still 0.*

| Framework | Obligation | Rule count [primary] |
|-----------|-----------|------------|
| EU_AI_ACT | mandatory | **53** [23] |
| NIST_AI_RMF | mandatory | 0 [0] |

**M2b:** Transparency mandatory: EU AI Act = 23, CAC = 13–21, NIST AI RMF = 0

**Example rules (EU_AI_ACT):**
- `EU-Art6(4)` (EU-6(4)-1039-R03): "Upon request of national competent authorities, the provider shall provide the documentation of
the assessment."
- `EU-Art8(2)` (EU-8(2)-1047-R02): "In ensuring
the compliance of high-risk AI systems referred to in paragraph 1 with the requirements set out in this Sect"

**Thesis implication:** The EU AI Act (53 rules) and the CAC frameworks (CAC_ALGO = 19, CAC_DEEP = 23) both mandate transparency obligations, while NIST AI RMF contains no mandatory transparency rule. For organisations deploying AI globally this is a regulatory patchwork: EU and Chinese markets impose statutory disclosure, documentation and labelling duties while US guidance treats transparency as voluntary best practice.

---

## GAP-12 — Autonomy prohibited: EU AI Act = 7 rules, NITI Part 1 = 0, NIST AI RMF = 0

**Status:** closed | **Category:** autonomy | **Gap type:** `prohibited_vs_absent`

*Closed by a change of method: P30H retired the `autonomy` category. The EU's Article 5 prohibited practices are matched by the specific-practice key (corpus/taxonomy/art5_practices.json), not by a category, and are counted under safety and ethics.*

| Framework | Obligation | Rule count [primary] |
|-----------|-----------|------------|
| EU_AI_ACT | prohibited | **0** [0] |
| NITI_PART1 | prohibited | 0 [0] |
| NIST_AI_RMF | prohibited | 0 [0] |

**M2b:** Autonomy prohibited: EU AI Act = 7 rules, NITI Part 1 = 0, NIST AI RMF = 0

**Thesis implication:** M2b reading, kept as history: the EU AI Act prohibited 7 categories of AI practices related to autonomous AI behaviour, while NIST AI RMF and NITI Aayog Part 1 contained none.

---

## GAP-13 — Information-integrity prohibitions: CAC_ALGO = 8, CAC_DEEP = 4, EU AI Act = 1, NIST and NITI = 0

**Status:** new | **Category:** transparency | **Gap type:** `prohibited_vs_absent`

*New in the P30Y re-reading. It carries GAP-04's CAC prohibitions, now counted under transparency: information-integrity bans that only the Chinese regulations contain. Freeze 1.1 (P30AD): 9 -> 8, CAC-ALGO-29 (inspectors' confidentiality) is a mandatory duty of an authority, not a prohibited practice.*

| Framework | Obligation | Rule count [primary] |
|-----------|-----------|------------|
| CAC_ALGO | prohibited | **8** [8] |
| CAC_DEEP | prohibited | 4 [4] |
| EU_AI_ACT | prohibited | 1 [0] |
| NIST_AI_RMF | prohibited | 0 [0] |
| NITI_PART1 | prohibited | 0 [0] |
| NITI_PART2 | prohibited | 0 [0] |

**Example rules (CAC_ALGO):**
- `CAC-ALGO-Art6` (CAC-ALGO-6-0817-R02): "The providers of algorithmic recommendation services must not use algorithmic recommendation services to engage in activ"
- `CAC-ALGO-Art8` (CAC-ALGO-8-0819-R01): "The providers of algorithmic recommendation services shall periodically check, assess, and verify algorithm mechanisms, "

**Thesis implication:** Only the Chinese regulations prohibit specific information-integrity practices: CAC Algorithmic Recommendations bans fake accounts and fabricated engagement, pushing harmful content to minors and unfair algorithmic treatment of consumers (8 rules), and CAC Deep Synthesis bans producing fake news and removing synthetic-content labels (4 rules). The EU AI Act has a single transparency-category prohibition and NIST AI RMF and NITI Aayog none. China legislates the integrity of the information AI produces as a ban; the other frameworks address it, if at all, through disclosure duties or guidance.

---
