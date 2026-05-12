"""
ContinenteSpider — scrapes continente.pt.

Navigation is rendered server-side (HTML), so no Playwright needed here.
Playwright is only activated for the Auchan spider.
"""

from urllib.parse import urljoin
import scrapy

from scraper.items import ProductItem
from scraper.spiders.base import BaseSpider


class ContinenteSpider(BaseSpider):
    name = "continente"
    store_key = "continente"
    allowed_domains = ["continente.pt"]
    start_urls = ["https://www.continente.pt"]

    _IGNORED = {
        "col", "col-produtos", "destaques", "campanhas", "col-entregazero",
        "food-lab", "negocios", "gifts-prendas-todas-ocasioes",
        "entregas-sustentaveis", "a-melhor-colheita-de-presentes",
        "escolhas-saudaveis", "cafe-cha-e-chocolate-soluvel", "oportunidades",
        "bilheteira",
    }

    def start_requests(self):
        progress = self.load_progress()
        self.maybe_reset_for_new_day(progress)
        yield scrapy.Request(self.start_urls[0], callback=self.parse_categories)

    # ------------------------------------------------------------------
    # Step 1 — discover categories
    # ------------------------------------------------------------------

    def parse_categories(self, response):
        progress = self.load_progress()
        scraped_cats = set(progress["continente"]["categories_scraped"])
        scraped_subs = progress["continente"].get("subcategories_scraped", {})

        limit = self.get_category_limit()
        cat_map: dict[str, list[dict]] = {}

        for link in response.css("a.dropdown-link::attr(href)").getall():
            full = urljoin("https://www.continente.pt", link)
            parts = full.rstrip("/").split("/")
            if len(parts) != 6:
                continue
            cat = parts[3]
            sub = f"{parts[4]}/{parts[5]}"
            if cat in self._IGNORED or parts[4] in self._IGNORED or parts[5] in self._IGNORED:
                continue
            cat_map.setdefault(cat, [])
            entry = {"sub_category": sub, "link": full}
            if entry not in cat_map[cat]:
                cat_map[cat].append(entry)

        categories_to_scrape: list[tuple[str, str, str]] = []
        cats_seen: set[str] = set()

        for cat, subcats in cat_map.items():
            if cat in scraped_cats:
                continue
            for info in subcats:
                sub = info["sub_category"]
                if sub in scraped_subs.get(cat, []):
                    continue
                if cat not in cats_seen:
                    cats_seen.add(cat)
                if len(cats_seen) > limit:
                    break
                categories_to_scrape.append((cat, sub, info["link"]))
            if len(cats_seen) >= limit:
                break

        self.logger.info(
            f"Continente — {len(categories_to_scrape)} subcategory pages to scrape "
            f"({len(cats_seen)} categories, limit={limit})"
        )

        for cat, sub, url in categories_to_scrape:
            yield response.follow(
                url,
                callback=self.parse_products,
                meta={"category": cat, "sub_category": sub},
            )

    # ------------------------------------------------------------------
    # Step 2 — scrape products + paginate
    # ------------------------------------------------------------------

    def parse_products(self, response):
        cat = response.meta["category"]
        sub = response.meta["sub_category"]

        tiles = response.css("div.product-tile")
        for tile in tiles:
            item = ProductItem()
            item["store"] = "continente"
            item["category"] = cat
            item["sub_category"] = sub
            item["name"] = tile.css("h2.pwc-tile--description::text").get(default="").strip()
            item["brand"] = (
                tile.css("p.pwc-tile--brand::text").get()
                or tile.css("span.pwc-tile--brand--productSet::text").get()
                or "continente"
            )
            item["quantity"] = tile.css("p.pwc-tile--quantity::text").get(default="1")
            item["external_id"] = tile.css("a::attr(href)").get(default=item["name"])

            price = self._extract_primary_price(tile)
            item["primary_price"] = price
            item["primary_price_unit"] = "un"
            item["before_discount_price"] = tile.css(
                "span.strike-through span.value::text"
            ).get(default=price)

            sec_price, sec_unit = self._extract_secondary_price(tile, price)
            item["secondary_price"] = sec_price
            item["secondary_price_unit"] = sec_unit
            item["img_lnk"] = (
                tile.css("img.ct-tile-image::attr(data-src)").get()
                or tile.css("img.ct-tile-image::attr(src)").get()
            )
            yield item

        next_url = response.css(
            "div.search-view-more-products-btn-wrapper::attr(data-url)"
        ).get()

        if next_url:
            yield response.follow(
                next_url,
                callback=self.parse_products,
                meta={"category": cat, "sub_category": sub},
            )
        else:
            progress = self.load_progress()
            self.mark_subcategory_scraped(progress, cat, sub)

            # Check if all subcategories for this category are done
            all_subs_for_cat = self._get_all_subs_for_cat(response, cat)
            scraped_subs = set(progress["continente"]["subcategories_scraped"].get(cat, []))
            if all_subs_for_cat and scraped_subs >= all_subs_for_cat:
                self.mark_category_scraped(progress, cat)
                self.logger.info(f"Category '{cat}' complete")

    def _extract_primary_price(self, tile) -> str | None:
        # New layout: price split across parent + child span — use xpath string() to join
        price = tile.css("span.pwc-tile--price-primary").xpath("string()").get()
        if price:
            return price
        # Old layout fallback
        return tile.css("span.ct-price-formatted::text").get()

    def _extract_secondary_price(self, tile, fallback) -> tuple[str, str]:
        # New layout: "12,29€/kg" in a single div
        raw = tile.css("div.pwc-tile--price-secondary").xpath("string()").get(default="")
        if raw and "/" in raw:
            parts = raw.rsplit("/", 1)
            return parts[0].strip(), parts[1].strip()
        # Old layout fallback
        old_price = tile.css("span.ct-price-value::text").get()
        old_unit = tile.css("div.pwc-tile--price-secondary span.pwc-m-unit::text").get(default="un")
        return (old_price or fallback), old_unit

    def _get_all_subs_for_cat(self, response, cat: str) -> set[str]:
        subs: set[str] = set()
        for link in response.css("a.dropdown-link::attr(href)").getall():
            full = urljoin("https://www.continente.pt", link)
            parts = full.rstrip("/").split("/")
            if len(parts) == 6 and parts[3] == cat:
                subs.add(f"{parts[4]}/{parts[5]}")
        return subs
