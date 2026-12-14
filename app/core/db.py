'''
Author: qifuxiao 867225266@qq.com
Date: 2026-02-14 02:12:48
FilePath: /alexqi/develop/nl2analysis-agent/app/core/db.py
'''
from sqlalchemy import URL, create_engine
from app.core.config import settings


def build_db_url() -> URL:
    drivers = {
        "postgres": "postgresql+psycopg2",
        "doris": "mysql+pymysql",
        "clickhouse": "clickhouse+http",
    }
    driver = drivers.get(settings.DB_TYPE)
    if driver is None:
        raise ValueError("Unsupported DB_TYPE")
    return URL.create(
        driver,
        username=settings.DB_USER,
        password=settings.DB_PASSWORD,
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        database=settings.DB_NAME,
    )


database_url = build_db_url()
connect_args = {"connect_timeout": 5} if database_url.get_backend_name() == "postgresql" else {}
engine = create_engine(database_url, pool_pre_ping=True, connect_args=connect_args)
