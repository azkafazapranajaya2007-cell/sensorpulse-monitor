# SensorPulse-Monitor — System & IoT Telemetry Anomaly Pipeline

A zero-dependency command-line telemetry monitoring and statistical anomaly detection tool built with Python 3 and SQLite. It collects live Ubuntu host metrics (`cpu_load`, `memory_pct`, and thermal zone readings via `/proc` and `/sys`) alongside simulated or manual sensor streams, computes metric summaries and health statuses, compares Global and Rolling Z-score detectors with `Precision`, `Recall`, and `F1-Score`, and exports anomalies to CSV.

## Key Features

- **Live Ubuntu Host Telemetry (`host_metrics.py`):** Reads 1-minute CPU load average (`/proc/loadavg`), RAM usage (`/proc/meminfo`), and thermal zone temperatures (`/sys/class/thermal`) with zero external dependencies.
- **SQLite Persistence (`db.py`):** Stores telemetry readings and anomaly events locally in `data/telemetry.db`.
- **Simulated & Manual Input:** Supports synthetic sensor streams (`temperature`, `humidity`, `power_w`) and manual reading ingestion with input validation.
- **Summary & Health Checks:** Calculates `count`, `min`, `mean`, `max`, `latest`, and `delta` per metric, plus health status checks (`OK`, `WATCH`, `ALERT`).
- **Global & Rolling Z-Score Detection:** Detects outliers using both full-series Z-score and sliding-window (`window=6`) rolling Z-score with `MEDIUM` and `HIGH` severity levels.
- **Detector Evaluation:** Evaluates `Precision`, `Recall`, and `F1-Score` on a deterministic synthetic series using pure Python.
- **CSV Export & Bilingual CLI (`EN` / `ID`):** Exports anomaly reports to `reports/` and switches between English and Indonesian directly in the terminal.
- **Unit Testing (`test_monitor.py`):** Covers host sampling, metric summaries, health checks, anomaly detection, evaluation metrics, and CSV export using `unittest`.

## Project Structure

```text
sensorpulse-monitor/
├── main.py             # Bilingual CLI menu and terminal output formatting
├── telemetry_engine.py # Host sampling, SQLite storage, summary/health, Z-score, & CSV export
├── host_metrics.py     # Ubuntu /proc and thermal zone telemetry reader
├── db.py               # SQLite connection and table initialization
├── test_monitor.py     # Automated unit tests using unittest
├── data/               # Auto-generated SQLite database (git-ignored)
└── reports/            # Auto-generated CSV anomaly reports (git-ignored)
