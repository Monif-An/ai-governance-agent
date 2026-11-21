"""Capture the oversight dashboard for the thesis's Figure 6.3 (M6-P59).

    python scripts/capture_dashboard.py

Run by hand, once; never by a test. Screenshots vary with fonts and the machine, so the
images are committed as one dated capture, with a record of how they were made
(``dashboard_capture.json``), like the latency measurement.

Steps:
1. seed a fresh scratch store with the walkthrough's 15 cases (never the M5 run store);
2. start the API on it (port 8000) and the dashboard (``ng serve``, port 4200);
3. record one review through the API: the "Supervisor" upholds the block of the first
   Blocked case, with a note, so the screenshots show a review beside the unchanged decision;
4. capture the screens with headless Chrome, 1600 pixels wide: the queue and the audit
   trail 1000 high, a case panel 2300 high so the whole panel is shown;
5. stop both servers, whatever happened.
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any

AGENT = Path(__file__).resolve().parent.parent
REPO = AGENT.parent
OUT = AGENT / "reproducibility" / "figures"
API = "http://localhost:8000"
UI = "http://localhost:4200"
WINDOW = (1600, 1000)
CASE_HEIGHT = 2300
CHROME_CANDIDATES = (
    os.environ.get("CHROME", ""),
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    shutil.which("google-chrome") or "",
    shutil.which("chromium") or "",
)


def _get(url: str) -> Any:
    with urllib.request.urlopen(url, timeout=10) as r:
        return json.loads(r.read().decode("utf-8"))


def _post(url: str, body: dict[str, Any]) -> Any:
    req = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def _wait(url: str, seconds: int) -> None:
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=5):
                return
        except Exception:  # noqa: BLE001 - not up yet
            time.sleep(2)
    raise TimeoutError(f"{url} did not answer within {seconds} s")


def _chrome() -> str:
    for c in CHROME_CANDIDATES:
        if c and Path(c).exists():
            return c
    raise FileNotFoundError("no Chrome or Edge found; set $CHROME")


def _shoot(chrome: str, url: str, path: Path, height: int) -> None:
    subprocess.run(
        [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            f"--window-size={WINDOW[0]},{height}",
            "--virtual-time-budget=15000",
            f"--screenshot={path}",
            url,
        ],
        check=True,
        capture_output=True,
        timeout=120,
    )


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="m6_p59_"))
    db_url = f"sqlite:///{(tmp / 'capture.db').as_posix()}"
    py = sys.executable
    env = {**os.environ, "PYTHONPATH": str(AGENT)}
    subprocess.run(
        [py, "-m", "governance_api.seed", "--database-url", db_url], cwd=AGENT, env=env, check=True
    )
    api = subprocess.Popen(
        [
            py,
            "-c",
            "import uvicorn; from governance_api.app import create_app; "
            "from governance_api.settings import ApiSettings; "
            f"uvicorn.run(create_app(ApiSettings(database_url={db_url!r})), host='localhost', port=8000, log_level='warning')",
        ],
        cwd=AGENT,
        env=env,
    )
    ng = REPO / "dashboard" / "node_modules" / ".bin" / ("ng.cmd" if os.name == "nt" else "ng")
    ui = subprocess.Popen(
        [str(ng), "serve", "--port", "4200"],
        cwd=REPO / "dashboard",
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        shell=False,
    )
    try:
        _wait(f"{API}/health", 120)
        _wait(UI, 300)
        cases = _get(f"{API}/cases")
        items = cases["items"] if isinstance(cases, dict) and "items" in cases else cases
        # Two Blocked cases: the first is reviewed (the review shown beside the unchanged
        # block); the last stays unreviewed (its review form, with the Override verdict).
        # The last is the free-text one, the only Blocked seed case that names who is
        # affected (the structured seed cases use the placeholder "x").
        blocked_cases = sorted(
            (c for c in items if c["decision"]["status_label"] == "Blocked"), key=lambda c: c["id"]
        )
        blocked, unreviewed = blocked_cases[0], blocked_cases[-1]
        held = next(
            (
                c
                for c in items
                if c["decision"]["status_label"] == "Needs Review"
                and c["decision"].get("hold_reason")
            ),
            None,
        )
        review = {
            "reviewer_id": "rev-supervisor",
            "verdict": "reject",
            "notes": "Block upheld: the provision's medical-or-safety exception is not established for this flag.",
        }
        _post(f"{API}/cases/{blocked['id']}/review", review)
        chrome = _chrome()
        OUT.mkdir(parents=True, exist_ok=True)
        # A case panel is longer than one screen: it is captured in a taller window, so the
        # whole panel (down to the review form) is in the image.
        screens = {
            "dashboard_queue.png": (f"{UI}/queue", WINDOW[1]),
            "dashboard_case_blocked.png": (f"{UI}/queue?case={unreviewed['id']}", CASE_HEIGHT),
            "dashboard_case_reviewed.png": (f"{UI}/queue?case={blocked['id']}", CASE_HEIGHT),
            "dashboard_audit.png": (f"{UI}/audit", WINDOW[1]),
        }
        if held is not None:
            screens["dashboard_case_held.png"] = (f"{UI}/queue?case={held['id']}", CASE_HEIGHT)
        for name, (url, height) in screens.items():
            _shoot(chrome, url, OUT / name, height)
            print(f"captured {name}: {(OUT / name).stat().st_size} bytes")
        version = subprocess.run(
            [chrome, "--version"], capture_output=True, text=True
        ).stdout.strip()
        record = {
            "description": "One dated capture of the oversight dashboard for Figure 6.3 (scripts/capture_dashboard.py, M6-P59). A fresh scratch store seeded with the walkthrough's 15 cases; one review recorded through the API; not byte-reproducible (fonts, machine).",
            "date": time.strftime("%Y-%m-%d"),
            "browser": version or Path(chrome).name,
            "os": platform.platform(),
            "window": {"width": WINDOW[0], "height": WINDOW[1]},
            "store": "fresh scratch store seeded by governance_api.seed (15 cases)",
            "cases": {
                "blocked_unreviewed": unreviewed["id"],
                "blocked_reviewed": blocked["id"],
                "held": held["id"] if held else None,
            },
            "review_recorded": {"case": blocked["id"], **review},
            "screens": {
                name: {"path": url.replace(UI, ""), "height": height}
                for name, (url, height) in screens.items()
            },
        }
        (OUT / "dashboard_capture.json").write_bytes(
            (json.dumps(record, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        )
        return 0
    finally:
        for proc in (ui, api):
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
            else:
                proc.terminate()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
