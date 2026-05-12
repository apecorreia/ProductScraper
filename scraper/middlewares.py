import random
import requests
from scrapy import signals
from scrapy.exceptions import NotConfigured


FALLBACK_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
]


class ScrapeOpsFakeUserAgentMiddleware:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.agents: list[str] = self._fetch_agents()

    @classmethod
    def from_crawler(cls, crawler):
        api_key = crawler.settings.get("SCRAPEOPS_API_KEY", "")
        if not api_key:
            raise NotConfigured("SCRAPEOPS_API_KEY not set — using fallback user-agents")
        obj = cls(api_key)
        crawler.signals.connect(obj._on_spider_opened, signal=signals.spider_opened)
        return obj

    def _fetch_agents(self) -> list[str]:
        try:
            resp = requests.get(
                "https://headers.scrapeops.io/v1/user-agents",
                params={"api_key": self.api_key, "num_results": 50},
                timeout=10,
            )
            resp.raise_for_status()
            return resp.json().get("result", []) or FALLBACK_AGENTS
        except Exception:
            return FALLBACK_AGENTS

    def _on_spider_opened(self, spider):
        spider.logger.info(f"ScrapeOps middleware — {len(self.agents)} user-agents loaded")

    def process_request(self, request, spider):  # noqa: ARG002
        request.headers["User-Agent"] = random.choice(self.agents)
