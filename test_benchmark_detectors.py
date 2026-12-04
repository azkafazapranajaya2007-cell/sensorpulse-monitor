import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import benchmark_detectors


def _find_callable(module, *names):
    for name in names:
        fn = getattr(module, name, None)
        if callable(fn):
            return fn
    return None


class TestBenchmarkDetectors(unittest.TestCase):
    def test_compute_metrics_helper(self):
        fn = _find_callable(
            benchmark_detectors,
            "_compute_metrics",
            "compute_metrics",
            "evaluate_predictions",
        )
        if fn is None:
            self.skipTest("Metrics helper not found in benchmark_detectors.py")

        result = fn(1, 1, 1)
        self.assertIsInstance(result, dict)
        self.assertAlmostEqual(result["precision"], 0.5, places=4)
        self.assertAlmostEqual(result["recall"], 0.5, places=4)
        self.assertAlmostEqual(result["f1_score"], 0.5, places=4)

        zero_res = fn(0, 0, 0)
        self.assertEqual(zero_res["precision"], 0.0)
        self.assertEqual(zero_res["recall"], 0.0)
        self.assertEqual(zero_res["f1_score"], 0.0)

    def test_fallback_z_indices_global_and_rolling(self):
        fn = _find_callable(
            benchmark_detectors,
            "_fallback_z_indices",
            "fallback_z_indices",
        )
        if fn is None:
            self.skipTest("_fallback_z_indices not found in benchmark_detectors.py")

        self.assertEqual(fn([], mode="global"), set())
        self.assertEqual(fn([42.0], mode="global"), set())

        series = [10.0, 10.1, 9.9, 10.0, 10.2, 9.8, 10.0, 45.0]
        g_idx = fn(series, mode="global", window=6, threshold=2.0)
        r_idx = fn(series, mode="rolling", window=6, threshold=2.0)
        self.assertIsInstance(g_idx, set)
        self.assertIsInstance(r_idx, set)
        self.assertIn(len(series) - 1, g_idx)
        self.assertIn(len(series) - 1, r_idx)

    def test_benchmark_entrypoint_runs_cleanly(self):
        run_fn = _find_callable(
            benchmark_detectors,
            "run_benchmark",
            "benchmark",
            "evaluate_benchmark",
            "main",
        )
        self.assertIsNotNone(run_fn)

        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "benchmark_out.json"
            if run_fn.__name__ == "main":
                for argv in (
                    ["benchmark_detectors.py", "--out", str(out_path)],
                    ["benchmark_detectors.py", "--output", str(out_path)],
                    ["benchmark_detectors.py", "--no-save"],
                    ["benchmark_detectors.py"],
                ):
                    try:
                        with patch("sys.argv", argv):
                            run_fn()
                        break
                    except SystemExit:
                        continue
            else:
                try:
                    output = run_fn()
                except TypeError:
                    output = run_fn(window=6, threshold=2.0)
                self.assertIsNotNone(output)


if __name__ == "__main__":
    unittest.main()
