"""The latency distribution figure, from the committed measurement (M6-P53, step 56).

    python scripts/plot_latency.py --write   # SVG + 300-dpi PNG + the numbers drawn
    python scripts/plot_latency.py --check   # rebuild the SVG and the numbers; compare bytes

Drawn only from ``reproducibility/evaluation/latency_measurement.json`` (one dated run,
committed as data): the cumulative distribution of milliseconds per case on a log axis,
structured and free text in two colours, p50 / p95 / p99 marked, and the 100 ms
requirement. The timings are not reproducible; the figure drawn from them is: the SVG is
written with no date and a fixed id salt, and checked byte for byte. The PNG (for Word) is
not byte-checked.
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

AGENT = Path(__file__).resolve().parent.parent
MEASUREMENT = AGENT / "reproducibility" / "evaluation" / "latency_measurement.json"
OUT = AGENT / "reproducibility" / "figures"
SVG, PNG, NUMBERS = (
    OUT / "latency_distribution.svg",
    OUT / "latency_distribution.png",
    OUT / "latency_figure.json",
)
SETS = (("structured", "tab:blue"), ("free text", "tab:orange"))
QUANTILES = (50, 95, 99)


def percentile(xs: list[float], q: float) -> float:
    """The rank used by governance_eval.latency and scripts/bench_latency.py."""
    s = sorted(xs)
    return s[max(0, min(len(s) - 1, int(round(q / 100 * (len(s) - 1)))))]


def numbers() -> dict[str, Any]:
    doc = json.loads(MEASUREMENT.read_text(encoding="utf-8"))
    env = doc["environment"]
    out: dict[str, Any] = {
        "description": "M6-P53: the numbers behind latency_distribution.svg, from reproducibility/evaluation/latency_measurement.json.",
        "environment": env,
        "classifier_startup_ms_excluded": doc["classifier_startup_ms_excluded"],
        "requirement_ms_p95": doc["requirement_ms_p95"],
        "sets": {},
    }
    for name, _ in SETS:
        ms = [r["ms"] for r in doc["timings"] if r["set"] == name]
        out["sets"][name] = {
            "n": len(ms),
            **{f"p{q}_ms": round(percentile(ms, q), 3) for q in QUANTILES},
            "max_ms": round(max(ms), 3),
            "meets_requirement": percentile(ms, 95) < doc["requirement_ms_p95"],
        }
    return out


def draw(doc: dict[str, Any]) -> Any:
    timings = json.loads(MEASUREMENT.read_text(encoding="utf-8"))["timings"]
    env = doc["environment"]
    fig, ax = plt.subplots(figsize=(8, 5.6))
    for name, colour in SETS:
        ms = sorted(r["ms"] for r in timings if r["set"] == name)
        n = len(ms)
        s = doc["sets"][name]
        quantiles = ", ".join(f"p{q} {s[f'p{q}_ms']:.1f}" for q in QUANTILES)
        ax.step(
            ms,
            [(i + 1) / n for i in range(n)],
            where="post",
            color=colour,
            label=f"{name}, n = {n}: {quantiles} ms",
        )
        for q, marker in zip(QUANTILES, ("o", "s", "^"), strict=True):
            ax.plot([s[f"p{q}_ms"]], [q / 100], marker=marker, color=colour, markersize=6)
    for q, marker in zip(QUANTILES, ("o", "s", "^"), strict=True):
        ax.plot([], [], marker=marker, color="#555555", linestyle="none", label=f"p{q}")
    ax.axvline(doc["requirement_ms_p95"], color="tab:red", linestyle="--", linewidth=1)
    ax.text(
        doc["requirement_ms_p95"] * 0.9,
        0.5,
        "100 ms requirement (p95)",
        color="tab:red",
        fontsize=8,
        ha="right",
        va="center",
        rotation=90,
    )
    ax.set_xscale("log")
    ax.set_xlabel("milliseconds per case (log scale)")
    ax.set_ylabel("cumulative share of cases")
    ax.set_ylim(0, 1.02)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), fontsize=7, ncol=2, frameon=False)
    ax.set_title("Latency on the M5 cases (one dated run)", fontsize=10)
    fig.text(
        0.01,
        0.01,
        f"{env['date']} · {env['os']} · {env['cpu']}, {env['cores']} cores · Python {env['python']}. "
        f"Classifier start-up ({doc['classifier_startup_ms_excluded'] / 1000:.1f} s, once) excluded.",
        fontsize=6,
        color="#555555",
    )
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    return fig


def produce() -> dict[Path, bytes]:
    import io

    doc = numbers()
    plt.rcParams["svg.hashsalt"] = "m6-p53-latency"
    plt.rcParams["svg.fonttype"] = "path"
    fig = draw(doc)
    buf = io.BytesIO()
    fig.savefig(buf, format="svg", metadata={"Date": None})
    plt.close(fig)
    # LF and no trailing whitespace: what the repository's commit hooks would make of it.
    svg = b"\n".join(line.rstrip() for line in buf.getvalue().replace(b"\r\n", b"\n").split(b"\n"))
    return {
        SVG: svg.rstrip(b"\n") + b"\n",
        NUMBERS: (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    stage = parser.add_mutually_exclusive_group(required=True)
    stage.add_argument("--write", action="store_true")
    stage.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    files = produce()
    if args.write:
        OUT.mkdir(parents=True, exist_ok=True)
        for path, data in files.items():
            path.write_bytes(data)
        fig = draw(numbers())
        fig.savefig(PNG, dpi=300)
        plt.close(fig)
        for p in (*files, PNG):
            print(f"wrote {p.relative_to(AGENT)}")
        return 0
    stale = [p.name for p, d in files.items() if not p.exists() or p.read_bytes() != d]
    print("OK" if not stale else f"DRIFT: {', '.join(stale)}")
    return 0 if not stale else 1


if __name__ == "__main__":
    sys.exit(main())
