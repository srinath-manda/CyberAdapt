#!/usr/bin/env python3
"""
Bounded-CUSUM Sub-Threshold Drift Detection Evaluation.
Tests whether augmenting CA_full with a two-sided CUSUM accumulator over
consistency and Doppler residuals catches sustained sub-threshold bias (Proposition 7)
while preserving zero false positives / collisions across L1, L2, L3.
"""

import json
import math
import sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sim"))
import sim


def summarize(runs):
    det_delays = [r["first_det"] for r in runs if r["first_det"] is not None]
    return {
        "n": len(runs),
        "collisions": sum(1 for r in runs if r["collision"]),
        "detections": sum(1 for r in runs if r["first_det"] is not None),
        "revocations": sum(1 for r in runs if r["rev"] is not None),
        "mean_det_delay": float(np.mean(det_delays)) if det_delays else None,
        "mean_min_gap": float(np.mean([r["min_gap"] for r in runs])),
        "std_min_gap": float(np.std([r["min_gap"] for r in runs])),
        "mean_headway": float(np.mean([r["mean_headway"] for r in runs])),
        "min_w": float(np.mean([r["minw"] for r in runs])),
    }


def make_injector(kind: str, mag: float, t_start: float = 20.0):
    if kind == "constant":
        return lambda t: mag if t >= t_start else 0.0
    if kind == "ramp":
        return lambda t: min(mag, (mag / 10.0) * (t - t_start)) if t >= t_start else 0.0
    if kind == "sine":
        return lambda t: mag * math.sin(2.0 * math.pi * 0.1 * (t - t_start)) if t >= t_start else 0.0
    raise ValueError(kind)


def main():
    out = {"nominal_and_attacks": {}, "subthreshold": {}}

    print("=" * 72)
    print("BOUNDED-CUSUM SUB-THRESHOLD DRIFT EVALUATION")
    print("=" * 72)

    print("\n[1/2] Nominal & Standard Scenarios (20 seeds each: L1-L3, A1-A3)...")
    seeds20 = list(range(1, 21))
    for scen in ("L1_normal", "L2_legit_brake", "L3_moderate_brake", "A1_false_brake", "A2_false_accel", "A3_stealth_ramp"):
        out["nominal_and_attacks"][scen] = {}
        for label, use_cusum in (("CA_full", False), ("CA_cusum", True)):
            runs = [sim.run("CA_full", scen, s, cusum=use_cusum) for s in seeds20]
            st = summarize(runs)
            out["nominal_and_attacks"][scen][label] = st
            print(
                f"  {scen:17s} | {label:8s}: coll={st['collisions']:2d}/20, "
                f"det={st['detections']:2d}/20, rev={st['revocations']:2d}/20, "
                f"gap={st['mean_min_gap']:6.2f}m, min_w={st['min_w']:.3f}"
            )

    print("\n[2/2] Sub-Threshold Bounded Bias Attacks (10 seeds each, t>=20s)...")
    seeds10 = list(range(1, 11))
    for kind in ("constant", "ramp", "sine"):
        out["subthreshold"][kind] = {}
        for mag in (0.4, 0.6, 1.0, 1.4):
            inj = make_injector(kind, mag)
            out["subthreshold"][kind][str(mag)] = {}
            for label, use_cusum in (("CA_full", False), ("CA_cusum", True)):
                runs = [sim.run("CA_full", "L1_normal", s, attack_injector=inj, cusum=use_cusum) for s in seeds10]
                st = summarize(runs)
                out["subthreshold"][kind][str(mag)][label] = st
                dstr = f"{st['mean_det_delay']:.2f}s" if st["mean_det_delay"] is not None else "--"
                print(
                    f"  {kind:8s} bias={mag:3.1f} | {label:8s}: det={st['detections']:2d}/10 ({dstr:>6s}), "
                    f"rev={st['revocations']:2d}/10, gap={st['mean_min_gap']:5.2f}m, min_w={st['min_w']:.3f}"
                )

    dst = ROOT / "results" / "cusum_results.json"
    dst.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\nSaved: {dst}")


if __name__ == "__main__":
    main()
