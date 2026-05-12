"""
Category normalization.

Two-stage lookup:
1. Exact alias match from category_mapping.json (handles non-obvious mappings
   like "frescos-12" → "Produtos Frescos").
2. Word-overlap fallback (Jaccard similarity) for slugs not in the JSON —
   strips Portuguese stop words and trailing numbers, then compares token sets
   against canonical name tokens. Threshold: 0.4.

The JSON only needs entries for non-obvious cases; the algorithm handles
anything where the slug words directly appear in the canonical name.
"""

import json
import os
import re
import unicodedata
from typing import Optional


_PT_STOP = frozenset({
    "e", "de", "a", "o", "os", "as", "do", "da", "dos", "das",
    "em", "no", "na", "nos", "nas", "um", "uma", "para", "com",
})
_TRAILING_NUM = re.compile(r"[-_]?\d+$")


def _deaccent(s: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", s)
        if not unicodedata.combining(c)
    )


def _slug_words(slug: str) -> frozenset[str]:
    """'frutas-e-vegetais-12' → frozenset({'frutas', 'vegetais'})"""
    cleaned = _TRAILING_NUM.sub("", _deaccent(slug.lower()))
    tokens = set(cleaned.replace("-", " ").replace("_", " ").split())
    return frozenset(tokens - _PT_STOP)


def _name_words(name: str) -> frozenset[str]:
    """'Cervejas e Sidras' → frozenset({'cervejas', 'sidras'})"""
    cleaned = re.sub(r"[,.\-]", " ", _deaccent(name.lower()))
    return frozenset(set(cleaned.split()) - _PT_STOP)


def _jaccard(a: frozenset, b: frozenset) -> float:
    union = a | b
    return len(a & b) / len(union) if union else 0.0


class CategoryNormalizer:
    _THRESHOLD = 0.4

    def __init__(self, mapping_file: Optional[str] = None):
        if mapping_file is None:
            mapping_file = os.path.join(
                os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
                "data",
                "category_mapping.json",
            )
        self._cat: dict[str, str] = {}            # alias → canonical (categories)
        self._sub: dict[str, str] = {}            # alias → canonical (subcategories)
        self._cat_words: dict[str, frozenset] = {}  # canonical → word set
        self._sub_words: dict[str, frozenset] = {}
        self._cat_canon: dict[str, str] = {}      # canonical.lower() → canonical
        self._sub_canon: dict[str, str] = {}
        self._load(mapping_file)

    def _load(self, path: str) -> None:
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except FileNotFoundError:
            return

        for canonical, aliases in data.get("category_mapping", {}).items():
            self._cat_words[canonical] = _name_words(canonical)
            self._cat_canon[canonical.lower()] = canonical
            for alias in aliases:
                self._cat[alias.lower()] = canonical

        for canonical, aliases in data.get("sub_category_mapping", {}).items():
            self._sub_words[canonical] = _name_words(canonical)
            self._sub_canon[canonical.lower()] = canonical
            for alias in aliases:
                self._sub[alias.lower()] = canonical

    def _fuzzy_match(self, raw: str, word_index: dict[str, frozenset]) -> Optional[str]:
        words = _slug_words(raw)
        if not words:
            return None
        best_score = self._THRESHOLD
        best: Optional[str] = None
        for canonical, can_words in word_index.items():
            score = _jaccard(words, can_words)
            if score > best_score:
                best_score = score
                best = canonical
        return best

    def normalize_category(self, raw: str) -> str:
        if not raw:
            return raw
        key = raw.lower()
        # Already a known canonical — return as-is (preserves correct casing)
        if key in self._cat_canon:
            return self._cat_canon[key]
        hit = self._cat.get(key)
        if hit:
            return hit
        return self._fuzzy_match(raw, self._cat_words) or raw

    def normalize_sub_category(self, raw: str) -> str:
        if not raw:
            return raw
        key = raw.lower()
        # Already a known canonical — return as-is
        if key in self._sub_canon:
            return self._sub_canon[key]
        # Exact alias match
        hit = self._sub.get(key)
        if hit:
            return hit
        # Two-part Auchan slugs like 'vinhos vinho-tinto' or
        # 'saude-e-lazer saude-e-bem-estar' — try the more specific
        # (second) part first, then the first part.
        if " " in raw:
            first, second = raw.split(" ", 1)
            for part in (second, first):
                hit = self._sub.get(part.lower())
                if hit:
                    return hit
                fuzzy = self._fuzzy_match(part, self._sub_words)
                if fuzzy:
                    return fuzzy
        # Word overlap on the full slug
        return self._fuzzy_match(raw, self._sub_words) or raw

    def normalize(self, category: str, sub_category: str) -> tuple[str, str]:
        return self.normalize_category(category), self.normalize_sub_category(sub_category)
