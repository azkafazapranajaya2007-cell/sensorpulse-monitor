# sensorpulse-monitor

Lightweight host telemetry collector, statistical anomaly detector, evaluator, and JSON REST API built on the Python standard library and SQLite for Ubuntu / Linux (WSL2) environments.

## Overview

`sensorpulse-monitor` is a zero-dependency, modular telemetry and anomaly-detection toolkit designed for local Linux/WSL2 host inspection, reproducible detector evaluation, and JSON API integration. It combines host metric sampling (`/proc` and thermal sensors), SQLite persistence (`sensor_readings` and `anomaly_events`), Global and Rolling Z-score anomaly detection, quantitative detector scoring (`Precision`, `Recall`, `F1-Score`), CSV reporting, and a threaded HTTP JSON server.

## Architecture & Modules

- `db.py` — SQLite connection factory (`get_connection`) and schema initialization (`init_db`) for `sensor_readings` and `anomaly_events`.
- `telemetry_engine.py` — Host telemetry sampling, health classification (`OK`, `WATCH`, `ALERT`), Global Z-score and Rolling Z-score anomaly detectors, detector metric evaluation (`Precision`, `Recall`, `F1-Score`), summary reporting, and CSV export (`reports/`).
- `api_server.py` — Lightweight `ThreadingHTTPServer` REST API supporting flexible port binding (`--port`, `SENSORPULSE_PORT`, default `8001`), strict ISO-8601 timestamp and finite-number validation, payload size enforcement (`413`), `405 Method Not Allowed` responses, and direct integration with `db.py` and `telemetry_engine.py`.
- `benchmark_detectors.py` — Reproducible benchmark comparing Global Z-score vs. Rolling Z-score detectors across synthetic telemetry patterns, computing `Precision`, `Recall`, and `F1-Score` with optional CSV/JSON report output.
- `test_monitor.py` — Unit tests covering host sampling, ingestion, health status classification, Global/Rolling Z-score anomaly detection, evaluation metrics, and CSV export.
- `test_api_server.py` — Unit and integration tests for HTTP endpoints, error handling (`400`, `405`, `413`), timestamp validation, and port resolution using temporary SQLite databases and ephemeral ports.
- `test_benchmark_detectors.py` — Unit tests verifying detector metric calculations, fallback Z-score indexing, and benchmark execution.

## Quick Start (Linux / WSL2)

Run the full test suite with warnings treated as errors:

    cd ~/sensorpulse-monitor
    python3 -W error -m unittest discover -v

## Running the REST API

Start the API server on the default port (`8001`) or specify a custom port via CLI argument or environment variable:

    python3 api_server.py
    python3 api_server.py --port 8085
    SENSORPULSE_PORT=8085 python3 api_server.py

### Endpoints

- `GET /api/health` — Service liveness status (`200 OK`).
- `GET /api/summary` — Aggregated metric summary and health classification (`OK`, `WATCH`, `ALERT`).
- `GET /api/anomalies` — Anomaly query supporting `detector=global` or `detector=rolling`, `window` (default `6`), and `threshold` (default `2.0`).
- `POST /api/readings` — Telemetry ingestion accepting `node_id`, `metric`, `value`, `unit`, and optional ISO-8601 `timestamp`.

### Example API Calls

    curl -s http://127.0.0.1:8001/api/health

    curl -s -X POST http://127.0.0.1:8001/api/readings \
      -H "Content-Type: application/json" \
      -d '{"node_id":"UBUNTU-HOST-01","metric":"memory_pct","value":92.5,"unit":"%","timestamp":"2026-12-05T05:00:00Z"}'

    curl -s "http://127.0.0.1:8001/api/anomalies?detector=rolling&window=6&threshold=2.0"

## Global vs. Rolling Z-Score Benchmark

Use `benchmark_detectors.py` to compare full-series Global Z-score against localized Rolling Z-score (`window=6`) on synthetic workloads such as sharp spikes and gradual baseline drift:

    python3 benchmark_detectors.py

- **Global Z-score:** Evaluates every point against the entire series mean and standard deviation; effective for isolated spikes on stationary baselines, but vulnerable to baseline distortion during sustained drift.
- **Rolling Z-score:** Evaluates each point against a trailing sliding window (`window=6`), adapting faster to recent operating regimes while highlighting localized deviations.
- **Evaluation Metrics:** Reports `Precision`, `Recall`, and `F1-Score` so trade-offs between false positives and missed anomalies are measurable rather than anecdotal.

## Engineering Highlights for Research & Portfolio

- **Standard-Library Discipline:** Zero third-party runtime dependencies, keeping execution predictable across Linux/WSL2 environments.
- **Modular Separation of Concerns:** Storage (`db.py`), telemetry & detection (`telemetry_engine.py`), HTTP transport (`api_server.py`), and benchmarking (`benchmark_detectors.py`) stay decoupled and testable.
- **Defensive Input Validation:** Rejects non-finite numbers, invalid timestamps, oversized payloads (`413`), and disallowed HTTP methods (`405`).
