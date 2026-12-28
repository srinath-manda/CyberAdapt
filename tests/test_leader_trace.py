"""Unit tests for the optional CSV leader-trace loader using strictly synthetic data."""

import json
import math
import statistics
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sim"))

import sim  # noqa: E402

FIXTURE_CSV = ROOT / "tests" / "fixtures" / "synthetic_openacc_trace.csv"


class TestLeaderTraceLoader(unittest.TestCase):
    def test_synthetic_fixture_skip_rows_and_units(self):
        loaded = sim.load_leader_trace(
            FIXTURE_CSV,
            time_col="Time_ms",
            speed_col="Veh1_Speed_kmh",
            time_unit="ms",
            speed_unit="km/h",
            skip_rows=2,
            max_gap=0.25,
            filter_cutoff_hz=2.0,
        )
        self.assertEqual(loaded["dt"], sim.DT)
        self.assertAlmostEqual(loaded["raw_duration"], 16.0, places=6)
        self.assertEqual(len(loaded["a"]), 1600)
        # 72 km/h == 20.0 m/s initial speed; initial steady cruise has ~0 acceleration.
        self.assertAlmostEqual(loaded["v0"], 20.0, places=3)
        self.assertLess(abs(loaded["a"][0]), 1e-6)
        # Peak deceleration matches ~-4.0 m/s^2 ramp in the synthetic trace.
        self.assertLess(min(loaded["a"]), -3.0)
        self.assertGreater(min(loaded["a"]), -4.5)

    def test_long_gap_rejected_instead_of_interpolated(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as fh:
            tmp_path = Path(fh.name)
            fh.write("t,v\n0.0,15.0\n0.1,15.0\n0.9,15.0\n1.0,15.0\n")
        try:
            with self.assertRaises(ValueError) as ctx:
                sim.load_leader_trace(tmp_path, time_col="t", speed_col="v", max_gap=0.5)
            self.assertIn("exceeds max_gap", str(ctx.exception))
        finally:
            tmp_path.unlink(missing_ok=True)

    def test_lowpass_filter_attenuates_noise_and_keeps_ramp(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as fh:
            tmp_path = Path(fh.name)
            fh.write("t,v\n")
            # Linear deceleration ramp (-2.0 m/s^2) plus 20 Hz jitter (+/- 0.25 m/s) at 100 Hz.
            for k in range(401):
                t = k * 0.01
                v_clean = 25.0 - 2.0 * t
                jitter = 0.25 * math.sin(2.0 * math.pi * 20.0 * t)
                fh.write(f"{t:.3f},{v_clean + jitter:.6f}\n")
        try:
            raw_diff = sim.load_leader_trace(tmp_path, time_col="t", speed_col="v", filter_cutoff_hz=None)
            filtered = sim.load_leader_trace(tmp_path, time_col="t", speed_col="v", filter_cutoff_hz=2.0)
            raw_sd = statistics.pstdev(raw_diff["a"][25:-25])
            filt_sd = statistics.pstdev(filtered["a"][25:-25])
            self.assertGreater(raw_sd, 15.0)
            self.assertLess(filt_sd, 0.25)
            self.assertAlmostEqual(statistics.mean(filtered["a"][25:-25]), -2.0, delta=0.05)
        finally:
            tmp_path.unlink(missing_ok=True)

    def test_follower_initialization_and_closed_loop_run_on_synthetic_csv(self):
        opts = dict(
            time_col="Time_ms",
            speed_col="Veh1_Speed_kmh",
            time_unit="ms",
            speed_unit="km/h",
            skip_rows=2,
            max_gap=0.25,
            filter_cutoff_hz=2.0,
        )
        res = sim.run(
            "CA_full",
            "L1_normal",
            1,
            trace=True,
            cbf=True,
            leader_trace=FIXTURE_CSV,
            leader_trace_opts=opts,
        )
        # First trace point must start near the trace's 20.0 m/s speed and nominal 0.6 s headway gap.
        self.assertAlmostEqual(res["trace"][0][5], 20.0, places=2)
        self.assertAlmostEqual(res["trace"][0][4], sim.D0 + sim.H_NOM * 20.0, delta=0.2)
        self.assertFalse(res["collision"])
        self.assertIsNone(res["first_det"])
        self.assertIsNone(res["rev"])
        self.assertGreaterEqual(res["minw"], 0.95)
        self.assertGreater(res["min_gap"], 5.0)

    def test_scripted_scenarios_identical_to_canonical_results(self):
        sim_results = json.loads((ROOT / "results" / "sim_results.json").read_text(encoding="utf-8"))["main"]
        for key in ("L1_normal|CA_full", "L2_legit_brake|CA_full", "A1_false_brake|CA_full", "A2_false_accel|CA_full", "A2_false_accel|D0_none"):
            sc, cfg = key.split("|")
            expected = sim_results[key][0]
            actual = sim.run(cfg, sc, 1)
            self.assertEqual(actual["collision"], expected["collision"], key)
            self.assertAlmostEqual(actual["min_gap"], expected["min_gap"], places=10, msg=key)
            self.assertAlmostEqual(actual["mean_headway"], expected["mean_headway"], places=10, msg=key)
            self.assertAlmostEqual(actual["minw"], expected["minw"], places=10, msg=key)
            self.assertEqual(actual["first_det"], expected["first_det"], key)
            self.assertEqual(actual["rev"], expected["rev"], key)


if __name__ == "__main__":
    unittest.main()
