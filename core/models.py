from datetime import datetime, date
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, Date, DateTime,
    ForeignKey, UniqueConstraint, Text, func,
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class Store(Base):
    __tablename__ = "stores"

    id = Column(Integer, primary_key=True)
    name = Column(String(50), unique=True, nullable=False)
    base_url = Column(String(255), nullable=False)

    products = relationship("Product", back_populates="store")
    scrape_runs = relationship("ScrapeRun", back_populates="store")


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (UniqueConstraint("store_id", "external_id", name="uq_store_product"),)

    id = Column(Integer, primary_key=True)
    store_id = Column(Integer, ForeignKey("stores.id"), nullable=False)
    external_id = Column(String(255), nullable=False)

    raw_name = Column(String(512), nullable=False)
    name = Column(String(512))
    brand = Column(String(128))
    category = Column(String(128))
    sub_category = Column(String(128))
    image_url = Column(Text)

    quantity_raw = Column(String(64))
    quantity_value = Column(Float)
    quantity_unit = Column(String(16))
    quantity_items = Column(Integer)
    quantity_total = Column(Float)

    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    store = relationship("Store", back_populates="products")
    price_snapshots = relationship("PriceSnapshot", back_populates="product")


class PriceSnapshot(Base):
    __tablename__ = "price_snapshots"
    __table_args__ = (UniqueConstraint("product_id", "scraped_date", name="uq_product_daily_price"),)

    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    scraped_date = Column(Date, nullable=False, default=date.today)

    price = Column(Float, nullable=False)
    before_discount_price = Column(Float)
    has_discount = Column(Boolean, default=False)
    unit_price = Column(Float)
    unit_price_unit = Column(String(32))

    product = relationship("Product", back_populates="price_snapshots")


class ScrapeRun(Base):
    __tablename__ = "scrape_runs"

    id = Column(Integer, primary_key=True)
    store_id = Column(Integer, ForeignKey("stores.id"), nullable=False)
    status = Column(String(20), nullable=False, default="running")
    started_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    finished_at = Column(DateTime)
    items_scraped = Column(Integer, default=0)
    items_skipped = Column(Integer, default=0)
    error_message = Column(Text)

    store = relationship("Store", back_populates="scrape_runs")
