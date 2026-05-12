"""
Flask dashboard for ProductScraper.

Run with:
    flask --app dashboard.app run --port 8080
    # or
    python -m dashboard
"""

import json
import os
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from flask import Flask, jsonify, render_template, request
from sqlalchemy import func

# Ensure project root is on sys.path when run as a module
ROOT = Path(__file__).parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.chdir(ROOT)

from core.config import get_settings
from core.database import get_session
from core.models import PriceSnapshot, Product, ScrapeRun, Store
from dashboard import runner

app = Flask(__name__, template_folder="templates")

PROGRESS_FILE = ROOT / "data" / "progress.json"
_STALE_AFTER = timedelta(hours=4)


def _cleanup_stale_runs() -> None:
    """Mark any ScrapeRun stuck in 'running' for more than 4 hours as 'interrupted'."""
    cfg = get_settings()
    try:
        cutoff = datetime.utcnow() - _STALE_AFTER
        with get_session(cfg.database_url) as session:
            stale = (
                session.query(ScrapeRun)
                .filter(ScrapeRun.status == "running", ScrapeRun.started_at < cutoff)
                .all()
            )
            for run in stale:
                run.status = "interrupted"
                run.finished_at = run.finished_at or cutoff
    except Exception:
        pass  # DB might not be up yet; ignore silently


with app.app_context():
    _cleanup_stale_runs()


def _load_progress() -> dict:
    try:
        with open(PROGRESS_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/run", methods=["POST"])
def api_run():
    spider = (request.json or {}).get("spider", "")
    if spider == "all":
        results = {s: runner.start(s) for s in runner.SPIDERS}
        return jsonify(results)
    return jsonify(runner.start(spider))


@app.route("/api/status")
def api_status():
    return jsonify({
        "runners": runner.get_all_status(),
        "progress": _load_progress(),
    })


@app.route("/api/metrics")
def api_metrics():
    cfg = get_settings()
    try:
        with get_session(cfg.database_url) as session:
            runs_q = (
                session.query(ScrapeRun, Store.name)
                .join(Store)
                .order_by(ScrapeRun.started_at.desc())
                .limit(20)
                .all()
            )
            runs = []
            for run, store_name in runs_q:
                duration = None
                if run.finished_at and run.started_at:
                    duration = int((run.finished_at - run.started_at).total_seconds())
                runs.append({
                    "store": store_name,
                    "status": run.status,
                    "started_at": run.started_at.isoformat() if run.started_at else None,
                    "duration_s": duration,
                    "items_scraped": run.items_scraped,
                    "items_skipped": run.items_skipped,
                })

            product_counts = dict(
                session.query(Store.name, func.count(Product.id))
                .join(Product)
                .group_by(Store.name)
                .all()
            )

            today_snaps = dict(
                session.query(Store.name, func.count(PriceSnapshot.id))
                .join(Product, Store.id == Product.store_id)
                .join(PriceSnapshot)
                .filter(PriceSnapshot.scraped_date == date.today())
                .group_by(Store.name)
                .all()
            )

            discounts = dict(
                session.query(Store.name, func.count(PriceSnapshot.id))
                .join(Product, Store.id == Product.store_id)
                .join(PriceSnapshot)
                .filter(PriceSnapshot.scraped_date == date.today())
                .filter(PriceSnapshot.has_discount.is_(True))
                .group_by(Store.name)
                .all()
            )

        return jsonify({
            "ok": True,
            "runs": runs,
            "product_counts": product_counts,
            "today_snapshots": today_snaps,
            "discounts_today": discounts,
        })
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)})


if __name__ == "__main__":
    app.run(port=8080, debug=True)
