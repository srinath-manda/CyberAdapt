#!/usr/bin/env python3
"""
Out-of-Sample Generalization Study for CyberAdapt.
Evaluates CyberAdapt with fixed parameters (J_lim=10.0 m/s^3) across unseen
cruise speeds, platoon sizes, and attacker positions without retuning.
"""

import json
import sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sim"))
import sim


def summarize(runs):
    return {
        "n": len(runs),
        "collisions": sum(1 for r in runs if r["collision"]),
        "detections": sum(1 for r in runs if r["first_det"] is not None),
        "revocations": sum(1 for r in runs if r["rev"] is not None),
        "mean_min_gap": float(np.mean([r["min_gap"] for r in runs])),
        "std_min_gap": float(np.std([r["min_gap"] for r in runs])),
        "min_w": float(np.mean([r["minw"] for r in runs])),
    }


def main():
    seeds = list(range(1, 11))
    out = {
        "speed_sweep": {},
        "platoon_size_sweep": {},
        "attacker_position_sweep": {},
    }

    print("=" * 72)
    print("OUT-OF-SAMPLE GENERALIZATION STUDY (J_lim = 10.0 fixed)")
    print("=" * 72)

    # 1. Speed generalization across legitimate severe braking (L2) and attack (A2)
    print("\n[1/3] Cruise Speed Generalization (V0 in {10, 14, 22, 28} m/s)...")
    for v0 in (10.0, 14.0, 22.0, 28.0):
        out["speed_sweep"][str(v0)] = {}
        for scen in ("L2_legit_brake", "A2_false_accel"):
            out["speed_sweep"][str(v0)][scen] = {}
            for cfg in ("D0_none", "D2b_binary_hfail", "CA_full"):
                runs = [sim.run(cfg, scen, s, v0=v0) for s in seeds]
                st = summarize(runs)
                out["speed_sweep"][str(v0)][scen][cfg] = st
                print(
                    f"  V0={v0:4.1f} | {scen:14s} | {cfg:16s}: "
                    f"coll={st['collisions']:2d}/10, det={st['detections']:2d}/10, "
                    f"rev={st['revocations']:2d}/10, gap={st['mean_min_gap']:6.2f}m"
                )

    # 2. Platoon size generalization
    print("\n[2/3] Platoon Size Generalization (N in {5, 8, 12})...")
    for nv in (5, 8, 12):
        out["platoon_size_sweep"][str(nv)] = {}
        for scen in ("L2_legit_brake", "A2_false_accel", "A3_stealth_ramp"):
            out["platoon_size_sweep"][str(nv)][scen] = {}
            for cfg in ("D0_none", "CA_full"):
                runs = [sim.run(cfg, scen, s, num_vehicles=nv) for s in seeds]
                st = summarize(runs)
                out["platoon_size_sweep"][str(nv)][scen][cfg] = st
                print(
                    f"  N={nv:2d}    | {scen:15s} | {cfg:8s}: "
                    f"coll={st['collisions']:2d}/10, det={st['detections']:2d}/10, "
                    f"gap={st['mean_min_gap']:6.2f}m"
                )

    # 3. Attacker position generalization (including leader veh 0)
    print("\n[3/3] Attacker Position Generalization (attacker_idx in {0, 1, 2, 4})...")
    for idx in (0, 1, 2, 4):
        out["attacker_position_sweep"][str(idx)] = {}
        for scen in ("A1_false_brake", "A2_false_accel", "A3_stealth_ramp"):
            out["attacker_position_sweep"][str(idx)][scen] = {}
            for cfg in ("D0_none", "CA_full"):
                runs = [sim.run(cfg, scen, s, attacker_idx=idx) for s in seeds]
                st = summarize(runs)
                out["attacker_position_sweep"][str(idx)][scen][cfg] = st
                print(
                    f"  atk={idx}   | {scen:15s} | {cfg:8s}: "
                    f"coll={st['collisions']:2d}/10, det={st['detections']:2d}/10, "
                    f"gap={st['mean_min_gap']:6.2f}m"
                )

    dst = ROOT / "results" / "out_of_sample_results.json"
    dst.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\nSaved: {dst}")


if __name__ == "__main__":
    main()
