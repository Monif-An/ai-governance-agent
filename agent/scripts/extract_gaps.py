import json
import sqlite3
from pathlib import Path

DB_FILE = Path("corpus/overlay/overlay.db")
RULES_FILE = Path("corpus/rules/rules_enriched.jsonl")
GAPS_JSON = Path("corpus/overlay/gaps.json")
GAPS_MD = Path("corpus/overlay/gaps.md")

# M3a-P30Y (Phase B, G-02): the twelve M2b gaps re-read against the 1,156-rule corpus.
# Counting basis: a rule counts under every category in its multi-label `categories`
# (the model the decision engine uses since P30H); the primary-category count is
# reported beside it so the M2b numbers stay comparable. Ids are stable; `status`
# says what happened to each gap (holds / moved / closed / new) and `m2b` keeps the
# original title and count as history.
STATUSES = ("holds", "moved", "closed", "new")

CURATED_GAPS = [
    {
        "gap_id": "GAP-01",
        "status": "moved",
        "status_note": "EU mandatory oversight rules grew from 98 to 218 as the EU text was "
        "segmented at paragraph level; NIST still has none, but CAC Deep Synthesis now has 2.",
        "m2b": {
            "title": "Mandatory human oversight: EU AI Act = 98 rules, NIST AI RMF = 0",
            "stronger_count": 98,
        },
        "title": "Mandatory human oversight: EU AI Act = 218 rules, NIST AI RMF = 0, "
        "CAC Deep Synthesis = 2",
        "category": "oversight",
        "gap_type": "mandatory_vs_absent",
        "stronger_framework": "EU_AI_ACT",
        "stronger_obligation": "mandatory",
        "weaker_pairs": [("NIST_AI_RMF", "mandatory"), ("CAC_DEEP", "mandatory")],
        "thesis_implication": (
            "EU AI Act Art.14 creates a legally binding obligation requiring providers of "
            "high-risk AI systems to implement human oversight measures, enabling deployers to "
            "monitor, correct, and override AI outputs; the corpus holds 218 mandatory "
            "oversight rules for it. NIST AI RMF contains no mandatory oversight requirement and "
            "CAC Deep Synthesis only 2, so oversight elsewhere remains largely discretionary. "
            "EU-deployed AI systems face enforceable oversight duties while US-framework-aligned "
            "systems may deploy without binding human-in-the-loop guarantees."
        ),
    },
    {
        "gap_id": "GAP-02",
        "status": "holds",
        "status_note": "Still EU-only, but 4 safety prohibitions, not 36: the M2b count "
        "included mandates the parser later read as obligations (P30E/P30F) and rules P30Q-T "
        "re-segmented; freeze 1.1 (P30AD) relabelled Art. 78(3) (authorities' "
        "confidentiality) as a mandatory duty, 5 -> 4. The shape of the gap (EU alone "
        "prohibits) is unchanged.",
        "m2b": {
            "title": "Safety prohibitions: EU AI Act = 36 rules, all other frameworks = 0",
            "stronger_count": 36,
        },
        "title": "Safety prohibitions: EU AI Act = 4 rules, all other frameworks = 0",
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
            "safety-category prohibitions (4 rules). No other framework (NIST AI RMF, NITI "
            "Aayog, CAC Algorithmic Recommendations, or CAC Deep Synthesis) contains a "
            "safety-specific prohibition. The EU treats certain AI safety risks as categorically "
            "impermissible, while the other frameworks treat similar risks as hazards to be "
            "managed or mitigated rather than banned."
        ),
    },
    {
        "gap_id": "GAP-03",
        "status": "moved",
        "status_note": "EU mandatory safety rules fall from 523 to 219 (the M2b count included "
        "rules re-categorised by P30H and re-segmented by P30Q-T); NIST still mandates none and "
        "now carries 1 recommended safety rule, not 10.",
        "m2b": {
            "title": "Safety obligations: EU mandates 523 rules, NIST AI RMF only recommends",
            "stronger_count": 523,
        },
        "title": "Safety obligations: EU mandates 219 rules, NIST AI RMF only recommends",
        "category": "safety",
        "gap_type": "mandatory_vs_recommended",
        "stronger_framework": "EU_AI_ACT",
        "stronger_obligation": "mandatory",
        "weaker_pairs": [("NIST_AI_RMF", "mandatory")],
        "thesis_implication": (
            "The EU AI Act's 219 mandatory safety rules create binding legal obligations for AI "
            "providers. NIST AI RMF, by contrast, produces no mandatory safety rule; its safety "
            "content is voluntary guidance. The EU employs command-and-control regulation while "
            "NIST employs a voluntary framework, so AI systems that follow NIST guidance alone "
            "may not satisfy EU legal requirements, creating compliance complexity for "
            "transatlantic AI deployments."
        ),
    },
    {
        "gap_id": "GAP-04",
        "status": "closed",
        "status_note": "Closed by a change of method, not of the frameworks: P30H retired the "
        "`autonomy` category (its terms are empty), so no rule carries it. The nine CAC "
        "Algorithmic Recommendations prohibitions are now counted under transparency and "
        "ethics; their story continues as GAP-13. Autonomy is read from autonomy_level "
        "(corpus/overlay/autonomy_by_framework.csv).",
        "m2b": {
            "title": "Autonomy prohibitions: CAC_ALGO = 9 rules, NIST AI RMF = 0, NITI Part 1 = 0",
            "stronger_count": 9,
        },
        "title": "Autonomy prohibitions: CAC_ALGO = 9 rules, NIST AI RMF = 0, NITI Part 1 = 0",
        "category": "autonomy",
        "gap_type": "prohibited_vs_absent",
        "stronger_framework": "CAC_ALGO",
        "stronger_obligation": "prohibited",
        "weaker_pairs": [("NIST_AI_RMF", "prohibited"), ("NITI_PART1", "prohibited")],
        "thesis_implication": (
            "M2b reading, kept as history: CAC Algorithmic Recommendations (China) contains 9 "
            "explicit prohibitions targeting algorithmic manipulation, addiction-inducing "
            "recommendation loops, and discriminatory content amplification, while NIST AI RMF "
            "and NITI Aayog Part 1 contain none."
        ),
    },
    {
        "gap_id": "GAP-05",
        "status": "holds",
        "status_note": "CAC Deep Synthesis transparency mandates 21 -> 23; NIST still 0.",
        "m2b": {
            "title": "Transparency mandatory: CAC Deep Synthesis = 21 rules, NIST AI RMF = 0",
            "stronger_count": 21,
        },
        "title": "Transparency mandatory: CAC Deep Synthesis = 23 rules, NIST AI RMF = 0",
        "category": "transparency",
        "gap_type": "mandatory_vs_absent",
        "stronger_framework": "CAC_DEEP",
        "stronger_obligation": "mandatory",
        "weaker_pairs": [("NIST_AI_RMF", "mandatory")],
        "thesis_implication": (
            "CAC Deep Synthesis Regulation (China) mandates 23 transparency-related obligations "
            "for deep synthesis service providers, including mandatory content labelling, user "
            "disclosure requirements, and consent mechanisms. NIST AI RMF contains no mandatory "
            "transparency rule. Chinese platforms face strict statutory disclosure duties for "
            "AI-generated content while NIST-aligned systems choose their own transparency "
            "approach, giving asymmetric consumer protection across jurisdictions."
        ),
    },
    {
        "gap_id": "GAP-06",
        "status": "closed",
        "status_note": "Closed by a change of method: P30H retired the `autonomy` category, so "
        "no rule carries it. Autonomy is read from autonomy_level instead, where no framework "
        "contemplates fully autonomous operation (corpus/overlay/autonomy_by_framework.csv).",
        "m2b": {
            "title": "Autonomy constraints mandatory: EU AI Act = 26 rules, NIST AI RMF = 0, "
            "NITI Part 1 = 0",
            "stronger_count": 26,
        },
        "title": "Autonomy constraints mandatory: EU AI Act = 26 rules, NIST AI RMF = 0, "
        "NITI Part 1 = 0",
        "category": "autonomy",
        "gap_type": "mandatory_vs_absent",
        "stronger_framework": "EU_AI_ACT",
        "stronger_obligation": "mandatory",
        "weaker_pairs": [("NIST_AI_RMF", "mandatory"), ("NITI_PART1", "mandatory")],
        "thesis_implication": (
            "M2b reading, kept as history: the EU AI Act imposed 26 mandatory rules constraining "
            "AI system autonomy, while NIST AI RMF and NITI Aayog Part 1 contained none."
        ),
    },
    {
        "gap_id": "GAP-07",
        "status": "moved",
        "status_note": "NITI Aayog still alone in framing ethics as recommendation: Part 1 = 3, "
        "Part 2 = 3 (M2b: 4 and 5); EU AI Act and CAC still 0.",
        "m2b": {
            "title": "Ethics framed as recommendation: NITI Aayog = 4+5 rules, EU AI Act = 0, "
            "CAC = 0",
            "stronger_count": 5,
        },
        "title": "Ethics framed as recommendation: NITI Aayog = 3+3 rules, EU AI Act = 0, CAC = 0",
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
            "NITI Aayog's AI strategy documents uniquely frame ethics as recommended practice: "
            "3 recommended ethics rules in Part 1 and 3 in Part 2. The EU AI Act and the CAC "
            "frameworks contain no recommended ethics rule, relying instead on mandatory "
            "provisions or silence. This reflects India's principles-based approach, promoting "
            "ethical AI through guidance rather than enforcement."
        ),
    },
    {
        "gap_id": "GAP-08",
        "status": "closed",
        "status_note": "The M2b claim (EU and NITI Part 2 mandate ethics, NIST and CAC are "
        "silent) no longer holds: NIST, CAC Algorithmic Recommendations and CAC Deep Synthesis "
        "each carry 1 mandatory ethics rule, and the EU now carries 34 against NITI Part 2's 4. "
        "The EU-heavy distribution remains visible in the overlay, but not as an absence.",
        "m2b": {
            "title": "Ethics mandatory: EU AI Act = 8, NITI Part 2 = 8, NIST AI RMF = 0, CAC = 0",
            "stronger_count": 8,
        },
        "title": "Ethics mandatory: EU AI Act = 8, NITI Part 2 = 8, NIST AI RMF = 0, CAC = 0",
        "category": "ethics",
        "gap_type": "mandatory_vs_absent",
        "stronger_framework": "EU_AI_ACT",
        "stronger_obligation": "mandatory",
        "weaker_pairs": [("NIST_AI_RMF", "mandatory"), ("CAC_ALGO", "mandatory")],
        "thesis_implication": (
            "M2b reading, kept as history: both the EU AI Act and NITI Aayog Part 2 mandated "
            "ethics-related obligations (8 rules each) while NIST AI RMF and the CAC frameworks "
            "contained none."
        ),
    },
    {
        "gap_id": "GAP-09",
        "status": "moved",
        "status_note": "Scale differential still holds: EU 219 mandatory safety rules (M2b: "
        "523) against CAC Algorithmic Recommendations 1 and CAC Deep Synthesis 2.",
        "m2b": {
            "title": "Safety mandate scale: EU AI Act = 523 rules, CAC_ALGO = 1, CAC_DEEP = 2",
            "stronger_count": 523,
        },
        "title": "Safety mandate scale: EU AI Act = 219 rules, CAC_ALGO = 1, CAC_DEEP = 2",
        "category": "safety",
        "gap_type": "mandatory_vs_sparse",
        "stronger_framework": "EU_AI_ACT",
        "stronger_obligation": "mandatory",
        "weaker_pairs": [("CAC_ALGO", "mandatory"), ("CAC_DEEP", "mandatory")],
        "thesis_implication": (
            "The EU AI Act generates 219 mandatory safety rules, against 1 in CAC Algorithmic "
            "Recommendations and 2 in CAC Deep Synthesis. Even accounting for document length, "
            "comprehensive safety regulation is not a shared priority: the EU treats safety as an "
            "extensive obligation spanning risk management, conformity assessment and post-market "
            "monitoring, while the Chinese regulations concentrate their mandates on transparency "
            "and content integrity rather than systemic safety."
        ),
    },
    {
        "gap_id": "GAP-10",
        "status": "closed",
        "status_note": "Closed: CAC Algorithmic Recommendations and CAC Deep Synthesis now carry "
        "2 mandatory oversight rules each (M2b: 6 and 0), so the intra-CAC split is gone.",
        "m2b": {
            "title": "Intra-CAC oversight split: CAC_ALGO = 6 mandatory oversight rules, "
            "CAC_DEEP = 0",
            "stronger_count": 6,
        },
        "title": "Intra-CAC oversight split: CAC_ALGO = 6 mandatory oversight rules, CAC_DEEP = 0",
        "category": "oversight",
        "gap_type": "mandatory_vs_absent",
        "stronger_framework": "CAC_ALGO",
        "stronger_obligation": "mandatory",
        "weaker_pairs": [("CAC_DEEP", "mandatory")],
        "thesis_implication": (
            "M2b reading, kept as history: within China's two studied AI regulations, CAC "
            "Algorithmic Recommendations mandated 6 oversight rules while CAC Deep Synthesis "
            "mandated none."
        ),
    },
    {
        "gap_id": "GAP-11",
        "status": "moved",
        "status_note": "EU transparency mandates 23 -> 53 (paragraph-level EU segmentation and "
        "multi-label categories); CAC 19 and 23; NIST still 0.",
        "m2b": {
            "title": "Transparency mandatory: EU AI Act = 23, CAC = 13–21, NIST AI RMF = 0",
            "stronger_count": 23,
        },
        "title": "Transparency mandatory: EU AI Act = 53, CAC = 19–23, NIST AI RMF = 0",
        "category": "transparency",
        "gap_type": "mandatory_vs_absent",
        "stronger_framework": "EU_AI_ACT",
        "stronger_obligation": "mandatory",
        "weaker_pairs": [("NIST_AI_RMF", "mandatory")],
        "thesis_implication": (
            "The EU AI Act (53 rules) and the CAC frameworks (CAC_ALGO = 19, CAC_DEEP = 23) both "
            "mandate transparency obligations, while NIST AI RMF contains no mandatory "
            "transparency rule. For organisations deploying AI globally this is a regulatory "
            "patchwork: EU and Chinese markets impose statutory disclosure, documentation and "
            "labelling duties while US guidance treats transparency as voluntary best practice."
        ),
    },
    {
        "gap_id": "GAP-12",
        "status": "closed",
        "status_note": "Closed by a change of method: P30H retired the `autonomy` category. The "
        "EU's Article 5 prohibited practices are matched by the specific-practice key "
        "(corpus/taxonomy/art5_practices.json), not by a category, and are counted under "
        "safety and ethics.",
        "m2b": {
            "title": "Autonomy prohibited: EU AI Act = 7 rules, NITI Part 1 = 0, NIST AI RMF = 0",
            "stronger_count": 7,
        },
        "title": "Autonomy prohibited: EU AI Act = 7 rules, NITI Part 1 = 0, NIST AI RMF = 0",
        "category": "autonomy",
        "gap_type": "prohibited_vs_absent",
        "stronger_framework": "EU_AI_ACT",
        "stronger_obligation": "prohibited",
        "weaker_pairs": [("NITI_PART1", "prohibited"), ("NIST_AI_RMF", "prohibited")],
        "thesis_implication": (
            "M2b reading, kept as history: the EU AI Act prohibited 7 categories of AI practices "
            "related to autonomous AI behaviour, while NIST AI RMF and NITI Aayog Part 1 "
            "contained none."
        ),
    },
    {
        "gap_id": "GAP-13",
        "status": "new",
        "status_note": "New in the P30Y re-reading. It carries GAP-04's CAC prohibitions, now "
        "counted under transparency: information-integrity bans that only the Chinese "
        "regulations contain. Freeze 1.1 (P30AD): 9 -> 8, CAC-ALGO-29 (inspectors' "
        "confidentiality) is a mandatory duty of an authority, not a prohibited practice.",
        "m2b": None,
        "title": "Information-integrity prohibitions: CAC_ALGO = 8, CAC_DEEP = 4, EU AI Act = 1, "
        "NIST and NITI = 0",
        "category": "transparency",
        "gap_type": "prohibited_vs_absent",
        "stronger_framework": "CAC_ALGO",
        "stronger_obligation": "prohibited",
        "weaker_pairs": [
            ("CAC_DEEP", "prohibited"),
            ("EU_AI_ACT", "prohibited"),
            ("NIST_AI_RMF", "prohibited"),
            ("NITI_PART1", "prohibited"),
            ("NITI_PART2", "prohibited"),
        ],
        "thesis_implication": (
            "Only the Chinese regulations prohibit specific information-integrity practices: "
            "CAC Algorithmic Recommendations bans fake accounts and fabricated engagement, "
            "pushing harmful content to minors and unfair algorithmic treatment of consumers "
            "(8 rules), and CAC Deep Synthesis bans producing fake news and removing synthetic-"
            "content labels (4 rules). The EU AI Act has a single transparency-category "
            "prohibition and NIST AI RMF and NITI Aayog none. China legislates the integrity of "
            "the information AI produces as a ban; the other frameworks address it, if at all, "
            "through disclosure duties or guidance."
        ),
    },
]


def count_rules(con: sqlite3.Connection, framework: str, category: str, obligation: str) -> int:
    """Rules of *framework* and *obligation* whose multi-label categories include *category*."""
    return con.execute(
        "SELECT COUNT(*) FROM rules, json_each(rules.categories) AS c "
        "WHERE framework=? AND obligation=? AND c.value=?",
        (framework, obligation, category),
    ).fetchone()[0]


def count_primary(con: sqlite3.Connection, framework: str, category: str, obligation: str) -> int:
    """The M2b basis: rules whose primary category is *category*."""
    return con.execute(
        "SELECT COUNT(*) FROM rules WHERE framework=? AND category=? AND obligation=?",
        (framework, category, obligation),
    ).fetchone()[0]


def sample_rules(
    rules: list[dict], framework: str, category: str, obligation: str, n: int = 2
) -> list[dict]:
    matching = [
        r
        for r in rules
        if r["framework"] == framework
        and category in r.get("categories", [])
        and r["obligation"] == obligation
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
    assert cg["status"] in STATUSES, cg["gap_id"]
    fw = cg["stronger_framework"]
    obl = cg["stronger_obligation"]
    cat = cg["category"]

    weaker = [
        {
            "framework": wfw,
            "obligation": wobl,
            "rule_count": count_rules(con, wfw, cat, wobl),
            "primary_count": count_primary(con, wfw, cat, wobl),
        }
        for wfw, wobl in cg["weaker_pairs"]
    ]
    gap_records.append(
        {
            "gap_id": cg["gap_id"],
            "status": cg["status"],
            "status_note": cg["status_note"],
            "title": cg["title"],
            "category": cat,
            "gap_type": cg["gap_type"],
            "stronger": {
                "framework": fw,
                "obligation": obl,
                "rule_count": count_rules(con, fw, cat, obl),
                "primary_count": count_primary(con, fw, cat, obl),
                "sample_rules": sample_rules(rules_list, fw, cat, obl),
            },
            "weaker": weaker,
            "thesis_implication": cg["thesis_implication"],
            "m2b": cg["m2b"],
        }
    )

con.close()

GAPS_JSON.write_text(
    json.dumps(gap_records, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
)

by_status = {s: [g["gap_id"] for g in gap_records if g["status"] == s] for s in STATUSES}
md_lines = [
    "# Cross-Framework Governance Gaps",
    "",
    "**Project:** AI Governance Agent — Ensuring Human Oversight in Autonomous Systems",
    "**Scholar:** Monif | **Institution:** IIT Patna | **Milestones:** M2b, re-read in " "M3a-P30Y",
    "",
    f"{len(gap_records)} gaps across 6 frameworks (EU AI Act, NIST AI RMF, NITI Aayog Part 1 & 2, "
    "CAC Algorithmic Recommendations, CAC Deep Synthesis), re-verified against the "
    f"{len(rules_list):,}-rule corpus. Counts are multi-label (a rule counts under every "
    "category it carries); the primary-category count is in brackets.",
    "",
    "| Status | Gaps |",
    "|---|---|",
    *[f"| {s} | {', '.join(ids) or '—'} |" for s, ids in by_status.items()],
    "",
    "---",
    "",
]

for g in gap_records:
    s = g["stronger"]
    md_lines += [
        f"## {g['gap_id']} — {g['title']}",
        "",
        f"**Status:** {g['status']} | **Category:** {g['category']} | "
        f"**Gap type:** `{g['gap_type']}`",
        "",
        f"*{g['status_note']}*",
        "",
        "| Framework | Obligation | Rule count [primary] |",
        "|-----------|-----------|------------|",
        f"| {s['framework']} | {s['obligation']} | **{s['rule_count']}** [{s['primary_count']}] |",
    ]
    for w in g["weaker"]:
        md_lines.append(
            f"| {w['framework']} | {w['obligation']} | {w['rule_count']} [{w['primary_count']}] |"
        )
    if g["m2b"]:
        md_lines += ["", f"**M2b:** {g['m2b']['title']}"]
    if s["sample_rules"]:
        md_lines += ["", f"**Example rules ({s['framework']}):**"]
        for sr in s["sample_rules"]:
            md_lines.append(f'- `{sr["source_anchor"]}` ({sr["rule_id"]}): "{sr["snippet"]}"')
    md_lines += [
        "",
        f"**Thesis implication:** {g['thesis_implication']}",
        "",
        "---",
        "",
    ]

GAPS_MD.write_text("\n".join(md_lines), encoding="utf-8", newline="\n")

print(f"Database  : {DB_FILE}")
print(f"Rules     : {RULES_FILE}")
print(f"Output    : {GAPS_JSON}  |  {GAPS_MD}")
print(f"\n{len(gap_records)} gaps: " + ", ".join(f"{s} {len(i)}" for s, i in by_status.items()))
