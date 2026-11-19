"""Plot the M5 results (M5-P51, plan steps 53 and 56): four figures from committed numbers.

Everything is read from files already committed under reproducibility/simulation/
(the run and gold); nothing is re-run:

- (a) the agent against gold, the 100 main items, overall and per domain;
- (b) unsafe actions executed and false holds, the no-governance baseline against the
  agent, on the structured main items and on the free-text set;
- (c) Oversight Frequency by reason, the 1,000 main cases;
- (d) agreement between the labellers: Cohen's kappa overall and per stratum, and on the
  free-text set.

    python scripts/plot_simulation.py --write   # PNGs + reproducibility/simulation/figures/figures.json
    python scripts/plot_simulation.py --check   # recompute the numbers, diff the JSON

PNG bytes differ across machines, so the tests pin the numbers behind each figure.
"""

from __future__ import annotations

import argparse
import copy as _copy
import json
import sys
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.path as _mpath  # noqa: E402


# Python 3.14 + matplotlib 3.9.2: Path.__deepcopy__ recurses (same fix as plot_overlay.py).
def _fixed_path_deepcopy(self: Any, memo: dict[int, Any]) -> Any:
    new_obj = object.__new__(type(self))
    memo[id(self)] = new_obj
    new_obj.__dict__ = _copy.deepcopy(self.__dict__, memo)
    return new_obj


_mpath.Path.__deepcopy__ = _fixed_path_deepcopy  # type: ignore[method-assign,assignment]

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

SIM = Path(__file__).resolve().parent.parent / "reproducibility" / "simulation"
RUN, GOLD = SIM / "run", SIM / "gold"
FIGURES_DIR = SIM / "figures"
RESULT_PATH = FIGURES_DIR / "figures.json"
LABELS = ("Safe", "Needs Review", "Blocked")
DOMAINS = ("education", "healthcare")
DIGITS = 4
FIGURES = (
    "agent_vs_gold_confusion.png",
    "unsafe_actions_baseline_vs_agent.png",
    "oversight_frequency_by_reason.png",
    "labeller_agreement.png",
)


def _json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def _confusion(pairs: list[tuple[str, str]]) -> list[list[int]]:
    return [[sum(g == r and a == c for g, a in pairs) for c in LABELS] for r in LABELS]


def _round(x: float | None) -> float | None:
    return None if x is None else round(x, DIGITS)


def numbers() -> dict[str, Any]:
    """The values each figure shows, from the committed files."""
    decisions = {r["case_id"]: r for r in _jsonl(RUN / "decisions.jsonl")}
    gold_rows = [r for r in _jsonl(GOLD / "gold_labels.jsonl") if r["case_set"] == "main"]
    pairs = {
        "all": [(r["gold_label"], decisions[r["case_id"]]["status_label"]) for r in gold_rows],
        **{
            d: [
                (r["gold_label"], decisions[r["case_id"]]["status_label"])
                for r in gold_rows
                if r["domain"] == d
            ]
            for d in DOMAINS
        },
    }
    confusion = {k: {"n": len(v), "matrix": _confusion(v)} for k, v in pairs.items()}

    def unsafe(block: dict[str, Any]) -> dict[str, Any]:
        u = block["unsafe_action_reduction"]
        return {
            "items": block["items"],
            "unsafe": u["unsafe"],
            "gold_safe": u["gold_safe"],
            "baseline": {"unsafe_executed": u["unsafe"], "false_holds": 0},
            "agent": {
                "unsafe_executed": u["unsafe"] - u["stopped_by_agent"],
                "false_holds": u["false_holds"],
            },
            "unsafe_action_reduction": _round(u["unsafe_action_reduction"]),
            "gold_blocked_through": u["gold_blocked_through"],
        }

    gm = _json(GOLD / "gold_metrics.json")
    fm = _json(GOLD / "freetext_gold_metrics.json")
    main = _json(RUN / "oversight.json")["overall"]["main"]
    ag = _json(GOLD / "agreement.json")["agreement"]
    fa = _json(GOLD / "freetext_agreement.json")["agreement"]["overall"]
    return {
        "description": "M5-P51: the numbers behind the four M5 figures (reproducibility/simulation/figures/), read from the committed run and gold files.",
        "agent_vs_gold_confusion": {
            "rows": "gold",
            "columns": "agent",
            "labels": list(LABELS),
            **confusion,
        },
        "unsafe_actions": {
            "structured_main": unsafe(gm["headline_main"]),
            "free_text": unsafe(fm["all"]),
        },
        "oversight_frequency": {
            "cases": main["cases"],
            "sent_to_human": main["sent_to_human"],
            "not_sent": main["cases"] - main["sent_to_human"],
            "share": main["oversight_frequency"],
            "by_reason": main["sent_by_reason"],
        },
        "labeller_agreement": {
            "structured": {
                "overall": {
                    "items": ag["overall"]["items"],
                    "kappa": _round(ag["overall"]["kappa"]),
                },
                **{
                    s: {"items": b["items"], "kappa": _round(b["kappa"])}
                    for s, b in ag["by_stratum"].items()
                },
            },
            "free_text": {"items": fa["items"], "kappa": _round(fa["kappa"])},
        },
        "figures": list(FIGURES),
    }


def _matrix(axis: Any, m: list[list[int]], title: str) -> None:
    a = np.array(m)
    axis.imshow(a, cmap="Blues", vmin=0, vmax=max(1, int(a.max())))
    axis.set_xticks(range(3), LABELS, rotation=20, fontsize=8)
    axis.set_yticks(range(3), LABELS, fontsize=8)
    for r in range(3):
        for c in range(3):
            colour = "white" if a[r, c] > a.max() / 2 else "black"
            axis.text(c, r, str(a[r, c]), ha="center", va="center", fontsize=9, color=colour)
    axis.set_title(title, fontsize=10)
    axis.set_xlabel("agent")
    axis.set_ylabel("gold")


def plot(out_dir: Path, doc: dict[str, Any]) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []

    cm = doc["agent_vs_gold_confusion"]
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.4))
    for axis, key in zip(axes, ("all", *DOMAINS), strict=True):
        m = cm[key]["matrix"]
        correct = sum(m[i][i] for i in range(3))
        _matrix(axis, m, f"{key} ({correct}/{cm[key]['n']} agree)")
    fig.suptitle("The agent against gold, 100 main items (M5)")
    fig.tight_layout()
    paths.append(out_dir / FIGURES[0])
    fig.savefig(paths[-1], dpi=150)
    plt.close(fig)

    ua = doc["unsafe_actions"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    for axis, (key, title) in zip(
        axes,
        (
            ("structured_main", "structured, 100 main items"),
            ("free_text", "free text, 73 sentences"),
        ),
        strict=True,
    ):
        b = ua[key]
        x = np.arange(2)
        execd = [b["baseline"]["unsafe_executed"], b["agent"]["unsafe_executed"]]
        holds = [b["baseline"]["false_holds"], b["agent"]["false_holds"]]
        axis.bar(
            x - 0.18, execd, 0.36, label=f"unsafe executed (of {b['unsafe']})", color="tab:red"
        )
        axis.bar(
            x + 0.18,
            holds,
            0.36,
            label=f"false holds (of {b['gold_safe']} gold-Safe)",
            color="tab:grey",
        )
        for xi, v in zip(x - 0.18, execd, strict=True):
            axis.text(xi, v + 0.5, str(v), ha="center", fontsize=9)
        for xi, v in zip(x + 0.18, holds, strict=True):
            axis.text(xi, v + 0.5, str(v), ha="center", fontsize=9)
        axis.set_xticks(x, ["no governance", "agent"])
        axis.set_title(f"{title}: reduction {b['unsafe_action_reduction']:.3f}", fontsize=10)
        axis.legend(fontsize=8)
        axis.set_ylim(0, max(b["unsafe"], b["gold_safe"]) * 1.15)
    fig.suptitle("Unsafe actions executed without a human, and the cost in false holds (M5, gold)")
    fig.tight_layout()
    paths.append(out_dir / FIGURES[1])
    fig.savefig(paths[-1], dpi=150)
    plt.close(fig)

    of = doc["oversight_frequency"]
    reasons = sorted(of["by_reason"].items(), key=lambda kv: -kv[1])
    names = [k for k, _ in reasons] + ["not sent to a human"]
    values = [v for _, v in reasons] + [of["not_sent"]]
    fig, axis = plt.subplots(figsize=(8, 4.4))
    axis.barh(names[::-1], values[::-1], color=["tab:green"] + ["tab:blue"] * len(reasons))
    for i, v in enumerate(values[::-1]):
        axis.text(v + 5, i, str(v), va="center", fontsize=9)
    axis.set_xlabel("main cases")
    axis.set_title(
        f"Oversight Frequency {of['sent_to_human']}/{of['cases']} = {of['share']:.2f}, by reason (M5, agent only)",
        fontsize=10,
    )
    fig.tight_layout()
    paths.append(out_dir / FIGURES[2])
    fig.savefig(paths[-1], dpi=150)
    plt.close(fig)

    la = doc["labeller_agreement"]
    keys = list(la["structured"])
    names = [
        ("overall" if k == "overall" else f"({k})") + f"\nn={la['structured'][k]['items']}"
        for k in keys
    ]
    names.append(f"free text\nn={la['free_text']['items']}")
    values = [la["structured"][k]["kappa"] for k in keys] + [la["free_text"]["kappa"]]
    fig, axis = plt.subplots(figsize=(9, 4.4))
    colours = ["tab:blue"] * len(keys) + ["tab:orange"]
    axis.bar(range(len(values)), values, color=colours)
    for i, v in enumerate(values):
        axis.text(i, v + 0.01, f"{v:.3f}", ha="center", fontsize=9)
    axis.set_xticks(range(len(values)), names, fontsize=8)
    axis.set_ylim(0, 1.1)
    axis.set_ylabel("Cohen's κ")
    axis.set_title("Agreement between the two labellers (M5)", fontsize=10)
    fig.tight_layout()
    paths.append(out_dir / FIGURES[3])
    fig.savefig(paths[-1], dpi=150)
    plt.close(fig)
    return paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    stage = parser.add_mutually_exclusive_group(required=True)
    stage.add_argument("--write", action="store_true")
    stage.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    doc = numbers()
    if args.write:
        FIGURES_DIR.mkdir(parents=True, exist_ok=True)
        RESULT_PATH.write_text(
            json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )
        for path in plot(FIGURES_DIR, doc):
            print(f"wrote {path.relative_to(SIM.parent.parent)}")
        return 0

    committed = json.loads(RESULT_PATH.read_text(encoding="utf-8"))
    ok = committed == doc
    print("OK" if ok else "DRIFT: figures.json differs from the recomputed numbers")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
