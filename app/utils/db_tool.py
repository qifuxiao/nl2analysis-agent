import math
import re

from sqlglot import ErrorLevel, exp, parse
from sqlglot.errors import SqlglotError

from app.core.db import engine

MAX_SQL_CHARS = 16_000
MAX_QUERY_ROWS = 500
QUERY_TIMEOUT_MS = 5_000
FENCED_SQL = re.compile(r"```(?:sql|postgresql|postgres)?[ \t]*\r?\n(.*?)\r?\n```", re.I | re.S)


class ReadOnlyQueryError(ValueError):
    """The SQL cannot be executed by the read-only analysis path."""


def extract_pure_sql(text: str) -> str:
    sql = text.strip()
    fenced = FENCED_SQL.fullmatch(sql)
    return fenced.group(1).strip() if fenced else sql


def validate_read_query(sql: str) -> str:
    if not sql or len(sql) > MAX_SQL_CHARS:
        raise ReadOnlyQueryError("查询为空或超出允许长度。")

    try:
        statements = [
            statement for statement in parse(sql, read="postgres", error_level=ErrorLevel.RAISE)
            if statement is not None and not isinstance(statement, exp.Semicolon)
        ]
        if len(statements) != 1 or not isinstance(statements[0], (exp.Select, exp.SetOperation)):
            raise ReadOnlyQueryError("仅支持单条只读 SELECT 查询。")

        query = statements[0]
        forbidden = (exp.DML, exp.DDL, exp.Command, exp.Into, exp.Lock)
        if any(isinstance(node, forbidden) for node in query.walk()):
            raise ReadOnlyQueryError("查询中包含不允许的语句。")
        return query.sql(dialect="postgres", comments=False, unsupported_level=ErrorLevel.RAISE)
    except (SqlglotError, RecursionError) as error:
        raise ReadOnlyQueryError("无法解析该 PostgreSQL 查询。") from error


def run_sql(sql: str) -> list[dict]:
    query = validate_read_query(sql)
    if engine.dialect.name != "postgresql":
        raise ReadOnlyQueryError("当前查询执行仅支持 PostgreSQL。")

    with engine.begin() as connection:
        connection.exec_driver_sql("SET TRANSACTION READ ONLY")
        connection.exec_driver_sql(f"SET LOCAL statement_timeout = {QUERY_TIMEOUT_MS}")
        with connection.exec_driver_sql(
            query, execution_options={"stream_results": True, "no_parameters": True}
        ) as result:
            rows = result.mappings().fetchmany(MAX_QUERY_ROWS + 1)
            if len(rows) > MAX_QUERY_ROWS:
                raise ReadOnlyQueryError(f"查询结果超过 {MAX_QUERY_ROWS} 行，请增加筛选条件或先汇总。")
            return [dict(row) for row in rows]


def clean_nans(obj):
    """Convert non-finite floats to values suitable for JSON."""
    if isinstance(obj, float) and not math.isfinite(obj):
        return None
    if isinstance(obj, dict):
        return {key: clean_nans(value) for key, value in obj.items()}
    if isinstance(obj, list):
        return [clean_nans(value) for value in obj]
    return obj


if __name__ == "__main__":
    print(run_sql("SELECT 1 AS test"))
