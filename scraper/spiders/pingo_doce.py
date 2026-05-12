"""
PingoDoceSpider — scrapes pingodoce.pt.

Server-side HTML, no Playwright needed.
Pagination uses ?start=N query parameter (12 items per page).
"""

from urllib.parse import urljoin, urlparse, urlencode, parse_qs
import scrapy

from scraper.items import ProductItem
from scraper.spiders.base import BaseSpider


class PingoDoceSpider(BaseSpider):
    name = "pingo_doce"
    store_key = "pingo_doce"
    allowed_domains = ["pingodoce.pt"]
    start_urls = ["https://www.pingodoce.pt/home/produtos"]

    _IGNORED = {"promocoes", "as-nossas-marcas"}
    _PAGE_SIZE = 12

    def start_requests(self):
        progress = self.load_progress()
        self.maybe_reset_for_new_day(progress)
        yield scrapy.Request(self.start_urls[0], callback=self.parse_categories)

    # ------------------------------------------------------------------
    # Step 1 — discover categories
    # ------------------------------------------------------------------

    def parse_categories(self, response):
        progress = self.load_progress()
        scraped_cats = set(progress[self.store_key]["categories_scraped"])
        scraped_subs = progress[self.store_key].get("subcategories_scraped", {})
        limit = self.get_category_limit()

        cat_map: dict[str, list[dict]] = {}

        # Walk the top-level nav items. Each <li.nav-item> is one category.
        # Sub-categories are <a.sub-category-container> inside it.
        # Two URL formats exist: /home/produtos/cat/sub (few categories) and
        # Demandware search URLs (?cgid=ec_{name}_{catnum}_{subnum}) for most.
        for nav_item in response.css("ul.nav.navbar-nav > li.nav-item"):
            cat_a = nav_item.css("div.category-container > a.menu-item-event-click")
            if not cat_a:
                cat_a = nav_item.css("a.menu-item-event-click")
            if not cat_a:
                continue

            cat_href = cat_a.attrib.get("href", "")
            cat_id = cat_a.attrib.get("id", "")

            if "/home/produtos/" in cat_href:
                cat = cat_href.rstrip("/").split("/")[-1]
            else:
                # ID format: ec_{catname}_{catnum} → slug between "ec" and trailing number
                id_parts = cat_id.split("_")
                cat = "_".join(id_parts[1:-1]) if len(id_parts) >= 3 else cat_id

            if cat in self._IGNORED or cat in scraped_cats:
                continue

            subcats_done = set(scraped_subs.get(cat, []))

            for sub_a in nav_item.css("a.sub-category-container"):
                sub_href = sub_a.attrib.get("href", "")
                sub_id = sub_a.attrib.get("id", "")

                if "/home/produtos/" in sub_href:
                    sub = sub_href.rstrip("/").split("/")[-1]
                else:
                    # ID format: ec_{subname}_{catnum}_{subnum}
                    id_parts = sub_id.split("_")
                    sub = "_".join(id_parts[1:-2]) if len(id_parts) >= 4 else sub_id

                if sub in subcats_done:
                    continue

                full_url = urljoin(response.url, sub_href)
                cat_map.setdefault(cat, [])
                entry = {"sub_category": sub, "link": full_url}
                if entry not in cat_map[cat]:
                    cat_map[cat].append(entry)

        categories_to_scrape: list[tuple[str, str, str]] = []
        cats_seen: set[str] = set()

        for cat, subcats in cat_map.items():
            for info in subcats:
                if cat not in cats_seen:
                    cats_seen.add(cat)
                if len(cats_seen) > limit:
                    break
                categories_to_scrape.append((cat, info["sub_category"], info["link"]))
            if len(cats_seen) >= limit:
                break

        self.logger.info(
            f"Pingo Doce — {len(categories_to_scrape)} subcategory pages to scrape "
            f"({len(cats_seen)} categories, limit={limit})"
        )

        for cat, sub, url in categories_to_scrape:
            yield scrapy.Request(
                url=url,
                callback=self.parse_products,
                meta={"category": cat, "sub_category": sub, "start": 0},
            )

    # ------------------------------------------------------------------
    # Step 2 — scrape products + paginate
    # ------------------------------------------------------------------

    def parse_products(self, response):
        cat = response.meta["category"]
        sub = response.meta["sub_category"]
        start: int = response.meta.get("start", 0)

        tiles = response.css("div.product-tile-pd")
        for tile in tiles:
            item = ProductItem()
            item["store"] = "pingo doce"
            item["category"] = cat
            item["sub_category"] = sub
            item["name"] = tile.css("div.product-name-link a::text").get(default="").strip()
            item["brand"] = tile.css("div.product-brand-name::text").get(default="").strip()
            item["external_id"] = (
                tile.css("div.product-name-link a::attr(href)").get(default=item["name"])
            )

            qty_text = tile.css("div.product-unit::text").get(default="").strip()
            if "|" in qty_text:
                qty_part, sec_price_part = qty_text.split("|", 1)
            else:
                qty_part, sec_price_part = qty_text, ""

            item["quantity"] = qty_part.strip() or None

            primary_price = tile.css("span.sales .value::attr(content)").get()
            if not primary_price:
                primary_price = tile.css("span.sales::text").get(default="0").strip()
            item["primary_price"] = primary_price
            item["primary_price_unit"] = "un"

            item["before_discount_price"] = tile.css(
                "div.product-price .strike-through .value::attr(content)"
            ).get(default=primary_price)

            item["secondary_price"] = sec_price_part.strip() or primary_price
            item["secondary_price_unit"] = "un"
            item["img_lnk"] = tile.css("img.product-tile-component-image::attr(src)").get()
            yield item

        if tiles:
            next_start = start + self._PAGE_SIZE
            parsed = urlparse(response.url)
            query = parse_qs(parsed.query)
            query["start"] = [str(next_start)]
            next_url = parsed._replace(query=urlencode(query, doseq=True)).geturl()
            yield scrapy.Request(
                url=next_url,
                callback=self.parse_products,
                meta={"category": cat, "sub_category": sub, "start": next_start},
            )
        else:
            progress = self.load_progress()
            self.mark_subcategory_scraped(progress, cat, sub)
            self.logger.info(f"Pingo Doce — finished {cat}/{sub}")
