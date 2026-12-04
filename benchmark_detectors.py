import argparse
import csv
import json
import math
from pathlib import Path

import telemetry_engine as pulse_engine


def _compute_metrics(tp: int, fp: int, fn: int) -> dict[str, float]:
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if (precision + recall) > 0
        else 0.0
    )
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1_score": round(f1, 4),
    }


def _fallback_z_indices(
    values: list[float],
    mode: str = "global",
    window: int = 6,
    threshold: float = 2.0,
) -> set[int]:
    flagged: set[int] = set()
    if len(values) < 2:
        return flagged

    for idx, val in enumerate(values):
        if mode == "rolling":
            start = max(0, idx - window)
            sample = values[start:idx] if idx > 0 else values[:1]
        else:
            sample = values

        if len(sample) < 2:
            continue
        mean = sum(sample) / len(sample)
        var = sum((x - mean) ** 2 for x in sample) / len(sample)
        std = math.sqrt(var)
        if std == 0.0:
            continue
        z = abs((val - mean) / std)
        if z >= threshold:
            flagged.add(idx)
    return flagged


def _detect_indices_from_engine(
    values: list[float],
    mode: str,
    window: int,
    threshold: float,
) -> set[int]:
    readings = [
        {
            "id": i + 1,
            "timestamp": f"2026-12-05T00:{i:02d}:00Z",
            "node_id": "BENCH-NODE-01",
            "metric": "cpu_load",
            "value": v,
            "unit": "%",
        }
        for i, v in enumerate(values)
    ]

    for fn_name in ("detect_anomalies", "find_anomalies", "analyze_anomalies"):
        fn = getattr(pulse_engine, fn_name, None)
        if not callable(fn):
            continue
        for call in (
            lambda: fn(readings, detector=mode, window=window, threshold=threshold),
            lambda: fn(readings, mode=mode, window=window),
            lambda: fn(readings, mode, window),
        ):
            try:
                out = call()
                items = out.get("anomalies", []) if isinstance(out, dict) else list(out)
                matched: set[int] = set()
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    if "index" in item and isinstance(item["index"], int):
                        matched.add(item["index"])
                    elif "id" in item and isinstance(item["id"], int):
                        matched.add(item["id"] - 1)
                if matched or len(items) == 0:
                    return matched
            except TypeError:
                continue

    return _fallback_z_indices(values, mode=mode, window=window, threshold=threshold)


def build_scenarios() -> dict[str, tuple[list[float], set[int]]]:
    spike_vals = [
        42.0, 43.1, 41.8, 42.5, 43.0, 42.2, 41.9, 42.7,
        94.0, 42.4, 42.1, 43.2, 42.0, 42.6, 41.7, 96.5,
        42.3, 42.8, 42.1, 42.5,
    ]
    spike_ground_truth = {8, 15}

    drift_vals = [
        30.0, 30.5, 31.0, 31.2, 30.8, 31.5,
        45.0, 58.0, 72.0, 86.0, 91.0, 92.0,
        91.5, 92.2, 91.8, 92.0, 91.7, 92.1,
    ]
    drift_ground_truth = {8, 9, 10, 11, 12, 13, 14, 15, 16, 17}

    return {
        "sudden_spike": (spike_vals, spike_ground_truth),
        "gradual_drift": (drift_vals, drift_ground_truth),
    }


def run_benchmark(window: int = 6, threshold: float = 2.0) -> list[dict]:
    scenarios = build_scenarios()
    results: list[dict] = []

    for scenario_name, (values, truth_set) in scenarios.items():
        for mode in ("global", "rolling"):
            pred_set = _detect_indices_from_engine(
                values, mode=mode, window=window, threshold=threshold
            )
            tp = len(pred_set & truth_set)
            fp = len(pred_set - truth_set)
            fn = len(truth_set - pred_set)
            metrics = _compute_metrics(tp, fp, fn)
            results.append(
                {
                    "scenario": scenario_name,
                    "detector": mode,
                    "window": window,
                    "threshold": threshold,
                    "samples": len(values),
                    "expected_anomalies": len(truth_set),
                    "detected_anomalies": len(pred_set),
                    "tp": tp,
                    "fp": fp,
                    "fn": fn,
                    **metrics,
                }
            )
    return results


def print_table(rows: list[dict]) -> None:
    headers = [
        "Scenario",
        "Detector",
        "TP",
        "FP",
        "FN",
        "Precision",
        "Recall",
        "F1",
    ]
    lines = [
        [
            r["scenario"],
            r["detector"],
            str(r["tp"]),
            str(r["fp"]),
            str(r["fn"]),
            f"{r['precision']:.4f}",
            f"{r['recall']:.4f}",
            f"{r['f1_score']:.4f}",
        ]
        for r in rows
    ]
    widths = [
        max(len(h), *(len(row[i]) for row in lines)) for i, h in enumerate(headers)
    ]
    fmt = " | ".join(f"{{:<{w}}}" for w in widths)
    sep = "-+-".join("-" * w for w in widths)
    print(fmt.format(*headers))
    print(sep)
    for row in lines:
        print(fmt.format(*row))


def save_outputs(rows: list[dict], out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "benchmark_zscore.json"
    csv_path = out_dir / "benchmark_zscore.csv"

    json_path.write_text(json.dumps(rows, indent=2), encoding="utf-8")

    fieldnames = list(rows[0].keys()) if rows else []
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return json_path, csv_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Benchmark Global vs Rolling Z-score anomaly detectors"
    )
    parser.add_argument("--window", type=int, default=6, help="Rolling window size (default: 6)")
    parser.add_argument("--threshold", type=float, default=2.0, help="Z-score threshold (default: 2.0)")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("reports"),
        help="Output directory for JSON and CSV reports (default: reports)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    rows = run_benchmark(window=args.window, threshold=args.threshold)
    print_table(rows)
    json_path, csv_path = save_outputs(rows, args.out_dir)
    print(f"\nSaved benchmark artifacts: {json_path}, {csv_path}")


if __name__ == "__main__":
    main()
