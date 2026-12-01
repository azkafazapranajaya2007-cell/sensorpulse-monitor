# SensorPulse-Monitor — IoT Telemetry & Anomaly Detection Pipeline

A modular, zero-dependency command-line IoT telemetry ingestion and statistical anomaly detection pipeline built with Python 3 and SQLite. Designed to store multi-metric sensor readings (`temperature`, `humidity`, `power_w`), compute baseline statistics and Z-scores from scratch, log detected anomalies in SQLite, and export anomaly reports to CSV.

## Key Features
- **SQLite Telemetry Persistence:** Stores structured sensor readings and detected anomaly events in `data/telemetry.db` using Python's built-in `sqlite3`.
- **Simulated & Manual Ingestion:** Includes a deterministic telemetry stream generator and interactive manual input with metric and value validation.
- **Z-Score Anomaly Detection:** Computes metric baseline averages and population standard deviations to flag outliers (`|z| >= threshold`) with `MEDIUM` / `HIGH` severity levels.
- **CSV Anomaly Reporting:** Exports timestamped anomaly audit files to `reports/`.
- **Bilingual CLI (`EN` / `ID`) & Unit Tests:** Supports runtime language switching and includes `unittest` coverage in `test_monitor.py`.

## Project Structure
```text
sensorpulse-monitor/
├── main.py            # Bilingual CLI interface for ingestion, anomaly runs, and exports
├── telemetry_engine.py# Ingestion logic, Z-score anomaly detector, & CSV exporter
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
==================================================================================
  SENSORPULSE-MONITOR — IOT TELEMETRY & ANOMALY PIPELINE
  Language: ENGLISH [EN] | Z-Score Threshold: 2.0
==================================================================================

>> DETECTED TELEMETRY ANOMALIES
NODE ID         | METRIC      |      VAL |     MEAN |  Z-SCORE | SEV
---------------------------------------------------------------------------
ESP32-RACK-01   | temperature |    34.50 |    26.64 |    +3.87 | HIGH
ESP32-RACK-01   | temperature |    36.20 |    26.64 |    +4.70 | HIGH
ESP32-RACK-01   | humidity    |    72.00 |    52.49 |    +4.23 | HIGH
ESP8266-PWR-02  | power_w     |   215.00 |   151.08 |    +3.48 | HIGH
ESP8266-PWR-02  | power_w     |   230.00 |   151.08 |    +4.29 | HIGH
---------------------------------------------------------------------------
```
