import os
import sys
from telemetry_engine import SensorPulseEngine, TelemetryException

RESET = "\033[0m"
BOLD = "\033[1m"
CYAN = "\033[96m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
DIM = "\033[2m"

TEXTS = {
    "EN": {
        "title": "SENSORPULSE-MONITOR — IOT TELEMETRY & ANOMALY PIPELINE",
        "lang": "Language: ENGLISH [EN]",
        "menu": [
            "1. Seed Simulated Sensor Stream (SQLite)",
            "2. Ingest Manual Sensor Reading",
            "3. View Recent Telemetry Readings",
            "4. Run Statistical Anomaly Detection (Z-Score)",
            "5. Export Detected Anomalies to CSV",
            "6. Switch Language (EN <-> ID)",
            "0. Exit"
        ],
        "choose": "Select option: ",
        "prompt_node": "Node ID (e.g., ESP32-RACK-01): ",
        "prompt_metric": "Metric (temperature / humidity / power_w): ",
        "prompt_val": "Sensor value: ",
        "succ_seed": "Inserted simulated telemetry readings:",
        "succ_ingest": "Telemetry reading stored:",
        "succ_export": "Anomaly report exported to:",
        "anom_hdr": "DETECTED TELEMETRY ANOMALIES",
        "no_anom": "No anomalies exceeded the Z-score threshold.",
        "err_num": "Input Error: Please enter a valid number.",
        "err_EMPTY_NODE_ID": "Validation Error: Node ID cannot be empty.",
        "err_INVALID_METRIC": "Validation Error: Metric must be temperature, humidity, or power_w.",
        "err_INVALID_VALUE": "Validation Error: Sensor value must be finite.",
        "err_INSUFFICIENT_SAMPLES": "Validation Error: Samples per metric must be >= 5.",
        "err_NO_READINGS": "Error: No sensor readings found in SQLite database.",
        "err_NO_ANOMALIES_TO_EXPORT": "Error: Run anomaly detection first or no anomalies available to export.",
        "invalid": "Invalid menu selection.",
        "pause": "\nPress [Enter] to continue...",
        "bye": "Exiting SensorPulse-Monitor. Stay sharp!"
    },
    "ID": {
        "title": "SENSORPULSE-MONITOR — PIPELINE TELEMETRI IOT & DETEKSI ANOMALI",
        "lang": "Bahasa: INDONESIA [ID]",
        "menu": [
            "1. Isi Data Simulasi Sensor (SQLite)",
            "2. Input Pembacaan Sensor Manual",
            "3. Lihat Data Telemetri Terbaru",
            "4. Jalankan Deteksi Anomali Statistik (Z-Score)",
            "5. Ekspor Anomali Terdeteksi ke CSV",
            "6. Ganti Bahasa / Switch Language (ID <-> EN)",
            "0. Keluar"
        ],
        "choose": "Pilih menu: ",
        "prompt_node": "Node ID (mis. ESP32-RACK-01): ",
        "prompt_metric": "Metrik (temperature / humidity / power_w): ",
        "prompt_val": "Nilai sensor: ",
        "succ_seed": "Jumlah data simulasi telemetri masuk:",
        "succ_ingest": "Data telemetri tersimpan:",
        "succ_export": "Laporan anomali berhasil diekspor ke:",
        "anom_hdr": "ANOMALI TELEMETRI TERDETEKSI",
        "no_anom": "Tidak ada anomali yang melewati batas Z-score.",
        "err_num": "Error Input: Masukkan angka yang valid.",
        "err_EMPTY_NODE_ID": "Error Validasi: Node ID wajib diisi.",
        "err_INVALID_METRIC": "Error Validasi: Metrik harus temperature, humidity, atau power_w.",
        "err_INVALID_VALUE": "Error Validasi: Nilai sensor harus angka valid.",
        "err_INSUFFICIENT_SAMPLES": "Error Validasi: Jumlah sampel per metrik minimal 5.",
        "err_NO_READINGS": "Error: Belum ada data telemetri di database SQLite.",
        "err_NO_ANOMALIES_TO_EXPORT": "Error: Jalankan deteksi anomali dulu atau belum ada anomali untuk diekspor.",
        "invalid": "Pilihan menu tidak valid.",
        "pause": "\nTekan [Enter] untuk melanjutkan...",
        "bye": "Keluar dari SensorPulse-Monitor. Mantap!"
    }
}


class SensorPulseCLI:
    def __init__(self):
        self.engine = SensorPulseEngine(z_threshold=2.0)
        self.lang = "EN"

    def t(self, key: str):
        return TEXTS[self.lang][key]

    def clear(self):
        os.system("cls" if os.name == "nt" else "clear")

    def pause(self):
        input(f"{DIM}{self.t('pause')}{RESET}")

    def header(self):
        self.clear()
        print(f"{CYAN}{BOLD}{'=' * 82}{RESET}")
        print(f"{CYAN}{BOLD}  {self.t('title')}{RESET}")
        print(f"{YELLOW}  {self.t('lang')} | Z-Score Threshold: {self.engine.z_threshold}{RESET}")
        print(f"{CYAN}{BOLD}{'=' * 82}{RESET}\n")

    def render_readings(self, rows: list):
        print(f"{BOLD}{'ID':<5} | {'TIMESTAMP':<19} | {'NODE ID':<15} | {'METRIC':<12} | {'VALUE':>10}{RESET}")
        print("-" * 74)
        for r in rows:
            print(
                f"{r['id']:<5} | {r['timestamp']:<19} | {r['node_id']:<15} | "
                f"{r['metric']:<12} | {r['value']:>7.2f} {r['unit']}"
            )
        print("-" * 74)

    def render_anomalies(self, events: list):
        print(f"\n{RED}{BOLD}>> {self.t('anom_hdr')}{RESET}")
        if not events:
            print(f"  {GREEN}{self.t('no_anom')}{RESET}")
            return
        print(f"{BOLD}{'NODE ID':<15} | {'METRIC':<11} | {'VAL':>8} | {'MEAN':>8} | {'Z-SCORE':>8} | {'SEV':<6}{RESET}")
        print("-" * 75)
        for ev in events:
            sev_color = RED if ev["severity"] == "HIGH" else YELLOW
            print(
                f"{ev['node_id']:<15} | {ev['metric']:<11} | {ev['value']:>8.2f} | "
                f"{ev['baseline_mean']:>8.2f} | {ev['z_score']:>+8.2f} | {sev_color}{ev['severity']:<6}{RESET}"
            )
        print("-" * 75)

    def run(self):
        try:
            while True:
                self.header()
                for item in self.t("menu"):
                    print(f"  {item}")
                choice = input(f"\n{BOLD}{self.t('choose')}{RESET}").strip()

                try:
                    if choice == "1":
                        count = self.engine.seed_simulated_stream(samples_per_metric=24)
                        print(f"\n{GREEN}{self.t('succ_seed')} {count}{RESET}")
                        self.pause()

                    elif choice == "2":
                        self.header()
                        node_id = input(self.t("prompt_node"))
                        metric = input(self.t("prompt_metric"))
                        val = float(input(self.t("prompt_val")))
                        rec = self.engine.ingest_reading(node_id, metric, val)
                        print(
                            f"\n{GREEN}{self.t('succ_ingest')} [{rec['node_id']}] "
                            f"{rec['metric']} = {rec['value']} {rec['unit']}{RESET}"
                        )
                        self.pause()

                    elif choice == "3":
                        self.header()
                        rows = self.engine.get_recent_readings(limit=20)
                        self.render_readings(rows)
                        self.pause()

                    elif choice == "4":
                        self.header()
                        events = self.engine.detect_anomalies()
                        self.render_anomalies(events)
                        self.pause()

                    elif choice == "5":
                        out = self.engine.export_anomalies_csv()
                        print(f"\n{GREEN}{self.t('succ_export')} {CYAN}{out}{RESET}")
                        self.pause()

                    elif choice == "6":
                        self.lang = "ID" if self.lang == "EN" else "EN"

                    elif choice == "0":
                        print(f"\n{GREEN}{self.t('bye')}{RESET}")
                        sys.exit(0)

                    else:
                        print(f"{RED}{self.t('invalid')}{RESET}")
                        self.pause()

                except ValueError:
                    print(f"\n{RED}{self.t('err_num')}{RESET}")
                    self.pause()
                except TelemetryException as exc:
                    print(f"\n{RED}{self.t(f'err_{exc}')}{RESET}")
                    self.pause()
        finally:
            self.engine.close()


if __name__ == "__main__":
    SensorPulseCLI().run()
