"""
BaseSpider — shared progress-tracking logic.

Progress is stored as JSON in data/progress.json.
Atomic writes (write-to-temp then rename) prevent corruption on crash.

Daily reset: each store section carries a `run_date` field. When a spider
starts and the stored run_date differs from today, that store's progress is
wiped so all categories are scraped fresh. If the run_date matches today the
spider resumes where it left off (crash-safe resumability within a single day).
"""

import json
import os
import tempfile
from datetime import date

import scrapy

PROGRESS_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data",
    "progress.json",
)

_STORE_DEFAULTS: dict = {
    "continente": {"run_date": None, "categories_scraped": [], "subcategories_scraped": {}},
    "pingo_doce": {"run_date": None, "categories_scraped": [], "subcategories_scraped": {}},
    "auchan":     {"run_date": None, "categories_scraped": [], "categories_dict": {}},
}


def _fresh_store(key: str) -> dict:
    return json.loads(json.dumps(_STORE_DEFAULTS[key]))


class BaseSpider(scrapy.Spider):
    # Subclasses set this to their store key ("continente", "pingo_doce", "auchan")
    store_key: str = ""
    # Keys to carry over when daily reset wipes the store section
    _preserved_on_reset: tuple[str, ...] = ()

    # ------------------------------------------------------------------
    # Progress helpers
    # ------------------------------------------------------------------

    def load_progress(self) -> dict:
        if os.path.exists(PROGRESS_FILE):
            try:
                with open(PROGRESS_FILE, encoding="utf-8") as f:
                    data = json.load(f)
                for key, defaults in _STORE_DEFAULTS.items():
                    data.setdefault(key, json.loads(json.dumps(defaults)))
                return data
            except (json.JSONDecodeError, OSError):
                pass
        return json.loads(json.dumps(_STORE_DEFAULTS))

    def save_progress(self, progress: dict) -> None:
        os.makedirs(os.path.dirname(PROGRESS_FILE), exist_ok=True)
        dir_ = os.path.dirname(PROGRESS_FILE)
        fd, tmp = tempfile.mkstemp(dir=dir_, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(progress, f, ensure_ascii=False, indent=2)
            os.replace(tmp, PROGRESS_FILE)
        except Exception:
            os.unlink(tmp)
            raise

    def maybe_reset_for_new_day(self, progress: dict) -> dict:
        """If this store's run_date is not today, wipe its progress and update the date.

        Call this once at the start of start_requests(). Returns the (possibly
        updated) progress dict so callers don't need to reload.
        """
        today = date.today().isoformat()
        store = progress[self.store_key]
        if store.get("run_date") != today:
            self.logger.info(
                f"{self.store_key}: new day ({store.get('run_date')} → {today}), resetting progress"
            )
            preserved = {
                k: store[k]
                for k in self._preserved_on_reset
                if store.get(k)
            }
            progress[self.store_key] = _fresh_store(self.store_key)
            progress[self.store_key]["run_date"] = today
            progress[self.store_key].update(preserved)
            self.save_progress(progress)
        return progress

    # ------------------------------------------------------------------
    # Helpers used by multiple spiders
    # ------------------------------------------------------------------

    def get_category_limit(self) -> int:
        return self.settings.getint("CATEGORY_LIMIT", 15)

    @property
    def store_progress(self) -> dict:
        return self.load_progress()[self.store_key]

    def mark_category_scraped(self, progress: dict, category: str) -> None:
        cats = progress[self.store_key]["categories_scraped"]
        if category not in cats:
            cats.append(category)
        self.save_progress(progress)

    def mark_subcategory_scraped(self, progress: dict, category: str, sub_category: str) -> None:
        subs = progress[self.store_key].setdefault("subcategories_scraped", {})
        subs.setdefault(category, [])
        if sub_category not in subs[category]:
            subs[category].append(sub_category)
        self.save_progress(progress)

    def is_category_done(self, progress: dict, category: str) -> bool:
        return category in progress[self.store_key]["categories_scraped"]
