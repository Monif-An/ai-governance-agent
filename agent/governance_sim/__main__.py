"""Generate the M5 case set and the labellers' worksheets.

    python -m governance_sim generate [--check]
    python -m governance_sim worksheets [--check]

Run from agent/. With --check nothing is written: the files are rebuilt in memory and
compared byte for byte with the committed ones (exit 1 on any difference).
"""

from __future__ import annotations

import argparse
from pathlib import Path

from governance_sim import generate, worksheets


def _outputs(command: str) -> dict[Path, bytes]:
    if command == "generate":
        return {generate.OUT_DIR / name: data for name, data in generate.render().items()}
    sheets, key = worksheets.render()
    out = {worksheets.SHEET_DIR / name: data for name, data in sheets.items()}
    out[generate.OUT_DIR / "worksheet_key.json"] = key
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="governance_sim", description=__doc__)
    parser.add_argument("command", choices=("generate", "worksheets"))
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    outputs = _outputs(args.command)
    if args.check:
        stale = [p for p, data in outputs.items() if not p.exists() or p.read_bytes() != data]
        for p in stale:
            print(f"differs: {p.name}")
        print("OK" if not stale else f"{len(stale)} file(s) differ")
        return 1 if stale else 0
    for path, data in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        print(f"written: {path.name}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
