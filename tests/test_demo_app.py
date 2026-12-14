import json
import unittest
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.graph.nodes.analysis_prompt_node import MAX_ANALYSIS_ROWS, analysis_prompt_node
from app.main import app


class DemoApiTests(unittest.TestCase):
    def test_health_requires_no_external_service(self):
        response = TestClient(app).get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_rejected_sql_stops_graph_before_analysis(self):
        session = SimpleNamespace(messages=[])
        with (
            patch("app.router.nl2analysis.load_session", return_value=session),
            patch("app.router.nl2analysis.LLMService") as llm_service,
            patch("app.graph.nodes.pre_memory_node.load_session", return_value=session),
            patch("app.graph.nodes.nl2sql_prompt_node.get_schema_index") as schema_index,
            patch("app.graph.nodes.sql_llm_node.get_llm") as get_llm,
            patch("app.utils.db_tool.engine") as engine,
        ):
            schema_index.return_value.retrieve.return_value = ["demo_orders: order_id, status"]
            get_llm.return_value.ainvoke = mock_sql_reply
            response = TestClient(app).post("/nl2analysis/stream", json={
                "query": "按状态统计订单",
                "user_id": "demo",
                "session_id": "test",
            })

        self.assertEqual(response.status_code, 200)
        events = [json.loads(line.removeprefix("data: ")) for line in response.text.splitlines() if line.startswith("data: ")]
        self.assertEqual(events[-1]["node"], "db_query")
        self.assertIn("error", events[-1]["output"])
        engine.begin.assert_not_called()
        llm_service.return_value.astream.assert_not_called()


async def mock_sql_reply(prompt):
    return SimpleNamespace(content="UPDATE demo_orders SET status = 'paid'")


class AnalysisPromptTests(unittest.IsolatedAsyncioTestCase):
    async def test_grouped_values_remain_paired_and_preview_is_labeled(self):
        rows = [{"status": "paid", "total": Decimal("405.50")}]
        rows += [{"status": f"status-{index}", "total": index} for index in range(MAX_ANALYSIS_ROWS)]

        result = await analysis_prompt_node({"raw_data": rows, "query": "按状态汇总订单金额"})

        prompt = result["analysis_prompt"]
        self.assertIn('{"status": "paid", "total": 405.5}', prompt)
        self.assertIn(f"查询返回 {len(rows)} 行，以下展示 {MAX_ANALYSIS_ROWS} 行", prompt)
        self.assertNotIn(f'"status-{MAX_ANALYSIS_ROWS - 1}"', prompt)
