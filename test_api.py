import json
import unittest
from pathlib import Path

import httpx

from main import app


class ApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        )
        self.fixture = json.loads(Path(__file__).with_name("examples.json").read_text())

    async def asyncTearDown(self):
        await self.client.aclose()

    async def test_health(self):
        response = await self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    async def test_evaluate_contract(self):
        response = await self.client.post("/v1/evaluate", json=self.fixture["cases"][0])
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["passed"])
        self.assertNotIn("response", response.json())

    async def test_batch_fixture_regression(self):
        response = await self.client.post("/v1/evaluate/batch", json=self.fixture)
        self.assertEqual(response.status_code, 200)
        summary = response.json()["summary"]
        self.assertEqual(summary["total"], 4)
        self.assertEqual(summary["passed"], 2)
        self.assertEqual(summary["latency_p95_ms"], 1180)
        self.assertEqual(summary["cost_samples"], 2)
        self.assertAlmostEqual(summary["known_total_cost_usd"], 0.00045)

    async def test_invalid_request_returns_422(self):
        response = await self.client.post("/v1/evaluate", json={"case_id": "incompleto"})
        self.assertEqual(response.status_code, 422)

    async def test_unknown_fields_are_rejected(self):
        payload = {**self.fixture["cases"][0], "unrecognized": "field"}
        response = await self.client.post("/v1/evaluate", json=payload)
        self.assertEqual(response.status_code, 422)

    async def test_duplicate_case_ids_return_422(self):
        payload = {"cases": [self.fixture["cases"][0]] * 2}
        response = await self.client.post("/v1/evaluate/batch", json=payload)
        self.assertEqual(response.status_code, 422)

    async def test_openapi_exposes_both_post_routes(self):
        paths = (await self.client.get("/openapi.json")).json()["paths"]
        self.assertIn("post", paths["/v1/evaluate"])
        self.assertIn("post", paths["/v1/evaluate/batch"])


if __name__ == "__main__":
    unittest.main()
