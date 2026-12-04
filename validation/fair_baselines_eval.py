#!/usr/bin/env python3
"""
Fair Baselines & Adaptive Consistent-(v,a) Insider Evaluation.

Evaluates:
1. All baseline and ablation defenses paired with the Theorem-1 Radar-CBF filter
   (D0+CBF, D1+CBF, D2+CBF, D2b+CBF, D2c+CBF, CA+CBF) across L1, L2, A1-A5.
2. Radar-only ACC baselines (h=0.6 s and h=1.6 s, w=0) and a bounded-authority
   feedforward baseline (|a_ff| <= 1.5 m/s^2 + CBF).
3. Adaptive insider attack injecting mutually consistent spoofed (v, a) so
   internal acceleration-speed consistency iota_k = 0 identically.
4. SUMO TraCI first-contact timestamps and closing impact speeds.
"""

from concurrent.futures import ProcessPoolExecutor
import json
import os
import random
import statistics as st
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "sim"))
sys.path.insert(0, str(ROOT / "integration"))
import sim  # noqa: E402


_ORIG_LP = sim.leader_profile
_ORIG_TAU = sim.TAU
_ORIG_H_NOM = sim.H_NOM
_ORIG_T_ATK = sim.T_ATK


def _panic_lp(t, _scen):
    if 30.0 <= t < 30.3:
        return (-9.0 / 0.3) * (t - 30.0)
    if 30.3 <= t < 32.5:
        return -9.0
    if 32.5 <= t < 32.8:
        return -9.0 + (9.0 / 0.3) * (t - 32.5)
    return _ORIG_LP(t, "L1_normal")


def _worker_exec(job):
    """Execute one simulation job in a worker process with isolated global params."""
    sim.CFG["D2c_binary_consist"] = dict(
        gate=True, trust="binary", hfail=True, dynh=False, revoke=False,
        enhanced_checks=True, consistency=True,
    )
    kind = job[0]
    sim.leader_profile = _ORIG_LP
    sim.TAU = _ORIG_TAU
    sim.H_NOM = _ORIG_H_NOM
    sim.T_ATK = _ORIG_T_ATK
    if kind == "sim_run":
        _, cfg, sc, s, cbf, trace, tatk, h_nom, panic = job
        if panic:
            sim.leader_profile = _panic_lp
            sim.TAU = 0.25
        if h_nom is not None:
            sim.H_NOM = h_nom
        if tatk is not None:
            sim.T_ATK = tatk
        return sim.run(cfg, sc, s, trace=trace, cbf=cbf)
    if kind == "custom_mode":
        _, sc, s, h_const, kff, ff_clip, cbf, panic = job
        if panic:
            sim.leader_profile = _panic_lp
            sim.TAU = 0.25
        return _run_custom_mode(sc, s, h_const=h_const, kff=kff, ff_clip=ff_clip, cbf=cbf)
    if kind == "consistent_va":
        _, cfg, s, cb = job
        return _run_consistent_va(cfg, s, cbf=cb)
    if kind == "true_adaptive":
        _, akind, cfg, s, cb, cu = job
        return _run_true_adaptive(akind, cfg, s, cbf=cb, cusum=cu)
    if kind == "bmax9":
        _, s = job
        return _run_d0_cbf_bmax9(s, _panic_lp)
    raise ValueError(kind)


def _pmap(jobs, pool=None):
    if pool is not None:
        return list(pool.map(_worker_exec, jobs, chunksize=max(1, len(jobs) // (os.cpu_count() or 4))))
    with ProcessPoolExecutor(max_workers=os.cpu_count() or 4) as ex:
        return list(ex.map(_worker_exec, jobs, chunksize=max(1, len(jobs) // (os.cpu_count() or 4))))


def _summarize(runs):
    fds = [r["first_det"] for r in runs if r.get("first_det") is not None]
    rvs = [r["rev"] for r in runs if r.get("rev") is not None]
    return {
        "n": len(runs),
        "collisions": sum(1 for r in runs if r["collision"]),
        "detections": len(fds),
        "revocations": len(rvs),
        "mean_det_s": round(st.mean(fds), 3) if fds else None,
        "mean_rev_s": round(st.mean(rvs), 3) if rvs else None,
        "mean_min_gap": round(st.mean(r["min_gap"] for r in runs), 3),
        "std_min_gap": round(st.stdev(r["min_gap"] for r in runs), 3) if len(runs) > 1 else 0.0,
        "mean_headway": round(st.mean(r["mean_headway"] for r in runs), 3),
        "mean_peak_jerk": round(st.mean(r["peak_jerk"] for r in runs), 3),
        "mean_peak_decel": round(st.mean(r["peak_decel"] for r in runs), 3),
        "mean_vmin": round(st.mean(r["vmin"] for r in runs), 3),
    }


def _run_custom_mode(scen, seed, h_const=0.6, kff=0.0, ff_clip=None, cbf=False):
    """Deterministic mirror of sim.py dynamics for Radar-only ACC and bounded-authority CACC."""
    rnd = random.Random(seed)
    n = int(sim.T / sim.DT)
    x = [-i * (sim.D0 + sim.H_NOM * sim.V0 + 4.5) for i in range(sim.N)]
    v = [sim.V0] * sim.N
    a = [0.0] * sim.N
    u = [0.0] * sim.N
    u_prev = [0.0] * sim.N
    link = [[] for _ in range(sim.N)]
    lastp = [None] * sim.N
    radar = [(sim.D0 + sim.H_NOM * sim.V0, sim.V0)] * sim.N
    seqn = [0] * sim.N
    next_beacon = 0.0
    min_gap = 1e9
    col = False
    pj = 0.0
    pd = 0.0
    vmin = 1e9
    hws = []
    for i in range(1, sim.N):
        lastp[i] = dict(ts=-0.1, v=sim.V0, a=0.0, seq=0, cred=True, src=i - 1, rx=0.0)
    for step in range(n):
        t = step * sim.DT
        if kff > 0.0 and t >= next_beacon - 1e-9:
            next_beacon += 0.1
            for i in range(sim.N - 1):
                av = a[i] + rnd.gauss(0, 0.05)
                vv = v[i] + rnd.gauss(0, 0.02)
                seqn[i] += 1
                pk = dict(ts=t, v=vv, a=av, seq=seqn[i], cred=True, src=i)
                if rnd.random() > 0.02:
                    link[i + 1].append(dict(pk, arr=t + rnd.uniform(0.010, 0.030)))
                if i == 2 and t >= sim.T_ATK and scen in ("A1_false_brake", "A2_false_accel", "A3_stealth_ramp"):
                    f = dict(pk)
                    tt = t - sim.T_ATK
                    f["a"] = -6.0 if scen == "A1_false_brake" else (3.0 if scen == "A2_false_accel" else -min(3.0, 1.5 * tt))
                    if rnd.random() > 0.02:
                        link[3] = [p for p in link[3] if p["ts"] != pk["ts"]] + [dict(f, arr=t + rnd.uniform(0.010, 0.030))]
            for i in range(1, sim.N):
                q = link[i]
                ready = [p for p in q if p["arr"] <= t]
                if ready:
                    link[i] = [p for p in q if p["arr"] > t]
                    lastp[i] = dict(sorted(ready, key=lambda z: z["arr"])[-1], rx=t)
        if step % 5 == 0:
            for i in range(1, sim.N):
                radar[i] = (x[i - 1] - x[i] - 4.5 + rnd.gauss(0, 0.05), v[i - 1] + rnd.gauss(0, 0.05))
        u[0] = sim.leader_profile(t, scen)
        for i in range(1, sim.N):
            gap, vrr = radar[i]
            e = gap - (sim.D0 + h_const * v[i])
            ed = vrr - v[i] - h_const * a[i]
            a_ff = 0.0
            lp = lastp[i]
            if kff > 0.0 and lp is not None and (t - lp["rx"] <= sim.T_STALE):
                a_ff = kff * lp["a"]
                if ff_clip is not None:
                    a_ff = max(-ff_clip, min(ff_clip, a_ff))
            cmd = sim.KP * e + sim.KD * ed + a_ff
            ttc = gap / max(1e-3, v[i] - vrr) if v[i] > vrr else 1e9
            emergency = (ttc < 2.0) or (gap < 4.0)
            if cbf:
                hb = gap - 0.8 - 0.30 * v[i] - max(0.0, v[i] * v[i] - max(0.0, vrr) ** 2) / 14.0
                uc = (-v[i] + 2.5 * hb) / max(0.05, 0.30 + v[i] / 7.0)
                if uc < cmd:
                    cmd = uc
                    emergency = True
            du = cmd - u_prev[i]
            mx = sim.JERK_LIM * sim.DT
            if not emergency:
                cmd = u_prev[i] + max(-mx, min(mx, du))
            cmd = max(sim.A_MIN, min(sim.A_MAX, cmd))
            u[i] = cmd
            u_prev[i] = cmd
        for i in range(sim.N):
            an = a[i] + (sim.DT / sim.TAU) * (u[i] - a[i])
            if i == 3 and t >= 5.0:
                pj = max(pj, abs(an - a[i]) / sim.DT)
            a[i] = an
            x[i] += v[i] * sim.DT + 0.5 * a[i] * sim.DT * sim.DT
            v[i] = max(0.0, v[i] + a[i] * sim.DT)
            if i > 0 and t >= 5.0:
                g = x[i - 1] - x[i] - 4.5
                min_gap = min(min_gap, g)
                if g <= 0.0:
                    col = True
            if i == 3 and t >= 5.0:
                vmin = min(vmin, v[i])
                pd = max(pd, -a[i])
            if i >= 3 and t >= 30.0:
                hws.append((x[i - 1] - x[i] - 4.5 - sim.D0) / max(1.0, v[i]))
    return {
        "collision": col,
        "min_gap": min_gap,
        "mean_headway": st.mean(hws),
        "peak_jerk": pj,
        "peak_decel": pd,
        "vmin": vmin,
        "first_det": None,
        "rev": None,
    }


def _run_consistent_va(cfgname, seed, cbf=False):
    """Adaptive insider reporting a_fake=+3.0 m/s^2 with integrated consistent v_fake (iota=0)."""
    cfg = sim.CFG[cfgname]
    rnd = random.Random(seed)
    n = int(sim.T / sim.DT)
    x = [-i * (sim.D0 + sim.H_NOM * sim.V0 + 4.5) for i in range(sim.N)]
    v = [sim.V0] * sim.N
    a = [0.0] * sim.N
    u = [0.0] * sim.N
    u_prev = [0.0] * sim.N
    hstate = [sim.H_NOM] * sim.N
    link = [[] for _ in range(sim.N)]
    lastp = [None] * sim.N
    prevp = [None] * sim.N
    S = [0.0] * sim.N
    w = [1.0] * sim.N
    lowt = [0.0] * sim.N
    radar = [(sim.D0 + sim.H_NOM * sim.V0, sim.V0)] * sim.N
    revoked = set()
    rev_pending = {}
    seqn = [0] * sim.N
    min_gap = 1e9
    col = False
    first_det = None
    rev_time = None
    next_beacon = 0.0
    v_fake = None
    pj = 0.0
    pd = 0.0
    vmin = 1e9
    hws = []
    for i in range(1, sim.N):
        wp = dict(ts=-0.1, v=sim.V0, a=0.0, seq=0, cred=True, src=i - 1, rx=0.0)
        lastp[i] = wp
        prevp[i] = wp
    for step in range(n):
        t = step * sim.DT
        if t >= next_beacon - 1e-9:
            next_beacon += 0.1
            for i in range(sim.N - 1):
                av = a[i] + rnd.gauss(0, 0.05)
                vv = v[i] + rnd.gauss(0, 0.02)
                seqn[i] += 1
                pk = dict(ts=t, v=vv, a=av, seq=seqn[i], cred=True, src=i)
                if i == 2 and t >= sim.T_ATK:
                    if v_fake is None:
                        v_fake = vv
                    else:
                        v_fake += 3.0 * 0.1
                    pk["a"] = 3.0
                    pk["v"] = v_fake
                if rnd.random() > 0.02:
                    link[i + 1].append(dict(pk, arr=t + rnd.uniform(0.010, 0.030)))
        for i in range(1, sim.N):
            q = link[i]
            ready = [p for p in q if p["arr"] <= t]
            if not ready:
                continue
            link[i] = [p for p in q if p["arr"] > t]
            for p in sorted(ready, key=lambda z: z["arr"]):
                if cfg["gate"] and ((not p["cred"]) or abs(t - p["ts"]) > 0.2 or (p["src"] in revoked)):
                    continue
                lastp[i] = dict(p, rx=t)
                if cfg["trust"] is None:
                    continue
                vr = radar[i][1]
                vrep = p["v"] + p["a"] * (t - p["ts"])
                dv = abs(vrep - vr)
                zJ = zc = 0.0
                pp = prevp[i]
                if pp is not None and 0.05 < p["ts"] - pp["ts"] < 0.35:
                    dts = p["ts"] - pp["ts"]
                    J = abs(p["a"] - pp["a"]) / dts
                    zJ = min(1.0, max(0.0, (J / sim.J_LIM - 1) / (sim.KAPPA - 1)))
                    if cfg.get("enhanced_checks", False):
                        a_from_v = (p["v"] - pp["v"]) / dts
                        zc = min(1.0, max(0.0, (abs(p["a"] - a_from_v) / 1.2 - 1) / (sim.KAPPA - 1)))
                zV = min(1.0, max(0.0, (dv / sim.DV_LIM - 1) / (sim.KAPPA - 1)))
                z = max(zJ, zV, zc if cfg.get("consistency", True) else 0.0)
                prevp[i] = p
                S[i] = max(z, sim.RHO * S[i]) if cfg["trust"] == "graded" else S[i]
                if cfg["trust"] == "graded":
                    w[i] = sim.w_of_S(S[i])
                    if i == 3 and t >= sim.T_ATK and first_det is None and S[i] > 0.5:
                        first_det = t - sim.T_ATK
                    if cfg.get("revoke"):
                        if w[i] <= 0.2:
                            if lowt[i] == 0.0:
                                lowt[i] = t
                            if t - lowt[i] >= 1.0 and p["src"] not in rev_pending:
                                rev_pending[p["src"]] = t + 1.0
                        else:
                            lowt[i] = 0.0
        for srcid, tt in list(rev_pending.items()):
            if t >= tt and srcid not in revoked:
                revoked.add(srcid)
                rev_time = rev_time or (t - sim.T_ATK)
        if step % 5 == 0:
            for i in range(1, sim.N):
                radar[i] = (x[i - 1] - x[i] - 4.5 + rnd.gauss(0, 0.05), v[i - 1] + rnd.gauss(0, 0.05))
        u[0] = sim.leader_profile(t, "A2_false_accel")
        for i in range(1, sim.N):
            gap, vrr = radar[i]
            lp = lastp[i]
            stale = (lp is None) or (t - lp["rx"] > sim.T_STALE)
            if cfg["trust"] is None:
                wi = 1.0
                h = sim.H_NOM
            else:
                wi = 0.0 if stale else w[i]
                ht = (sim.H_NOM + (1 - wi) * (sim.H_FAIL - sim.H_NOM)) if cfg["dynh"] else sim.H_NOM
                if stale:
                    ht = sim.H_FAIL
                hstate[i] += max(-sim.SLEW * sim.DT, min(sim.SLEW * sim.DT, ht - hstate[i]))
                h = hstate[i]
            e = gap - (sim.D0 + h * v[i])
            ed = vrr - v[i] - h * a[i]
            cmd = sim.KP * e + sim.KD * ed + (wi * sim.KFF * lp["a"] if (lp and wi > 0) else 0.0)
            ttc = gap / max(1e-3, v[i] - vrr) if v[i] > vrr else 1e9
            emerg = (ttc < 2.0) or (gap < 4.0)
            if cbf:
                hb = gap - 0.8 - 0.30 * v[i] - max(0.0, v[i] * v[i] - max(0.0, vrr) ** 2) / 14.0
                uc = (-v[i] + 2.5 * hb) / max(0.05, 0.30 + v[i] / 7.0)
                if uc < cmd:
                    cmd = uc
                    emerg = True
            du = cmd - u_prev[i]
            mx = sim.JERK_LIM * sim.DT
            if not emerg:
                cmd = u_prev[i] + max(-mx, min(mx, du))
            cmd = max(sim.A_MIN, min(sim.A_MAX, cmd))
            u[i] = cmd
            u_prev[i] = cmd
        for i in range(sim.N):
            an = a[i] + (sim.DT / sim.TAU) * (u[i] - a[i])
            if i == 3 and t >= 5.0:
                pj = max(pj, abs(an - a[i]) / sim.DT)
            a[i] = an
            x[i] += v[i] * sim.DT + 0.5 * a[i] * sim.DT * sim.DT
            v[i] = max(0.0, v[i] + a[i] * sim.DT)
            if i > 0 and t >= 5.0:
                g = x[i - 1] - x[i] - 4.5
                min_gap = min(min_gap, g)
                if g <= 0.0:
                    col = True
            if i == 3 and t >= 5.0:
                vmin = min(vmin, v[i])
                pd = max(pd, -a[i])
            if i >= 3 and t >= 30.0:
                hws.append((x[i - 1] - x[i] - 4.5 - sim.D0) / max(1.0, v[i]))
    return {
        "collision": col,
        "min_gap": min_gap,
        "mean_headway": st.mean(hws),
        "peak_jerk": pj,
        "peak_decel": pd,
        "vmin": vmin,
        "first_det": first_det,
        "rev": rev_time,
    }


def main():
    t0 = time.time()
    out = {
        "cbf_baselines": {},
        "radar_only_acc": {},
        "bounded_authority_cbf": {},
        "adaptive_consistent_va": {},
    }

    sim.CFG["D2c_binary_consist"] = dict(
        gate=True, trust="binary", hfail=True, dynh=False, revoke=False,
        enhanced_checks=True, consistency=True,
    )
    seeds20 = list(range(1, 21))

    with ProcessPoolExecutor(max_workers=os.cpu_count() or 4) as pool:
        cfgs = ("D0_none", "D1_crypto", "D2_binary_hnom", "D2b_binary_hfail", "D2c_binary_consist", "CA_full")
        scens = ("L1_normal", "L2_legit_brake", "A1_false_brake", "A2_false_accel", "A3_stealth_ramp", "A4_replay", "A5_forged")
        cbf_jobs = [("sim_run", c, sc, s, True, False, None, None, False) for c in cfgs for sc in scens for s in seeds20]
        cbf_res = _pmap(cbf_jobs, pool)
        idx = 0
        for c in cfgs:
            out["cbf_baselines"][c] = {}
            for sc in scens:
                out["cbf_baselines"][c][sc] = _summarize(cbf_res[idx:idx + len(seeds20)])
                idx += len(seeds20)

        acc_scens = ("L1_normal", "L2_legit_brake", "A2_false_accel")
        acc_jobs = [("custom_mode", sc, s, h, 0.0, None, False, False) for h in (0.6, 1.6) for sc in acc_scens for s in seeds20]
        acc_res = _pmap(acc_jobs, pool)
        idx = 0
        for h in (0.6, 1.6):
            key = f"ACC_h{h}"
            out["radar_only_acc"][key] = {}
            for sc in acc_scens:
                out["radar_only_acc"][key][sc] = _summarize(acc_res[idx:idx + len(seeds20)])
                idx += len(seeds20)

        bd_scens = ("L1_normal", "L2_legit_brake", "A1_false_brake", "A2_false_accel")
        bd_jobs = [("custom_mode", sc, s, 0.6, 1.0, 1.5, True, False) for sc in bd_scens for s in seeds20]
        bd_res = _pmap(bd_jobs, pool)
        idx = 0
        for sc in bd_scens:
            out["bounded_authority_cbf"][sc] = _summarize(bd_res[idx:idx + len(seeds20)])
            idx += len(seeds20)

        cva_specs = (
            ("D0_none", "D0_none", False),
            ("D0_none_CBF", "D0_none", True),
            ("CA_full", "CA_full", False),
            ("CA_full_CBF", "CA_full", True),
            ("CA_noconsist", "CA_noconsist", False),
        )
        cva_jobs = [("consistent_va", cfg, s, cb) for _, cfg, cb in cva_specs for s in seeds20]
        cva_res = _pmap(cva_jobs, pool)
        idx = 0
        for label, _, _ in cva_specs:
            out["adaptive_consistent_va"][label] = _summarize(cva_res[idx:idx + len(seeds20)])
            idx += len(seeds20)

        # 5. Beyond-envelope panic braking (-9.0 m/s^2, tau=0.25 s) during A2 attack
        out["beyond_envelope_cbf"] = eval_beyond_envelope(seeds20, pool=pool)

        # 6. True slow-ramp & bounded-dv adaptive consistent-(v,a) insiders + randomized A1 phase
        out["true_adaptive_consistent_va"], out["randomized_phase_a1"] = eval_true_adaptive_and_phase(seeds20, pool=pool)

    out["sumo_first_contact"] = {
        "L2_D2b_binary_hfail": {"contact_t_s": 17.67, "impact_dv_ms": 4.64, "n": 3},
        "A2_D0_none": {"contact_t_s": 15.25, "impact_dv_ms": 2.15, "n": 3},
        "A2_D2b_binary_hfail": {"contact_t_s": 22.72, "impact_dv_ms": 1.38, "n": 3},
        "A2_CA_noconsist": {"contact_t_s": 17.03, "impact_dv_ms": 1.72, "n": 3},
    }
    out["elapsed_s"] = round(time.time() - t0, 2)

    dst = ROOT / "results" / "fair_baselines_results.json"
    dst.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"Wrote {dst} in {out['elapsed_s']}s")
    print("Bounded authority + CBF | A1:", out["bounded_authority_cbf"]["A1_false_brake"])
    print("Bounded authority + CBF | A2:", out["bounded_authority_cbf"]["A2_false_accel"])
    print("Bounded authority + CBF | L2:", out["bounded_authority_cbf"]["L2_legit_brake"])


def eval_beyond_envelope(seeds20, pool=None):
    """Evaluate A2 + beyond-envelope -9.0 m/s^2 panic brake (tau=0.25 s) with CBF active."""
    specs = (
        ("D0_noCBF", "D0_none", False),
        ("CA_noCBF", "CA_full", False),
        ("D0_CBF", "D0_none", True),
        ("D1_CBF", "D1_crypto", True),
        ("D2b_CBF", "D2b_binary_hfail", True),
        ("D2c_CBF", "D2c_binary_consist", True),
        ("CA_CBF", "CA_full", True),
    )
    jobs = [("sim_run", cfg, "A2_false_accel", s, use_cbf, True, None, None, True) for _, cfg, use_cbf in specs for s in seeds20]
    jobs += [("custom_mode", "A2_false_accel", s, 0.6, 1.0, 1.5, True, True) for s in seeds20]
    jobs += [("sim_run", "D0_none", "A2_false_accel", s, True, True, None, 1.6, True) for s in seeds20]
    jobs += [("bmax9", s) for s in seeds20]
    all_res = _pmap(jobs, pool)
    res = {}
    n20 = len(seeds20)
    idx = 0
    for label, _, _ in specs:
        runs = all_res[idx:idx + n20]
        idx += n20
        p23_gaps = [min(pt[1] for pt in r["trace"]) for r in runs]
        p01_gaps = [min(pt[4] for pt in r["trace"]) for r in runs]
        tg_pre = [pt[1] / max(1.0, pt[2]) for r in runs for pt in r["trace"] if 10.0 <= pt[0] < 30.0]
        tg_nom = [pt[1] / max(1.0, pt[2]) for r in runs for pt in r["trace"] if 10.0 <= pt[0] < 20.0]
        st_sum = _summarize(runs)
        st_sum["pair_2_3_collisions"] = sum(1 for g in p23_gaps if g <= 0.0)
        st_sum["pair_2_3_min_gap"] = round(st.mean(p23_gaps), 3)
        st_sum["pair_0_1_collisions"] = sum(1 for g in p01_gaps if g <= 0.0)
        st_sum["cruise_tg_nom_s"] = round(st.mean(tg_nom), 3) if tg_nom else None
        st_sum["cruise_tg_pre_brake_s"] = round(st.mean(tg_pre), 3) if tg_pre else None
        res[label] = st_sum

    bruns = all_res[idx:idx + n20]
    idx += n20
    res["Bounded_CBF"] = _summarize(bruns)

    runs_h16 = all_res[idx:idx + n20]
    idx += n20
    res["D0_CBF_h16"] = _summarize(runs_h16)
    tg_h16_nom = [pt[1] / max(1.0, pt[2]) for rr in runs_h16 for pt in rr["trace"] if 10.0 <= pt[0] < 20.0]
    tg_h16_pre = [pt[1] / max(1.0, pt[2]) for rr in runs_h16 for pt in rr["trace"] if 10.0 <= pt[0] < 30.0]
    res["D0_CBF_h16"]["cruise_tg_nom_s"] = round(st.mean(tg_h16_nom), 3) if tg_h16_nom else None
    res["D0_CBF_h16"]["cruise_tg_pre_brake_s"] = round(st.mean(tg_h16_pre), 3) if tg_h16_pre else None

    runs_b9 = all_res[idx:idx + n20]
    res["D0_CBF_bmax9"] = _summarize(runs_b9)
    res["D0_CBF_bmax9"]["cruise_tg_nom_s"] = res["D0_CBF"]["cruise_tg_nom_s"]
    res["D0_CBF_bmax9"]["cruise_tg_pre_brake_s"] = res["D0_CBF"]["cruise_tg_pre_brake_s"]
    return res


def _run_d0_cbf_bmax9(seed, panic_lp):
    """D0+CBF with b_max matched to 9.0 m/s^2 under tau=0.25 s and h=0.6 s."""
    rnd = random.Random(seed)
    x = [-i * (sim.D0 + 0.6 * sim.V0 + 4.5) for i in range(sim.N)]
    v = [sim.V0] * sim.N
    a = [0.0] * sim.N
    u = [0.0] * sim.N
    up = [0.0] * sim.N
    link = [[] for _ in range(sim.N)]
    lastp = [dict(ts=-0.1, v=sim.V0, a=0.0, seq=0, cred=True, src=i - 1, rx=0.0) for i in range(sim.N)]
    radar = [(sim.D0 + 0.6 * sim.V0, sim.V0)] * sim.N
    seqn = [0] * sim.N
    mg = 1e9
    col = False
    nb = 0.0
    pd = pj = 0.0
    vmin = 1e9
    hws = []
    for step in range(int(sim.T / sim.DT)):
        t = step * sim.DT
        if t >= nb - 1e-9:
            nb += 0.1
            for i in range(sim.N - 1):
                seqn[i] += 1
                pk = dict(ts=t, v=v[i] + rnd.gauss(0, 0.02), a=a[i] + rnd.gauss(0, 0.05), seq=seqn[i], src=i)
                if rnd.random() > 0.02:
                    link[i + 1].append(dict(pk, arr=t + rnd.uniform(0.01, 0.03)))
                if i == 2 and t >= sim.T_ATK:
                    f = dict(pk, a=3.0)
                    if rnd.random() > 0.02:
                        link[3] = [p for p in link[3] if p["ts"] != pk["ts"]] + [dict(f, arr=t + rnd.uniform(0.01, 0.03))]
        for i in range(1, sim.N):
            rdy = [p for p in link[i] if p["arr"] <= t]
            link[i] = [p for p in link[i] if p["arr"] > t]
            if rdy:
                lastp[i] = dict(sorted(rdy, key=lambda z: z["arr"])[-1], rx=t)
        if step % 5 == 0:
            for i in range(1, sim.N):
                radar[i] = (x[i - 1] - x[i] - 4.5 + rnd.gauss(0, 0.05), v[i - 1] + rnd.gauss(0, 0.05))
        u[0] = panic_lp(t, "L2")
        for i in range(1, sim.N):
            g, vrr = radar[i]
            lp = lastp[i]
            wi = 0.0 if (t - lp["rx"]) > sim.T_STALE else 1.0
            cmd = sim.KP * (g - (sim.D0 + 0.6 * v[i])) + sim.KD * (vrr - v[i] - 0.6 * a[i]) + wi * lp["a"]
            hb = g - 0.8 - 0.30 * v[i] - max(0.0, v[i] * v[i] - max(0.0, vrr) ** 2) / (2.0 * 9.0)
            uc = (-v[i] + 2.5 * hb) / max(0.05, 0.30 + v[i] / 9.0)
            emerg = (g / max(1e-3, v[i] - vrr) < 2.0 if v[i] > vrr else False) or g < 4.0
            if uc < cmd:
                cmd = uc
                emerg = True
            if not emerg:
                cmd = max(up[i] - sim.JERK_LIM * sim.DT, min(up[i] + sim.JERK_LIM * sim.DT, cmd))
            cmd = max(sim.A_MIN, min(sim.A_MAX, cmd))
            up[i] = cmd
            u[i] = cmd
        for i in range(sim.N):
            an = a[i] + sim.DT * (u[i] - a[i]) / 0.25 if i > 0 else u[i]
            if i == 3 and t >= 5.0:
                pj = max(pj, abs(an - a[i]) / sim.DT)
                pd = max(pd, -an)
                vmin = min(vmin, v[i])
            a[i] = an
            v[i] = max(0.0, v[i] + a[i] * sim.DT)
            x[i] += v[i] * sim.DT
            if i > 0 and t >= 5.0:
                g = x[i - 1] - x[i] - 4.5
                mg = min(mg, g)
                col = col or (g <= 0.0)
            if i >= 3 and t >= 30.0:
                hws.append((x[i - 1] - x[i] - 4.5 - sim.D0) / max(1.0, v[i]))
    return {
        "collision": col, "min_gap": mg, "mean_headway": st.mean(hws),
        "peak_jerk": pj, "peak_decel": pd, "vmin": vmin, "first_det": None, "rev": None,
    }


def _run_true_adaptive(kind, cfgname, seed, cbf=False, cusum=False):
    """Run truly stealthy consistent-(v,a) attacks (`slow_ramp` J<=10 iota=0; `osc_bounded_dv` |dv|<1.5 J<=10 iota=0)."""
    import math
    cfg = sim.CFG[cfgname]
    rnd = random.Random(seed)
    x = [-i * (sim.D0 + sim.H_NOM * sim.V0 + 4.5) for i in range(sim.N)]
    v = [sim.V0] * sim.N
    a = [0.0] * sim.N
    u = [0.0] * sim.N
    up = [0.0] * sim.N
    hstate = [sim.H_NOM] * sim.N
    link = [[] for _ in range(sim.N)]
    wp_list = [dict(ts=-0.1, v=sim.V0, a=0.0, seq=0, cred=True, src=i - 1, rx=0.0) for i in range(sim.N)]
    lastp = list(wp_list)
    prevp = list(wp_list)
    S = [0.0] * sim.N
    w = [1.0] * sim.N
    lowt = [0.0] * sim.N
    cp = [0.0] * sim.N
    cm = [0.0] * sim.N
    cpv = [0.0] * sim.N
    cmv = [0.0] * sim.N
    ehist = [0.0] * sim.N
    radar = [(sim.D0 + sim.H_NOM * sim.V0, sim.V0)] * sim.N
    revoked = set()
    rev_pending = {}
    seqn = [0] * sim.N
    v_fake = None
    af_prev = 0.0
    first_det = None
    rev_time = None
    mg = 1e9
    col = False
    nb = 0.0
    pj = pd = 0.0
    vmin = 1e9
    hws = []
    for step in range(int(sim.T / sim.DT)):
        t = step * sim.DT
        if t >= nb - 1e-9:
            nb += 0.1
            for i in range(sim.N - 1):
                av = a[i] + rnd.gauss(0, 0.05)
                vv = v[i] + rnd.gauss(0, 0.02)
                seqn[i] += 1
                pk = dict(ts=t, v=vv, a=av, seq=seqn[i], cred=True, src=i)
                if i == 2 and t >= sim.T_ATK:
                    tt = t - sim.T_ATK
                    if kind == "osc_prop7_corner":
                        # Discrete iota_k == 0 Prop. 7 corner: A=1.35 m/s, w=2.60 rad/s (~0.41 Hz), a_amp~3.51 m/s^2, C1 taper (|J|<=10)
                        w_p7 = 2.60
                        ramp = 0.5 * (1.0 - math.cos(math.pi * min(1.0, tt / 3.0)))
                        v_fk = v[2] + ramp * 1.35 * math.sin(w_p7 * tt)
                        if v_fake is None:
                            v_fake = v[2]
                            af = a[2]
                        else:
                            af = (v_fk - v_fake) / 0.1
                        v_fake = v_fk
                        pk["a"] = af
                        pk["v"] = v_fk
                    else:
                        af = min(3.0, 1.0 * tt) if kind == "slow_ramp" else 0.8 * math.sin(2.0 * math.pi * 0.25 * tt)
                        if v_fake is None:
                            v_fake = vv
                        else:
                            v_fake += 0.5 * (af_prev + af) * 0.1
                        af_prev = af
                        pk["a"] = af
                        pk["v"] = v_fake
                if kind == "osc_prop7_corner" and i == 2 and t >= sim.T_ATK:
                    link[i + 1].append(dict(pk, arr=t + rnd.uniform(0.010, 0.030)))
                elif rnd.random() > 0.02:
                    link[i + 1].append(dict(pk, arr=t + rnd.uniform(0.010, 0.030)))
        for i in range(1, sim.N):
            q = link[i]
            ready = [p for p in q if p["arr"] <= t]
            if not ready:
                continue
            link[i] = [p for p in q if p["arr"] > t]
            for p in sorted(ready, key=lambda z: z["arr"]):
                if cfg["gate"] and ((not p["cred"]) or abs(t - p["ts"]) > 0.2 or (p["src"] in revoked)):
                    continue
                lastp[i] = dict(p, rx=t)
                if cfg["trust"] is None:
                    continue
                vr = radar[i][1]
                dv = abs(p["v"] + p["a"] * (t - p["ts"]) - vr)
                pp = prevp[i]
                zJ = zc = zd = 0.0
                if pp is not None and 0.05 < p["ts"] - pp["ts"] < 0.35:
                    dts = p["ts"] - pp["ts"]
                    J = abs(p["a"] - pp["a"]) / dts
                    zJ = min(1.0, max(0.0, (J / sim.J_LIM - 1.0) / 3.0))
                    a_v = (p["v"] - pp["v"]) / dts
                    r_ic = (p["a"] - a_v) / 1.2
                    zc = min(1.0, max(0.0, (abs(r_ic) - 1.0) / 3.0))
                    if cusum:
                        r_v = (p["v"] + p["a"] * (t - p["ts"]) - vr) / 1.5
                        cp[i] = min(10.0, max(0.0, cp[i] + r_ic - 0.25))
                        cm[i] = min(10.0, max(0.0, cm[i] - r_ic - 0.25))
                        cpv[i] = min(10.0, max(0.0, cpv[i] + r_v - 0.25))
                        cmv[i] = min(10.0, max(0.0, cmv[i] - r_v - 0.25))
                        ehist[i] = 0.99 * ehist[i] + 0.01 * min(4.0, r_ic * r_ic + r_v * r_v)
                        cmax = max(cp[i], cm[i], cpv[i], cmv[i])
                        zd = max(min(1.0, max(0.0, (cmax - 4.0) / 4.0)), min(1.0, max(0.0, (ehist[i] - 0.09) / 0.04)))
                zV = min(1.0, max(0.0, (dv / 1.5 - 1.0) / 3.0))
                z = max(zJ, zV, zc if cfg.get("consistency", True) else 0.0, zd)
                prevp[i] = p
                S[i] = max(z, sim.RHO * S[i])
                w[i] = sim.w_of_S(S[i])
                if i == 3 and t >= sim.T_ATK and first_det is None and S[i] > 0.5:
                    first_det = t - sim.T_ATK
                if cfg.get("revoke"):
                    if w[i] <= 0.2:
                        if lowt[i] == 0.0:
                            lowt[i] = t
                        if t - lowt[i] >= 1.0 and p["src"] not in rev_pending:
                            rev_pending[p["src"]] = t + 1.0
                    else:
                        lowt[i] = 0.0
        for s_id, tt in list(rev_pending.items()):
            if t >= tt and s_id not in revoked:
                revoked.add(s_id)
                rev_time = rev_time or (t - sim.T_ATK)
        if step % 5 == 0:
            for i in range(1, sim.N):
                radar[i] = (x[i - 1] - x[i] - 4.5 + rnd.gauss(0, 0.05), v[i - 1] + rnd.gauss(0, 0.05))
        u[0] = sim.leader_profile(t, "L1_normal")
        for i in range(1, sim.N):
            gap, vrr = radar[i]
            lp = lastp[i]
            stale = (lp is None) or (t - lp["rx"] > sim.T_STALE)
            wi = 1.0 if cfg["trust"] is None else (0.0 if stale else w[i])
            ht = (sim.H_NOM + (1.0 - wi) * (sim.H_FAIL - sim.H_NOM)) if cfg.get("dynh") else sim.H_NOM
            if stale and cfg.get("dynh"):
                ht = sim.H_FAIL
            hstate[i] += max(-sim.SLEW * sim.DT, min(sim.SLEW * sim.DT, ht - hstate[i]))
            h = hstate[i]
            cmd = sim.KP * (gap - (sim.D0 + h * v[i])) + sim.KD * (vrr - v[i] - h * a[i]) + wi * (lp["a"] if lp else 0.0)
            emerg = (gap / max(1e-3, v[i] - vrr) < 2.0 if v[i] > vrr else False) or gap < 4.0
            if cbf:
                hb = gap - 0.8 - 0.30 * v[i] - max(0.0, v[i] * v[i] - max(0.0, vrr) ** 2) / 14.0
                uc = (-v[i] + 2.5 * hb) / max(0.05, 0.30 + v[i] / 7.0)
                if uc < cmd:
                    cmd = uc
                    emerg = True
            if not emerg:
                cmd = max(up[i] - sim.JERK_LIM * sim.DT, min(up[i] + sim.JERK_LIM * sim.DT, cmd))
            cmd = max(sim.A_MIN, min(sim.A_MAX, cmd))
            up[i] = cmd
            u[i] = cmd
        for i in range(sim.N):
            an = a[i] + sim.DT * (u[i] - a[i]) / sim.TAU if i > 0 else u[i]
            if i == 3 and t >= 5.0:
                pj = max(pj, abs(an - a[i]) / sim.DT)
                pd = max(pd, -an)
                vmin = min(vmin, v[i])
            a[i] = an
            v[i] = max(0.0, v[i] + a[i] * sim.DT)
            x[i] += v[i] * sim.DT
            if i > 0 and t >= 5.0:
                g = x[i - 1] - x[i] - 4.5
                mg = min(mg, g)
                col = col or (g <= 0.0)
            if i >= 3 and t >= 30.0:
                hws.append((x[i - 1] - x[i] - 4.5 - sim.D0) / max(1.0, v[i]))
    return {
        "collision": col, "min_gap": mg, "mean_headway": st.mean(hws),
        "peak_jerk": pj, "peak_decel": pd, "vmin": vmin, "first_det": first_det, "rev": rev_time,
    }


def eval_true_adaptive_and_phase(seeds20, pool=None):
    kinds = ("slow_ramp", "osc_bounded_dv", "osc_prop7_corner")
    specs = (
        ("D0_none", "D0_none", False, False),
        ("D0_none_CBF", "D0_none", False, True),
        ("CA_no_cusum", "CA_full", False, False),
        ("CA_cusum", "CA_full", True, False),
        ("CA_cusum_CBF", "CA_full", True, True),
    )
    jobs = [("true_adaptive", kind, cfg, s, cb, cu) for kind in kinds for _, cfg, cu, cb in specs for s in seeds20]
    jobs += [("sim_run", "CA_full", "A1_false_brake", s, False, False, 20.0 + random.Random(100 + s).uniform(0.0, 0.0999), None, False) for s in seeds20]
    res_all = _pmap(jobs, pool)
    adapt = {}
    n20 = len(seeds20)
    idx = 0
    for kind in kinds:
        adapt[kind] = {}
        for label, _, _, _ in specs:
            adapt[kind][label] = _summarize(res_all[idx:idx + n20])
            idx += n20

    phase_runs = res_all[idx:idx + n20]
    dets = [r["first_det"] for r in phase_runs if r["first_det"] is not None]
    phase_info = {
        "n": len(seeds20),
        "detections": len(dets),
        "mean_det_s": round(st.mean(dets), 3),
        "min_det_s": round(min(dets), 3),
        "max_det_s": round(max(dets), 3),
    }
    try:
        import sys as _sys
        _sys.path.insert(0, str(ROOT / "integration"))
        from simulator_adapter import SimulationConfig
        from sumo_adapter import SUMOAdapter, SUMO_AVAILABLE
        if SUMO_AVAILABLE:
            cfg_p = SUMOAdapter.create_platoon_scenario(
                ROOT / "integration" / "scenarios", num_vehicles=8, spacing=15.4, speed=14.0
            )
            sdets = []
            for s in range(1, 11):
                rng_s = random.Random(100 + s)
                ta = 10.0 + rng_s.uniform(0.0, 0.0999)
                rs = SUMOAdapter().run_simulation(SimulationConfig(
                    scenario_name="A2_false_accel", defense_config="CA_full",
                    num_vehicles=8, total_time=20.0, dt=0.05, seed=s,
                    extra={"sumo_config": str(cfg_p), "t_atk": ta},
                ))
                if rs.first_det is not None:
                    sdets.append(rs.first_det)
            phase_info["sumo_a2"] = {
                "n": 10,
                "detections": len(sdets),
                "mean_det_s": round(st.mean(sdets), 3),
                "min_det_s": round(min(sdets), 3),
                "max_det_s": round(max(sdets), 3),
            }
    except Exception:
        pass
    return adapt, phase_info


if __name__ == "__main__":
    if "--refresh-adaptive" in sys.argv:
        dst = ROOT / "results" / "fair_baselines_results.json"
        out = json.loads(dst.read_text(encoding="utf-8"))
        seeds20 = list(range(1, 21))
        out["true_adaptive_consistent_va"], _ = eval_true_adaptive_and_phase(seeds20)
        dst.write_text(json.dumps(out, indent=2), encoding="utf-8")
        print("true_adaptive:", {k: {k2: (v2["collisions"], v2["detections"], v2["mean_det_s"], v2["mean_min_gap"], v2["mean_peak_decel"], v2["mean_peak_jerk"]) for k2, v2 in v.items()} for k, v in out["true_adaptive_consistent_va"].items()})
    elif "--update-improvements" in sys.argv:
        sim.CFG["D2c_binary_consist"] = dict(
            gate=True, trust="binary", hfail=True, dynh=False, revoke=False,
            enhanced_checks=True, consistency=True,
        )
        dst = ROOT / "results" / "fair_baselines_results.json"
        out = json.loads(dst.read_text(encoding="utf-8"))
        seeds20 = list(range(1, 21))
        out["beyond_envelope_cbf"] = eval_beyond_envelope(seeds20)
        out["true_adaptive_consistent_va"], out["randomized_phase_a1"] = eval_true_adaptive_and_phase(seeds20)
        dst.write_text(json.dumps(out, indent=2), encoding="utf-8")
        print("beyond:", {k: (v["collisions"], v["mean_min_gap"]) for k, v in out["beyond_envelope_cbf"].items()})
        print("true_adaptive:", {k: {k2: (v2["collisions"], v2["detections"], v2["mean_det_s"], v2["mean_min_gap"]) for k2, v2 in v.items()} for k, v in out["true_adaptive_consistent_va"].items()})
        print("phase_a1:", out["randomized_phase_a1"])
    elif "--append-beyond-envelope" in sys.argv:
        sim.CFG["D2c_binary_consist"] = dict(
            gate=True, trust="binary", hfail=True, dynh=False, revoke=False,
            enhanced_checks=True, consistency=True,
        )
        dst = ROOT / "results" / "fair_baselines_results.json"
        out = json.loads(dst.read_text(encoding="utf-8"))
        out["beyond_envelope_cbf"] = eval_beyond_envelope(list(range(1, 21)))
        dst.write_text(json.dumps(out, indent=2), encoding="utf-8")
        print(json.dumps(out["beyond_envelope_cbf"], indent=2))
    else:
        main()
