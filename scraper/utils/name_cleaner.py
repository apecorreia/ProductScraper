"""
Cleans product names for SmartCart matching.
Removes quantities, units, certifications, brands, and stopwords.
"""

import re
import unicodedata

_STOPWORDS = {
    "de", "da", "do", "das", "dos", "e", "em", "com", "para", "sem",
    "ao", "aos", "a", "o", "os", "as", "um", "uma", "uns", "umas",
    "no", "na", "nos", "nas", "por", "pelo", "pela", "pelos", "pelas",
}

_CERTIFICATIONS = re.compile(
    r"\b(bio|msc|asc|uht|dop|igp|etg|vegan|veg|sem gluten|sem lactose)\b",
    re.IGNORECASE,
)

_SIZE_LABELS = re.compile(r"\b(xs|s|m|l|xl|xxl|xxxl)\b", re.IGNORECASE)

_QUANTITY_PATTERN = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:x\s*\d+(?:[.,]\d+)?\s*)?(?:g|gr|kg|ml|l|lt|cl|un|unid|unidades|cápsulas|comprimidos)\b",
    re.IGNORECASE,
)

_ISOLATED_NUMBERS = re.compile(r"(?<!\w)\d+(?!\w)")
_SPECIAL_CHARS = re.compile(r"[^\w\s]")
_MULTI_SPACE = re.compile(r"\s{2,}")


def _remove_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def clean_product_name(name: str, brand: str | None = None) -> str:
    """
    Returns a normalised, deduplicated product name suitable for search/matching.
    """
    if not name:
        return ""

    s = name.lower()

    # Remove brand if known
    if brand:
        s = re.sub(r"\b" + re.escape(brand.lower()) + r"\b", "", s)

    s = _CERTIFICATIONS.sub("", s)
    s = _SIZE_LABELS.sub("", s)
    s = _QUANTITY_PATTERN.sub("", s)
    s = _ISOLATED_NUMBERS.sub("", s)
    s = _SPECIAL_CHARS.sub(" ", s)

    # Remove stopwords
    tokens = s.split()
    tokens = [t for t in tokens if t not in _STOPWORDS and len(t) > 1]
    s = " ".join(tokens)

    s = _remove_accents(s)
    s = _MULTI_SPACE.sub(" ", s).strip()
    return s
