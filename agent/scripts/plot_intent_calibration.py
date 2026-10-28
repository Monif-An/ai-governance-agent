"""Plot the classifier's calibration and the held-out confusion matrix (M3b-37A, thesis §7.6).

Everything is drawn from numbers already committed, with no refit: the reliability
bins of ``intent_threshold.json`` (grouped CV and held-out) and the held-out
confusion matrix of ``intent_comparison.json``.

    python scripts/plot_intent_calibration.py --write   # PNGs + reproducibility/intent_calibration.json
    python scripts/plot_intent_calibration.py --check   # recompute the numbers, diff the JSON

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

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.taxonomy import TaxonomyLoader  # noqa: E402

_REPRO = Path(__file__).resolve().parent.parent / "reproducibility"
THRESHOLD_PATH = _REPRO / "intent_threshold.json"
COMPARISON_PATH = _REPRO / "intent_comparison.json"
RESULT_PATH = _REPRO / "intent_calibration.json"
FIGURES_DIR = _REPRO / "figures"
DIGITS = 4


def ece(bins: list[dict[str, Any]]) -> float:
    """Expected calibration error: the bin-weighted mean |accuracy - confidence|."""
    n = sum(b["n"] for b in bins)
    gaps = sum(b["n"] * abs(b["accuracy"] - b["mean_confidence"]) for b in bins if b["n"])
    return float(gaps / n)


def numbers() -> dict[str, Any]:
    """The values each figure shows, from the committed JSON."""
    threshold = json.loads(THRESHOLD_PATH.read_text(encoding="utf-8"))
    comparison = json.loads(COMPARISON_PATH.read_text(encoding="utf-8"))
    taxonomy = TaxonomyLoader()
    labels = taxonomy.labels()
    matrix = np.array(comparison["heldout"]["confusion"])
    domains: dict[str, dict[str, Any]] = {}
    for domain in sorted({s.domain for s in taxonomy.all_intents()}):
        idx = [i for i, label in enumerate(labels) if taxonomy.get(label).domain == domain]  # type: ignore[union-attr]
        sub = matrix[np.ix_(idx, idx)]
        domains[domain] = {
            "labels": [labels[i] for i in idx],
            "n": int(sub.sum()),
            "correct": int(np.trace(sub)),
        }
    cross = int(matrix.sum()) - sum(d["n"] for d in domains.values())
    return {
        "description": "M3b-37A: the numbers behind the reliability diagram and the held-out "
        "confusion matrix (figures in reproducibility/figures/).",
        "tau": threshold["cv"]["tau"],
        "ece": {
            "cv": round(ece(threshold["cv"]["reliability"]), DIGITS),
            "heldout": round(ece(threshold["heldout"]["reliability"]), DIGITS),
        },
        "n": {
            "cv": sum(b["n"] for b in threshold["cv"]["reliability"]),
            "heldout": sum(b["n"] for b in threshold["heldout"]["reliability"]),
        },
        "confusion": {"n": int(matrix.sum()), "cross_domain": cross, "by_domain": domains},
        "figures": ["reliability_diagram.png", "confusion_heldout.png"],
    }


def plot(out_dir: Path) -> list[Path]:
    """Draw both figures into *out_dir*; returns their paths."""
    threshold = json.loads(THRESHOLD_PATH.read_text(encoding="utf-8"))
    comparison = json.loads(COMPARISON_PATH.read_text(encoding="utf-8"))
    taxonomy = TaxonomyLoader()
    labels = taxonomy.labels()
    tau = threshold["cv"]["tau"]
    out_dir.mkdir(parents=True, exist_ok=True)

    fig, (top, bottom) = plt.subplots(
        2, 1, figsize=(6.5, 7), sharex=True, gridspec_kw={"height_ratios": [3, 1]}
    )
    top.plot([0, 1], [0, 1], color="grey", linestyle=":", label="perfect calibration")
    for key, label, marker in (
        ("cv", "grouped CV (6,000)", "o"),
        ("heldout", "held-out (200)", "s"),
    ):
        bins = [b for b in threshold[key]["reliability"] if b["n"]]
        top.plot(
            [b["mean_confidence"] for b in bins],
            [b["accuracy"] for b in bins],
            marker=marker,
            label=f"{label}, ECE {ece(threshold[key]['reliability']):.3f}",
        )
    for axis in (top, bottom):
        axis.axvline(tau, color="tab:red", linestyle="--", linewidth=1)
    top.text(tau + 0.01, 0.05, f"τ = {tau:.2f}", color="tab:red")
    top.set_ylabel("accuracy")
    top.set_ylim(0, 1.02)
    top.set_title("Classifier confidence vs. correctness")
    top.legend(loc="upper left", fontsize=8)
    centres = [(b["low"] + b["high"]) / 2 for b in threshold["cv"]["reliability"]]
    width = 0.04
    bottom.bar(
        [c - width / 2 for c in centres],
        [b["n"] / threshold["cv"]["n"] for b in threshold["cv"]["reliability"]],
        width=width,
        label="CV",
    )
    bottom.bar(
        [c + width / 2 for c in centres],
        [b["n"] / threshold["heldout"]["n"] for b in threshold["heldout"]["reliability"]],
        width=width,
        label="held-out",
    )
    bottom.set_xlabel("confidence (renormalised top probability, domain-masked)")
    bottom.set_ylabel("share")
    bottom.set_xlim(0, 1)
    bottom.legend(fontsize=8)
    fig.tight_layout()
    reliability_path = out_dir / "reliability_diagram.png"
    fig.savefig(reliability_path, dpi=150)
    plt.close(fig)

    matrix = np.array(comparison["heldout"]["confusion"])
    domains = sorted({s.domain for s in taxonomy.all_intents()})
    fig, axes = plt.subplots(1, len(domains), figsize=(13, 6))
    for axis, domain in zip(axes, domains, strict=True):
        idx = [i for i, label in enumerate(labels) if taxonomy.get(label).domain == domain]  # type: ignore[union-attr]
        sub = matrix[np.ix_(idx, idx)]
        axis.imshow(sub, cmap="Blues", vmin=0, vmax=10)
        names = [labels[i] for i in idx]
        axis.set_xticks(range(len(idx)), names, rotation=60, ha="right", fontsize=7)
        axis.set_yticks(range(len(idx)), names, fontsize=7)
        for r in range(len(idx)):
            for c in range(len(idx)):
                if sub[r, c]:
                    colour = "white" if sub[r, c] > 5 else "black"
                    axis.text(
                        c, r, str(sub[r, c]), ha="center", va="center", fontsize=7, color=colour
                    )
        axis.set_title(f"{domain} ({int(np.trace(sub))}/{int(sub.sum())} correct)")
        axis.set_xlabel("predicted")
        axis.set_ylabel("true")
    fig.suptitle("Held-out confusion matrix (final model; predictions masked to the domain)")
    fig.tight_layout()
    confusion_path = out_dir / "confusion_heldout.png"
    fig.savefig(confusion_path, dpi=150)
    plt.close(fig)
    return [reliability_path, confusion_path]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    stage = parser.add_mutually_exclusive_group(required=True)
    stage.add_argument("--write", action="store_true")
    stage.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    doc = numbers()
    if args.write:
        RESULT_PATH.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8", newline="\n")
        for path in plot(FIGURES_DIR):
            print(f"wrote {path.relative_to(_REPRO.parent)}")
        print(f"ECE: {doc['ece']}")
        return 0

    committed = json.loads(RESULT_PATH.read_text(encoding="utf-8"))
    ok = committed == doc
    print("OK" if ok else "DRIFT: intent_calibration.json differs from the recomputed numbers")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
