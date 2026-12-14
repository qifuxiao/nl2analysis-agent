import unittest
from unittest.mock import MagicMock, call, patch

from app.utils import db_tool


class ReadQueryTests(unittest.TestCase):
    def test_fenced_query_preserves_semicolon_in_string(self):
        sql = db_tool.extract_pure_sql("```SQL\r\nSELECT 'paid;pending' AS status;\r\n```")
        self.assertEqual(db_tool.validate_read_query(sql), "SELECT 'paid;pending' AS status")

    def test_select_with_cte_and_union(self):
        sql = "WITH orders AS (SELECT 1 AS id) SELECT id FROM orders UNION ALL SELECT 2"
        self.assertEqual(db_tool.validate_read_query(sql), sql)

    def test_trailing_comment_does_not_count_as_an_extra_statement(self):
        self.assertEqual(db_tool.validate_read_query("SELECT 1; -- demo"), "SELECT 1")

    def test_rejected_statements_do_not_open_a_connection(self):
        with patch.object(db_tool, "engine") as engine:
            for sql in (
                "",
                "SELECT 1; SELECT 2",
                "UPDATE demo_orders SET status = 'paid'",
                "SELECT * FROM demo_orders FOR UPDATE",
                "CREATE TABLE example (id int)",
            ):
                with self.subTest(sql=sql), self.assertRaises(db_tool.ReadOnlyQueryError):
                    db_tool.run_sql(sql)
            engine.begin.assert_not_called()

    def test_query_uses_read_only_transaction_timeout_and_row_cap(self):
        with patch.object(db_tool, "engine") as engine:
            engine.dialect.name = "postgresql"
            connection = engine.begin.return_value.__enter__.return_value
            streamed = MagicMock()
            result = streamed.__enter__.return_value
            result.mappings.return_value.fetchmany.return_value = [{"id": 1}]
            connection.exec_driver_sql.side_effect = [None, None, streamed]

            self.assertEqual(db_tool.run_sql("SELECT 1 AS id"), [{"id": 1}])

            self.assertEqual(connection.exec_driver_sql.call_args_list, [
                call("SET TRANSACTION READ ONLY"),
                call(f"SET LOCAL statement_timeout = {db_tool.QUERY_TIMEOUT_MS}"),
                call("SELECT 1 AS id", execution_options={"stream_results": True, "no_parameters": True}),
            ])
            result.mappings.return_value.fetchmany.assert_called_once_with(db_tool.MAX_QUERY_ROWS + 1)
            streamed.__exit__.assert_called_once()

    def test_excess_rows_are_rejected_before_analysis(self):
        with patch.object(db_tool, "engine") as engine:
            engine.dialect.name = "postgresql"
            connection = engine.begin.return_value.__enter__.return_value
            result = connection.exec_driver_sql.return_value.__enter__.return_value
            result.mappings.return_value.fetchmany.return_value = [{"id": 1}] * (db_tool.MAX_QUERY_ROWS + 1)

            with self.assertRaisesRegex(db_tool.ReadOnlyQueryError, "请增加筛选条件或先汇总"):
                db_tool.run_sql("SELECT 1 AS id")
