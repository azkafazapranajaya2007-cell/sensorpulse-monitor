import json
import os
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import api_server


class TestTelemetryAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.TemporaryDirectory()
        try:
            cls.db_path = os.path.join(cls.tmpdir.name, "test_telemetry.db")
            handler_cls = getattr(api_server, "TelemetryAPIHandler", None)
            if handler_cls is not None:
                class BoundHandler(handler_cls):
                    db_path = cls.db_path

                cls.server = ThreadingHTTPServer(("127.0.0.1", 0), BoundHandler)
            else:
                cls.server = api_server.create_server(
                    host="127.0.0.1",
                    port=0,
                    db_path=cls.db_path,
                )

            cls.port = cls.server.server_address[1]
            cls.base_url = f"http://127.0.0.1:{cls.port}"
            cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
            cls.thread.start()
        except Exception:
            cls.tmpdir.cleanup()
            raise

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "server"):
            cls.server.shutdown()
            cls.server.server_close()
        if hasattr(cls, "thread"):
            cls.thread.join(timeout=2)
        if hasattr(cls, "tmpdir"):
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
            with exc:
                try:
                    raw = exc.read().decode("utf-8")
                    body = json.loads(raw) if raw else {}
                except Exception:
                    body = {"error": str(exc)}
                return exc.code, body

    def _request_status(self, method: str, path: str):
        req = Request(f"{self.base_url}{path}", method=method)
        try:
            with urlopen(req, timeout=5) as resp:
                return resp.status, dict(resp.headers)
        except HTTPError as exc:
            with exc:
                exc.read()
                headers = dict(exc.headers) if exc.headers else {}
                return exc.code, headers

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
        status, body = self._post_json(
            "/api/readings",
            {"node_id": "", "metric": "cpu_load", "value": "bad"},
        )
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
        self.assertTrue(
            any(item["metric"] == "temperature" and item["value"] == 35.0 for item in r_body["anomalies"])
        )

    def test_unsupported_method_returns_405(self):
        status, headers = self._request_status("DELETE", "/api/readings")
        self.assertEqual(status, 405)
        self.assertIn("Allow", headers)

    def test_oversized_payload_returns_413(self):
        if not hasattr(api_server, "MAX_BODY_BYTES"):
            self.skipTest("MAX_BODY_BYTES belum diaktifkan di api_server.py")

        huge_note = "x" * (api_server.MAX_BODY_BYTES + 1024)
        status, body = self._post_json(
            "/api/readings",
            {
                "node_id": "NODE-TEST-01",
                "metric": "cpu_load",
                "value": 25.0,
                "unit": "%",
                "note": huge_note,
            },
        )
        self.assertEqual(status, 413)
        self.assertIn("error", body)

    def test_timestamp_validation(self):
        bad_status, bad_body = self._post_json(
            "/api/readings",
            {
                "node_id": "NODE-TEST-01",
                "metric": "cpu_load",
                "value": 30.0,
                "unit": "%",
                "timestamp": "bukan-tanggal",
            },
        )
        self.assertEqual(bad_status, 400)
        self.assertIn("error", bad_body)

        ok_status, ok_body = self._post_json(
            "/api/readings",
            {
                "node_id": "NODE-TEST-01",
                "metric": "cpu_load",
                "value": 30.0,
                "unit": "%",
                "timestamp": "2026-12-04T16:30:00Z",
            },
        )
        self.assertIn(ok_status, (200, 201))
        self.assertIsInstance(ok_body, dict)

    def test_resolve_port_env_and_cli(self):
        if not hasattr(api_server, "resolve_port"):
            self.skipTest("resolve_port belum diaktifkan di api_server.py")

        with patch.dict(os.environ, {"SENSORPULSE_PORT": "9010"}, clear=False):
            self.assertEqual(api_server.resolve_port(None), 9010)
            self.assertEqual(api_server.resolve_port(9090), 9090)


if __name__ == "__main__":
    unittest.main()
