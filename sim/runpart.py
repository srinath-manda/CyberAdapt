"""Canonical runner generating results/sim_results.json via coupled Rust FFI (sim_integrated.py)."""
from concurrent.futures import ProcessPoolExecutor
import json
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import sim
import sim_integrated

ALL_ARGS = [
    "L1_normal", "L2_legit_brake", "L3_moderate_brake",
    "A1_false_brake", "A2_false_accel", "A3_stealth_ramp", "A4_replay", "A5_forged",
    "J3.0", "J6.0", "J10.0", "J15.0",
]


def _worker(job):
    v, sc, s, j_lim = job
    return v, sc, s, sim_integrated.run(v, sc, s, j_lim=j_lim)


def main():
    part = sys.argv[1:] or ALL_ARGS
    out_path = os.path.join(_HERE, "..", "results", "sim_results.json")
    out = {"main": {}, "jsweep": {}}
    VAR = list(sim.CFG.keys())
    SEEDS = list(range(1, 21))
    t0 = time.time()

    workers = min(16, max(2, os.cpu_count() or 8))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for sc in part:
            if sc.startswith("J"):
                J = float(sc[1:])
                for s2 in ("L1_normal", "L2_legit_brake", "L3_moderate_brake", "A1_false_brake", "A3_stealth_ramp"):
                    jobs = [("CA_full", s2, s, J) for s in SEEDS]
                    out["jsweep"][f"{J}|{s2}"] = [res for _, _, _, res in pool.map(_worker, jobs)]
            else:
                jobs = [(v, sc, s, None) for v in VAR for s in SEEDS]
                by_var = {v: [] for v in VAR}
                for v, _, _, res in pool.map(_worker, jobs):
                    by_var[v].append(res)
                for v in VAR:
                    out["main"][f"{sc}|{v}"] = by_var[v]
            with open(out_path, "w", encoding="utf-8") as fh:
                json.dump(out, fh)
            print(sc, "done", round(time.time() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main()
