"""
CleaningPipeline — first pipeline in the chain (priority 100).

Responsibilities:
- Normalise string fields (lowercase, strip whitespace)
- Parse all price fields to float
- Standardise unit strings
- Set has_discount flag
- Clean product name for search/matching
"""

import re
from itemadapter import ItemAdapter
from scraper.utils.price import parse_price, standardize_unit
from scraper.utils.name_cleaner import clean_product_name


class CleaningPipeline:
    _STRING_FIELDS = {"store", "category", "sub_category", "name", "brand", "quantity"}
    _PRICE_FIELDS = ("primary_price", "secondary_price", "before_discount_price")
    _UNIT_FIELDS = ("primary_price_unit", "secondary_price_unit")

    def process_item(self, item, spider):  # noqa: ARG002
        adapter = ItemAdapter(item)

        # Normalise strings
        for field in self._STRING_FIELDS:
            val = adapter.get(field)
            if isinstance(val, str):
                adapter[field] = re.sub(r"[\s/€]+", " ", val).strip().lower()

        # Parse prices
        for field in self._PRICE_FIELDS:
            adapter[field] = parse_price(adapter.get(field))

        # Discount flag
        primary = adapter.get("primary_price") or 0.0
        before = adapter.get("before_discount_price") or 0.0
        adapter["has_discount"] = bool(before > primary and before != 0.0)

        # Standardise units
        for field in self._UNIT_FIELDS:
            val = adapter.get(field, "") or ""
            adapter[field] = standardize_unit(val)

        return item
