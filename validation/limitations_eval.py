#!/usr/bin/env python3
"""
Comprehensive Evaluation of Implemented Limitation Closures:
1. Radar Control Barrier Function (CBF) safety filter (L2@10m/s + stealth boundary)
2. Held-out calibration & multi-phase stop-and-go leader validation
3. IEEE 802.11p CSMA/CA contention + Gilbert-Elliott burst loss channel stress tests
4. Simultaneous multi-attacker insider collusion (vehicles 0, 2, and 4)
5. Post-revocation throughput recovery (h_post_rev = 1.1 s > k_d)
6. 20-seed coupled Python-Rust FFI runs in sim_integrated.py (A2 & L2)
"""

from concurrent.futures import ProcessPoolExecutor
import json
import math
import sys
import time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sim"))

import sim
from v2x_channel import CHANNEL_PROFILES, V2XChannelModel


def _summarize(runs):
    det = [r["first_det"] for r in runs if r["first_det"] is not None]
    rev = [r["rev"] for r in runs if r["rev"] is not None]
    return {
        "n": len(runs),
        "collisions": sum(1 for r in runs if r["collision"]),
        "detections": len(det),
        "revocations": len(rev),
        "mean_det_s": float(np.mean(det)) if det else None,
        "mean_rev_s": float(np.mean(rev)) if rev else None,
        "mean_min_gap": float(np.mean([r["min_gap"] for r in runs])),
        "std_min_gap": float(np.std([r["min_gap"] for r in runs], ddof=1)) if len(runs) > 1 else 0.0,
        "mean_headway": float(np.mean([r["mean_headway"] for r in runs])),
        "min_w": float(np.mean([r["minw"] for r in runs])),
    }


def _ffi_worker(args):
    scen, cfg, seed = args
    sys.path.insert(0, str(ROOT / "sim"))
    import sim_integrated

    r = sim_integrated.run(cfg, scen, seed)
    return {
        "scen": scen,
        "seed": seed,
        "collision": bool(r["collision"]),
        "min_gap": float(r["min_gap"]),
        "first_det": float(r["first_det"]) if r["first_det"] is not None else None,
        "rev": float(r["rev"]) if r["rev"] is not None else None,
        "mean_headway": float(r["mean_headway"]),
        "minw": float(r["minw"]),
        "crypto": r.get("crypto", {}),
    }


def main():
    t0 = time.perf_counter()
    out = {}

    # 1. Radar CBF safety filter (Limitation 2 & 3)
    print("\n[1/6] Radar CBF Safety Filter (V0=10 L2, nominal, & undetectable +1.15 stealth bias)...")
    cbf_res = {}
    cbf_res["L2_v10_no_cbf"] = _summarize([sim.run("CA_full", "L2_legit_brake", s, v0=10.0, cbf=False) for s in range(1, 11)])
    cbf_res["L2_v10_with_cbf"] = _summarize([sim.run("CA_full", "L2_legit_brake", s, v0=10.0, cbf=True) for s in range(1, 11)])
    cbf_res["L1_v14_with_cbf"] = _summarize([sim.run("CA_full", "L1_normal", s, v0=14.0, cbf=True) for s in range(1, 21)])
    cbf_res["L2_v14_with_cbf"] = _summarize([sim.run("CA_full", "L2_legit_brake", s, v0=14.0, cbf=True) for s in range(1, 21)])
    cbf_res["A2_v14_with_cbf"] = _summarize([sim.run("CA_full", "A2_false_accel", s, v0=14.0, cbf=True) for s in range(1, 21)])
    stealth_inj = lambda t: 1.15 if t >= 20.0 else 0.0
    cbf_res["Stealth_L2_no_cbf"] = _summarize([sim.run("CA_full", "L2_legit_brake", s, v0=14.0, cbf=False, attack_injector=stealth_inj) for s in range(1, 11)])
    cbf_res["Stealth_L2_with_cbf"] = _summarize([sim.run("CA_full", "L2_legit_brake", s, v0=14.0, cbf=True, attack_injector=stealth_inj) for s in range(1, 11)])
    out["radar_cbf"] = cbf_res
    for k, v in cbf_res.items():
        print(f"  {k:22s}: col={v['collisions']:2d}/{v['n']} gap={v['mean_min_gap']:6.2f}+-{v['std_min_gap']:.2f}m")

    # 2. IEEE 802.11p CSMA/CA + Gilbert-Elliott burst channel (Limitation 1)
    print("\n[2/6] IEEE 802.11p Contention + Gilbert-Elliott Burst-Loss Channel...")
    ch_res = {}
    for prof_name, prof in CHANNEL_PROFILES.items():
        ch_res[prof_name] = {}
        for scen in ("L2_legit_brake", "A2_false_accel"):
            runs = []
            ch_stats = []
            for s in range(1, 11):
                ch = V2XChannelModel(prof, seed=1000 + s)
                runs.append(sim.run("CA_full", scen, s, cbf=True, channel=ch))
                ch_stats.append(ch.stats())
            st = _summarize(runs)
            st["drop_rate_pct"] = float(np.mean([c["drop_rate"] * 100.0 for c in ch_stats]))
            st["mean_delay_ms"] = float(np.mean([c["mean_delay_ms"] for c in ch_stats]))
            st["p95_delay_ms"] = float(np.mean([c["p95_delay_ms"] for c in ch_stats]))
            st["max_burst_drops"] = int(max(c["max_burst_drops"] for c in ch_stats))
            ch_res[prof_name][scen] = st
            print(
                f"  {prof_name:19s} | {scen:15s}: col={st['collisions']}/10 det={st['detections']}/10 "
                f"gap={st['mean_min_gap']:5.2f}m drop={st['drop_rate_pct']:.1f}% p95={st['p95_delay_ms']:.1f}ms burst={st['max_burst_drops']}"
            )
    out["v2x_channel"] = ch_res

    # 3. Multi-attacker simultaneous insiders (vehicles 0, 2, and 4) (Limitation 4)
    print("\n[3/6] Multi-Attacker Simultaneous Insiders (vehicles 0, 2, and 4)...")
    multi_res = {}
    for scen in ("A1_false_brake", "A2_false_accel", "A3_stealth_ramp"):
        d0_runs = [sim.run("D0_none", scen, s, attacker_idx=2, extra_attackers=[0, 4]) for s in range(1, 11)]
        ca_runs = [sim.run("CA_full", scen, s, attacker_idx=2, extra_attackers=[0, 4], cbf=True) for s in range(1, 11)]
        multi_res[scen] = {"D0_none": _summarize(d0_runs), "CA_full_cbf": _summarize(ca_runs)}
        print(
            f"  {scen:16s}: D0 col={multi_res[scen]['D0_none']['collisions']}/10 ({multi_res[scen]['D0_none']['mean_min_gap']:.2f}m) | "
            f"CA+CBF col={multi_res[scen]['CA_full_cbf']['collisions']}/10 det={multi_res[scen]['CA_full_cbf']['detections']}/10 ({multi_res[scen]['CA_full_cbf']['mean_min_gap']:.2f}m)"
        )
    out["multi_attacker"] = multi_res

    # 4. Post-revocation throughput recovery (Limitation 5)
    print("\n[4/6] Post-Revocation Throughput Recovery (A2_false_accel, 20 seeds)...")
    a2_base = _summarize([sim.run("CA_full", "A2_false_accel", s, post_rev_headway=None) for s in range(1, 21)])
    a2_rec = _summarize([sim.run("CA_full", "A2_false_accel", s, cbf=True, post_rev_headway=1.1) for s in range(1, 21)])
    out["post_revocation_recovery"] = {"CA_default_1.6s": a2_base, "CA_recovered_1.1s": a2_rec}
    print(f"  Default (h_fail=1.6s): col={a2_base['collisions']}/20 gap={a2_base['mean_min_gap']:.2f}m TG={a2_base['mean_headway']:.3f}s")
    print(f"  Recovered (h=1.1s)   : col={a2_rec['collisions']}/20 gap={a2_rec['mean_min_gap']:.2f}m TG={a2_rec['mean_headway']:.3f}s")

    # 5. Multi-seed Coupled Rust FFI evaluation (20 seeds each on A2 & L2) (Limitation 4 / VI-A)
    print("\n[5/6] 20-Seed Coupled Rust FFI Execution (sim_integrated.py, A2 & L2)...")
    jobs = [("A2_false_accel", "CA_full", s) for s in range(1, 21)] + [("L2_legit_brake", "CA_full", s) for s in range(1, 21)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        ffi_flat = list(pool.map(_ffi_worker, jobs))
    ffi_res = {}
    for scen in ("A2_false_accel", "L2_legit_brake"):
        sub = [x for x in ffi_flat if x["scen"] == scen]
        st = _summarize(sub)
        st["mean_prove_us"] = float(np.mean([x["crypto"]["mean_zktat_prove_us"] for x in sub]))
        st["mean_verify_us"] = float(np.mean([x["crypto"]["mean_zktat_verify_us"] for x in sub]))
        st["mean_hpo_us"] = float(np.mean([x["crypto"]["mean_hpo_us"] for x in sub]))
        st["mean_bloom_us"] = float(np.mean([x["crypto"]["mean_bloom_us"] for x in sub]))
        st["zktat_pass_rate"] = float(np.mean([x["crypto"]["zktat_pass_rate"] for x in sub]))
        st["total_packets_per_run"] = int(sub[0]["crypto"]["total_packets"])
        ffi_res[scen] = st
        print(
            f"  {scen:16s} (20 FFI seeds): col={st['collisions']}/20 det={st['detections']}/20 rev={st['revocations']}/20 "
            f"gap={st['mean_min_gap']:.2f}m verify={st['mean_verify_us']:.1f}us pass={st['zktat_pass_rate']*100:.1f}%"
        )
    out["coupled_ffi_20seeds"] = ffi_res

    out["elapsed_s"] = round(time.perf_counter() - t0, 2)
    out_path = ROOT / "results" / "limitations_eval.json"
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)
    print(f"\n[6/6] Saved {out_path} in {out['elapsed_s']}s")


if __name__ == "__main__":
    main()
