"""
Entry point — runs all three spiders sequentially.

Usage:
    python app.py
    python app.py --spider continente   # run a single spider
"""

import logging
import os
import sys
import argparse
from datetime import datetime

os.chdir(os.path.dirname(os.path.abspath(__file__)))

from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings
from twisted.internet import defer

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(
            f"logs/run_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.log",
            encoding="utf-8",
        ),
    ],
)

os.makedirs("logs", exist_ok=True)

SPIDERS = ["continente", "pingo_doce", "auchan"]


class SpiderRunner:
    def __init__(self, spiders: list[str]):
        self.spiders = spiders
        self.settings = get_project_settings()
        self.process = CrawlerProcess(self.settings)
        self.stats: dict = {}

    @defer.inlineCallbacks
    def _crawl_all(self):
        for name in self.spiders:
            logging.info(f"Starting spider: {name}")
            try:
                yield self.process.crawl(name)
                logging.info(f"Spider '{name}' finished")
            except Exception as exc:
                logging.error(f"Spider '{name}' failed: {exc}")
        self.process.stop()

    def run(self):
        self._crawl_all()
        self.process.start()


def main():
    parser = argparse.ArgumentParser(description="ProductScraper runner")
    parser.add_argument("--spider", choices=SPIDERS, default=None, help="Run a single spider")
    args = parser.parse_args()

    spiders = [args.spider] if args.spider else SPIDERS
    logging.info(f"Running spiders: {spiders}")
    SpiderRunner(spiders).run()


if __name__ == "__main__":
    main()
