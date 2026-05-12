"""
Quantity extraction and standardization.

Two public functions:
- extract_quantity_from_name(name) → str | None
  Used for Auchan products where quantity is embedded in the product name.
- standardize_quantity(raw, secondary_unit) → dict
  Parses any quantity string into {value, unit, items, total}.
"""

import re
from typing import Optional

_SPECIAL_CASES = {
    "uma dúzia": "12 un",
    "duas dúzias": "24 un",
    "três dúzias": "36 un",
    "meia dúzia": "6 un",
}

_EXTRACT_PATTERNS: list[tuple[str, str]] = [
    # 2x100g(50g) — pack with net weight
    (r"(\d+)\s*x\s*(\d+(?:[.,]\d+)?)\s*(g|gr|kg|ml|l|cl)\s*\((\d+(?:[.,]\d+)?)\s*(g|gr|kg|ml|l|cl)\)",
     "{0[0]}x{0[1]}{0[2]}({0[3]}{0[4]})"),
    # 2x10 un
    (r"(\d+)\s*x\s*(\d+)\s*un", "{0[0]}x{0[1]}un"),
    # 12x1L
    (r"(\d+)\s*x\s*(\d+(?:[.,]\d+)?)\s*(g|gr|kg|ml|l|cl|un)", "{0[0]}x{0[1]}{0[2]}"),
    # 100g / 1.5kg / 500ml
    (r"(?:^|\s)(\d+(?:[.,]\d+)?)\s*(g|gr|kg|ml|l|cl)(?:\s|$)", "{0[0]}{0[1]}"),
    # 40 un / 12 unidades
    (r"(\d+)\s*(unidades|und|un|par|doses|dúzia|dúzias|saquetas)", "{0[0]}un"),
    # trailing unit only: " kg"
    (r"\s(kg|g|gr|ml|l|cl)\s*$", "1{0[0]}"),
]


def extract_quantity_from_name(name: str) -> Optional[str]:
    """Extracts quantity string from a product name (Auchan-style)."""
    lower = name.lower()
    for phrase, replacement in _SPECIAL_CASES.items():
        if phrase in lower:
            return replacement

    for pattern, template in _EXTRACT_PATTERNS:
        match = re.search(pattern, lower, re.IGNORECASE)
        if match:
            return template.format(match.groups())
    return None


def _to_base(value: float, unit: str) -> float:
    u = unit.lower()
    if u == "kg":
        return value * 1000
    if u in ("l", "lt"):
        return value * 1000
    if u == "cl":
        return value * 10
    return value


def _std_unit(unit: str) -> str:
    u = unit.lower()
    if u in ("g", "gr", "kg"):
        return "g"
    if u in ("ml", "l", "lt", "cl"):
        return "ml"
    return "un"


def _empty() -> dict:
    return {"quantity_value": 1, "quantity_unit": "un", "quantity_items": 1, "quantity_total": 1}


def standardize_quantity(raw, secondary_unit: Optional[str] = None) -> dict:
    """
    Returns dict with keys: quantity_value, quantity_unit, quantity_items, quantity_total.
    """
    if isinstance(raw, (int, float)):
        if secondary_unit == "KGM":
            raw = f"{raw}g"
        elif secondary_unit == "LTR":
            raw = f"{raw}ml"
        else:
            raw = f"{raw}un"

    if not raw or not isinstance(raw, str):
        return _empty()

    s = raw.lower().strip()
    s = re.sub(r"\b(emb\.?|quant\. mínima =|aprox\.?|grátis|aproximadamente|cerca de)\b", "", s).strip()

    rules: list[tuple[str, callable]] = [
        # "1.075g (38 un)"
        (r"(\d+[.,]?\d*)\s*(g|gr|ml|l|lt|cl|kg)\s*\((\d+)\s*un\)",
         lambda m: {
             "quantity_value": _to_base(float(m.group(1).replace(",", ".")), m.group(2)) / int(m.group(3)),
             "quantity_unit": _std_unit(m.group(2)),
             "quantity_items": int(m.group(3)),
             "quantity_total": _to_base(float(m.group(1).replace(",", ".")), m.group(2)),
         }),
        # "peso escorrido 41g"
        (r"peso\s*escorrido\s*(\d+)\s*(g|gr|ml|l|lt|cl|kg)",
         lambda m: {
             "quantity_value": _to_base(float(m.group(1)), m.group(2)),
             "quantity_unit": _std_unit(m.group(2)),
             "quantity_items": 1,
             "quantity_total": _to_base(float(m.group(1)), m.group(2)),
         }),
        # "12 x 1 lt"
        (r"(\d+)\s*x\s*(\d+[.,]?\d*)\s*(g|gr|ml|l|lt|cl|kg)",
         lambda m: {
             "quantity_value": _to_base(float(m.group(2).replace(",", ".")), m.group(3)),
             "quantity_unit": _std_unit(m.group(3)),
             "quantity_items": int(m.group(1)),
             "quantity_total": int(m.group(1)) * _to_base(float(m.group(2).replace(",", ".")), m.group(3)),
         }),
        # "100 un + 20 grátis"
        (r"(\d+)\s*un\s*\+\s*(\d+)",
         lambda m: {
             "quantity_value": int(m.group(1)) + int(m.group(2)),
             "quantity_unit": "un",
             "quantity_items": 1,
             "quantity_total": int(m.group(1)) + int(m.group(2)),
         }),
        # "2 x emb. 10 un"
        (r"(\d+)\s*x\s*(?:emb\.)?\s*(\d+)\s*un",
         lambda m: {
             "quantity_value": int(m.group(2)),
             "quantity_unit": "un",
             "quantity_items": int(m.group(1)),
             "quantity_total": int(m.group(1)) * int(m.group(2)),
         }),
        # "40 un"
        (r"^(\d+)\s*un",
         lambda m: {
             "quantity_value": int(m.group(1)),
             "quantity_unit": "un",
             "quantity_items": 1,
             "quantity_total": int(m.group(1)),
         }),
        # "200g" / "1.5kg"
        (r"(\d+[.,]?\d*)\s*(g|gr|ml|l|lt|cl|kg)",
         lambda m: {
             "quantity_value": _to_base(float(m.group(1).replace(",", ".")), m.group(2)),
             "quantity_unit": _std_unit(m.group(2)),
             "quantity_items": 1,
             "quantity_total": _to_base(float(m.group(1).replace(",", ".")), m.group(2)),
         }),
        # "90 cápsulas / comprimidos"
        (r"(\d+)\s*(comprimidos|cápsulas|drageias|doses)",
         lambda m: {
             "quantity_value": int(m.group(1)),
             "quantity_unit": "un",
             "quantity_items": 1,
             "quantity_total": int(m.group(1)),
         }),
    ]

    for pattern, handler in rules:
        match = re.search(pattern, s)
        if match:
            return handler(match)

    return _empty()
