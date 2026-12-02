# SensorPulse-Monitor — System & IoT Telemetry Anomaly Pipeline

A modular, zero-dependency command-line and REST API telemetry monitoring and statistical anomaly detection pipeline built with Python 3 and SQLite. Designed with a clean separation between live host/sensor data collection, SQLite persistence, metric summaries and health checks, Global vs. Rolling Z-score anomaly detection with `Precision`/`Recall`/`F1-Score` evaluation, CSV reporting, a lightweight JSON REST API, and a bilingual terminal interface (English & Indonesian).

## Key Features
- **Instant Bilingual Switcher (`EN` / `ID`):** Dynamically toggles the entire user interface, prompts, and validation messages between English and Indonesian at runtime.
- **Live Ubuntu Host Telemetry & Sensor Ingestion:**
  - **Host Metrics (`host_metrics.py`):** Reads 1-minute CPU load average (`/proc/loadavg`), RAM usage percentage (`/proc/meminfo`), and thermal zone temperatures (`/sys/class/thermal`) with zero external dependencies or hardware cost.
  - **Simulated & Manual Streams (`telemetry_engine.py`):** Generates deterministic synthetic sensor streams (`temperature`, `humidity`, `power_w`) or ingests manual readings with `node_id`, metric, and finite-value validation.
- **Metric Summary, Health Status & Z-Score Anomaly Detection:** Computes per-metric `count`, `min`, `mean`, `max`, `latest`, and `delta`, classifies health status (`OK`, `WATCH`, `ALERT`), and detects outliers via Global Z-score or sliding-window Rolling Z-score (`window=6`) with `MEDIUM` and `HIGH` severity levels.
- **Detector Evaluation (`Precision`, `Recall`, `F1-Score`):** Benchmarks Global Z-score against Rolling Z-score on a deterministic synthetic dataset using pure Python.
- **Lightweight JSON REST API (`api_server.py`):** Zero-dependency HTTP server (`http.server`) exposing `/api/health`, `/api/summary`, `/api/anomalies` (Global & Rolling Z-score), and `POST /api/readings` backed by SQLite.
- **CSV Reporting Exports:** Generates timestamped `.csv` anomaly reports inside `reports/`.
- **Persistent SQLite Storage (`db.py`):** Automatically initializes and synchronizes telemetry readings and detected anomaly events to `data/telemetry.db`.
- **Exception Handling & Unit Testing (`test_monitor.py`, `test_api_server.py`):** Custom domain exceptions (`TelemetryException`) and automated `unittest` coverage verifying host sampling, metric summaries, health checks, Global/Rolling Z-score detection, evaluation metrics, CSV exports, and REST API endpoints.

## Project Structure

    sensorpulse-monitor/
    ├── main.py                  # Bilingual CLI presentation layer and terminal table formatting
    ├── telemetry_engine.py      # Host sampling, SQLite queries, summary/health, Z-score, eval, & CSV export
    ├── host_metrics.py          # Zero-dependency Ubuntu /proc and thermal zone telemetry collector
    ├── db.py                    # SQLite database connection helper and schema initialization
    ├── api_server.py            # Zero-dependency JSON REST API server (http.server + sqlite3)
    ├── test_monitor.py          # Automated CLI & engine unit test suite using Python's unittest
    ├── test_api_server.py       # Automated REST API endpoint unit test suite
    ├── data/
    │   └── telemetry.db         # Auto-generated SQLite database (git-ignored)
    └── reports/
        └── *.csv                # Auto-generated CSV anomaly reports (git-ignored)

## Quick Start (Ubuntu / Linux)
1. **Clone the repository:**

       git clone https://github.com/azkafazapranajaya2007-cell/sensorpulse-monitor.git
       cd sensorpulse-monitor

2. **Run the CLI application** (requires Python 3.8+):

       python3 main.py

3. **Run the REST API server** (default port `8001`):

       python3 api_server.py

4. **Run the automated unit tests:**

       python3 -m unittest discover -v

## Sample Terminal Output

    ====================================================================================
      SENSORPULSE-MONITOR — SYSTEM & IOT TELEMETRY ANOMALY PIPELINE
      Language: ENGLISH [EN] | Z-Score Threshold: 2.0
    ====================================================================================

    >> LATEST TELEMETRY HEALTH STATUS
    METRIC        |   LATEST |    DELTA | UNIT  | STATUS
    ----------------------------------------------------------
    cpu_load      |     1.45 |    +0.35 | load  | OK
    memory_pct    |    92.50 |    +4.10 | %     | ALERT
    ----------------------------------------------------------

    >> DETECTOR EVALUATION BENCHMARK
    DETECTOR             |  TP |  FP |  FN |    PREC |     REC |      F1
    --------------------------------------------------------------------------
    global_zscore        |   2 |   0 |   0 |  1.0000 |  1.0000 |  1.0000
    rolling_zscore_w6    |   2 |   0 |   0 |  1.0000 |  1.0000 |  1.0000
    --------------------------------------------------------------------------

    >> DETECTED TELEMETRY ANOMALIES
    NODE ID            | METRIC      |      VAL |     MEAN |  Z-SCORE | SEV
    ------------------------------------------------------------------------------
    UBUNTU-HOST-01     | cpu_load    |     4.85 |     1.42 |    +3.61 | HIGH
    ESP32-RACK-01      | temperature |    36.20 |    26.64 |    +4.70 | HIGH
    ESP8266-PWR-02     | power_w     |   230.00 |   151.08 |    +4.29 | HIGH
    ------------------------------------------------------------------------------
