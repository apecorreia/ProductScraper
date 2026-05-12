"""
Subprocess-based spider runner for the dashboard.

Each spider runs as an independent `scrapy crawl` subprocess so Flask and
Scrapy's Twisted reactor never conflict. Status is tracked in-process memory
(resets if Flask restarts — fine for a local dev tool).
"""

import sys
import subprocess
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).parent.parent
# Use the same Python interpreter that's running Flask so the venv is correct
SCRAPY = str(Path(sys.executable).parent / "scrapy")

SPIDERS = ["continente", "pingo_doce", "auchan"]

_procs: dict[str, subprocess.Popen] = {}
_started: dict[str, datetime] = {}


def start(spider: str) -> dict:
    if spider not in SPIDERS:
        return {"ok": False, "error": f"unknown spider: {spider}"}

    proc = _procs.get(spider)
    if proc and proc.poll() is None:
        return {"ok": False, "error": "already running"}

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = ROOT / "logs" / f"{spider}_{ts}.log"
    log_path.parent.mkdir(exist_ok=True)

    _procs[spider] = subprocess.Popen(
        [
            SCRAPY, "crawl", spider,
            "-s", f"LOG_FILE={log_path}",
            "-s", "LOG_FILE_APPEND=False",
        ],
        cwd=str(ROOT),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    _started[spider] = datetime.utcnow()
    return {"ok": True}


def get_status(spider: str) -> dict:
    proc = _procs.get(spider)
    if proc is None:
        return {"state": "idle"}

    rc = proc.poll()
    elapsed = int((datetime.utcnow() - _started[spider]).total_seconds())

    if rc is None:
        return {"state": "running", "elapsed_s": elapsed, "pid": proc.pid}

    return {"state": "done", "ok": rc == 0, "elapsed_s": elapsed}


def get_all_status() -> dict:
    return {s: get_status(s) for s in SPIDERS}
