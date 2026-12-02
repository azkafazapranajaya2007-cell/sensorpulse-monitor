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
        "title": "SENSORPULSE-MONITOR — SYSTEM & IOT TELEMETRY ANOMALY PIPELINE",
        "lang": "Language: ENGLISH [EN]",
        "menu": [
            "1. Sample Live Ubuntu System Telemetry (CPU Load / RAM / Temp)",
            "2. Seed Simulated Sensor Stream (SQLite)",
            "3. Ingest Manual Telemetry Reading",
            "4. View Recent Telemetry Readings",
            "5. View Metric Summary (Count / Min / Mean / Max / Latest / Delta)",
            "6. View Metric Health Status (OK / WATCH / ALERT)",
            "7. Run Anomaly Detection — Global Z-Score",
            "8. Run Anomaly Detection — Rolling Z-Score (Window=6)",
            "9. Evaluate Detectors (Precision / Recall / F1-Score)",
            "10. Export Detected Anomalies to CSV",
            "11. Switch Language (EN <-> ID)",
            "0. Exit"
        ],
        "choose": "Select option: ",
        "prompt_samples": "Number of snapshots to capture (1-60, default 5): ",
        "prompt_node": "Node ID (e.g., UBUNTU-HOST-01): ",
        "prompt_metric": "Metric (cpu_load / memory_pct / cpu_temp_c / temperature / humidity / power_w): ",
        "prompt_val": "Reading value: ",
        "succ_host": "Captured live Ubuntu telemetry records:",
        "succ_seed": "Inserted simulated telemetry readings:",
        "succ_ingest": "Telemetry reading stored:",
        "succ_export": "Anomaly report exported to:",
        "sum_hdr": "TELEMETRY METRIC SUMMARY",
        "hlth_hdr": "LATEST TELEMETRY HEALTH STATUS",
        "eval_hdr": "DETECTOR EVALUATION BENCHMARK",
        "anom_hdr": "DETECTED TELEMETRY ANOMALIES",
        "no_anom": "No anomalies exceeded the Z-score threshold.",
        "err_num": "Input Error: Please enter a valid number.",
        "err_EMPTY_NODE_ID": "Validation Error: Node ID cannot be empty.",
        "err_INVALID_METRIC": "Validation Error: Unsupported metric name.",
        "err_INVALID_VALUE": "Validation Error: Reading value must be finite.",
        "err_INVALID_SAMPLE_COUNT": "Validation Error: Snapshot count must be between 1 and 60.",
        "err_INSUFFICIENT_SAMPLES": "Validation Error: Samples per metric must be >= 5.",
        "err_INVALID_WINDOW_SIZE": "Validation Error: Rolling window size must be >= 3.",
        "err_INVALID_METHOD": "Validation Error: Unsupported detection method.",
        "err_NO_READINGS": "Error: No telemetry readings found in SQLite database.",
        "err_NO_ANOMALIES_TO_EXPORT": "Error: Run anomaly detection first or no anomalies available to export.",
        "invalid": "Invalid menu selection.",
        "pause": "\nPress [Enter] to continue...",
        "bye": "Exiting SensorPulse-Monitor. Stay sharp!"
    },
    "ID": {
        "title": "SENSORPULSE-MONITOR — PIPELINE TELEMETRI SISTEM & DETEKSI ANOMALI",
        "lang": "Bahasa: INDONESIA [ID]",
        "menu": [
            "1. Ambil Data Telemetri Laptop Ubuntu Langsung (CPU Load / RAM / Suhu)",
            "2. Isi Data Simulasi Sensor (SQLite)",
            "3. Input Pembacaan Telemetri Manual",
            "4. Lihat Data Telemetri Terbaru",
            "5. Lihat Ringkasan Metrik (Jumlah / Min / Rata-rata / Maks / Terakhir / Delta)",
            "6. Cek Status Kondisi Metrik (OK / WATCH / ALERT)",
            "7. Deteksi Anomali — Global Z-Score",
            "8. Deteksi Anomali — Rolling Z-Score (Window=6)",
            "9. Evaluasi Detektor (Precision / Recall / F1-Score)",
            "10. Ekspor Anomali Terdeteksi ke CSV",
            "11. Ganti Bahasa / Switch Language (ID <-> EN)",
            "0. Keluar"
        ],
        "choose": "Pilih menu: ",
        "prompt_samples": "Jumlah snapshot yang diambil (1-60, default 5): ",
        "prompt_node": "Node ID (mis. UBUNTU-HOST-01): ",
        "prompt_metric": "Metrik (cpu_load / memory_pct / cpu_temp_c / temperature / humidity / power_w): ",
        "prompt_val": "Nilai pembacaan: ",
        "succ_host": "Berhasil merekam data telemetri Ubuntu:",
        "succ_seed": "Jumlah data simulasi telemetri masuk:",
        "succ_ingest": "Data telemetri tersimpan:",
        "succ_export": "Laporan anomali berhasil diekspor ke:",
        "sum_hdr": "RINGKASAN STATISTIK METRIK TELEMETRI",
        "hlth_hdr": "STATUS KONDISI METRIK TERAKHIR",
        "eval_hdr": "EVALUASI PERBANDINGAN METODE DETEKSI",
        "anom_hdr": "ANOMALI TELEMETRI TERDETEKSI",
        "no_anom": "Tidak ada anomali yang melewati batas Z-score.",
        "err_num": "Error Input: Masukkan angka yang valid.",
        "err_EMPTY_NODE_ID": "Error Validasi: Node ID wajib diisi.",
        "err_INVALID_METRIC": "Error Validasi: Nama metrik tidak dikenali.",
        "err_INVALID_VALUE": "Error Validasi: Nilai pembacaan harus angka valid.",
        "err_INVALID_SAMPLE_COUNT": "Error Validasi: Jumlah snapshot harus antara 1 sampai 60.",
        "err_INSUFFICIENT_SAMPLES": "Error Validasi: Jumlah sampel per metrik minimal 5.",
        "err_INVALID_WINDOW_SIZE": "Error Validasi: Ukuran rolling window minimal 3.",
        "err_INVALID_METHOD": "Error Validasi: Metode deteksi tidak dikenali.",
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
        print(f"{CYAN}{BOLD}{'=' * 84}{RESET}")
        print(f"{CYAN}{BOLD}  {self.t('title')}{RESET}")
        print(f"{YELLOW}  {self.t('lang')} | Z-Score Threshold: {self.engine.z_threshold}{RESET}")
        print(f"{CYAN}{BOLD}{'=' * 84}{RESET}\n")

    def render_readings(self, rows: list):
        print(f"{BOLD}{'ID':<5} | {'TIMESTAMP':<19} | {'NODE ID':<18} | {'METRIC':<12} | {'VALUE':>10}{RESET}")
        print("-" * 78)
        for r in rows:
            print(
                f"{r['id']:<5} | {r['timestamp']:<19} | {r['node_id']:<18} | "
                f"{r['metric']:<12} | {r['value']:>6.2f} {r['unit']}"
            )
        print("-" * 78)

    def render_summary(self, rows: list):
        print(f"{GREEN}{BOLD}>> {self.t('sum_hdr')}{RESET}")
        print(
            f"{BOLD}{'METRIC':<13} | {'CNT':>4} | {'MIN':>7} | {'MEAN':>7} | "
            f"{'MAX':>7} | {'LATEST':>7} | {'DELTA':>8} | {'UNIT':<5}{RESET}"
        )
        print("-" * 82)
        for s in rows:
            delta_color = GREEN if s["delta"] <= 0 else YELLOW
            print(
                f"{s['metric']:<13} | {s['count']:>4} | {s['min']:>7.2f} | "
                f"{s['mean']:>7.2f} | {s['max']:>7.2f} | {s['latest']:>7.2f} | "
                f"{delta_color}{s['delta']:>+8.2f}{RESET} | {s['unit']:<5}"
            )
        print("-" * 82)

    def render_health(self, rows: list):
        print(f"{CYAN}{BOLD}>> {self.t('hlth_hdr')}{RESET}")
        print(f"{BOLD}{'METRIC':<13} | {'LATEST':>8} | {'DELTA':>8} | {'UNIT':<5} | {'STATUS':<7}{RESET}")
        print("-" * 58)
        for h in rows:
            st = h["status"]
            st_color = GREEN if st == "OK" else (YELLOW if st == "WATCH" else RED)
            print(
                f"{h['metric']:<13} | {h['latest']:>8.2f} | {h['delta']:>+8.2f} | "
                f"{h['unit']:<5} | {st_color}{st:<7}{RESET}"
            )
        print("-" * 58)

    def render_evaluation(self, rows: list):
        print(f"{CYAN}{BOLD}>> {self.t('eval_hdr')}{RESET}")
        print(
            f"{BOLD}{'DETECTOR':<20} | {'TP':>3} | {'FP':>3} | {'FN':>3} | "
            f"{'PREC':>7} | {'REC':>7} | {'F1':>7}{RESET}"
        )
        print("-" * 74)
        for r in rows:
            print(
                f"{r['detector']:<20} | {r['tp']:>3} | {r['fp']:>3} | {r['fn']:>3} | "
                f"{r['precision']:>7.4f} | {r['recall']:>7.4f} | {GREEN}{r['f1_score']:>7.4f}{RESET}"
            )
        print("-" * 74)

    def render_anomalies(self, events: list):
        print(f"\n{RED}{BOLD}>> {self.t('anom_hdr')}{RESET}")
        if not events:
            print(f"  {GREEN}{self.t('no_anom')}{RESET}")
            return
        print(f"{BOLD}{'NODE ID':<18} | {'METRIC':<11} | {'VAL':>8} | {'MEAN':>8} | {'Z-SCORE':>8} | {'SEV':<6}{RESET}")
        print("-" * 78)
        for ev in events:
            sev_color = RED if ev["severity"] == "HIGH" else YELLOW
            print(
                f"{ev['node_id']:<18} | {ev['metric']:<11} | {ev['value']:>8.2f} | "
                f"{ev['baseline_mean']:>8.2f} | {ev['z_score']:>+8.2f} | {sev_color}{ev['severity']:<6}{RESET}"
            )
        print("-" * 78)

    def run(self):
        try:
            while True:
                self.header()
                for item in self.t("menu"):
                    print(f"  {item}")
                choice = input(f"\n{BOLD}{self.t('choose')}{RESET}").strip()

                try:
                    if choice == "1":
                        raw = input(f"\n{self.t('prompt_samples')}").strip()
                        count = int(raw) if raw else 5
                        recs = self.engine.sample_local_host(samples=count, interval_sec=0.4)
                        print(f"\n{GREEN}{self.t('succ_host')} {len(recs)}{RESET}")
                        self.render_readings(recs)
                        self.pause()

                    elif choice == "2":
                        count = self.engine.seed_simulated_stream(samples_per_metric=24)
                        print(f"\n{GREEN}{self.t('succ_seed')} {count}{RESET}")
                        self.pause()

                    elif choice == "3":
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

                    elif choice == "4":
                        self.header()
                        rows = self.engine.get_recent_readings(limit=20)
                        self.render_readings(rows)
                        self.pause()

                    elif choice == "5":
                        self.header()
                        summary = self.engine.get_metric_summary()
                        self.render_summary(summary)
                        self.pause()

                    elif choice == "6":
                        self.header()
                        statuses = self.engine.get_health_status()
                        self.render_health(statuses)
                        self.pause()

                    elif choice == "7":
                        self.header()
                        events = self.engine.detect_anomalies(method="global")
                        self.render_anomalies(events)
                        self.pause()

                    elif choice == "8":
                        self.header()
                        events = self.engine.detect_anomalies(method="rolling", window=6)
                        self.render_anomalies(events)
                        self.pause()

                    elif choice == "9":
                        self.header()
                        metrics_eval = self.engine.evaluate_detectors(window=6)
                        self.render_evaluation(metrics_eval)
                        self.pause()

                    elif choice == "10":
                        out = self.engine.export_anomalies_csv()
                        print(f"\n{GREEN}{self.t('succ_export')} {CYAN}{out}{RESET}")
                        self.pause()

                    elif choice == "11":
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
