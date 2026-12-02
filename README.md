# SensorPulse-Monitor — System & IoT Telemetry Anomaly Pipeline

A modular, zero-dependency command-line telemetry ingestion, health monitoring, and statistical anomaly detection pipeline built with Python 3 and SQLite. Designed to collect live Ubuntu host metrics (`cpu_load`, `memory_pct`, and optional thermal zone temperatures via `/proc` and `/sys`) as well as simulated or manual sensor streams, store readings and anomaly events in SQLite, compute metric summaries and health statuses, compare Global vs. Rolling Z-score anomaly detectors with Precision/Recall/F1 evaluation, and export reports to CSV.

## Key Features
- **Live Ubuntu Host Telemetry (`host_metrics.py`):** Reads 1-minute CPU load average (`/proc/loadavg`), RAM usage percentage (`/proc/meminfo`), and thermal zone readings (`/sys/class/thermal`) with zero external dependencies or hardware cost.
- **SQLite Telemetry Persistence (`db.py`):** Stores sensor readings and detected anomaly events in `data/telemetry.db` using Python's built-in `sqlite3`.
- **Simulated & Manual Ingestion:** Supports deterministic synthetic telemetry streams and interactive manual reading ingestion with metric and finite-value validation.
- **Metric Summary & Health Status Checks:** Computes per-metric `count`, `min`, `mean`, `max`, `latest`, and `delta` changes, plus rule-based health status classification (`OK`, `WATCH`, `ALERT`).
- **Global & Rolling Z-Score Anomaly Detection:** Supports both full-series Z-score and sliding-window (`window=6`) rolling Z-score detection with `MEDIUM` or `HIGH` severity classification.
- **Detector Evaluation (`Precision`, `Recall`, `F1-Score`):** Benchmarks Global Z-score against Rolling Z-score on a deterministic synthetic series using pure Python.
- **CSV Anomaly Reporting:** Exports timestamped anomaly audit files to `reports/`.
- **Bilingual CLI (`EN` / `ID`) & Unit Tests:** Supports runtime language switching and includes `unittest` coverage in `test_monitor.py`.

## Project Structure
```text
sensorpulse-monitor/
├── main.py            # Bilingual CLI for host sampling, summaries, health, detection, & eval
├── telemetry_engine.py# Host sampling, ingestion, summary/health, Z-score detectors, & CSV export
├── host_metrics.py    # Zero-dependency Ubuntu /proc and thermal telemetry collector
├── db.py              # SQLite connection helper and schema initialization
├── test_monitor.py    # Automated unit tests using Python's unittest
├── data/              # Auto-generated SQLite database (git-ignored)
└── reports/           # Auto-generated CSV anomaly reports (git-ignored)
