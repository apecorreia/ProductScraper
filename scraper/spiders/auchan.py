"""
AuchanSpider — scrapes auchan.pt.

The main navigation is JavaScript-rendered, so we use scrapy-playwright
for the first request only (category discovery). Product pages are plain
HTML and use regular Scrapy requests.

Flow:
  1. parse_categories (playwright=True) — accept cookies, click burger
     menu, extract all subcategory links
  2. parse_products — paginate through product tiles
"""

from urllib.parse import urlparse
import scrapy
from scrapy_playwright.page import PageMethod

from scraper.items import ProductItem
from scraper.spiders.base import BaseSpider


class AuchanSpider(BaseSpider):
    name = "auchan"
    store_key = "auchan"
    allowed_domains = ["auchan.pt"]
    start_url = "https://www.auchan.pt"

    # categories_dict is expensive (requires Playwright); keep it across daily resets
    _preserved_on_reset = ("categories_dict",)

    _IGNORED = {
        "61eede01fd2bff003f50830b",
        "marcas-auchan",
        "produtos-locais",
        "61eedde9fd2bff003f508159",
        "papelaria-e-livraria",
    }

    custom_settings = {
        # Playwright handler only active for this spider
        "DOWNLOAD_HANDLERS": {
            "http": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
            "https": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
        },
        "CONCURRENT_REQUESTS": 32,
        "CONCURRENT_REQUESTS_PER_DOMAIN": 16,
        "DOWNLOAD_DELAY": 0.5,
        "AUTOTHROTTLE_TARGET_CONCURRENCY": 8.0,
    }

    def start_requests(self):
        progress = self.load_progress()
        progress = self.maybe_reset_for_new_day(progress)
        need_discovery = not progress["auchan"].get("categories_dict")

        if need_discovery:
            # Use Playwright to render JS navigation
            yield scrapy.Request(
                self.start_url,
                callback=self.parse_categories,
                meta={
                    "playwright": True,
                    "playwright_include_page": True,
                    "playwright_page_methods": [
                        # Accept cookies
                        PageMethod(
                            "click",
                            "#onetrust-accept-btn-handler",
                            timeout=8000,
                        ),
                        PageMethod("wait_for_timeout", 800),
                        # Open burger menu
                        PageMethod("click", ".auc-button--burger"),
                        PageMethod(
                            "wait_for_selector",
                            "#sg-navbar-collapse",
                            timeout=10000,
                        ),
                    ],
                    "errback": self.handle_playwright_error,
                },
            )
        else:
            yield from self._schedule_product_requests(progress)

    async def parse_categories(self, response):
        page = response.meta.get("playwright_page")
        try:
            links: list[str] = await page.eval_on_selector_all(
                "[id*='menu-subcategory']",
                "els => els.map(el => el.href).filter(Boolean)",
            )
        finally:
            await page.close()

        categories_dict = self._build_categories_dict(links)
        if not categories_dict:
            self.logger.error("Auchan — failed to extract categories from Playwright page")
            return

        progress = self.load_progress()
        progress["auchan"]["categories_dict"] = categories_dict
        self.save_progress(progress)
        self.logger.info(f"Auchan — discovered {len(categories_dict)} categories")

        for request in self._schedule_product_requests(progress):
            yield request

    def _schedule_product_requests(self, progress: dict):
        categories_dict: dict = progress["auchan"]["categories_dict"]
        scraped = set(progress["auchan"]["categories_scraped"])
        limit = self.get_category_limit()

        to_scrape = [
            cat for cat in categories_dict if cat not in scraped and cat not in self._IGNORED
        ][:limit]

        for cat in to_scrape:
            for info in categories_dict[cat]:
                yield scrapy.Request(
                    url=info["link"],
                    callback=self.parse_products,
                    cb_kwargs={"cat": cat, "sub_cat": info["sub_category"]},
                    errback=self.log_error,
                )

            progress = self.load_progress()
            self.mark_category_scraped(progress, cat)

    # ------------------------------------------------------------------
    # Step 2 — products + pagination
    # ------------------------------------------------------------------

    def parse_products(self, response, cat: str, sub_cat: str):
        tiles = response.css("div.product-tile")
        for tile in tiles:
            item = ProductItem()
            item["store"] = "auchan"
            item["category"] = cat
            item["sub_category"] = sub_cat
            item["name"] = tile.css("a.link::text").get(default="").strip()
            item["external_id"] = tile.css("a.link::attr(href)").get(default=item["name"])

            prices = self._extract_prices(tile)
            item.update(prices)

            item["img_lnk"] = (
                tile.css("picture link::attr(href)").get()
                or tile.css("img.ct-tile-image::attr(data-src)").get()
            )
            yield item

        next_url = response.css(
            "button.auc-js-show-more-next-button::attr(data-url)"
        ).get()
        if next_url:
            yield response.follow(
                next_url,
                callback=self.parse_products,
                cb_kwargs={"cat": cat, "sub_cat": sub_cat},
                dont_filter=True,
            )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _extract_prices(self, tile) -> dict:
        primary = (
            tile.css("span.sales span.value::attr(content)").get()
            or tile.css("span.list span.value::attr(content)").get()
            or "0.0"
        )
        before = tile.css("span.list span.strike-through::attr(content)").get()

        sec_text = tile.css("span.auc-measures--price-per-unit::text").get()
        sec_price, sec_unit = "0.0", "un"
        if sec_text:
            parts = sec_text.split()
            if len(parts) >= 2:
                sec_price, sec_unit = parts[0], parts[1]

        return {
            "primary_price": primary.replace("€", "").strip(),
            "before_discount_price": (before or primary).replace("€", "").strip(),
            "primary_price_unit": "un",
            "secondary_price": sec_price,
            "secondary_price_unit": sec_unit,
        }

    def _build_categories_dict(self, links: list[str]) -> dict:
        categories: dict[str, list] = {}
        for link in links:
            if "auchan.pt" not in link:
                continue
            parsed = urlparse(link)
            parts = parsed.path.strip("/").split("/")
            if len(parts) < 2:
                continue
            cat = parts[1].lower()
            sub = parts[2].lower() if len(parts) > 2 else None
            if cat in self._IGNORED:
                continue
            categories.setdefault(cat, [])
            entry = {"sub_category": sub, "link": link}
            if entry not in categories[cat]:
                categories[cat].append(entry)
        return categories

    def handle_playwright_error(self, failure):
        self.logger.error(f"Playwright error: {failure.value}")

    def log_error(self, failure):
        self.logger.error(f"Request failed: {failure.request.url} — {failure.value}")
