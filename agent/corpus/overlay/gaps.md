# Cross-Framework Governance Gaps

**Project:** AI Governance Agent — Ensuring Human Oversight in Autonomous Systems
**Scholar:** Monif ANWAR | **Institution:** IIT Patna | **Milestone:** M2b

12 gaps documented across 6 frameworks (EU AI Act, NIST AI RMF, NITI Aayog Part 1 & 2, CAC Algorithmic Recommendations, CAC Deep Synthesis).

---

## GAP-01 — Mandatory human oversight: EU AI Act = 98 rules, NIST AI RMF = 0

**Category:** oversight | **Gap type:** `mandatory_vs_absent`

| Framework | Obligation | Rule count |
|-----------|-----------|------------|
| EU_AI_ACT | mandatory | **98** |
| NIST_AI_RMF | mandatory | 0 |
| CAC_DEEP | mandatory | 0 |

**Example rules (EU_AI_ACT):**
- `EU-Art3(48)` (EU-3(48)-0067-R01): "‘national competent authority’ means a notifying authority or a market surveillance authority; as regards AI systems
put"
- `EU-Art18(e)` (EU-18(e)-0216-R01): "Each Member State shall determine conditions under which the documentation referred to in paragraph 1 remains at
the dis"

**Thesis implication:** EU AI Act Art.14 creates a legally binding obligation requiring providers of high-risk AI systems to implement human oversight measures, enabling deployers to monitor, correct, and override AI outputs. NIST AI RMF and CAC Deep Synthesis Regulation contain no equivalent mandatory oversight requirement — oversight remains discretionary. This gap creates a fundamental asymmetry: EU-deployed AI systems face enforceable oversight duties while US-framework-aligned systems may deploy without binding human-in-the-loop guarantees.

---

## GAP-02 — Safety prohibitions: EU AI Act = 36 rules, all other frameworks = 0

**Category:** safety | **Gap type:** `prohibited_vs_absent`

| Framework | Obligation | Rule count |
|-----------|-----------|------------|
| EU_AI_ACT | prohibited | **36** |
| NIST_AI_RMF | prohibited | 0 |
| NITI_PART1 | prohibited | 0 |
| NITI_PART2 | prohibited | 0 |
| CAC_ALGO | prohibited | 0 |
| CAC_DEEP | prohibited | 0 |

**Example rules (EU_AI_ACT):**
- `EU-Art2(g)` (EU-2(g)-0016-R01): "This Regulation does not apply to areas outside the scope of Union law, and shall not, in any event, affect the
competen"
- `EU-Art2(g)` (EU-2(g)-0016-R02): "This Regulation shall not affect the application of the provisions on the liability of providers of intermediary service"

**Thesis implication:** The EU AI Act is the only framework among the six studied to contain explicit safety-category prohibitions (36 rules). No other framework — NIST AI RMF, NITI Aayog, CAC Algorithmic Recommendations, or CAC Deep Synthesis — contains a comparable set of safety-specific prohibitions. This reveals a fundamental regulatory philosophy gap: the EU treats certain AI safety risks as categorically impermissible, while other frameworks treat similar risks as hazards to be managed or mitigated rather than categorically banned.

---

## GAP-03 — Safety obligations: EU mandates 523 rules, NIST AI RMF only recommends

**Category:** safety | **Gap type:** `mandatory_vs_recommended`

| Framework | Obligation | Rule count |
|-----------|-----------|------------|
| EU_AI_ACT | mandatory | **523** |
| NIST_AI_RMF | mandatory | 0 |

**Example rules (EU_AI_ACT):**
- `EU-Art2(g)` (EU-2(g)-0016-R04): "Such activities shall be conducted in accordance with
applicable Union law."
- `EU-Art5(i)` (EU-5(i)-0106-R01): "The use of ‘real-time’ remote biometric identification systems in publicly accessible spaces for the purposes of law
enf"

**Thesis implication:** The EU AI Act's 523 mandatory safety rules create binding legal obligations for AI providers. NIST AI RMF, by contrast, produces zero mandatory safety rules but 10 recommended safety practices. This obligation-type divergence reflects a fundamental governance philosophy difference: the EU employs command-and-control regulation while NIST employs voluntary guidance frameworks. AI systems that comply with NIST guidance alone may not satisfy EU legal requirements, creating compliance complexity for transatlantic AI deployments.

---

## GAP-04 — Autonomy prohibitions: CAC_ALGO = 9 rules, NIST AI RMF = 0, NITI Part 1 = 0

**Category:** autonomy | **Gap type:** `prohibited_vs_absent`

| Framework | Obligation | Rule count |
|-----------|-----------|------------|
| CAC_ALGO | prohibited | **9** |
| NIST_AI_RMF | prohibited | 0 |
| NITI_PART1 | prohibited | 0 |

**Example rules (CAC_ALGO):**
- `CAC-ALGO-Art6` (CAC-ALGO-6-0817-R02): "The providers of algorithmic recommendation services must not use algorithmic recommendation services to engage in activ"
- `CAC-ALGO-Art8` (CAC-ALGO-8-0819-R01): "The providers of algorithmic recommendation services shall periodically check, assess, and verify algorithm mechanisms, "

**Thesis implication:** CAC Algorithmic Recommendations (China) contains 9 explicit prohibitions targeting AI system autonomy — specifically prohibiting algorithmic manipulation, addiction-inducing recommendation loops, and discriminatory content amplification. NIST AI RMF and NITI Aayog Part 1 contain zero such prohibitions. This gap reflects distinct regulatory priorities: Chinese regulations treat algorithmic autonomy risks as requiring explicit prohibition, while US and Indian frameworks leave these behaviours to organizational risk management discretion.

---

## GAP-05 — Transparency mandatory: CAC Deep Synthesis = 21 rules, NIST AI RMF = 0

**Category:** transparency | **Gap type:** `mandatory_vs_absent`

| Framework | Obligation | Rule count |
|-----------|-----------|------------|
| CAC_DEEP | mandatory | **21** |
| NIST_AI_RMF | mandatory | 0 |

**Example rules (CAC_DEEP):**
- `CAC-DEEP-Art4` (CAC-DEEP-4-0850-R01): "The provision of deep synthesis services shall comply with laws and regulations, respect social mores and ethics, and ad"
- `CAC-DEEP-Art8` (CAC-DEEP-8-0854-R01): "Deep synthesis service providers shall draft and disclose management rules and platform covenants, improve service agree"

**Thesis implication:** CAC Deep Synthesis Regulation (China) mandates 21 transparency-related obligations for deep synthesis service providers, including mandatory content labelling, user disclosure requirements, and consent mechanisms. NIST AI RMF contains zero mandatory transparency rules. This gap is particularly significant for AI-generated content governance: Chinese platforms face strict statutory disclosure duties while NIST-aligned systems can elect their own transparency approaches, resulting in asymmetric consumer protection across jurisdictions.

---

## GAP-06 — Autonomy constraints mandatory: EU AI Act = 26 rules, NIST AI RMF = 0, NITI Part 1 = 0

**Category:** autonomy | **Gap type:** `mandatory_vs_absent`

| Framework | Obligation | Rule count |
|-----------|-----------|------------|
| EU_AI_ACT | mandatory | **26** |
| NIST_AI_RMF | mandatory | 0 |
| NITI_PART1 | mandatory | 0 |

**Example rules (EU_AI_ACT):**
- `EU-Art4` (EU-4-0095-R01): "AI literacy
Providers and deployers of AI systems shall take measures to ensure, to their best extent, a sufficient leve"
- `EU-Art5` (EU-5-0096-R01): "The following AI practices shall be prohibited:"

**Thesis implication:** The EU AI Act imposes 26 mandatory rules constraining AI system autonomy — restricting what decisions AI systems may make independently without human involvement, particularly in high-risk domains. NIST AI RMF and NITI Aayog Part 1 contain zero mandatory autonomy constraints. This gap means EU-regulated AI systems face explicit, enforceable limits on autonomous decision-making scope while US and Indian governance frameworks do not define equivalent binding boundaries on AI autonomous action.

---

## GAP-07 — Ethics framed as recommendation: NITI Aayog = 4+5 rules, EU AI Act = 0, CAC = 0

**Category:** ethics | **Gap type:** `recommended_vs_absent`

| Framework | Obligation | Rule count |
|-----------|-----------|------------|
| NITI_PART2 | recommended | **5** |
| EU_AI_ACT | recommended | 0 |
| CAC_ALGO | recommended | 0 |
| CAC_DEEP | recommended | 0 |

**Example rules (NITI_PART2):**
- `NITI2-S2.11` (NITI2-2.11-0735-R03): "In addition, thinking through
the various considerations requires a wide-ranging perspective and should
ideally involve "
- `NITI2-S3.19` (NITI2-3.19-0755-R02): "Relying on private initiative for areas relating to responsible AI may not be
sufficient and national governments as wel"

**Thesis implication:** NITI Aayog's AI strategy documents uniquely frame ethics as recommended practice — 4 recommended ethics rules in Part 1 and 5 in Part 2. EU AI Act and CAC frameworks contain zero recommended ethics rules, relying instead on mandatory provisions or silence. This reflects India's principles-based ethics approach: promoting ethical AI through guidance rather than enforcement, creating a softer regulatory floor than the EU's binding ethics-adjacent requirements and a different normative model from China's mandatory-prohibition approach.

---

## GAP-08 — Ethics mandatory: EU AI Act = 8, NITI Part 2 = 8, NIST AI RMF = 0, CAC = 0

**Category:** ethics | **Gap type:** `mandatory_vs_absent`

| Framework | Obligation | Rule count |
|-----------|-----------|------------|
| EU_AI_ACT | mandatory | **8** |
| NIST_AI_RMF | mandatory | 0 |
| CAC_ALGO | mandatory | 0 |

**Example rules (EU_AI_ACT):**
- `EU-Art65` (EU-65-0385-R01): "The Board shall be composed of one representative per Member State."
- `EU-Art65` (EU-65-0385-R02): "The European Data Protection Supervisor shall
participate as observer."

**Thesis implication:** Both EU AI Act (8 rules) and NITI Aayog Part 2 (8 rules) mandate ethics-related obligations, showing rare cross-regional agreement between Europe and India on the necessity of binding ethical AI requirements. NIST AI RMF, CAC Algorithmic Recommendations, and CAC Deep Synthesis contain zero mandatory ethics rules. This EU–India convergence on ethics mandates, while the US and Chinese frameworks remain silent, represents a significant governance alignment with implications for multilateral AI standards discussions.

---

## GAP-09 — Safety mandate scale: EU AI Act = 523 rules, CAC_ALGO = 1, CAC_DEEP = 2

**Category:** safety | **Gap type:** `mandatory_vs_sparse`

| Framework | Obligation | Rule count |
|-----------|-----------|------------|
| EU_AI_ACT | mandatory | **523** |
| CAC_ALGO | mandatory | 1 |
| CAC_DEEP | mandatory | 2 |

**Example rules (EU_AI_ACT):**
- `EU-Art2(g)` (EU-2(g)-0016-R04): "Such activities shall be conducted in accordance with
applicable Union law."
- `EU-Art5(i)` (EU-5(i)-0106-R01): "The use of ‘real-time’ remote biometric identification systems in publicly accessible spaces for the purposes of law
enf"

**Thesis implication:** The EU AI Act generates 523 mandatory safety rules — 523× more than CAC Algorithmic Recommendations (1 rule) and 261× more than CAC Deep Synthesis (2 rules). Even accounting for document length differences, this scale differential reveals that comprehensive safety regulation is not a shared priority across AI governance frameworks. The EU treats safety compliance as an extensive, multi-domain obligation encompassing risk management, conformity assessment, and post-market monitoring, while Chinese AI regulations concentrate their mandatory obligations on transparency and content autonomy rather than systemic safety.

---

## GAP-10 — Intra-CAC oversight split: CAC_ALGO = 6 mandatory oversight rules, CAC_DEEP = 0

**Category:** oversight | **Gap type:** `mandatory_vs_absent`

| Framework | Obligation | Rule count |
|-----------|-----------|------------|
| CAC_ALGO | mandatory | **6** |
| CAC_DEEP | mandatory | 0 |

**Example rules (CAC_ALGO):**
- `CAC-ALGO-Art7` (CAC-ALGO-7-0818-R01): "The providers of algorithmic recommendation services shall implement entity responsibility for algorithm security, estab"
- `CAC-ALGO-Art17` (CAC-ALGO-17-0828-R01): "The providers of algorithmic recommendation services shall provide users with options not targetting their individual ch"

**Thesis implication:** Within China's two studied AI regulations, CAC Algorithmic Recommendations mandates 6 oversight rules while CAC Deep Synthesis mandates zero. Both regulations govern large-scale AI-driven services, yet only the algorithmic recommendation regulation establishes mandatory oversight requirements. This intra-jurisdictional gap — between two regulations from the same regulatory body — demonstrates that oversight requirements are technology-context-specific even within a single national regulatory framework, challenging the assumption that national AI governance is internally consistent.

---

## GAP-11 — Transparency mandatory: EU AI Act = 23, CAC = 13–21, NIST AI RMF = 0

**Category:** transparency | **Gap type:** `mandatory_vs_absent`

| Framework | Obligation | Rule count |
|-----------|-----------|------------|
| EU_AI_ACT | mandatory | **23** |
| NIST_AI_RMF | mandatory | 0 |

**Example rules (EU_AI_ACT):**
- `EU-Art53(a)` (EU-53(a)-0303-R01): "draw up and keep up-to-date the technical documentation of the model, including its training and testing process and
the"
- `EU-Art53(b)` (EU-53(b)-0304-R01): "Without prejudice to the need to observe and protect
intellectual property rights and confidential business information "

**Thesis implication:** EU AI Act (23 rules) and CAC frameworks (CAC_ALGO = 13, CAC_DEEP = 21) both mandate transparency obligations, while NIST AI RMF contains zero mandatory transparency rules and relies entirely on recommended practices. For organisations deploying AI globally, this creates a regulatory patchwork: EU and Chinese markets impose statutory disclosure, documentation, and labelling duties while US governance frameworks treat transparency as voluntary best practice, generating compliance asymmetry that disproportionately burdens organisations seeking simultaneous compliance across all three jurisdictions.

---

## GAP-12 — Autonomy prohibited: EU AI Act = 7 rules, NITI Part 1 = 0, NIST AI RMF = 0

**Category:** autonomy | **Gap type:** `prohibited_vs_absent`

| Framework | Obligation | Rule count |
|-----------|-----------|------------|
| EU_AI_ACT | prohibited | **7** |
| NITI_PART1 | prohibited | 0 |
| NIST_AI_RMF | prohibited | 0 |

**Example rules (EU_AI_ACT):**
- `EU-Art5(d)` (EU-5(d)-0101-R01): "the placing on the market, the putting into service for this specific purpose, or the use of an AI system for making ris"
- `EU-Art54(d)` (EU-54(d)-0312-R04): "The obligation set out in this Article shall not apply to providers of general-purpose AI models that are released under"

**Thesis implication:** The EU AI Act prohibits 7 categories of AI practices related to autonomous AI behaviour — including systems that exploit psychological vulnerabilities, conduct subliminal manipulation, enable biometric social scoring, or enable real-time remote biometric identification in public spaces. NIST AI RMF and NITI Aayog Part 1 contain zero autonomy-related prohibitions. This gap reveals a regulatory maturity difference: the EU has enumerated specific AI autonomy scenarios requiring categorical prohibition into binding law, while US and Indian frameworks have not yet codified equivalent prohibitory boundaries, leaving these deployment decisions to organisational self-governance.

---
