import json
import os
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import api_server


class TestTelemetryAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.TemporaryDirectory()
        cls.db_path = os.path.join(cls.tmpdir.name, "test_telemetry.db")

        class BoundHandler(api_server.TelemetryAPIHandler):
            db_path = cls.db_path

        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), BoundHandler)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmpdir.cleanup()

    def _get_json(self, path: str):
        with urlopen(f"{self.base_url}{path}", timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def _post_json(self, path: str, payload):
        data = json.dumps(payload).encode("utf-8")
        req = Request(
            f"{self.base_url}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_health_endpoint(self):
        status, body = self._get_json("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["service"], "sensorpulse-monitor-api")

    def test_post_reading_and_summary(self):
        status, created = self._post_json(
            "/api/readings",
            {
                "node_id": "UBUNTU-HOST-01",
                "metric": "memory_pct",
                "value": 92.5,
                "unit": "%",
            },
        )
        self.assertEqual(status, 201)
        self.assertEqual(created["metric"], "memory_pct")

        s_code, summary = self._get_json("/api/summary")
        self.assertEqual(s_code, 200)
        mem = next(m for m in summary["metrics"] if m["metric"] == "memory_pct")
        self.assertEqual(mem["latest"], 92.5)
        self.assertEqual(mem["status"], "ALERT")

    def test_post_invalid_payload_returns_400(self):
        status, body = self._post_json("/api/readings", {"node_id": "", "metric": "cpu_load", "value": "bad"})
        self.assertEqual(status, 400)
        self.assertIn("error", body)

    def test_anomalies_global_and_rolling(self):
        values = [10.0, 10.2, 9.8, 10.1, 10.0, 9.9, 10.1, 35.0]
        for v in values:
            code, _ = self._post_json(
                "/api/readings",
                {"node_id": "NODE-TEST-01", "metric": "temperature", "value": v, "unit": "C"},
            )
            self.assertEqual(code, 201)

        g_code, g_body = self._get_json("/api/anomalies?detector=global&threshold=2.0")
        self.assertEqual(g_code, 200)
        self.assertGreaterEqual(g_body["count"], 1)

        r_code, r_body = self._get_json("/api/anomalies?detector=rolling&window=6&threshold=2.0")
        self.assertEqual(r_code, 200)
        self.assertTrue(any(item["metric"] == "temperature" and item["value"] == 35.0 for item in r_body["anomalies"]))


if __name__ == "__main__":
    unittest.main()
