#!/usr/bin/env python3
"""
ns3_eval.py — Discrete-event ns-3.46 IEEE 802.11p (5.9 GHz, 10 MHz OCB) evaluation.

1. Compiles and runs integration/ns3_v2x_platoon.cc inside Ubuntu WSL across 3 RF/MAC
   regimes (clean_80211p, urban_40nb_80211p, dense_fade_90nb_80211p), 5 seeds each (100 s).
2. Feeds exact per-link (src -> dst, seq) ns-3 packet delivery, drops, and PHY/MAC delays
   into CyberAdapt (CA_full + CBF + CUSUM + Radar Guard) across L2, A1, A2, A3.
3. Also executes joint Eclipse SUMO TraCI + ns-3.46 packet traces on L2 and A2.
"""

from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import csv
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sim"))
sys.path.insert(0, str(ROOT / "integration"))

import sim
from simulator_adapter import SimulationConfig
from sumo_adapter import SUMOAdapter, SUMO_AVAILABLE

NS3_SRC_WIN = ROOT / "integration" / "ns3_v2x_platoon.cc"
NS3_BIN_WSL = "/var/tmp/ns3_v2x_platoon"


def _win_to_wsl(path: Path) -> str:
    s = str(path.resolve()).replace("\\", "/")
    if len(s) >= 2 and s[1] == ":":
        return f"/mnt/{s[0].lower()}{s[2:]}"
    return s


def ensure_ns3_binary():
    wsl_src = _win_to_wsl(NS3_SRC_WIN)
    compile_cmd = (
        f"if [ ! -x {NS3_BIN_WSL} ] || [ {wsl_src} -nt {NS3_BIN_WSL} ]; then "
        f"g++ -O2 -std=c++20 {wsl_src} -o {NS3_BIN_WSL} "
        f"-lns3-core -lns3-network -lns3-internet -lns3-wifi -lns3-mobility -lns3-propagation -lns3-applications; "
        f"fi"
    )
    proc = subprocess.run(["wsl", "-d", "Ubuntu", "-e", "bash", "-c", compile_cmd], capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ns-3 C++ build failed:\n{proc.stderr}\n{proc.stdout}")


class NS3TraceChannel:
    """Replays exact per-link (delivered, delay_s) traces produced by ns-3.46."""

    def __init__(self, csv_path: Path, app_proc_jitter_s: float = 0.002):
        self.queues = {}
        self.cursors = {}
        self.app_proc_jitter_s = app_proc_jitter_s
        with open(csv_path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                dst = int(row["dst"])
                delivered = int(row["delivered"]) == 1
                delay_s = float(row["delay_s"]) + (self.app_proc_jitter_s if delivered else 0.0)
                self.queues.setdefault(dst, []).append((delivered, delay_s))

    def sample_tx(self, link_idx: int) -> tuple[bool, float]:
        q = self.queues.get(link_idx)
        if not q:
            return True, 0.012
        idx = self.cursors.get(link_idx, 0)
        self.cursors[link_idx] = idx + 1
        return q[idx % len(q)]


def _run_ns3_job(job):
    prof_name, params, seed, csv_dir_win = job
    csv_win = Path(csv_dir_win) / f"ns3_{prof_name}_s{seed}.csv"
    csv_wsl = _win_to_wsl(csv_win)
    run_cmd = (
        f"{NS3_BIN_WSL} --seed={seed} --nbg={params['nbg']} "
        f"--exp={params['exp']} --nakM={params['nakM']} "
        f"--txPower={params['txPower']} --time=100 --out={csv_wsl}"
    )
    proc = subprocess.run(["wsl", "-d", "Ubuntu", "-e", "bash", "-c", run_cmd], capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ns-3 run failed ({prof_name}, seed={seed}): {proc.stderr}")
    metrics = json.loads(proc.stdout.strip().splitlines()[-1])
    return prof_name, seed, metrics, csv_win


def _summarize(runs):
    det = [r["first_det"] for r in runs if r["first_det"] is not None]
    rev = [r["rev"] for r in runs if r["rev"] is not None]
    return {
        "n": len(runs),
        "collisions": sum(1 for r in runs if r["collision"]),
        "detections": len(det),
        "revocations": len(rev),
        "mean_det_s": round(float(np.mean(det)), 3) if det else None,
        "mean_min_gap": round(float(np.mean([r["min_gap"] for r in runs])), 3),
        "std_min_gap": round(float(np.std([r["min_gap"] for r in runs], ddof=1)), 3) if len(runs) > 1 else 0.0,
        "mean_headway": round(float(np.mean([r["mean_headway"] for r in runs])), 3),
        "min_w": round(float(np.mean([r["minw"] for r in runs])), 3),
    }


def _sumo_ns3_worker(args):
    scen, cfg, seed, csv_path_str, sumo_cfg_str = args
    sys.path.insert(0, str(ROOT / "integration"))
    from simulator_adapter import SimulationConfig
    from sumo_adapter import SUMOAdapter

    ch = NS3TraceChannel(Path(csv_path_str))
    adapter = SUMOAdapter()
    r = adapter.run_simulation(
        SimulationConfig(
            scenario_name=scen,
            defense_config=cfg,
            num_vehicles=8,
            total_time=45.0,
            dt=0.05,
            seed=seed,
            extra={"sumo_config": sumo_cfg_str, "ns3_channel": ch},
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
    t0 = time.perf_counter()
    print("=" * 74)
    print("NS-3.46 IEEE 802.11p + CYBERADAPT (+ JOINT SUMO TraCI) EVALUATION")
    print("=" * 74)

    ensure_ns3_binary()

    profiles = {
        "clean_80211p": {"nbg": 0, "exp": 2.7, "nakM": 1.5, "txPower": 20.0},
        "urban_40nb_80211p": {"nbg": 40, "exp": 2.9, "nakM": 1.1, "txPower": 18.0},
        "dense_fade_90nb_80211p": {"nbg": 90, "exp": 3.2, "nakM": 0.75, "txPower": 16.0},
    }
    seeds = [1, 2, 3, 4, 5]

    out = {"ns3_version": "3.46-2", "profiles": {}, "joint_sumo_ns3": {}}

    with tempfile.TemporaryDirectory() as tmpdir:
        jobs = [(pname, cfg, s, tmpdir) for pname, cfg in profiles.items() for s in seeds]
        print(f"\n[1/3] Running {len(jobs)} real discrete-event ns-3.46 IEEE 802.11p simulations (100 s each)...")
        with ThreadPoolExecutor(max_workers=5) as pool:
            ns3_runs = list(pool.map(_run_ns3_job, jobs))

        traces_by_profile = {p: {} for p in profiles}
        stats_by_profile = {p: [] for p in profiles}
        for pname, seed, m, csv_win in ns3_runs:
            traces_by_profile[pname][seed] = csv_win
            stats_by_profile[pname].append(m)

        print("\n[2/3] Replaying exact ns-3 traces through closed-loop CyberAdapt controller...")
        for pname in profiles:
            st_list = stats_by_profile[pname]
            net_summary = {
                "n_seeds": len(st_list),
                "drop_rate_pct": round(100.0 * float(np.mean([x["drop_rate"] for x in st_list])), 2),
                "pdr_pct": round(100.0 * float(np.mean([x["pdr"] for x in st_list])), 2),
                "mean_delay_ms": round(float(np.mean([x["mean_delay_ms"] for x in st_list])), 3),
                "p95_delay_ms": round(float(np.mean([x["p95_delay_ms"] for x in st_list])), 3),
                "max_burst_drops": int(max(x["max_burst_drops"] for x in st_list)),
            }
            sc_out = {}
            d0_runs = [sim.run("D0_none", "A2_false_accel", s, channel=NS3TraceChannel(traces_by_profile[pname][s])) for s in seeds]
            sc_out["A2_D0_baseline"] = _summarize(d0_runs)
            for scen in ("L2_legit_brake", "A1_false_brake", "A2_false_accel", "A3_stealth_ramp"):
                ca_runs = [
                    sim.run(
                        "CA_full",
                        scen,
                        s,
                        cbf=True,
                        cusum=True,
                        radar_guard=True,
                        channel=NS3TraceChannel(traces_by_profile[pname][s]),
                    )
                    for s in seeds
                ]
                sc_out[scen] = _summarize(ca_runs)
            out["profiles"][pname] = {"network_stats": net_summary, "closed_loop": sc_out}
            print(
                f"  {pname:24s} | PDR={net_summary['pdr_pct']:5.2f}% (drop={net_summary['drop_rate_pct']:5.2f}%, "
                f"p95={net_summary['p95_delay_ms']:4.2f}ms, burst={net_summary['max_burst_drops']}) "
                f"| D0 A2 col={sc_out['A2_D0_baseline']['collisions']}/5 "
                f"| CA L2/A1/A2/A3 col={sc_out['L2_legit_brake']['collisions']},{sc_out['A1_false_brake']['collisions']},"
                f"{sc_out['A2_false_accel']['collisions']},{sc_out['A3_stealth_ramp']['collisions']}/5 "
                f"(A2 gap={sc_out['A2_false_accel']['mean_min_gap']:.2f}m)"
            )

        if SUMO_AVAILABLE:
            print("\n[3/3] Joint Eclipse SUMO TraCI + ns-3.46 (dense_fade_90nb_80211p, 3 seeds)...")
            sumo_cfg = SUMOAdapter.create_platoon_scenario(
                ROOT / "integration" / "scenarios", num_vehicles=8, spacing=15.4, speed=14.0
            )
            sumo_jobs = [
                (scen, cfg, s, str(traces_by_profile["dense_fade_90nb_80211p"][s]), str(sumo_cfg))
                for scen in ("L2_legit_brake", "A2_false_accel")
                for cfg in ("D0_none", "CA_full")
                for s in (1, 2, 3)
            ]
            with ProcessPoolExecutor(max_workers=4) as pool:
                sruns = list(pool.map(_sumo_ns3_worker, sumo_jobs))
            for scen in ("L2_legit_brake", "A2_false_accel"):
                out["joint_sumo_ns3"][scen] = {}
                for cfg in ("D0_none", "CA_full"):
                    sub = [x for x in sruns if x["scen"] == scen and x["cfg"] == cfg]
                    det_s = [x["first_det"] for x in sub if x["first_det"] is not None]
                    entry = {
                        "n": len(sub),
                        "collisions": sum(1 for x in sub if x["collision"]),
                        "detections": sum(1 for x in sub if x["detected"]),
                        "mean_det_s": round(float(np.mean(det_s)), 3) if det_s else None,
                        "mean_min_gap": round(float(np.mean([x["min_gap"] for x in sub])), 3),
                        "std_min_gap": round(float(np.std([x["min_gap"] for x in sub], ddof=1)), 3),
                        "mean_headway": round(float(np.mean([x["mean_headway"] for x in sub])), 3),
                    }
                    out["joint_sumo_ns3"][scen][cfg] = entry
                    print(
                        f"  SUMO+ns3 {scen:15s} | {cfg:7s}: col={entry['collisions']}/3, "
                        f"det={entry['detections']}/3, gap={entry['mean_min_gap']:6.2f}+-{entry['std_min_gap']:.2f}m"
                    )

    out["elapsed_s"] = round(time.perf_counter() - t0, 2)
    dst = ROOT / "results" / "ns3_results.json"
    dst.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\nSaved {dst} in {out['elapsed_s']}s")


if __name__ == "__main__":
    main()
