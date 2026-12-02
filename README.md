# SensorPulse-Monitor — System & IoT Telemetry Anomaly Pipeline

A modular, zero-dependency command-line telemetry ingestion, health monitoring, and statistical anomaly detection pipeline built with Python 3 and SQLite. Designed to collect live Ubuntu host metrics (`cpu_load`, `memory_pct`, and optional thermal zone temperatures via `/proc` and `/sys`) as well as simulated or manual sensor streams, store readings and anomaly events in SQLite, compute metric summaries and health statuses, detect outliers via Z-score from scratch, and export reports to CSV.

## Key Features
- **Live Ubuntu Host Telemetry (`host_metrics.py`):** Reads 1-minute CPU load average (`/proc/loadavg`), RAM usage percentage (`/proc/meminfo`), and thermal zone readings (`/sys/class/thermal`) with zero external dependencies or hardware cost.
- **SQLite Telemetry Persistence (`db.py`):** Stores sensor readings and detected anomaly events in `data/telemetry.db` using Python's built-in `sqlite3`.
- **Simulated & Manual Ingestion:** Supports deterministic synthetic telemetry streams and interactive manual reading ingestion with metric and finite-value validation.
- **Metric Summary & Health Status Checks:** Computes per-metric `count`, `min`, `mean`, `max`, `latest`, and `delta` changes, plus rule-based health status classification (`OK`, `WATCH`, `ALERT`).
- **Z-Score Anomaly Detection:** Computes per-metric baseline averages and population standard deviations to flag outliers (`|z| >= threshold`) with `MEDIUM` or `HIGH` severity levels.
- **CSV Anomaly Reporting:** Exports timestamped anomaly audit files to `reports/`.
- **Bilingual CLI (`EN` / `ID`) & Unit Tests:** Supports runtime language switching and includes `unittest` coverage in `test_monitor.py`.

## Project Structure
```text
sensorpulse-monitor/
├── main.py            # Bilingual CLI for host sampling, summaries, health checks, & exports
├── telemetry_engine.py# Host sampling, ingestion, summary/health checks, Z-score, & CSV export
├── host_metrics.py    # Zero-dependency Ubuntu /proc and thermal telemetry collector
├── db.py              # SQLite connection helper and schema initialization
├── test_monitor.py    # Automated unit tests using Python's unittest
├── data/              # Auto-generated SQLite database (git-ignored)
└── reports/           # Auto-generated CSV anomaly reports (git-ignored)
```

## Quick Start (Ubuntu / Linux)
1. **Clone the repository:**
   ```bash
   git clone [https://github.com/azkafazapranajaya2007-cell/sensorpulse-monitor.git](https://github.com/azkafazapranajaya2007-cell/sensorpulse-monitor.git)
   cd sensorpulse-monitor
   ```
2. **Run the application** (requires Python 3.8+):
   ```bash
   python3 main.py
   ```
3. **Run the automated unit tests:**
   ```bash
   python3 -m unittest discover -v
   ```

## Sample Terminal Output
```text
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

>> DETECTED TELEMETRY ANOMALIES
NODE ID            | METRIC      |      VAL |     MEAN |  Z-SCORE | SEV
------------------------------------------------------------------------------
UBUNTU-HOST-01     | cpu_load    |     4.85 |     1.42 |    +3.61 | HIGH
ESP32-RACK-01      | temperature |    36.20 |    26.64 |    +4.70 | HIGH
ESP8266-PWR-02     | power_w     |   230.00 |   151.08 |    +4.29 | HIGH
------------------------------------------------------------------------------
```
