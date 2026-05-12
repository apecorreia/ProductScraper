import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.config import get_settings

_cfg = get_settings()

BOT_NAME = "productscraper"
SPIDER_MODULES = ["scraper.spiders"]
NEWSPIDER_MODULE = "scraper.spiders"

ROBOTSTXT_OBEY = False
COOKIES_ENABLED = False
REDIRECT_ENABLED = True

DOWNLOAD_DELAY = 0.25
DOWNLOAD_TIMEOUT = 20
CONCURRENT_REQUESTS = 64
CONCURRENT_REQUESTS_PER_DOMAIN = 32
RANDOMIZE_DOWNLOAD_DELAY = True

AUTOTHROTTLE_ENABLED = True
AUTOTHROTTLE_START_DELAY = 0.25
AUTOTHROTTLE_MAX_DELAY = 2.0
AUTOTHROTTLE_TARGET_CONCURRENCY = 16.0

RETRY_ENABLED = True
RETRY_TIMES = 3
RETRY_HTTP_CODES = [500, 502, 503, 504, 408, 429]

HTTPCACHE_ENABLED = True
HTTPCACHE_EXPIRATION_SECS = 43200  # 12h
HTTPCACHE_DIR = ".httpcache"
HTTPCACHE_IGNORE_HTTP_CODES = [500, 502, 503, 504, 408, 429]
HTTPCACHE_STORAGE = "scrapy.extensions.httpcache.FilesystemCacheStorage"

MEMUSAGE_ENABLED = True
MEMUSAGE_LIMIT_MB = 2048
MEMUSAGE_WARNING_MB = 1536

DOWNLOADER_MIDDLEWARES = {
    "scraper.middlewares.ScrapeOpsFakeUserAgentMiddleware": 400,
}

ITEM_PIPELINES = {
    "scraper.pipelines.cleaning.CleaningPipeline": 100,
    "scraper.pipelines.database.DatabasePipeline": 300,
}

# AsyncIO reactor — required by scrapy-playwright (used only in AuchanSpider)
TWISTED_REACTOR = "twisted.internet.asyncioreactor.AsyncioSelectorReactor"

# Playwright config — handler is NOT set globally; AuchanSpider sets it via custom_settings
PLAYWRIGHT_BROWSER_TYPE = "chromium"
PLAYWRIGHT_LAUNCH_OPTIONS = {
    "headless": True,
    "args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
}
PLAYWRIGHT_DEFAULT_NAVIGATION_TIMEOUT = 30000

FEED_EXPORT_ENCODING = "utf-8"
REQUEST_FINGERPRINTER_IMPLEMENTATION = "2.7"

# Loaded from .env via Pydantic
CATEGORY_LIMIT = _cfg.category_limit
SCRAPEOPS_API_KEY = _cfg.scrapeops_api_key
DATABASE_URL = _cfg.database_url

LOG_LEVEL = _cfg.log_level
LOG_FILE = "logs/scrapy.log"
LOG_FILE_APPEND = False

AUCHAN_CATEGORIES_TO_SKIP = {
    "61eede01fd2bff003f50830b",
    "marcas-auchan",
    "produtos-locais",
    "61eedde9fd2bff003f508159",
    "papelaria-e-livraria",
}
