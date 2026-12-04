# sensorpulse-monitor

Lightweight host telemetry collector, statistical anomaly detector, and JSON REST API built on the Python standard library and SQLite for Ubuntu / Linux (WSL2) environments.

## Overview

`sensorpulse-monitor` is designed as a zero-dependency, modular telemetry and anomaly-detection toolkit suitable for local Linux/WSL2 host inspection, automated ingestion, and reproducible evaluation. It combines host metric sampling (`/proc` and thermal sensors), SQLite persistence (`sensor_readings` and `anomaly_events`), Global and Rolling Z-score anomaly detection, detector metric evaluation (`Precision`, `Recall`, `F1-Score`), CSV reporting, and a threaded HTTP JSON API.

## Architecture & Modules

- `db.py` — SQLite connection management (`get_connection`) and schema initialization (`init_db`) for `sensor_readings` and `anomaly_events`.
- `telemetry_engine.py` — Host telemetry sampling, health classification (`OK`, `WATCH`, `ALERT`), Global Z-score and Rolling Z-score anomaly detectors, detector evaluation metrics (`Precision`, `Recall`, `F1-Score`), summary reporting, and CSV export (`reports/`).
- `api_server.py` — Lightweight `ThreadingHTTPServer` REST API supporting configurable port binding (`--port`, `SENSORPULSE_PORT`, default `8001`), strict timestamp and payload size validation, `405 Method Not Allowed` responses, and reuse of `db.py` / `telemetry_engine.py` routines.
- `test_monitor.py` — Unit tests covering host sampling, ingestion, health status classification, Global/Rolling Z-score anomaly detection, evaluation metrics, and CSV export.
- `test_api_server.py` — Integration and unit tests for HTTP endpoints, error codes (`400`, `405`, `413`), timestamp validation, and port resolution using temporary SQLite databases and ephemeral ports.

## Quick Start (Linux / WSL2)

Navigate to the project directory and run the full test suite with warnings treated as errors:

    cd ~/sensorpulse-monitor
    python3 -W error -m unittest discover -v

## Running the REST API

Start the API server on the default port (`8001`) or specify a custom port via CLI flag or environment variable:

    python3 api_server.py
    python3 api_server.py --port 8085
    SENSORPULSE_PORT=8085 python3 api_server.py

### Available Endpoints

- `GET /api/health` — Service liveness check (`200 OK`).
- `GET /api/summary` — Aggregated metric statistics and health status (`OK`, `WATCH`, `ALERT`).
- `GET /api/anomalies` — Query anomalies using `detector=global` or `detector=rolling`, optional `window` (default `6`), and optional `threshold` (default `2.0`).
- `POST /api/readings` — Ingest a telemetry reading (`node_id`, `metric`, `value`, `unit`, and optional ISO-8601 `timestamp`).

### Example API Usage

    curl -s http://127.0.0.1:8001/api/health

    curl -s -X POST http://127.0.0.1:8001/api/readings \
      -H "Content-Type: application/json" \
      -d '{"node_id":"UBUNTU-HOST-01","metric":"memory_pct","value":92.5,"unit":"%","timestamp":"2026-12-05T05:00:00Z"}'

    curl -s "http://127.0.0.1:8001/api/anomalies?detector=rolling&window=6&threshold=2.0"

## Engineering & Portfolio Highlights

- **Zero External Dependencies:** Relies on Python standard library modules (`http.server`, `sqlite3`, `unittest`, `argparse`, `json`, `datetime`), keeping deployment lightweight and deterministic.
- **Dual Statistical Anomaly Detection:** Compares full-series baseline behavior (`global`) against localized sliding windows (`rolling`) to surface sudden shifts without masking gradual drift.
- **Quantitative Detector Evaluation:** Computes `Precision`, `Recall`, and `F1-Score` alongside CSV export for repeatable benchmarking.
- **Defensive HTTP Handling:** Enforces body size limits (`413`), ISO-8601 timestamp parsing (`400`), and `405 Method Not Allowed` responses with `Allow: GET, POST` headers.

## Future Enhancements

- Add structured request size/rate guards and expanded edge-case coverage for malformed query parameters.
- Add reproducible benchmark scripts comparing Global vs. Rolling Z-score behavior across synthetic spike and drift workloads.
- Connect automated ingestion pipelines (`cron` or periodic host samplers) directly to `POST /api/readings`.
