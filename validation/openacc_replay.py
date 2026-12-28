#!/usr/bin/env python3
"""
Phase 2 & 3 OpenACC AstaZero Leader-Trace Replay Evaluation.

Reuses sim.load_leader_trace(..., filter_cutoff_hz=None) and sim.run() on
step3_ASta.csv independent drive leaders (TIDs 0, 4, 8, 12, 16, 20, 24, 28)
across D0, CA, CA+CUSUM+E, and CA+CBF (cusum=False) with frozen thresholds.
"""

from concurrent.futures import ProcessPoolExecutor
import csv
import json
import os
import statistics as st
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sim"))
import sim  # noqa: E402

DATA_CSV = ROOT / "data" / "openacc" / "step3_ASta.csv"
SIM_RESULTS_JSON = ROOT / "results" / "sim_results.json"
OUT_JSON = ROOT / "results" / "openacc_replay_results.json"

LEADER_DRIVES = [
    (0, 0),
    (1, 4),
    (2, 8),
    (3, 12),
    (4, 16),
    (5, 20),
    (6, 24),
    (7, 28),
]
TID_TO_DRIVE = {tid: drv for drv, tid in LEADER_DRIVES}

# (label, cfgname, cusum, cbf)
CONFIGS = [
    ("D0", "D0_none", False, False),
    ("CA", "CA_full", False, False),
    ("CA+CUSUM+E", "CA_full", True, False),
    ("CA+CBF", "CA_full", False, True),
]

# (attack_label, scen, injector_name)
ATTACKS = [
    ("A1", "A1_false_brake", None),
    ("A2", "A2_false_accel", None),
    ("A3", "A3_stealth_ramp", None),
    ("drift_0.4", "L1_normal", "drift_0.4"),
]

SEED = 1


def _drift_04(t):
    return 0.4 if t >= sim.T_ATK else 0.0


def _verify_worker(job):
    cfg, scen, seed = job
    return sim.run(cfg, scen, seed)


def verify_scripted_scenarios(pool):
    """Confirm existing scripted scenarios in sim_results.json give identical results."""
    data = json.loads(SIM_RESULTS_JSON.read_text(encoding="utf-8"))["main"]
    checks = []
    jobs = []
    for key, expected_list in data.items():
        if "|" not in key:
            continue
        scen, cfg = key.split("|", 1)
        if cfg not in sim.CFG:
            continue
        for idx, exp in enumerate(expected_list, start=1):
            checks.append((key, idx, exp))
            jobs.append((cfg, scen, idx))

    if not jobs:
        raise RuntimeError("No matching scripted scenarios found in sim_results.json")

    actuals = list(pool.map(_verify_worker, jobs, chunksize=max(1, len(jobs) // (os.cpu_count() or 4))))
    max_gap_err = 0.0
    max_hw_err = 0.0
    max_w_err = 0.0
    for (key, seed, exp), act in zip(checks, actuals):
        if act["collision"] != exp["collision"]:
            raise AssertionError(f"Parity mismatch collision on {key} seed={seed}: {act['collision']} != {exp['collision']}")
        if act["first_det"] != exp["first_det"]:
            raise AssertionError(f"Parity mismatch first_det on {key} seed={seed}: {act['first_det']} != {exp['first_det']}")
        if act["rev"] != exp["rev"]:
            raise AssertionError(f"Parity mismatch rev on {key} seed={seed}: {act['rev']} != {exp['rev']}")
        gap_err = abs(act["min_gap"] - exp["min_gap"])
        hw_err = abs(act["mean_headway"] - exp["mean_headway"])
        w_err = abs(act["minw"] - exp["minw"])
        max_gap_err = max(max_gap_err, gap_err)
        max_hw_err = max(max_hw_err, hw_err)
        max_w_err = max(max_w_err, w_err)
        if gap_err > 1e-10 or hw_err > 1e-10 or w_err > 1e-10:
            raise AssertionError(
                f"Parity numeric mismatch on {key} seed={seed}: "
                f"gap_err={gap_err}, hw_err={hw_err}, w_err={w_err}"
            )
    return {
        "checked_runs": len(checks),
        "checked_keys": sorted({k for k, _, _ in checks}),
        "max_abs_min_gap_diff": max_gap_err,
        "max_abs_mean_headway_diff": max_hw_err,
        "max_abs_minw_diff": max_w_err,
        "identical": True,
    }


def _find_low_speed_episodes(rows_after_start, threshold=2.0):
    episodes = []
    in_ep = False
    ep_start = None
    ep_min = None
    ep_count = 0
    total_low_s = 0.0
    n = len(rows_after_start)
    for idx, (t, v) in enumerate(rows_after_start):
        if idx > 0 and v < threshold:
            total_low_s += 0.1
        if v < threshold and not in_ep:
            in_ep = True
            ep_start = t
            ep_min = v
            ep_count = 1
        elif v < threshold and in_ep:
            ep_min = min(ep_min, v)
            ep_count += 1
        elif v >= threshold and in_ep:
            in_ep = False
            episodes.append({
                "t_start_s": round(ep_start, 1),
                "t_end_s": round(rows_after_start[idx - 1][0], 1),
                "samples": ep_count,
                "duration_s": round(ep_count * 0.1, 1),
                "min_speed_ms": round(ep_min, 3),
            })
    if in_ep:
        episodes.append({
            "t_start_s": round(ep_start, 1),
            "t_end_s": round(rows_after_start[-1][0], 1),
            "samples": ep_count,
            "duration_s": round(ep_count * 0.1, 1),
            "min_speed_ms": round(ep_min, 3),
        })
    return {
        "episode_count": len(episodes),
        "total_low_speed_s": round(total_low_s, 1),
        "min_speed_ms": round(min(v for _, v in rows_after_start), 3),
        "episodes": episodes,
    }


def _load_slice_via_existing_loader(tmpdir, tag, rows):
    p = Path(tmpdir) / f"{tag}.csv"
    with p.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Time_Index", "Speed_LV"])
        for t, v in rows:
            w.writerow([repr(t), repr(v)])
    return sim.load_leader_trace(
        p,
        time_col="Time_Index",
        speed_col="Speed_LV",
        time_unit="s",
        speed_unit="m/s",
        max_gap=0.15,
        filter_cutoff_hz=None,
    )


def prepare_openacc_traces():
    raw = {tid: [] for _, tid in LEADER_DRIVES}
    with DATA_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            tid = int(row["Trajectory_ID"])
            if tid in raw:
                raw[tid].append((float(row["Time_Index"]), float(row["Speed_LV"])))

    benign_segments = {}
    attack_windows = []
    excluded_windows = []

    with tempfile.TemporaryDirectory() as tmpdir:
        for drv, tid in LEADER_DRIVES:
            rows = raw[tid]
            i0 = next((idx for idx, (_, v) in enumerate(rows) if v >= 2.0), None)
            if i0 is None:
                raise RuntimeError(f"TID {tid} never reaches 2.0 m/s")
            seg_rows = rows[i0:]
            trace_dict = _load_slice_via_existing_loader(tmpdir, f"benign_d{drv}_t{tid}", seg_rows)
            low_info = _find_low_speed_episodes(seg_rows, threshold=2.0)
            benign_segments[drv] = {
                "drive": drv,
                "tid": tid,
                "raw_start_t": round(rows[0][0], 1),
                "trimmed_start_idx": i0,
                "start_t": round(seg_rows[0][0], 1),
                "start_v": round(seg_rows[0][1], 3),
                "duration_s": round(trace_dict["duration"], 1),
                "later_low_speed": low_info,
                "trace": trace_dict,
            }

            n_win = (len(rows) - 1) // 1000
            for w_idx in range(n_win):
                sl = rows[w_idx * 1000 : w_idx * 1000 + 1001]
                v_start = sl[0][1]
                if v_start < 2.0:
                    excluded_windows.append({
                        "drive": drv,
                        "tid": tid,
                        "window_idx": w_idx,
                        "start_t": round(sl[0][0], 1),
                        "start_v": round(v_start, 3),
                    })
                    continue
                w_trace = _load_slice_via_existing_loader(tmpdir, f"win_d{drv}_t{tid}_w{w_idx}", sl)
                attack_windows.append({
                    "drive": drv,
                    "tid": tid,
                    "window_idx": w_idx,
                    "start_t": round(sl[0][0], 1),
                    "start_v": round(v_start, 3),
                    "trace": w_trace,
                })

    if len(attack_windows) != 99:
        raise RuntimeError(f"Expected 99 clean windows, got {len(attack_windows)}")
    return benign_segments, attack_windows, excluded_windows


def _replay_worker(job):
    kind, key, cfg_label, cfgname, cusum, cbf, scen, inj_name, trace_dict = job
    inj = _drift_04 if inj_name == "drift_0.4" else None
    r = sim.run(
        cfgname,
        scen,
        SEED,
        attack_injector=inj,
        cusum=cusum,
        cbf=cbf,
        leader_trace=trace_dict,
    )
    return (kind, key, cfg_label, scen if inj_name is None else inj_name, {
        "collision": bool(r["collision"]),
        "min_gap": float(r["min_gap"]),
        "min_hb": float(r["min_hb"]),
        "first_det": float(r["first_det"]) if r["first_det"] is not None else None,
        "rev": float(r["rev"]) if r["rev"] is not None else None,
        "rev_count": int(r["rev_count"]),
        "minw": float(r["minw"]),
        "peak_decel": float(r["peak_decel"]),
        "peak_jerk": float(r["peak_jerk"]),
    })


def _summarize_group(benign_runs, attack_runs, benign_hours):
    b_col = sum(1 for r in benign_runs if r["collision"])
    b_min_gap = min(r["min_gap"] for r in benign_runs)
    b_min_hb = min(r["min_hb"] for r in benign_runs)
    false_revs = sum(r["rev_count"] for r in benign_runs)
    false_rev_per_hr = false_revs / benign_hours if benign_hours > 0 else 0.0

    a_col = sum(1 for r in attack_runs if r["collision"])
    a_min_gap = min(r["min_gap"] for r in attack_runs)
    a_min_hb = min(r["min_hb"] for r in attack_runs)
    det_delays = [r["first_det"] for r in attack_runs if r["first_det"] is not None]
    rev_delays = [r["rev"] for r in attack_runs if r["rev"] is not None]
    n_atk = len(attack_runs)
    n_det = len(det_delays)
    n_rev = len(rev_delays)

    by_attack = {}
    for atk_label, scen, inj_name in ATTACKS:
        sub = [r for r in attack_runs if r["_atk"] == atk_label]
        sd = [r["first_det"] for r in sub if r["first_det"] is not None]
        by_attack[atk_label] = {
            "n": len(sub),
            "collisions": sum(1 for r in sub if r["collision"]),
            "min_gap": min(r["min_gap"] for r in sub),
            "min_hb": min(r["min_hb"] for r in sub),
            "detections": len(sd),
            "det_rate": len(sd) / len(sub) if sub else 0.0,
            "mean_det_delay_s": st.mean(sd) if sd else None,
        }

    return {
        "benign_n": len(benign_runs),
        "benign_hours": round(benign_hours, 4),
        "benign_collisions": b_col,
        "benign_min_gap_m": round(b_min_gap, 3),
        "benign_min_hb_m": round(b_min_hb, 3),
        "false_revocations": false_revs,
        "false_rev_per_hr": round(false_rev_per_hr, 4),
        "attack_n": n_atk,
        "attack_collisions": a_col,
        "attack_min_gap_m": round(a_min_gap, 3),
        "attack_min_hb_m": round(a_min_hb, 3),
        "detections": n_det,
        "detection_rate": round(n_det / n_atk, 4) if n_atk else 0.0,
        "mean_det_delay_s": round(st.mean(det_delays), 3) if det_delays else None,
        "revocations": n_rev,
        "mean_rev_delay_s": round(st.mean(rev_delays), 3) if rev_delays else None,
        "by_attack": by_attack,
    }


def main():
    t0 = time.perf_counter()
    workers = os.cpu_count() or 4

    with ProcessPoolExecutor(max_workers=workers) as pool:
        parity = verify_scripted_scenarios(pool)
        benign_segments, attack_windows, excluded_windows = prepare_openacc_traces()

        jobs = []
        for drv, seg in benign_segments.items():
            for cfg_label, cfgname, cusum, cbf in CONFIGS:
                jobs.append(("benign", drv, cfg_label, cfgname, cusum, cbf, "L1_normal", None, seg["trace"]))
        for win in attack_windows:
            for atk_label, scen, inj_name in ATTACKS:
                for cfg_label, cfgname, cusum, cbf in CONFIGS:
                    jobs.append((
                        "attack",
                        (win["drive"], win["window_idx"], atk_label),
                        cfg_label,
                        cfgname,
                        cusum,
                        cbf,
                        scen,
                        inj_name,
                        win["trace"],
                    ))

        raw_results = list(pool.map(_replay_worker, jobs, chunksize=max(1, len(jobs) // workers)))

    benign_by_dc = {(drv, cfg[0]): [] for drv, _ in LEADER_DRIVES for cfg in CONFIGS}
    attack_by_dc = {(drv, cfg[0]): [] for drv, _ in LEADER_DRIVES for cfg in CONFIGS}

    for kind, key, cfg_label, scen_or_inj, res in raw_results:
        if kind == "benign":
            benign_by_dc[(key, cfg_label)].append(res)
        else:
            drv, win_idx, atk_label = key
            res_with_meta = dict(res, _atk=atk_label, _win=win_idx)
            attack_by_dc[(drv, cfg_label)].append(res_with_meta)

    by_drive = {}
    for drv, tid in LEADER_DRIVES:
        seg = benign_segments[drv]
        hrs = seg["duration_s"] / 3600.0
        n_w = sum(1 for w in attack_windows if w["drive"] == drv)
        by_drive[str(drv)] = {
            "tid": tid,
            "benign_start_t_s": seg["start_t"],
            "benign_start_v_ms": seg["start_v"],
            "benign_duration_s": seg["duration_s"],
            "later_low_speed": seg["later_low_speed"],
            "attack_windows": n_w,
            "configs": {},
        }
        for cfg_label, _, _, _ in CONFIGS:
            by_drive[str(drv)]["configs"][cfg_label] = _summarize_group(
                benign_by_dc[(drv, cfg_label)],
                attack_by_dc[(drv, cfg_label)],
                hrs,
            )

    overall = {}
    total_benign_hrs = sum(benign_segments[d]["duration_s"] for d, _ in LEADER_DRIVES) / 3600.0
    for cfg_label, _, _, _ in CONFIGS:
        b_all = [r for d, _ in LEADER_DRIVES for r in benign_by_dc[(d, cfg_label)]]
        a_all = [r for d, _ in LEADER_DRIVES for r in attack_by_dc[(d, cfg_label)]]
        overall[cfg_label] = _summarize_group(b_all, a_all, total_benign_hrs)

    elapsed = round(time.perf_counter() - t0, 2)
    payload = {
        "metadata": {
            "source_csv": str(DATA_CSV.relative_to(ROOT)).replace("\\", "/"),
            "leader_tids": [tid for _, tid in LEADER_DRIVES],
            "smoothing": None,
            "filter_cutoff_hz": None,
            "thresholds_frozen": True,
            "CA+CBF_includes_cusum": False,
            "seed": SEED,
            "total_benign_runs": len(benign_segments) * len(CONFIGS),
            "total_attack_runs": len(attack_windows) * len(ATTACKS) * len(CONFIGS),
            "total_runs": len(jobs),
            "elapsed_s": elapsed,
            "workers": workers,
        },
        "scripted_parity_check": parity,
        "excluded_low_speed_windows": excluded_windows,
        "by_drive": by_drive,
        "overall": overall,
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print(f"Scripted parity: {parity['checked_runs']} runs identical={parity['identical']} "
          f"(max |d_gap|={parity['max_abs_min_gap_diff']:.1e})")
    print(f"Total replay runs: {len(jobs)} in {elapsed:.2f}s (workers={workers})")
    print("CA+CBF includes CUSUM: False")
    print("\nLater low-speed periods (<2 m/s) in benign full segments:")
    for drv, tid in LEADER_DRIVES:
        seg = benign_segments[drv]
        ls = seg["later_low_speed"]
        print(f"  Drive {drv} (TID {tid}): start t={seg['start_t']}s v={seg['start_v']}m/s, "
              f"dur={seg['duration_s']}s | low-speed episodes={ls['episode_count']}, "
              f"total={ls['total_low_speed_s']}s, min_v={ls['min_speed_ms']}m/s, detail={ls['episodes']}")

    print("\nSummary Table (Grouped by Drive and Overall):")
    hdr = (f"{'Drive(TID)':11s} | {'Config':10s} | {'B.Col':5s} | {'B.Gap':6s} | {'B.hb':6s} | "
           f"{'FRev/h':7s} | {'A.Col':7s} | {'A.Gap':6s} | {'A.hb':6s} | {'DetRate':9s} | {'Delay(s)':8s}")
    print(hdr)
    print("-" * len(hdr))
    for grp_name, cfg_map in [(f"D{d}(T{t})", by_drive[str(d)]["configs"]) for d, t in LEADER_DRIVES] + [("OVERALL", overall)]:
        for cfg_label, _, _, _ in CONFIGS:
            s = cfg_map[cfg_label]
            d_str = f"{s['mean_det_delay_s']:.3f}" if s["mean_det_delay_s"] is not None else "--"
            print(
                f"{grp_name:11s} | {cfg_label:10s} | "
                f"{s['benign_collisions']:2d}/{s['benign_n']:<2d} | "
                f"{s['benign_min_gap_m']:6.2f} | {s['benign_min_hb_m']:6.2f} | "
                f"{s['false_rev_per_hr']:7.2f} | "
                f"{s['attack_collisions']:3d}/{s['attack_n']:<3d} | "
                f"{s['attack_min_gap_m']:6.2f} | {s['attack_min_hb_m']:6.2f} | "
                f"{s['detections']:3d}/{s['attack_n']:<3d}   | {d_str:>8s}"
            )


if __name__ == "__main__":
    main()
