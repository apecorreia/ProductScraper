from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    database_url: str = "postgresql://scraper:scraper@localhost:5432/productscraper"
    scrapeops_api_key: str = ""
    category_limit: int = 15
    log_level: str = "INFO"
    data_dir: str = "data"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
