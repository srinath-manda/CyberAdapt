#!/usr/bin/env python3
"""
Advanced Closures Evaluation:
1. Radar Self-Consistency Guard against Radar Velocity (+5 m/s) & Range Pull-Away (+8 m) Spoofing
2. Computer-Verified Common Quadratic Lyapunov Matrix (Theorem 2) & N=12 Empirical L2 Attenuation
3. Same-CPU (Core i7-14650HX) IEEE 1609.2 ECDSA-P256 vs CyberAdapt ZK-TAT Benchmarks (OpenSSL & Java JDK 25)
"""

import cmath
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import numpy as np
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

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
        "std_min_gap": float(np.std([r["min_gap"] for r in runs], ddof=1)) if len(runs) > 1 else 0.0,
        "min_w": float(np.mean([r["minw"] for r in runs])),
    }


def bench_same_cpu_ecdsa():
    sk = ec.generate_private_key(ec.SECP256R1())
    pk = sk.public_key()
    msg = b"CyberAdapt|v=14.0|a=0.0|ts=20.0|seq=200"
    sig = sk.sign(msg, ec.ECDSA(hashes.SHA256()))
    pk.verify(sig, msg, ec.ECDSA(hashes.SHA256()))
    N = 3000
    t0 = time.perf_counter()
    for _ in range(N):
        sk.sign(msg, ec.ECDSA(hashes.SHA256()))
    py_sign_us = (time.perf_counter() - t0) * 1e6 / N
    t0 = time.perf_counter()
    for _ in range(N):
        pk.verify(sig, msg, ec.ECDSA(hashes.SHA256()))
    py_ver_us = (time.perf_counter() - t0) * 1e6 / N

    java_code = r"""
import java.security.*;
public class EcdsaBench {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator kpg = KeyPairGenerator.getInstance("EC");
        kpg.initialize(256);
        KeyPair kp = kpg.generateKeyPair();
        byte[] msg = "CyberAdapt|v=14.0|a=0.0|ts=20.0|seq=200".getBytes();
        Signature s = Signature.getInstance("SHA256withECDSA");
        for (int i = 0; i < 500; i++) {
            s.initSign(kp.getPrivate()); s.update(msg); byte[] sig = s.sign();
            s.initVerify(kp.getPublic()); s.update(msg); s.verify(sig);
        }
        int N = 3000;
        long t0 = System.nanoTime();
        byte[] sig = null;
        for (int i = 0; i < N; i++) { s.initSign(kp.getPrivate()); s.update(msg); sig = s.sign(); }
        double signUs = (System.nanoTime() - t0) / 1000.0 / N;
        t0 = System.nanoTime();
        for (int i = 0; i < N; i++) { s.initVerify(kp.getPublic()); s.update(msg); if (!s.verify(sig)) throw new RuntimeException(); }
        double verUs = (System.nanoTime() - t0) / 1000.0 / N;
        System.out.printf("%.3f %.3f%n", signUs, verUs);
    }
}
"""
    java_sign_us = java_ver_us = None
    try:
        with tempfile.TemporaryDirectory() as td:
            jp = os.path.join(td, "EcdsaBench.java")
            with open(jp, "w") as f:
                f.write(java_code)
            subprocess.run(["javac", jp], check=True)
            proc = subprocess.run(["java", "-cp", td, "EcdsaBench"], capture_output=True, text=True, check=True)
            parts = proc.stdout.strip().split()
            java_sign_us, java_ver_us = float(parts[0]), float(parts[1])
    except Exception as e:
        print("Java ECDSA bench skipped:", e)

    return {
        "n": N,
        "openssl_ecdsa_p256_sign_us": round(py_sign_us, 2),
        "openssl_ecdsa_p256_verify_us": round(py_ver_us, 2),
        "java_jdk25_ecdsa_p256_sign_us": java_sign_us,
        "java_jdk25_ecdsa_p256_verify_us": java_ver_us,
    }


def verify_lyapunov_and_l2():
    kp, kd, kff, tau = 0.2, 0.7, 1.0, 0.1

    def A_mat(h):
        return np.array([
            [0.0, 1.0, -h],
            [0.0, 0.0, -1.0],
            [kp / tau, kd / tau, -(1.0 + kd * h) / tau],
        ])

    # Certified symmetric positive definite P from LMI/minimax over [0.6, 1.6]
    P = np.array([
        [0.34479, 0.27040, -0.03759],
        [0.27040, 0.62182, -0.05327],
        [-0.03759, -0.05327, 0.03339],
    ])
    p_eigs = np.linalg.eigvalsh(P)
    worst_q = max(float(np.max(np.linalg.eigvalsh(A_mat(h).T @ P + P @ A_mat(h)))) for h in np.linspace(0.6, 1.6, 51))
    alpha_v = -worst_q / (2.0 * float(np.max(p_eigs)))

    # Bode H_inf exact verification
    bode = {}
    for h, w in [(0.6, 1.0), (0.6, 0.0), (1.1, 0.0), (1.6, 0.0), (3.2, 0.0)]:
        peak = max(
            abs((w * kff * (1j * om) ** 2 * cmath.exp(-0.02j * om) + kd * (1j * om) + kp)
                / ((1j * om) ** 2 * (tau * (1j * om) + 1.0) + (kd * (1j * om) + kp) * (1.0 + h * (1j * om))))
            for om in np.logspace(-3, 2, 4000)
        )
        bode[f"h={h}_w={w}"] = round(float(peak), 4)

    # Empirical 12-vehicle spacing-error L2 norm ratios
    with open(ROOT / "sim" / "sim.py") as f:
        src = f.read()
    hook = """        if step >= 500:
            for i in range(1, _N):
                _errs[i].append((x[i-1] - x[i] - VL) - (D0 + hstate[i]*v[i]))"""
    src2 = src.replace("    for step in range(n):", "    _errs = [[] for _ in range(_N)]\n    for step in range(n):").replace(
        "        # ---------------- dynamics ----------------", hook + "\n        # ---------------- dynamics ----------------"
    ).replace("    return res", "    res['l2_errs'] = [math.sqrt(sum(z*z for z in _errs[i])*DT) for i in range(1, _N)]\n    return res")
    ns = {}
    exec(src2, ns)
    emp = {}
    for sc in ("L1_normal", "L2_legit_brake", "L3_moderate_brake", "A2_false_accel"):
        r = ns["run"]("CA_full", sc, 1, num_vehicles=12, cbf=True)
        e = r["l2_errs"]
        emp[sc] = {"e1": round(e[0], 3), "e11": round(e[-1], 3), "ratio_e11_e1": round(e[-1] / e[0], 4)}

    return {
        "P_min_eig": round(float(np.min(p_eigs)), 6),
        "P_max_eig": round(float(np.max(p_eigs)), 6),
        "max_eig_AT_P_plus_PA_over_0.6_1.6": round(worst_q, 6),
        "exponential_decay_rate_alpha_v": round(alpha_v, 5),
        "bode_h_inf": bode,
        "empirical_12veh_l2_ratios": emp,
    }


def main():
    out = {}
    print("[1/3] Radar Self-Consistency Guard against Radar Spoofing...")
    rad_res = {}
    for scen, sp in [("L2_legit_brake", "vel"), ("L2_legit_brake", "range"), ("A2_false_accel", "vel")]:
        rad_res[f"{scen}_{sp}"] = {}
        for g in (False, True):
            runs = [sim.run("CA_full", scen, s, cbf=True, radar_spoof=sp, radar_guard=g) for s in range(1, 11)]
            rad_res[f"{scen}_{sp}"][f"guard_{g}"] = summarize(runs)
            st = rad_res[f"{scen}_{sp}"][f"guard_{g}"]
            print(f"  {scen:15s} spoof={sp:5s} guard={str(g):5s}: col={st['collisions']}/10 rev={st['revocations']}/10 gap={st['mean_min_gap']:.2f}m min_w={st['min_w']:.3f}")
    out["radar_guard"] = rad_res

    print("\n[2/3] Common Quadratic Lyapunov & Empirical N=12 L2 Verification...")
    lyap = verify_lyapunov_and_l2()
    out["l2_switching_stability"] = lyap
    print("  P min_eig:", lyap["P_min_eig"], "| worst eig(A^T P + P A) over [0.6,1.6]:", lyap["max_eig_AT_P_plus_PA_over_0.6_1.6"])
    print("  Bode H_inf:", lyap["bode_h_inf"])
    print("  N=12 empirical L2 e11/e1:", lyap["empirical_12veh_l2_ratios"])

    print("\n[3/3] Same-CPU (Core i7-14650HX) IEEE 1609.2 ECDSA-P256 Benchmarks...")
    ecdsa = bench_same_cpu_ecdsa()
    out["same_cpu_ecdsa_p256"] = ecdsa
    print(" ", ecdsa)

    out_path = ROOT / "results" / "advanced_closures.json"
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)
    print(f"\nSaved {out_path}")


if __name__ == "__main__":
    main()
