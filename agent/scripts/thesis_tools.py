"""The tools and versions the thesis's Table 3.2 lists, read from the pinned files (M6-P56).

    python scripts/thesis_tools.py --write   # agent/reproducibility/thesis/tools.json
    python scripts/thesis_tools.py --check   # rebuild and compare byte for byte

Versions come from the lockfiles, never typed: ``requirements.txt`` (pip-tools),
``.python-version``, ``pyproject.toml``, the CI workflow, and the dashboard's
``package-lock.json``.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

AGENT = Path(__file__).resolve().parent.parent
REPO = AGENT.parent
OUT = AGENT / "reproducibility" / "thesis" / "tools.json"
LIBRARIES = {
    "spacy": "NLP parsing (dependency parse)",
    "pdfplumber": "PDF text extraction",
    "jsonschema": "schema validation (Draft 2020-12)",
    "scikit-learn": "free-text intent classifier",
    "numpy": "numerics, bootstrap intervals",
    "pydantic": "data model",
    "fastapi": "oversight API",
    "uvicorn": "API server",
    "sqlalchemy": "case store (SQLite)",
    "matplotlib": "figures",
}
FRONTEND = {"@angular/core": "oversight dashboard", "typescript": "dashboard language"}


def _pins(path: Path) -> dict[str, str]:
    return dict(
        re.findall(r"^([A-Za-z0-9_.\-]+)==([^\s;]+)", path.read_text(encoding="utf-8"), re.M)
    )


def numbers() -> dict[str, Any]:
    pins = {k.lower(): v for k, v in _pins(AGENT / "requirements.txt").items()}
    dev = {k.lower(): v for k, v in _pins(AGENT / "requirements-dev.txt").items()}
    lock = json.loads((REPO / "dashboard" / "package-lock.json").read_text(encoding="utf-8"))
    packages = lock.get("packages", {})
    ci = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    pyproject = (AGENT / "pyproject.toml").read_text(encoding="utf-8")
    return {
        "description": "Tools and pinned versions for the thesis's Table 3.2 (scripts/thesis_tools.py), read from the lockfiles.",
        "python": {
            "local": (AGENT / ".python-version").read_text(encoding="utf-8").strip(),
            "ci": re.search(r'python-version:\s*"([^"]+)"', ci).group(1),  # type: ignore[union-attr]
            "requires": re.search(r'requires-python\s*=\s*"([^"]+)"', pyproject).group(1),  # type: ignore[union-attr]
        },
        "libraries": {
            name: {"version": pins[name], "role": role} for name, role in LIBRARIES.items()
        },
        "test": {"pytest": dev["pytest"]},
        "frontend": {
            name: {"version": packages[f"node_modules/{name}"]["version"], "role": role}
            for name, role in FRONTEND.items()
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    data = (json.dumps(numbers(), indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    if args.write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_bytes(data)
        print(f"wrote {OUT.relative_to(AGENT)}")
        return 0
    ok = OUT.exists() and OUT.read_bytes() == data
    print("OK" if ok else "DRIFT: tools.json differs from the lockfiles")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
