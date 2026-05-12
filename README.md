# ProductScraper

[![MIT License](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/)
[![Scrapy](https://img.shields.io/badge/Scrapy-2.12-green.svg)](https://scrapy.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-blue.svg)](https://www.postgresql.org/)

**ProductScraper** is a production-grade automated price intelligence system that scrapes, normalizes, and tracks product data from the three largest Portuguese supermarkets — **Continente, Pingo Doce, and Auchan**. It runs daily, detects price changes and discounts, and powers downstream consumer applications like **SmartCart** (price comparison and optimized shopping lists).

---

## Features

### Multi-Store Scraping
- Dedicated Scrapy spiders for each store, sharing a common `BaseSpider` with crash-safe progress tracking
- Server-side HTML parsing for Continente and Pingo Doce
- Playwright (headless Chromium) for Auchan's JavaScript-rendered storefront
- Category and subcategory discovery via DOM-walking, handling multiple URL formats (clean paths and Demandware search URLs)
- Pagination support with `?start=N` offset — stops automatically when a page returns no products

### Crash-Safe Daily Progress Tracking
- Progress stored atomically in `data/progress.json` (write-to-temp + `os.replace` — no corruption on crash)
- Per-store `run_date` field: resets progress automatically each day while resuming within the same day after a crash
- Configurable `CATEGORY_LIMIT` per run (default: 15) — controls daily scraping budget
- Auchan's expensive Playwright category discovery is preserved across daily resets via `_preserved_on_reset`

### Database & Price Tracking
- PostgreSQL with SQLAlchemy ORM; schema managed with Alembic
- Products upserted via `ON CONFLICT DO UPDATE` — always reflects latest product state
- Daily price snapshots with `ON CONFLICT DO NOTHING` — one record per product per day, never overwritten
- Discount detection: `has_discount` computed in the pipeline by comparing `price` vs `before_discount_price`
- `ScrapeRun` table tracks status, duration, and item counts for every spider execution
- Stale runs (stuck in `running` for > 4 hours) are automatically marked `interrupted` on dashboard startup

### Category Normalization
- Two-stage normalizer in `scraper/utils/category.py`:
  1. **Exact alias lookup** from `data/category_mapping.json` — handles non-obvious mappings (e.g., `frescos-12 → Produtos Frescos`, `parafarmacia → Beleza e Higiene`)
  2. **Jaccard word-overlap fallback** for unseen slugs — strips Portuguese stop words, trailing numbers, and diacritics; compares token sets against canonical names (threshold: 0.4)
- Handles two-part Auchan slugs (e.g., `vinhos vinho-tinto → Vinhos`), concatenated slugs (`higieneoral → Higiene Oral`), and plural/variant forms (`caes → Cão`)
- Canonical names are protected from re-processing — already normalized values pass through unchanged
- Used in the pipeline on every scrape; can be run as a backfill script against the full database

### Monitoring Dashboard
- Flask web dashboard at `http://localhost:8080`
- Start individual spiders or all at once via UI buttons
- Real-time status badges (Idle / Running / Done / Failed) with 3-second polling
- Progress bars per store based on subcategories scraped
- Summary stats: total products per store, today's snapshots, discounts found today
- Bar chart of recent scrape runs; detailed runs table with duration and item counts
- Spiders launched as subprocesses (avoids Twisted reactor conflict with Flask); logs saved per run to `logs/`

### Data Pipeline
- `CleaningPipeline` (priority 200): normalizes prices, strips whitespace, validates required fields
- `DatabasePipeline` (priority 300): batch upserts (1000 items), category normalization, quantity standardization, brand extraction
- Quantity parsing handles formats like `1.5L`, `500g`, `2x250ml`, `pack of 6`
- Product names cleaned for SmartCart search (brand deduplication, special character removal)

---

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.11+ |
| Scraping | Scrapy 2.12 · Scrapy-Playwright 0.0.40 (Chromium) |
| Database | PostgreSQL 16 · SQLAlchemy 2.0 · Alembic (migrations) |
| Dashboard | Flask 3.1 · Tailwind CSS (CDN) · Chart.js (CDN) |
| Config | Pydantic Settings · python-dotenv |
| Infrastructure | Docker Compose (local) · Hetzner VPS (production) |
| Scheduling | GitHub Actions (daily cron) |

---

## Project Structure

```
ProductScraper/
├── core/
│   ├── config.py           # Pydantic settings (DATABASE_URL, CATEGORY_LIMIT, etc.)
│   ├── database.py         # SQLAlchemy engine + session context manager
│   └── models.py           # ORM models: Store, Product, PriceSnapshot, ScrapeRun
│
├── scraper/
│   ├── spiders/
│   │   ├── base.py         # BaseSpider: progress load/save, daily reset, category limit
│   │   ├── continente.py   # Continente spider (server-side HTML, 3-level nav)
│   │   ├── pingo_doce.py   # Pingo Doce spider (HTML + Demandware search URLs)
│   │   └── auchan.py       # Auchan spider (Playwright for JS rendering)
│   ├── pipelines/
│   │   ├── cleaning.py     # Price normalization, field validation
│   │   └── database.py     # Batch upsert, discount detection, scrape run tracking
│   ├── utils/
│   │   ├── category.py     # Two-stage category normalizer (alias + Jaccard similarity)
│   │   ├── quantity.py     # Quantity parsing and standardization
│   │   ├── name_cleaner.py # Product name normalization for SmartCart
│   │   ├── brands.py       # Brand extraction
│   │   └── price.py        # Price string parsing
│   ├── items.py            # ProductItem definition
│   ├── middlewares.py      # User-agent rotation (ScrapeOps)
│   └── settings.py         # Scrapy settings (pipelines, Playwright, concurrency)
│
├── dashboard/
│   ├── app.py              # Flask app (routes: /, /api/run, /api/status, /api/metrics)
│   ├── runner.py           # Subprocess-based spider launcher with status tracking
│   └── templates/
│       └── index.html      # Dashboard UI (Tailwind + Chart.js)
│
├── data/
│   ├── progress.json       # Per-store scraping progress (atomic writes)
│   ├── category_mapping.json  # Canonical category aliases
│   └── brands.csv          # Brand reference data
│
├── migrations/             # Alembic migration scripts
├── requirements/
│   ├── base.txt            # Shared: SQLAlchemy, Flask, Pydantic, psycopg2
│   └── scraper.txt         # Scrapy, Playwright, itemadapter
├── .env                    # DATABASE_URL, SCRAPEOPS_API_KEY, CATEGORY_LIMIT
├── scrapy.cfg
└── app.py                  # CLI entry point
```

---

## Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/apecorreia/ProductScraper.git
   cd ProductScraper
   ```

2. **Create a virtual environment and install dependencies**
   ```bash
   python -m venv .venv
   source .venv/bin/activate      # Windows: .venv\Scripts\activate
   pip install -r requirements/scraper.txt
   ```

3. **Install Playwright browser**
   ```bash
   playwright install chromium
   ```

4. **Configure environment**
   ```bash
   cp .env.example .env
   # Edit .env:
   DATABASE_URL=postgresql://scraper:password@localhost:5432/productscraper
   SCRAPEOPS_API_KEY=your_key_here
   CATEGORY_LIMIT=15
   ```

5. **Start PostgreSQL and run migrations**
   ```bash
   docker compose up -d postgres
   alembic upgrade head
   ```

---

## Usage

### Run individual spiders
```bash
scrapy crawl continente
scrapy crawl pingo_doce
scrapy crawl auchan
```

### Run all spiders via CLI
```bash
python app.py
```

### Launch the monitoring dashboard
```bash
flask --app dashboard.app run --port 8080
# or
python -m dashboard
```
Open `http://localhost:8080` — start spiders, monitor progress, and view metrics from the UI.

### Normalize categories in the database (backfill)
```bash
python -c "
from core.config import get_settings
from core.database import get_session
from core.models import Product
from scraper.utils.category import CategoryNormalizer

n = CategoryNormalizer()
cfg = get_settings()
with get_session(cfg.database_url) as session:
    for p in session.query(Product).all():
        p.category, p.sub_category = n.normalize(p.category or '', p.sub_category or '')
"
```

---

## Data Model

| Table | Description |
|---|---|
| `stores` | Store registry (continente, pingo doce, auchan) |
| `products` | Master product catalog — upserted on every scrape; unique per `(store_id, external_id)` |
| `price_snapshots` | One price record per product per day — never overwritten; tracks `price`, `before_discount_price`, `has_discount`, `unit_price` |
| `scrape_runs` | Execution log per spider — `status`, `started_at`, `finished_at`, `items_scraped`, `items_skipped` |

---

## Configuration

All settings are controlled via `.env`:

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | — | PostgreSQL connection string |
| `SCRAPEOPS_API_KEY` | — | User-agent rotation (ScrapeOps free tier) |
| `CATEGORY_LIMIT` | `15` | Max categories to scrape per spider run |
| `LOG_LEVEL` | `INFO` | Scrapy log verbosity |

---

## Author

Developed by **António Correia**  
[LinkedIn](https://www.linkedin.com/in/antónio-correia-4013242b7) · antoniocorreia0708@gmail.com
