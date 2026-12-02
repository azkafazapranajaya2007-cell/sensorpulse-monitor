import csv
import math
import os
import random
import socket
import time
from datetime import datetime, timedelta
from db import DEFAULT_DB_PATH, get_connection, init_db
from host_metrics import collect_host_snapshot

REPORT_DIR = "reports"
VALID_METRICS = {
    "temperature": "C",
    "humidity": "%",
    "power_w": "W",
    "cpu_load": "load",
    "memory_pct": "%",
    "cpu_temp_c": "C"
}


class TelemetryException(Exception):
    """Custom exception for telemetry and anomaly detection operations."""
    pass


class SensorPulseEngine:
    def __init__(self, db_path: str = DEFAULT_DB_PATH, z_threshold: float = 2.0):
        self.db_path = db_path
        self.z_threshold = float(z_threshold)
        self.conn = get_connection(self.db_path)
        init_db(self.conn)

    def close(self) -> None:
        if self.conn:
            self.conn.close()

    def ingest_reading(
        self,
        node_id: str,
        metric: str,
        value: float,
        timestamp: str = ""
    ) -> dict:
        n_id = node_id.strip()
        m_key = metric.strip().lower()

        if not n_id:
            raise TelemetryException("EMPTY_NODE_ID")
        if m_key not in VALID_METRICS:
            raise TelemetryException("INVALID_METRIC")
        if not math.isfinite(value):
            raise TelemetryException("INVALID_VALUE")

        ts = timestamp.strip() if timestamp.strip() else datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        unit = VALID_METRICS[m_key]
        val = float(value)

        cur = self.conn.cursor()
        cur.execute(
            """
            INSERT INTO sensor_readings (timestamp, node_id, metric, value, unit)
            VALUES (?, ?, ?, ?, ?)
            """,
            (ts, n_id, m_key, val, unit)
        )
        self.conn.commit()

        return {
            "id": cur.lastrowid,
            "timestamp": ts,
            "node_id": n_id,
            "metric": m_key,
            "value": val,
            "unit": unit
        }

    def sample_local_host(self, samples: int = 5, interval_sec: float = 0.5) -> list:
        """Capture live telemetry readings directly from the local Ubuntu machine."""
        if samples < 1 or samples > 60:
            raise TelemetryException("INVALID_SAMPLE_COUNT")

        host_node = f"UBUNTU-{socket.gethostname().upper()}"
        recorded = []

        for idx in range(samples):
            snap = collect_host_snapshot()
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            for metric_name, val in snap.items():
                rec = self.ingest_reading(
                    node_id=host_node,
                    metric=metric_name,
                    value=val,
                    timestamp=ts
                )
                recorded.append(rec)
            if idx < samples - 1 and interval_sec > 0:
                time.sleep(interval_sec)

        return recorded

    def seed_simulated_stream(self, samples_per_metric: int = 24) -> int:
        if samples_per_metric < 5:
            raise TelemetryException("INSUFFICIENT_SAMPLES")

        rng = random.Random(42)
        base_time = datetime(2026, 12, 1, 9, 0, 0)
        inserted = 0

        profiles = {
            "temperature": ("ESP32-RACK-01", 26.0, 1.2, [(18, 34.5), (22, 36.2)]),
            "humidity": ("ESP32-RACK-01", 52.0, 3.0, [(15, 72.0)]),
            "power_w": ("ESP8266-PWR-02", 145.0, 8.5, [(20, 215.0), (23, 230.0)])
        }

        for metric, (node_id, mean_val, std_val, spikes) in profiles.items():
            spike_map = dict(spikes)
            for idx in range(samples_per_metric):
                ts = (base_time + timedelta(minutes=idx * 5)).strftime("%Y-%m-%d %H:%M:%S")
                if idx in spike_map:
                    val = spike_map[idx]
                else:
                    val = round(rng.gauss(mean_val, std_val), 2)
                self.ingest_reading(node_id=node_id, metric=metric, value=val, timestamp=ts)
                inserted += 1

        return inserted

    def get_recent_readings(self, limit: int = 20) -> list:
        cur = self.conn.cursor()
        cur.execute(
            """
            SELECT id, timestamp, node_id, metric, value, unit
            FROM sensor_readings
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,)
        )
        return [dict(row) for row in cur.fetchall()]

    def get_metric_summary(self) -> list:
        """Return count, min, mean, max, latest, and delta per metric stored in SQLite."""
        cur = self.conn.cursor()
        cur.execute(
            """
            SELECT metric, unit, value
            FROM sensor_readings
            ORDER BY id ASC
            """
        )
        rows = [dict(r) for r in cur.fetchall()]
        if not rows:
            raise TelemetryException("NO_READINGS")

        grouped = {}
        for r in rows:
            key = (r["metric"], r["unit"])
            grouped.setdefault(key, []).append(r["value"])

        summary = []
        for (metric_name, unit), vals in sorted(grouped.items()):
            latest_val = vals[-1]
            delta_val = (vals[-1] - vals[-2]) if len(vals) >= 2 else 0.0
            summary.append({
                "metric": metric_name,
                "unit": unit,
                "count": len(vals),
                "min": round(min(vals), 2),
                "mean": round(sum(vals) / len(vals), 2),
                "max": round(max(vals), 2),
                "latest": round(latest_val, 2),
                "delta": round(delta_val, 2)
            })
        return summary

    def _classify_health(self, metric: str, latest_val: float) -> str:
        """Classify latest reading into OK, WATCH, or ALERT using rule-of-thumb thresholds."""
        thresholds = {
            "cpu_load": (2.5, 4.5),
            "memory_pct": (75.0, 90.0),
            "cpu_temp_c": (70.0, 85.0),
            "temperature": (31.0, 35.0),
            "humidity": (65.0, 75.0),
            "power_w": (180.0, 210.0),
        }
        warn_cut, crit_cut = thresholds.get(metric, (float("inf"), float("inf")))
        if latest_val >= crit_cut:
            return "ALERT"
        if latest_val >= warn_cut:
            return "WATCH"
        return "OK"

    def get_health_status(self) -> list:
        """Return latest reading health status per metric."""
        base_summary = self.get_metric_summary()
        statuses = []
        for item in base_summary:
            statuses.append({
                "metric": item["metric"],
                "latest": item["latest"],
                "unit": item["unit"],
                "delta": item["delta"],
                "status": self._classify_health(item["metric"], item["latest"])
            })
        return statuses

    def detect_anomalies(self, metric: str = "") -> list:
        m_filter = metric.strip().lower()
        cur = self.conn.cursor()

        if m_filter:
            if m_filter not in VALID_METRICS:
                raise TelemetryException("INVALID_METRIC")
            cur.execute(
                "SELECT id, timestamp, node_id, metric, value, unit FROM sensor_readings WHERE metric = ? ORDER BY id ASC",
                (m_filter,)
            )
        else:
            cur.execute(
                "SELECT id, timestamp, node_id, metric, value, unit FROM sensor_readings ORDER BY id ASC"
            )

        rows = [dict(r) for r in cur.fetchall()]
        if not rows:
            raise TelemetryException("NO_READINGS")

        by_metric = {}
        for r in rows:
            by_metric.setdefault(r["metric"], []).append(r["value"])

        stats = {}
        for m_name, vals in by_metric.items():
            mean_v = sum(vals) / len(vals)
            variance = sum((x - mean_v) ** 2 for x in vals) / len(vals)
            std_v = math.sqrt(variance)
            stats[m_name] = (mean_v, std_v)

        cur.execute("DELETE FROM anomaly_events" + (" WHERE metric = ?" if m_filter else ""), (m_filter,) if m_filter else ())

        detected = []
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        for r in rows:
            mean_v, std_v = stats[r["metric"]]
            if std_v == 0:
                continue
            z_score = (r["value"] - mean_v) / std_v
            if abs(z_score) >= self.z_threshold:
                severity = "HIGH" if abs(z_score) >= 3.0 else "MEDIUM"
                event = {
                    "detected_at": now_str,
                    "node_id": r["node_id"],
                    "metric": r["metric"],
                    "value": r["value"],
                    "baseline_mean": round(mean_v, 2),
                    "z_score": round(z_score, 2),
                    "severity": severity
                }
                cur.execute(
                    """
                    INSERT INTO anomaly_events
                        (detected_at, node_id, metric, value, baseline_mean, z_score, severity)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        event["detected_at"],
                        event["node_id"],
                        event["metric"],
                        event["value"],
                        event["baseline_mean"],
                        event["z_score"],
                        event["severity"]
                    )
                )
                detected.append(event)

        self.conn.commit()
        return detected

    def export_anomalies_csv(self, output_dir: str = REPORT_DIR) -> str:
        cur = self.conn.cursor()
        cur.execute(
            """
            SELECT id, detected_at, node_id, metric, value, baseline_mean, z_score, severity
            FROM anomaly_events
            ORDER BY id ASC
            """
        )
        rows = [dict(r) for r in cur.fetchall()]
        if not rows:
            raise TelemetryException("NO_ANOMALIES_TO_EXPORT")

        os.makedirs(output_dir, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = os.path.join(output_dir, f"anomaly_report_{stamp}.csv")

        with open(filepath, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=["id", "detected_at", "node_id", "metric", "value", "baseline_mean", "z_score", "severity"]
            )
            writer.writeheader()
            writer.writerows(rows)

        return filepath
