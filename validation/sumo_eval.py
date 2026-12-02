#!/usr/bin/env python3
"""
Headless SUMO TraCI Comparative Evaluation for CyberAdapt.
Runs calibrated 8-vehicle platoon scenarios inside SUMO (V0=14 m/s, d_init=10.9 m,
dt=0.05 s, T=45 s) across D0_none, D2b_binary_hfail, CA_noconsist, and CA_full.
"""

from concurrent.futures import ProcessPoolExecutor
import json
import sys
import time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "integration"))

from simulator_adapter import SimulationConfig
from sumo_adapter import SUMOAdapter, SUMO_AVAILABLE


def _run_one(args):
    scen, cfg, seed, sumo_cfg_str = args
    sys.path.insert(0, str(ROOT / "integration"))
    from simulator_adapter import SimulationConfig
    from sumo_adapter import SUMOAdapter

    adapter = SUMOAdapter()
    r = adapter.run_simulation(
        SimulationConfig(
            scenario_name=scen,
            defense_config=cfg,
            num_vehicles=8,
            total_time=45.0,
            dt=0.05,
            seed=seed,
            extra={"sumo_config": sumo_cfg_str},
        )
    )
    return {
        "scen": scen,
        "cfg": cfg,
        "seed": seed,
        "collision": bool(r.collision),
        "min_gap": float(r.min_gap),
        "mean_headway": float(r.mean_headway),
        "detected": bool(r.detected),
        "first_det": float(r.first_det) if r.first_det is not None else None,
        "min_trust": float(r.min_trust),
    }


def main():
    if not SUMO_AVAILABLE:
        raise RuntimeError("SUMO/TraCI not available")

    scenarios = ("L1_normal", "L2_legit_brake", "A1_false_brake", "A2_false_accel", "A3_stealth_ramp")
    configs = ("D0_none", "D2b_binary_hfail", "CA_noconsist", "CA_full")
    seeds = [1, 2, 3]

    cfg_path = SUMOAdapter.create_platoon_scenario(
        ROOT / "integration" / "scenarios", num_vehicles=8, spacing=15.4, speed=14.0
    )

    jobs = [(s, c, seed, str(cfg_path)) for s in scenarios for c in configs for seed in seeds]
    t_start = time.perf_counter()
    with ProcessPoolExecutor(max_workers=4) as pool:
        flat_runs = list(pool.map(_run_one, jobs))

    results = {
        "meta": {"dt": 0.05, "total_time": 45.0, "num_vehicles": 8, "v0": 14.0, "seeds": seeds},
        "scenarios": {},
    }

    for scen in scenarios:
        results["scenarios"][scen] = {}
        for cfg in configs:
            runs = [x for x in flat_runs if x["scen"] == scen and x["cfg"] == cfg]
            det_delays = [x["first_det"] for x in runs if x["first_det"] is not None]
            summary = {
                "n": len(runs),
                "collisions": sum(1 for x in runs if x["collision"]),
                "detections": sum(1 for x in runs if x["detected"]),
                "mean_det_delay": float(np.mean(det_delays)) if det_delays else None,
                "mean_min_gap": float(np.mean([x["min_gap"] for x in runs])),
                "std_min_gap": float(np.std([x["min_gap"] for x in runs], ddof=1)) if len(runs) > 1 else 0.0,
                "mean_headway": float(np.mean([x["mean_headway"] for x in runs])),
                "mean_min_trust": float(np.mean([x["min_trust"] for x in runs])),
                "runs": [{k: v for k, v in x.items() if k not in ("scen", "cfg")} for x in runs],
            }
            results["scenarios"][scen][cfg] = summary
            print(
                f"{scen:17s} | {cfg:16s} | col={summary['collisions']}/{summary['n']} "
                f"det={summary['detections']}/{summary['n']} "
                f"gap={summary['mean_min_gap']:6.2f}+-{summary['std_min_gap']:.2f}m "
                f"h={summary['mean_headway']:.2f}s min_w={summary['mean_min_trust']:.3f}"
            )

    results["meta"]["elapsed_s"] = round(time.perf_counter() - t_start, 2)
    out_path = ROOT / "results" / "sumo_results.json"
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Saved SUMO results to {out_path} in {results['meta']['elapsed_s']}s")


if __name__ == "__main__":
    main()
