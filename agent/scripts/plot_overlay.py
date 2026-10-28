import copy as _copy
import json
import sqlite3
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.path as _mpath


# Fix: Python 3.14 + matplotlib 3.9.2 — Path.__deepcopy__ calls
# copy.deepcopy(super(), memo) which recurses infinitely in Python 3.14.
# Replace with a straightforward implementation.
def _fixed_path_deepcopy(self, memo):
    new_obj = object.__new__(type(self))
    memo[id(self)] = new_obj
    new_obj.__dict__ = _copy.deepcopy(self.__dict__, memo)
    return new_obj


_mpath.Path.__deepcopy__ = _fixed_path_deepcopy

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

DB_FILE = Path("corpus/overlay/overlay.db")
RULES_FILE = Path("corpus/rules/rules_enriched.jsonl")
OUT_DIR = Path("corpus/overlay")

FRAMEWORKS = ["EU_AI_ACT", "NIST_AI_RMF", "NITI_PART1", "NITI_PART2", "CAC_ALGO", "CAC_DEEP"]
FW_LABELS = ["EU AI Act", "NIST AI RMF", "NITI Pt.1", "NITI Pt.2", "CAC Algo", "CAC Deep"]
CATEGORIES = ["safety", "oversight", "autonomy", "transparency", "ethics"]
OBLIGATIONS = ["mandatory", "prohibited", "recommended", "permitted"]
OBL_COLORS = ["#e74c3c", "#e67e22", "#3498db", "#2ecc71"]
PRINCIPLES = [
    "safety",
    "prohibited_practice",
    "privacy",
    "accountability",
    "bias",
    "transparency",
    "human_oversight",
    "robustness",
    "fairness",
    "user_rights",
]

con = sqlite3.connect(DB_FILE)

# Build heatmap matrix: CATEGORIES x FRAMEWORKS
heat = np.zeros((len(CATEGORIES), len(FRAMEWORKS)), dtype=int)
for i, cat in enumerate(CATEGORIES):
    for j, fw in enumerate(FRAMEWORKS):
        heat[i, j] = con.execute(
            "SELECT COUNT(*) FROM rules WHERE framework=? AND category=?",
            (fw, cat),
        ).fetchone()[0]

# Build obligation matrix: FRAMEWORKS x OBLIGATIONS
obl = np.zeros((len(FRAMEWORKS), len(OBLIGATIONS)), dtype=int)
for j, fw in enumerate(FRAMEWORKS):
    for k, ob in enumerate(OBLIGATIONS):
        obl[j, k] = con.execute(
            "SELECT COUNT(*) FROM rules WHERE framework=? AND obligation=?",
            (fw, ob),
        ).fetchone()[0]

con.close()

# Build principle matrix: FRAMEWORKS x PRINCIPLES
prin = np.zeros((len(FRAMEWORKS), len(PRINCIPLES)), dtype=int)
with RULES_FILE.open(encoding="utf-8") as fh:
    for line in fh:
        rule = json.loads(line)
        fi = FRAMEWORKS.index(rule["framework"])
        for p in rule.get("ethical_principle", []):
            if p in PRINCIPLES:
                prin[fi, PRINCIPLES.index(p)] += 1

# ── Chart 1: Heatmap ─────────────────────────────────────────────────────────
fig, ax = plt.subplots(figsize=(10, 5))
log_heat = np.log1p(heat)
im = ax.imshow(log_heat, cmap="YlOrRd", aspect="auto")
ax.set_xticks(range(len(FRAMEWORKS)))
ax.set_yticks(range(len(CATEGORIES)))
ax.set_xticklabels(FW_LABELS, rotation=30, ha="right", fontsize=10)
ax.set_yticklabels(CATEGORIES, fontsize=10)
for i in range(len(CATEGORIES)):
    for j in range(len(FRAMEWORKS)):
        text_color = "white" if log_heat[i, j] > 4.5 else "black"
        ax.text(
            j,
            i,
            str(heat[i, j]),
            ha="center",
            va="center",
            color=text_color,
            fontsize=9,
            fontweight="bold",
        )
cbar = plt.colorbar(im, ax=ax)
cbar.set_label("log(1 + rule count)", fontsize=9)
ax.set_title("Rule Coverage Heatmap - Framework x Category", fontsize=13, pad=10)
fig.tight_layout()
fig.savefig(OUT_DIR / "heatmap_coverage.png", dpi=150)
plt.close(fig)
print("  heatmap_coverage.png")

# ── Chart 2: Principle Frequency Stacked Bar ──────────────────────────────────
colors10 = plt.cm.tab10(np.linspace(0, 0.9, len(PRINCIPLES)))
fig, ax = plt.subplots(figsize=(13, 6))
bottom = np.zeros(len(FRAMEWORKS))
for pi, (p, col) in enumerate(zip(PRINCIPLES, colors10, strict=True)):
    ax.bar(FW_LABELS, prin[:, pi], bottom=bottom, label=p, color=col)
    bottom += prin[:, pi]
ax.set_ylabel("Rule count (principle mentions)", fontsize=10)
ax.set_title("Per-Framework Ethical Principle Frequency", fontsize=13)
ax.legend(loc="upper right", fontsize=8, ncol=2, framealpha=0.8)
ax.tick_params(axis="x", rotation=20)
fig.tight_layout()
fig.savefig(OUT_DIR / "principles_by_framework.png", dpi=150)
plt.close(fig)
print("  principles_by_framework.png")

# ── Chart 3: Obligation Distribution Stacked Bar ──────────────────────────────
fig, ax = plt.subplots(figsize=(10, 5))
bottom = np.zeros(len(FRAMEWORKS))
for ki, (ob, col) in enumerate(zip(OBLIGATIONS, OBL_COLORS, strict=True)):
    ax.bar(FW_LABELS, obl[:, ki], bottom=bottom, label=ob, color=col)
    bottom += obl[:, ki]
ax.set_ylabel("Rule count", fontsize=10)
ax.set_title("Obligation Type Distribution by Framework", fontsize=13)
ax.legend(loc="upper right", fontsize=9)
ax.tick_params(axis="x", rotation=20)
fig.tight_layout()
fig.savefig(OUT_DIR / "obligation_by_framework.png", dpi=150)
plt.close(fig)
print("  obligation_by_framework.png")

# ── Chart 4: Autonomy Level by Framework (M3a-P30Y, G-03) ─────────────────────
# Shares, not counts: the EU's 941 rules would flatten NIST's 11. Each bar is
# labelled with its rule count; fully_autonomous stays in the legend at zero
# because its absence from every framework is the finding.
AUTONOMY_LEVELS = [
    "fully_autonomous",
    "human_on_the_loop",
    "human_in_the_loop",
    "advisory",
    "unspecified",
]
AUTONOMY_COLORS = ["#7f1d1d", "#e67e22", "#3498db", "#2ecc71", "#bdc3c7"]
with (OUT_DIR / "autonomy_by_framework.csv").open(encoding="utf-8") as fh:
    rows = {line.split(",")[0]: line.strip().split(",")[1:] for line in list(fh)[1:]}
auto = np.array([[int(c) for c in rows[level]] for level in AUTONOMY_LEVELS])
totals = auto.sum(axis=0)
fig, ax = plt.subplots(figsize=(10, 5))
bottom = np.zeros(len(FRAMEWORKS))
for li, (level, col) in enumerate(zip(AUTONOMY_LEVELS, AUTONOMY_COLORS, strict=True)):
    share = auto[li] / totals
    ax.bar(FW_LABELS, share, bottom=bottom, label=f"{level} ({auto[li].sum()})", color=col)
    bottom += share
for j, n in enumerate(totals):
    ax.text(j, 1.01, f"n={n}", ha="center", va="bottom", fontsize=9)
ax.set_ylim(0, 1.08)
ax.set_ylabel("Share of the framework's rules", fontsize=10)
ax.set_title("Autonomy Level Stated by Each Framework", fontsize=13)
ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=9)
ax.tick_params(axis="x", rotation=20)
fig.tight_layout()
fig.savefig(OUT_DIR / "autonomy_by_framework.png", dpi=150)
plt.close(fig)
print("  autonomy_by_framework.png")

print(f"\nAll four visualisations saved to {OUT_DIR}/")
