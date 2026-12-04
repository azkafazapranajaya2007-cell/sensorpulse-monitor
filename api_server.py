import argparse
import json
import math
import os
import sqlite3
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import db as pulse_db
import telemetry_engine as pulse_engine

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = Path(
    getattr(pulse_db, "DEFAULT_DB_PATH", BASE_DIR / "data" / "telemetry.db")
)
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8001
MAX_BODY_BYTES = 65536


def resolve_port(cli_port: int | None = None) -> int:
    if cli_port is not None:
        return int(cli_port)
    env_port = os.environ.get("SENSORPULSE_PORT", "").strip()
    if env_port:
        return int(env_port)
    return DEFAULT_PORT


def validate_timestamp(raw_ts: object) -> str:
    if raw_ts is None:
        return datetime.now(timezone.utc).isoformat()
    if isinstance(raw_ts, bool) or not isinstance(raw_ts, str):
        raise ValueError("Timestamp must be an ISO-8601 string")
    text = raw_ts.strip()
    if not text:
        return datetime.now(timezone.utc).isoformat()
    normalized = text[:-1] + "+00:00" if text.endswith("Z") else text
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.isoformat()


def _parse_finite_float(raw_val: object, field_name: str) -> float:
    if isinstance(raw_val, bool) or raw_val is None:
        raise ValueError(f"Field '{field_name}' must be a valid finite number")
    num = float(raw_val)
    if not math.isfinite(num):
        raise ValueError(f"Field '{field_name}' must be a valid finite number")
    return num


def _resolve_callable(module: object, candidates: tuple[str, ...]):
    for name in candidates:
        fn = getattr(module, name, None)
        if callable(fn):
            return fn
    return None


def open_db(db_path: str | Path) -> sqlite3.Connection:
    resolved_str = str(db_path)
    get_conn_fn = _resolve_callable(pulse_db, ("get_connection", "connect_db"))
    if get_conn_fn is not None:
        conn = get_conn_fn(resolved_str)
    else:
        path_obj = Path(resolved_str)
        if resolved_str != ":memory:":
            path_obj.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(resolved_str, check_same_thread=False)
        conn.row_factory = sqlite3.Row

    init_fn = _resolve_callable(pulse_db, ("init_db", "ensure_schema", "create_tables"))
    if init_fn is not None:
        init_fn(conn)

    return conn


def fetch_readings(conn: sqlite3.Connection) -> list[dict]:
    fn = _resolve_callable(
        pulse_db,
        (
            "fetch_readings",
            "get_readings",
            "list_readings",
            "load_readings",
            "query_readings",
            "read_readings",
        ),
    )
    if fn is not None:
        rows = fn(conn)
        return [dict(r) for r in rows]

    cur = conn.execute(
        """
        SELECT id, timestamp, node_id, metric, value, unit
        FROM sensor_readings
        ORDER BY id ASC
        """
    )
    return [dict(r) for r in cur.fetchall()]


def save_reading(conn: sqlite3.Connection, reading: dict) -> dict:
    fn = _resolve_callable(
        pulse_db,
        (
            "insert_reading",
            "add_reading",
            "save_reading",
            "create_reading",
            "record_reading",
            "store_reading",
        ),
    )
    if fn is not None:
        calls = (
            lambda: fn(
                conn,
                reading["timestamp"],
                reading["node_id"],
                reading["metric"],
                reading["value"],
                reading["unit"],
            ),
            lambda: fn(
                conn,
                reading["node_id"],
                reading["metric"],
                reading["value"],
                reading["unit"],
                reading["timestamp"],
            ),
            lambda: fn(
                conn,
                timestamp=reading["timestamp"],
                node_id=reading["node_id"],
                metric=reading["metric"],
                value=reading["value"],
                unit=reading["unit"],
            ),
            lambda: fn(conn, reading),
        )
        for call in calls:
            try:
                res = call()
                return dict(res) if isinstance(res, dict) else reading
            except TypeError:
                continue

    cur = conn.execute(
        """
        INSERT INTO sensor_readings (timestamp, node_id, metric, value, unit)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            reading["timestamp"],
            reading["node_id"],
            reading["metric"],
            reading["value"],
            reading["unit"],
        ),
    )
    conn.commit()
    row = conn.execute(
        """
        SELECT id, timestamp, node_id, metric, value, unit
        FROM sensor_readings
        WHERE id = ?
        """,
        (cur.lastrowid,),
    ).fetchone()
    return dict(row) if row else reading


def build_summary(readings: list[dict]) -> dict:
    fn = _resolve_callable(
        pulse_engine,
        ("build_summary", "compute_summary", "summarize_readings", "evaluate_telemetry"),
    )
    if fn is not None:
        summary = fn(readings)
        if isinstance(summary, dict):
            return summary

    grouped: dict[str, list[dict]] = {}
    for item in readings:
        grouped.setdefault(str(item.get("metric", "unknown")), []).append(item)

    metrics_summary = []
    for metric_name, items in grouped.items():
        vals = [float(x["value"]) for x in items]
        latest_val = vals[-1]
        status = "ALERT" if latest_val >= 90.0 else ("WATCH" if latest_val >= 75.0 else "OK")
        metrics_summary.append(
            {
                "metric": metric_name,
                "count": len(vals),
                "latest": latest_val,
                "avg": round(sum(vals) / len(vals), 2),
                "status": status,
            }
        )
    return {"count": len(readings), "metrics": metrics_summary}


def detect_anomalies(
    readings: list[dict],
    detector: str = "global",
    window: int = 6,
    threshold: float = 2.0,
) -> dict:
    fn = _resolve_callable(
        pulse_engine, ("detect_anomalies", "find_anomalies", "analyze_anomalies")
    )
    if fn is not None:
        for call in (
            lambda: fn(readings, detector=detector, window=window, threshold=threshold),
            lambda: fn(readings, mode=detector, window=window),
            lambda: fn(readings, detector, window),
        ):
            try:
                out = call()
                if isinstance(out, dict):
                    return out
                items = list(out)
                return {
                    "detector": detector,
                    "window": window,
                    "count": len(items),
                    "anomalies": items,
                }
            except TypeError:
                continue

    anomalies = []
    grouped: dict[str, list[dict]] = {}
    for item in readings:
        grouped.setdefault(str(item.get("metric", "unknown")), []).append(item)

    for _, items in grouped.items():
        vals = [float(x["value"]) for x in items]
        for idx, val in enumerate(vals):
            sample = vals[max(0, idx - window) : idx] if detector == "rolling" and idx > 0 else vals
            if len(sample) < 2:
                continue
            mean = sum(sample) / len(sample)
            std = (sum((v - mean) ** 2 for v in sample) / len(sample)) ** 0.5
            if std == 0:
                continue
            z = (val - mean) / std
            if abs(z) >= threshold:
                row = dict(items[idx])
                row["z_score"] = round(z, 3)
                anomalies.append(row)

    return {
        "detector": detector,
        "window": window,
        "count": len(anomalies),
        "anomalies": anomalies,
    }


class TelemetryAPIHandler(BaseHTTPRequestHandler):
    db_path: str | Path = DEFAULT_DB_PATH
    max_body_bytes: int = MAX_BODY_BYTES

    def _send_json(
        self,
        status_code: int,
        body: dict | list,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)

    def _method_not_allowed(self) -> None:
        self._send_json(
            405,
            {"error": f"Method {self.command} not allowed"},
            extra_headers={"Allow": "GET, POST"},
        )

    def do_PUT(self) -> None:
        self._method_not_allowed()

    def do_DELETE(self) -> None:
        self._method_not_allowed()

    def do_PATCH(self) -> None:
        self._method_not_allowed()

    def do_OPTIONS(self) -> None:
        self._method_not_allowed()

    def log_message(self, format: str, *args) -> None:
        return

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        query = parse_qs(parsed.query)

        if path == "/api/health":
            self._send_json(200, {"status": "ok", "service": "sensorpulse-monitor-api"})
            return

        conn = open_db(self.db_path)
        try:
            readings = fetch_readings(conn)

            if path == "/api/summary":
                self._send_json(200, build_summary(readings))
                return

            if path == "/api/anomalies":
                detector = query.get("detector", query.get("mode", ["global"]))[0].lower()
                if detector not in ("global", "rolling"):
                    self._send_json(400, {"error": "Invalid detector. Use 'global' or 'rolling'."})
                    return
                try:
                    window = int(query.get("window", ["6"])[0])
                    threshold = float(query.get("threshold", ["2.0"])[0])
                    if window < 2 or not math.isfinite(threshold) or threshold <= 0:
                        raise ValueError()
                except ValueError:
                    self._send_json(400, {"error": "Invalid window or threshold parameter."})
                    return

                result = detect_anomalies(
                    readings, detector=detector, window=window, threshold=threshold
                )
                self._send_json(200, result)
                return

            self._send_json(404, {"error": "Endpoint not found"})
        finally:
            conn.close()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"

        if path != "/api/readings":
            self._send_json(404, {"error": "Endpoint not found"})
            return

        raw_len = self.headers.get("Content-Length")
        if raw_len is None:
            self._send_json(400, {"error": "Missing Content-Length header"})
            return

        try:
            length = int(raw_len)
        except ValueError:
            self._send_json(400, {"error": "Invalid Content-Length header"})
            return

        if length <= 0:
            self._send_json(400, {"error": "Request body cannot be empty"})
            return

        if length > self.max_body_bytes:
            self._send_json(
                413,
                {"error": f"Payload too large. Max allowed is {self.max_body_bytes} bytes."},
            )
            return

        raw_body = self.rfile.read(length)
        if len(raw_body) > self.max_body_bytes:
            self._send_json(
                413,
                {"error": f"Payload too large. Max allowed is {self.max_body_bytes} bytes."},
            )
            return

        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "Invalid JSON payload"})
            return

        if not isinstance(payload, dict):
            self._send_json(400, {"error": "JSON payload must be an object"})
            return

        node_id = str(payload.get("node_id", "")).strip()
        metric = str(payload.get("metric", "")).strip()
        if not node_id or not metric or "value" not in payload:
            self._send_json(400, {"error": "Missing or invalid required fields: node_id, metric, value"})
            return

        try:
            val = _parse_finite_float(payload["value"], "value")
            ts_val = validate_timestamp(payload.get("timestamp"))
        except (TypeError, ValueError) as exc:
            self._send_json(400, {"error": str(exc)})
            return

        raw_unit = payload.get("unit")
        if raw_unit is not None and not isinstance(raw_unit, str):
            self._send_json(400, {"error": "Field 'unit' must be a string"})
            return
        unit_val = (raw_unit or "").strip() or "%"

        record = {
            "node_id": node_id,
            "metric": metric,
            "value": val,
            "unit": unit_val,
            "timestamp": ts_val,
        }

        conn = open_db(self.db_path)
        try:
            created = save_reading(conn, record)
            self._send_json(201, created)
        finally:
            conn.close()


def create_server(
    host: str = DEFAULT_HOST,
    port: int | None = None,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> ThreadingHTTPServer:
    resolved_port = resolve_port(port)
    resolved_db = Path(db_path)

    class ConfiguredHandler(TelemetryAPIHandler):
        db_path = resolved_db

    return ThreadingHTTPServer((host, resolved_port), ConfiguredHandler)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="sensorpulse-monitor REST API server")
    parser.add_argument("--host", default=DEFAULT_HOST, help="Bind host (default: 127.0.0.1)")
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Bind port (overrides SENSORPULSE_PORT and default 8001)",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help="Path to SQLite database",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    server = create_server(host=args.host, port=args.port, db_path=args.db)
    actual_port = server.server_address[1]
    print(f"sensorpulse-monitor API listening on http://{args.host}:{actual_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
