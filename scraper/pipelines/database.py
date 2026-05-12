"""
DatabasePipeline — second pipeline in the chain (priority 300).

Responsibilities:
- Upsert products into PostgreSQL (insert or update on conflict)
- Insert daily price snapshot (one per product per day)
- Process quantity for all stores, extract from name for Auchan
- Normalise categories using CategoryNormalizer
- Clean product name for SmartCart
- Register scrape_run stats on spider close
"""

from datetime import date, datetime
from itemadapter import ItemAdapter
from sqlalchemy.dialects.postgresql import insert as pg_insert

from core.database import get_session, init_db
from core.models import Store, Product, PriceSnapshot, ScrapeRun
from scraper.utils.quantity import standardize_quantity, extract_quantity_from_name
from scraper.utils.name_cleaner import clean_product_name
from scraper.utils.category import CategoryNormalizer
from scraper.utils.brands import get_brand_extractor


class DatabasePipeline:
    BATCH_SIZE = 1000

    def __init__(self, database_url: str):
        self.database_url = database_url
        self.normalizer = CategoryNormalizer()
        self._batch: list = []
        self._store_cache: dict[str, int] = {}
        self._run_ids: dict[str, int] = {}
        self._skipped = 0
        self._processed = 0

    @classmethod
    def from_crawler(cls, crawler):
        return cls(database_url=crawler.settings.get("DATABASE_URL"))

    def open_spider(self, spider):
        init_db(self.database_url)
        with get_session(self.database_url) as session:
            self._seed_stores(session)
            self._run_ids[spider.name] = self._open_run(session, spider.name)

    def close_spider(self, spider):
        if self._batch:
            self._flush(spider)

        with get_session(self.database_url) as session:
            run = session.get(ScrapeRun, self._run_ids.get(spider.name))
            if run:
                run.status = "completed"
                run.finished_at = datetime.utcnow()
                run.items_scraped = self._processed
                run.items_skipped = self._skipped

    def process_item(self, item, spider):
        adapter = ItemAdapter(item)

        primary = adapter.get("primary_price") or 0.0
        if primary == 0.0:
            self._skipped += 1
            return item

        self._batch.append(dict(adapter))
        self._processed += 1
        if len(self._batch) >= self.BATCH_SIZE:
            self._flush(spider)

        return item

    # ------------------------------------------------------------------
    def _flush(self, spider):
        try:
            with get_session(self.database_url) as session:
                for raw in self._batch:
                    self._upsert_item(session, raw)
            spider.logger.info(f"Flushed {len(self._batch)} items to DB")
        except Exception as exc:
            spider.logger.error(f"Batch flush failed: {exc}")
        finally:
            self._batch.clear()

    def _upsert_item(self, session, raw: dict) -> None:
        store_id = self._store_cache.get(raw["store"].lower())
        if store_id is None:
            return

        # For Auchan, quantity and brand are embedded in the product name
        quantity_raw = raw.get("quantity")
        brand = raw.get("brand")
        if raw["store"].lower() == "auchan":
            if not quantity_raw:
                quantity_raw = extract_quantity_from_name(raw.get("name", ""))
            if not brand:
                brand = get_brand_extractor().extract(raw.get("name", "")) or "Auchan"

        qty = standardize_quantity(quantity_raw, raw.get("secondary_price_unit"))

        # Category normalisation
        cat, sub_cat = self.normalizer.normalize(
            raw.get("category", ""), raw.get("sub_category", "")
        )

        # Cleaned name for SmartCart
        cleaned_name = clean_product_name(raw.get("name", ""), raw.get("brand"))

        external_id = raw.get("external_id") or raw.get("name", "")[:255]

        stmt = (
            pg_insert(Product)
            .values(
                store_id=store_id,
                external_id=external_id,
                raw_name=raw.get("name", ""),
                name=cleaned_name,
                brand=brand,
                category=cat,
                sub_category=sub_cat,
                image_url=raw.get("img_lnk"),
                quantity_raw=quantity_raw,
                quantity_value=qty["quantity_value"],
                quantity_unit=qty["quantity_unit"],
                quantity_items=qty["quantity_items"],
                quantity_total=qty["quantity_total"],
            )
            .on_conflict_do_update(
                constraint="uq_store_product",
                set_={
                    "raw_name": raw.get("name", ""),
                    "name": cleaned_name,
                    "brand": brand,
                    "category": cat,
                    "sub_category": sub_cat,
                    "image_url": raw.get("img_lnk"),
                    "quantity_raw": quantity_raw,
                    "quantity_value": qty["quantity_value"],
                    "quantity_unit": qty["quantity_unit"],
                    "quantity_items": qty["quantity_items"],
                    "quantity_total": qty["quantity_total"],
                },
            )
            .returning(Product.id)
        )
        result = session.execute(stmt)
        product_id = result.scalar_one()

        primary_price = raw.get("primary_price", 0.0)
        before_discount = raw.get("before_discount_price")
        has_discount = bool(before_discount and before_discount != primary_price)

        # Daily price snapshot — insert only; skip if already exists for today
        snapshot_stmt = (
            pg_insert(PriceSnapshot)
            .values(
                product_id=product_id,
                scraped_date=date.today(),
                price=primary_price,
                before_discount_price=before_discount if has_discount else None,
                has_discount=has_discount,
                unit_price=raw.get("secondary_price"),
                unit_price_unit=raw.get("secondary_price_unit"),
            )
            .on_conflict_do_nothing(constraint="uq_product_daily_price")
        )
        session.execute(snapshot_stmt)

    def _seed_stores(self, session) -> None:
        stores = [
            Store(name="continente",  base_url="https://www.continente.pt"),
            Store(name="pingo doce",  base_url="https://www.pingodoce.pt"),
            Store(name="auchan",      base_url="https://www.auchan.pt"),
        ]
        for store in stores:
            existing = session.query(Store).filter_by(name=store.name).first()
            if not existing:
                session.add(store)
        session.flush()
        for store in session.query(Store).all():
            self._store_cache[store.name] = store.id

    def _open_run(self, session, spider_name: str) -> int:
        store_name = spider_name.replace("_spider", "").replace("_", " ")
        store = session.query(Store).filter_by(name=store_name).first()
        run = ScrapeRun(
            store_id=store.id if store else 1,
            status="running",
            started_at=datetime.utcnow(),
        )
        session.add(run)
        session.flush()
        return run.id
