import json
import math
import os
import sqlite3
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

DB_PATH = os.path.join("data", "telemetry.db")

HEALTH_THRESHOLDS = {
    "cpu_load": (2.0, 4.0),
    "memory_pct": (75.0, 90.0),
    "temperature": (32.0, 38.0),
    "humidity": (70.0, 85.0),
    "power_w": (180.0, 220.0),
}


def get_connection(db_path: str = DB_PATH) -> sqlite3.Connection:
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            node_id TEXT NOT NULL,
            metric TEXT NOT NULL,
            value REAL NOT NULL,
            unit TEXT DEFAULT '',
            timestamp TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def classify_health(metric: str, latest: float) -> str:
    warn, alert = HEALTH_THRESHOLDS.get(metric, (float("inf"), float("inf")))
    if latest >= alert:
        return "ALERT"
    if latest >= warn:
        return "WATCH"
    return "OK"


def compute_summary(db_path: str = DB_PATH) -> list[dict]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT metric, value, unit, timestamp FROM readings ORDER BY id ASC"
        ).fetchall()

    grouped: dict[str, list[sqlite3.Row]] = {}
    for row in rows:
        grouped.setdefault(row["metric"], []).append(row)

    summaries = []
    for metric, items in sorted(grouped.items()):
        values = [float(r["value"]) for r in items]
        latest = values[-1]
        prev = values[-2] if len(values) > 1 else latest
        delta = round(latest - prev, 4)
        summaries.append(
            {
                "metric": metric,
                "unit": items[-1]["unit"] or "",
                "count": len(values),
                "min": round(min(values), 4),
                "mean": round(sum(values) / len(values), 4),
                "max": round(max(values), 4),
                "latest": round(latest, 4),
                "delta": delta,
                "status": classify_health(metric, latest),
                "last_timestamp": items[-1]["timestamp"],
            }
        )
    return summaries


def detect_anomalies(
    db_path: str = DB_PATH,
    detector: str = "global",
    window: int = 6,
    threshold: float = 2.0,
) -> list[dict]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT id, node_id, metric, value, unit, timestamp FROM readings ORDER BY id ASC"
        ).fetchall()

    grouped: dict[str, list[sqlite3.Row]] = {}
    for row in rows:
        grouped.setdefault(row["metric"], []).append(row)

    anomalies = []
    for metric, items in sorted(grouped.items()):
        values = [float(r["value"]) for r in items]
        for idx, row in enumerate(items):
            val = values[idx]
            if detector == "rolling":
                if idx < window:
                    continue
                sample = values[idx - window : idx]
            else:
                if len(values) < 2:
                    continue
                sample = values

            mean = sum(sample) / len(sample)
            variance = sum((x - mean) ** 2 for x in sample) / len(sample)
            std = math.sqrt(variance)
            if std == 0:
                continue

            z_score = (val - mean) / std
            if abs(z_score) >= threshold:
                anomalies.append(
                    {
                        "id": row["id"],
                        "node_id": row["node_id"],
                        "metric": metric,
                        "value": round(val, 4),
                        "mean": round(mean, 4),
                        "z_score": round(z_score, 4),
                        "severity": "HIGH" if abs(z_score) >= threshold + 1.0 else "MEDIUM",
                        "detector": f"rolling_w{window}" if detector == "rolling" else "global_zscore",
                        "timestamp": row["timestamp"],
                    }
                )
    return anomalies


class TelemetryAPIHandler(BaseHTTPRequestHandler):
    db_path = DB_PATH

    def _send_json(self, status_code: int, payload: dict) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:
        return

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        params = parse_qs(parsed.query)

        if path == "/api/health":
            with get_connection(self.db_path) as conn:
                total = conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0]
            self._send_json(
                200,
                {
                    "status": "ok",
                    "service": "sensorpulse-monitor-api",
                    "db_path": self.db_path,
                    "total_readings": total,
                },
            )
            return

        if path == "/api/summary":
            data = compute_summary(self.db_path)
            self._send_json(200, {"count": len(data), "metrics": data})
            return

        if path == "/api/anomalies":
            detector = params.get("detector", ["global"])[0].lower()
            try:
                window = max(2, int(params.get("window", ["6"])[0]))
                threshold = float(params.get("threshold", ["2.0"])[0])
            except ValueError:
                self._send_json(400, {"error": "Invalid numeric query parameter"})
                return

            if detector not in {"global", "rolling"}:
                self._send_json(400, {"error": "detector must be 'global' or 'rolling'"})
                return

            items = detect_anomalies(self.db_path, detector=detector, window=window, threshold=threshold)
            self._send_json(
                200,
                {
                    "detector": detector,
                    "window": window if detector == "rolling" else None,
                    "threshold": threshold,
                    "count": len(items),
                    "anomalies": items,
                },
            )
            return

        self._send_json(404, {"error": "Endpoint not found"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")
        if path != "/api/readings":
            self._send_json(404, {"error": "Endpoint not found"})
            return

        content_length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(content_length)
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "Invalid JSON body"})
            return

        node_id = str(payload.get("node_id", "")).strip()
        metric = str(payload.get("metric", "")).strip()
        unit = str(payload.get("unit", "")).strip()
        value = payload.get("value")

        if not node_id or not metric or not isinstance(value, (int, float)) or not math.isfinite(value):
            self._send_json(400, {"error": "node_id, metric, and finite numeric value are required"})
            return

        timestamp = payload.get("timestamp") or datetime.now(timezone.utc).isoformat()
        with get_connection(self.db_path) as conn:
            cursor = conn.execute(
                "INSERT INTO readings (node_id, metric, value, unit, timestamp) VALUES (?, ?, ?, ?, ?)",
                (node_id, metric, float(value), unit, str(timestamp)),
            )
            conn.commit()
            new_id = cursor.lastrowid

        self._send_json(
            201,
            {
                "id": new_id,
                "node_id": node_id,
                "metric": metric,
                "value": float(value),
                "unit": unit,
                "timestamp": str(timestamp),
            },
        )


def run_server(host: str = "127.0.0.1", port: int = 8001) -> None:
    server = ThreadingHTTPServer((host, port), TelemetryAPIHandler)
    print(f"SensorPulse REST API running on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down API server...")
        server.server_close()


if __name__ == "__main__":
    run_server()
