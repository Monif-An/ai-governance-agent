import json
import sqlite3
from pathlib import Path

DB_FILE = Path("corpus/overlay/overlay.db")
RULES_FILE = Path("corpus/rules/rules_enriched.jsonl")
GAPS_JSON = Path("corpus/overlay/gaps.json")
GAPS_MD = Path("corpus/overlay/gaps.md")

CURATED_GAPS = [
    {
        "gap_id": "GAP-01",
        "title": "Mandatory human oversight: EU AI Act = 98 rules, NIST AI RMF = 0",
        "category": "oversight",
        "gap_type": "mandatory_vs_absent",
        "stronger_framework": "EU_AI_ACT",
        "stronger_obligation": "mandatory",
        "weaker_pairs": [("NIST_AI_RMF", "mandatory"), ("CAC_DEEP", "mandatory")],
        "thesis_implication": (
            "EU AI Act Art.14 creates a legally binding obligation requiring providers of "
            "high-risk AI systems to implement human oversight measures, enabling deployers to "
            "monitor, correct, and override AI outputs. NIST AI RMF and CAC Deep Synthesis "
            "Regulation contain no equivalent mandatory oversight requirement — oversight remains "
            "discretionary. This gap creates a fundamental asymmetry: EU-deployed AI systems face "
            "enforceable oversight duties while US-framework-aligned systems may deploy without "
            "binding human-in-the-loop guarantees."
        ),
    },
    {
        "gap_id": "GAP-02",
        "title": "Safety prohibitions: EU AI Act = 36 rules, all other frameworks = 0",
        "category": "safety",
        "gap_type": "prohibited_vs_absent",
        "stronger_framework": "EU_AI_ACT",
        "stronger_obligation": "prohibited",
        "weaker_pairs": [
            ("NIST_AI_RMF", "prohibited"),
            ("NITI_PART1", "prohibited"),
            ("NITI_PART2", "prohibited"),
            ("CAC_ALGO", "prohibited"),
            ("CAC_DEEP", "prohibited"),
        ],
        "thesis_implication": (
            "The EU AI Act is the only framework among the six studied to contain explicit "
            "safety-category prohibitions (36 rules). No other framework — NIST AI RMF, NITI "
            "Aayog, CAC Algorithmic Recommendations, or CAC Deep Synthesis — contains a "
            "comparable set of safety-specific prohibitions. This reveals a fundamental regulatory "
            "philosophy gap: the EU treats certain AI safety risks as categorically impermissible, "
            "while other frameworks treat similar risks as hazards to be managed or mitigated "
            "rather than categorically banned."
        ),
    },
    {
        "gap_id": "GAP-03",
        "title": "Safety obligations: EU mandates 523 rules, NIST AI RMF only recommends",
        "category": "safety",
        "gap_type": "mandatory_vs_recommended",
        "stronger_framework": "EU_AI_ACT",
        "stronger_obligation": "mandatory",
        "weaker_pairs": [("NIST_AI_RMF", "mandatory")],
        "thesis_implication": (
            "The EU AI Act's 523 mandatory safety rules create binding legal obligations for AI "
            "providers. NIST AI RMF, by contrast, produces zero mandatory safety rules but 10 "
            "recommended safety practices. This obligation-type divergence reflects a fundamental "
            "governance philosophy difference: the EU employs command-and-control regulation while "
            "NIST employs voluntary guidance frameworks. AI systems that comply with NIST guidance "
            "alone may not satisfy EU legal requirements, creating compliance complexity for "
            "transatlantic AI deployments."
        ),
    },
    {
        "gap_id": "GAP-04",
        "title": "Autonomy prohibitions: CAC_ALGO = 9 rules, NIST AI RMF = 0, NITI Part 1 = 0",
        "category": "autonomy",
        "gap_type": "prohibited_vs_absent",
        "stronger_framework": "CAC_ALGO",
        "stronger_obligation": "prohibited",
        "weaker_pairs": [("NIST_AI_RMF", "prohibited"), ("NITI_PART1", "prohibited")],
        "thesis_implication": (
            "CAC Algorithmic Recommendations (China) contains 9 explicit prohibitions targeting "
            "AI system autonomy — specifically prohibiting algorithmic manipulation, "
            "addiction-inducing recommendation loops, and discriminatory content amplification. "
            "NIST AI RMF and NITI Aayog Part 1 contain zero such prohibitions. This gap reflects "
            "distinct regulatory priorities: Chinese regulations treat algorithmic autonomy risks "
            "as requiring explicit prohibition, while US and Indian frameworks leave these "
            "behaviours to organizational risk management discretion."
        ),
    },
    {
        "gap_id": "GAP-05",
        "title": "Transparency mandatory: CAC Deep Synthesis = 21 rules, NIST AI RMF = 0",
        "category": "transparency",
        "gap_type": "mandatory_vs_absent",
        "stronger_framework": "CAC_DEEP",
        "stronger_obligation": "mandatory",
        "weaker_pairs": [("NIST_AI_RMF", "mandatory")],
        "thesis_implication": (
            "CAC Deep Synthesis Regulation (China) mandates 21 transparency-related obligations "
            "for deep synthesis service providers, including mandatory content labelling, user "
            "disclosure requirements, and consent mechanisms. NIST AI RMF contains zero mandatory "
            "transparency rules. This gap is particularly significant for AI-generated content "
            "governance: Chinese platforms face strict statutory disclosure duties while "
            "NIST-aligned systems can elect their own transparency approaches, resulting in "
            "asymmetric consumer protection across jurisdictions."
        ),
    },
    {
        "gap_id": "GAP-06",
        "title": "Autonomy constraints mandatory: EU AI Act = 26 rules, NIST AI RMF = 0, NITI Part 1 = 0",
        "category": "autonomy",
        "gap_type": "mandatory_vs_absent",
        "stronger_framework": "EU_AI_ACT",
        "stronger_obligation": "mandatory",
        "weaker_pairs": [("NIST_AI_RMF", "mandatory"), ("NITI_PART1", "mandatory")],
        "thesis_implication": (
            "The EU AI Act imposes 26 mandatory rules constraining AI system autonomy — "
            "restricting what decisions AI systems may make independently without human "
            "involvement, particularly in high-risk domains. NIST AI RMF and NITI Aayog Part 1 "
            "contain zero mandatory autonomy constraints. This gap means EU-regulated AI systems "
            "face explicit, enforceable limits on autonomous decision-making scope while US and "
            "Indian governance frameworks do not define equivalent binding boundaries on AI "
            "autonomous action."
        ),
    },
    {
        "gap_id": "GAP-07",
        "title": "Ethics framed as recommendation: NITI Aayog = 4+5 rules, EU AI Act = 0, CAC = 0",
        "category": "ethics",
        "gap_type": "recommended_vs_absent",
        "stronger_framework": "NITI_PART2",
        "stronger_obligation": "recommended",
        "weaker_pairs": [
            ("EU_AI_ACT", "recommended"),
            ("CAC_ALGO", "recommended"),
            ("CAC_DEEP", "recommended"),
        ],
        "thesis_implication": (
            "NITI Aayog's AI strategy documents uniquely frame ethics as recommended practice — "
            "4 recommended ethics rules in Part 1 and 5 in Part 2. EU AI Act and CAC frameworks "
            "contain zero recommended ethics rules, relying instead on mandatory provisions or "
            "silence. This reflects India's principles-based ethics approach: promoting ethical AI "
            "through guidance rather than enforcement, creating a softer regulatory floor than the "
            "EU's binding ethics-adjacent requirements and a different normative model from "
            "China's mandatory-prohibition approach."
        ),
    },
    {
        "gap_id": "GAP-08",
        "title": "Ethics mandatory: EU AI Act = 8, NITI Part 2 = 8, NIST AI RMF = 0, CAC = 0",
        "category": "ethics",
        "gap_type": "mandatory_vs_absent",
        "stronger_framework": "EU_AI_ACT",
        "stronger_obligation": "mandatory",
        "weaker_pairs": [("NIST_AI_RMF", "mandatory"), ("CAC_ALGO", "mandatory")],
        "thesis_implication": (
            "Both EU AI Act (8 rules) and NITI Aayog Part 2 (8 rules) mandate ethics-related "
            "obligations, showing rare cross-regional agreement between Europe and India on the "
            "necessity of binding ethical AI requirements. NIST AI RMF, CAC Algorithmic "
            "Recommendations, and CAC Deep Synthesis contain zero mandatory ethics rules. This "
            "EU–India convergence on ethics mandates, while the US and Chinese frameworks remain "
            "silent, represents a significant governance alignment with implications for "
            "multilateral AI standards discussions."
        ),
    },
    {
        "gap_id": "GAP-09",
        "title": "Safety mandate scale: EU AI Act = 523 rules, CAC_ALGO = 1, CAC_DEEP = 2",
        "category": "safety",
        "gap_type": "mandatory_vs_sparse",
        "stronger_framework": "EU_AI_ACT",
        "stronger_obligation": "mandatory",
        "weaker_pairs": [("CAC_ALGO", "mandatory"), ("CAC_DEEP", "mandatory")],
        "thesis_implication": (
            "The EU AI Act generates 523 mandatory safety rules — 523× more than CAC Algorithmic "
            "Recommendations (1 rule) and 261× more than CAC Deep Synthesis (2 rules). Even "
            "accounting for document length differences, this scale differential reveals that "
            "comprehensive safety regulation is not a shared priority across AI governance "
            "frameworks. The EU treats safety compliance as an extensive, multi-domain obligation "
            "encompassing risk management, conformity assessment, and post-market monitoring, "
            "while Chinese AI regulations concentrate their mandatory obligations on transparency "
            "and content autonomy rather than systemic safety."
        ),
    },
    {
        "gap_id": "GAP-10",
        "title": "Intra-CAC oversight split: CAC_ALGO = 6 mandatory oversight rules, CAC_DEEP = 0",
        "category": "oversight",
        "gap_type": "mandatory_vs_absent",
        "stronger_framework": "CAC_ALGO",
        "stronger_obligation": "mandatory",
        "weaker_pairs": [("CAC_DEEP", "mandatory")],
        "thesis_implication": (
            "Within China's two studied AI regulations, CAC Algorithmic Recommendations mandates "
            "6 oversight rules while CAC Deep Synthesis mandates zero. Both regulations govern "
            "large-scale AI-driven services, yet only the algorithmic recommendation regulation "
            "establishes mandatory oversight requirements. This intra-jurisdictional gap — between "
            "two regulations from the same regulatory body — demonstrates that oversight "
            "requirements are technology-context-specific even within a single national regulatory "
            "framework, challenging the assumption that national AI governance is internally "
            "consistent."
        ),
    },
    {
        "gap_id": "GAP-11",
        "title": "Transparency mandatory: EU AI Act = 23, CAC = 13–21, NIST AI RMF = 0",
        "category": "transparency",
        "gap_type": "mandatory_vs_absent",
        "stronger_framework": "EU_AI_ACT",
        "stronger_obligation": "mandatory",
        "weaker_pairs": [("NIST_AI_RMF", "mandatory")],
        "thesis_implication": (
            "EU AI Act (23 rules) and CAC frameworks (CAC_ALGO = 13, CAC_DEEP = 21) both mandate "
            "transparency obligations, while NIST AI RMF contains zero mandatory transparency "
            "rules and relies entirely on recommended practices. For organisations deploying AI "
            "globally, this creates a regulatory patchwork: EU and Chinese markets impose "
            "statutory disclosure, documentation, and labelling duties while US governance "
            "frameworks treat transparency as voluntary best practice, generating compliance "
            "asymmetry that disproportionately burdens organisations seeking simultaneous "
            "compliance across all three jurisdictions."
        ),
    },
    {
        "gap_id": "GAP-12",
        "title": "Autonomy prohibited: EU AI Act = 7 rules, NITI Part 1 = 0, NIST AI RMF = 0",
        "category": "autonomy",
        "gap_type": "prohibited_vs_absent",
        "stronger_framework": "EU_AI_ACT",
        "stronger_obligation": "prohibited",
        "weaker_pairs": [("NITI_PART1", "prohibited"), ("NIST_AI_RMF", "prohibited")],
        "thesis_implication": (
            "The EU AI Act prohibits 7 categories of AI practices related to autonomous AI "
            "behaviour — including systems that exploit psychological vulnerabilities, conduct "
            "subliminal manipulation, enable biometric social scoring, or enable real-time remote "
            "biometric identification in public spaces. NIST AI RMF and NITI Aayog Part 1 contain "
            "zero autonomy-related prohibitions. This gap reveals a regulatory maturity "
            "difference: the EU has enumerated specific AI autonomy scenarios requiring categorical "
            "prohibition into binding law, while US and Indian frameworks have not yet codified "
            "equivalent prohibitory boundaries, leaving these deployment decisions to organisational "
            "self-governance."
        ),
    },
]


def count_rules(con: sqlite3.Connection, framework: str, category: str, obligation: str) -> int:
    if category == "null":
        return con.execute(
            "SELECT COUNT(*) FROM rules WHERE framework=? AND category IS NULL AND obligation=?",
            (framework, obligation),
        ).fetchone()[0]
    return con.execute(
        "SELECT COUNT(*) FROM rules WHERE framework=? AND category=? AND obligation=?",
        (framework, category, obligation),
    ).fetchone()[0]


def sample_rules(
    rules: list[dict], framework: str, category: str, obligation: str, n: int = 2
) -> list[dict]:
    def cat_match(r: dict) -> bool:
        if category == "null":
            return r.get("category") is None
        return r.get("category") == category

    matching = [
        r
        for r in rules
        if r["framework"] == framework and cat_match(r) and r["obligation"] == obligation
    ]
    return [
        {
            "rule_id": r["rule_id"],
            "source_anchor": r.get("source_anchor", ""),
            "snippet": r["raw_sentence"][:120],
        }
        for r in matching[:n]
    ]


rules_list: list[dict] = []
with RULES_FILE.open(encoding="utf-8") as fh:
    for line in fh:
        rules_list.append(json.loads(line))

con = sqlite3.connect(DB_FILE)

gap_records: list[dict] = []
for cg in CURATED_GAPS:
    fw = cg["stronger_framework"]
    obl = cg["stronger_obligation"]
    cat = cg["category"]

    stronger_count = count_rules(con, fw, cat, obl)
    samples = sample_rules(rules_list, fw, cat, obl)

    weaker = []
    for wfw, wobl in cg["weaker_pairs"]:
        weaker.append(
            {
                "framework": wfw,
                "obligation": wobl,
                "rule_count": count_rules(con, wfw, cat, wobl),
            }
        )

    gap_records.append(
        {
            "gap_id": cg["gap_id"],
            "title": cg["title"],
            "category": cat,
            "gap_type": cg["gap_type"],
            "stronger": {
                "framework": fw,
                "obligation": obl,
                "rule_count": stronger_count,
                "sample_rules": samples,
            },
            "weaker": weaker,
            "thesis_implication": cg["thesis_implication"],
        }
    )

con.close()

GAPS_JSON.write_text(json.dumps(gap_records, indent=2, ensure_ascii=False), encoding="utf-8")

md_lines = [
    "# Cross-Framework Governance Gaps",
    "",
    "**Project:** AI Governance Agent — Ensuring Human Oversight in Autonomous Systems",
    "**Scholar:** Monif ANWAR | **Institution:** IIT Patna | **Milestone:** M2b",
    "",
    f"{len(gap_records)} gaps documented across 6 frameworks (EU AI Act, NIST AI RMF, "
    "NITI Aayog Part 1 & 2, CAC Algorithmic Recommendations, CAC Deep Synthesis).",
    "",
    "---",
    "",
]

for g in gap_records:
    s = g["stronger"]
    md_lines += [
        f"## {g['gap_id']} — {g['title']}",
        "",
        f"**Category:** {g['category']} | **Gap type:** `{g['gap_type']}`",
        "",
        "| Framework | Obligation | Rule count |",
        "|-----------|-----------|------------|",
        f"| {s['framework']} | {s['obligation']} | **{s['rule_count']}** |",
    ]
    for w in g["weaker"]:
        md_lines.append(f"| {w['framework']} | {w['obligation']} | {w['rule_count']} |")
    md_lines += [
        "",
        f"**Example rules ({s['framework']}):**",
    ]
    for sr in s["sample_rules"]:
        md_lines.append(f'- `{sr["source_anchor"]}` ({sr["rule_id"]}): "{sr["snippet"]}"')
    md_lines += [
        "",
        f"**Thesis implication:** {g['thesis_implication']}",
        "",
        "---",
        "",
    ]

GAPS_MD.write_text("\n".join(md_lines), encoding="utf-8")

print(f"Database  : {DB_FILE}")
print(f"Rules     : {RULES_FILE}")
print(f"Output    : {GAPS_JSON}  |  {GAPS_MD}")
print(f"\n{len(gap_records)} gaps documented (>=10 required).")
