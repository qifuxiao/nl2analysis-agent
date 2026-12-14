import json
import os
import sqlite3
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from app.main import app
from app.utils.db_tool import run_sql
from demo.evaluate import CASES, equal_results, evaluate_case


class EvaluationTests(unittest.TestCase):
    def check_reference_queries(self, query):
        cases = json.loads(CASES.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len({case["id"] for case in cases}), 30)
        for case in cases:
            if "sql" in case:
                with self.subTest(case=case["id"]):
                    self.assertTrue(equal_results(query(case["sql"]), case["rows"], case.get("ordered", False)))

    def test_expected_rows_match_the_seed_fixture(self):
        seed = CASES.with_name("init.sql").read_text(encoding="utf-8")
        with sqlite3.connect(":memory:") as conn:
            for statement in seed.split(";"):
                if statement.strip().startswith(("CREATE TABLE", "INSERT INTO")):
                    conn.execute(statement)
            self.check_reference_queries(lambda sql: conn.execute(sql).fetchall())

    @unittest.skipUnless(os.getenv("CHECK_POSTGRES_FIXTURE") == "1", "requires the demo PostgreSQL database")
    def test_expected_rows_match_the_postgres_fixture(self):
        self.check_reference_queries(run_sql)

    def test_scoring_uses_database_rows_and_stream_completion(self):
        events = [{"node": "db_query", "output": {"raw_data": [{"total": 405.5}]}}, {"node": "analysis_end"}]
        body = "".join(f"data: {json.dumps(event)}\n\n" for event in events)
        transport = httpx.MockTransport(lambda request: httpx.Response(200, text=body))
        case = {"id": "case", "question": "已支付金额", "group": "filter", "rows": [[405.5]]}
        with httpx.Client(base_url="http://test/", transport=transport) as client:
            result = evaluate_case(client, case, "demo", None)
        self.assertTrue(result["passed"])
        self.assertTrue(result["query_executed"])
        self.assertTrue(result["analysis_completed"])
        self.assertFalse(equal_results([[1], [1]], [[1]]))
        self.assertFalse(equal_results([[2], [1]], [[1], [2]], ordered=True))

    def test_auth_rejects_missing_token_and_cross_user_session(self):
        token = "A" * 32
        with patch("app.core.auth.settings.API_TOKENS", json.dumps({"alice": token})):
            client = TestClient(app)
            request = {"user_id": "bob", "session_id": "demo", "query": "查询订单数"}
            response = client.post("/nl2analysis/stream", json=request)
            self.assertEqual(response.status_code, 401)
            response = client.post("/nl2analysis/stream", json=request, headers={"Authorization": f"Bearer {token}"})
            self.assertEqual(response.status_code, 403)
