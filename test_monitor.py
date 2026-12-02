import os
import tempfile
import unittest
from telemetry_engine import SensorPulseEngine, TelemetryException


class TestSensorPulseEngine(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_telemetry.db")
        self.engine = SensorPulseEngine(db_path=self.db_path, z_threshold=2.0)

    def tearDown(self):
        self.engine.close()
        self.temp_dir.cleanup()

    def test_sample_local_host_telemetry(self):
        records = self.engine.sample_local_host(samples=2, interval_sec=0.0)
        self.assertGreaterEqual(len(records), 4)
        metrics_seen = {r["metric"] for r in records}
        self.assertIn("cpu_load", metrics_seen)
        self.assertIn("memory_pct", metrics_seen)

    def test_metric_summary_with_latest_and_delta(self):
        self.engine.ingest_reading("UBUNTU-HOST-01", "cpu_load", 1.10, "2026-12-02 19:00:00")
        self.engine.ingest_reading("UBUNTU-HOST-01", "cpu_load", 1.45, "2026-12-02 19:01:00")
        summary = self.engine.get_metric_summary()
        cpu_row = next(item for item in summary if item["metric"] == "cpu_load")
        self.assertEqual(cpu_row["count"], 2)
        self.assertEqual(cpu_row["latest"], 1.45)
        self.assertAlmostEqual(cpu_row["delta"], 0.35, places=2)

    def test_health_status_classification(self):
        self.engine.ingest_reading("UBUNTU-HOST-01", "memory_pct", 92.5, "2026-12-02 19:05:00")
        statuses = self.engine.get_health_status()
        mem_row = next(item for item in statuses if item["metric"] == "memory_pct")
        self.assertEqual(mem_row["status"], "ALERT")

    def test_seed_and_detect_anomalies_global_and_rolling(self):
        count = self.engine.seed_simulated_stream(samples_per_metric=24)
        self.assertEqual(count, 72)

        global_anom = self.engine.detect_anomalies(method="global")
        self.assertGreater(len(global_anom), 0)

        rolling_anom = self.engine.detect_anomalies(method="rolling", window=6)
        self.assertGreater(len(rolling_anom), 0)

    def test_evaluate_detectors_metrics(self):
        eval_rows = self.engine.evaluate_detectors(window=6)
        self.assertEqual(len(eval_rows), 2)
        for row in eval_rows:
            self.assertGreaterEqual(row["precision"], 0.0)
            self.assertLessEqual(row["precision"], 1.0)
            self.assertGreaterEqual(row["recall"], 0.0)
            self.assertLessEqual(row["recall"], 1.0)
            self.assertGreaterEqual(row["f1_score"], 0.0)
            self.assertLessEqual(row["f1_score"], 1.0)

    def test_manual_ingest_and_invalid_metric(self):
        rec = self.engine.ingest_reading("ESP32-TEST-01", "temperature", 27.5, "2026-12-01 10:00:00")
        self.assertEqual(rec["unit"], "C")

        with self.assertRaises(TelemetryException) as ctx:
            self.engine.ingest_reading("ESP32-TEST-01", "pressure", 101.3)
        self.assertEqual(str(ctx.exception), "INVALID_METRIC")

    def test_export_anomalies_csv(self):
        self.engine.seed_simulated_stream(samples_per_metric=24)
        self.engine.detect_anomalies()
        out_csv = self.engine.export_anomalies_csv(output_dir=self.temp_dir.name)
        self.assertTrue(os.path.exists(out_csv))


if __name__ == "__main__":
    unittest.main(verbosity=2)
