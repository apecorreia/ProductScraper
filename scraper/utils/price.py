import re

_UNIT_MAP: dict[str, list[str]] = {
    "kg":    ["kg", "kgm"],
    "lt":    ["l", "ltr", "lt"],
    "cl":    ["cl"],
    "g":     ["gr", "g"],
    "ml":    ["ml"],
    "metro": ["m", "mtr", "cm"],
    "dose":  ["dos", "dose"],
    "un":    ["un", "ro", "undefined", "unknown", "edt", "un."],
}

# Reverse lookup: alias → standard
_ALIAS_TO_STANDARD = {alias: std for std, aliases in _UNIT_MAP.items() for alias in aliases}


def parse_price(value) -> float:
    """
    Parses a price value to float.
    Handles European (1.150,23) and US (1,150.23) formats.
    """
    if isinstance(value, (int, float)):
        return round(float(value), 2)

    if not isinstance(value, str):
        return 0.0

    value = re.sub(r"[^\d,.]", "", value).strip()
    if not value:
        return 0.0

    if "," in value and "." in value:
        if value.rfind(",") > value.rfind("."):
            value = value.replace(".", "").replace(",", ".")
        else:
            value = value.replace(",", "")
    elif value.count(",") > 1:
        parts = value.split(",")
        value = "".join(parts[:-1]) + "." + parts[-1]
    elif value.count(".") > 1:
        parts = value.split(".")
        value = "".join(parts[:-1]) + "." + parts[-1]
    else:
        value = value.replace(",", ".")

    try:
        return round(float(value), 2)
    except ValueError:
        return 0.0


def standardize_unit(raw: str) -> str:
    """Maps raw unit strings to a canonical form."""
    cleaned = raw.lower().strip().strip("/").strip()
    return _ALIAS_TO_STANDARD.get(cleaned, cleaned)
