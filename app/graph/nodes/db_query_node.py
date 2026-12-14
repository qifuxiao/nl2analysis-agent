import asyncio

from sqlalchemy.exc import SQLAlchemyError

from app.core.logger import logger
from app.utils.db_tool import ReadOnlyQueryError, run_sql


async def db_query_node(state):
    try:
        return {"raw_data": await asyncio.to_thread(run_sql, state["sql"])}
    except ReadOnlyQueryError as error:
        return {"error": str(error)}
    except SQLAlchemyError:
        logger.exception("Database query failed")
        return {"error": "数据库查询失败，请检查连接或查询条件。"}
