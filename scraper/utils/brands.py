"""
Brand extraction from product names.

Loads data/brands.csv (canonical,alias format) and builds:
  - a reverse lookup: alias → canonical
  - compiled regex patterns for each alias

Usage:
    extractor = BrandExtractor()
    brand = extractor.extract("Coca-Cola Zero 33cl")  # → "Coca-Cola"
"""

import csv
import os
import re
from functools import lru_cache
from typing import Optional

_DEFAULT_CSV = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
    "data",
    "brands.csv",
)


class BrandExtractor:
    def __init__(self, csv_path: Optional[str] = None):
        self._patterns: list[tuple[re.Pattern, str]] = []  # (pattern, canonical)
        self._load(csv_path or _DEFAULT_CSV)

    def _load(self, path: str) -> None:
        try:
            with open(path, encoding="utf-8", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    canonical = row.get("canonical", "").strip()
                    alias = row.get("alias", "").strip()
                    if canonical and alias:
                        pattern = re.compile(
                            r"\b" + re.escape(alias.lower()) + r"\b",
                            re.IGNORECASE,
                        )
                        self._patterns.append((pattern, canonical))
        except FileNotFoundError:
            pass

    def extract(self, name: str) -> Optional[str]:
        """Returns the canonical brand name if found in `name`, else None."""
        lower = name.lower()
        for pattern, canonical in self._patterns:
            if pattern.search(lower):
                return canonical
        return None


@lru_cache(maxsize=1)
def get_brand_extractor() -> BrandExtractor:
    """Singleton — loads the CSV once per process."""
    return BrandExtractor()
