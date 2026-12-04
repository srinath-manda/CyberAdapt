# CyberAdapt Architecture

## System Overview

CyberAdapt separates **cryptographic message authentication** from **physical message plausibility** across three coordinated stages on each follower OBU:

1. **Authentication Gate (`native/` & `sim/crypto_native_bridge.py`)**: Hard-rejects unauthenticated, malformed, stale, replayed, or revoked V2X beacons.
2. **Trust Supervisor (`sim/sim_integrated.py`, `sim/sim.py`)**: Scores kinematic consistency against local radar and computes a continuous trust weight `w in [0.05, 1.0]`.
3. **Graded Controller (`sim/sim_integrated.py`, `sim/sim.py`)**: Blends cooperative CACC with radar-only ACC via `w` and adapts time headway `h(w)` cleanly.

## Pipeline Flow

```
Platoon Predecessor OBU
  └─▶ V2X Beacon (v, a, ts, seq, H-PO tag, ZK-TAT token + RSU cert)
        │
        ▼
[1. Authentication Gate — Hard Reject on Failure]
  • Freshness window (|t - ts| <= 200 ms), Stage-1 HMAC-SHA256 (0.252 us) & monotonic seq check
  • Revocation Bloom filter query (m = 32,768 bits, k = 4, 0.098 us)
  • RSU Schnorr certificate (42.26 us) + Ristretto255 ZK-TAT verify (61.90 us)
  • Epoch-scoped H-PO tag match (0.144 us; ~104.7 us uncached / ~62.4 us cached total)
        │ accepted telemetry
        ▼
[2. Cyber-Physical Trust Supervisor]
  • Jerk check (J_lim = 10.0 m/s^3) with 0.5 s radar corroboration (< 0.7 m/s^2)
  • Radar-speed residual (dv_lim = 1.5 m/s)
  • Acceleration-speed internal consistency (iota_lim = 1.2 m/s^2)
  • Optional Energy-EWMA (r_ic^2 + r_v^2) + Bounded-CUSUM drift monitor (k_ref = 0.25, H_CUSUM = 4.0, E_k in [0.09, 0.13])
  • Optional Radar Self-Consistency Guard (`radar_guard`: range-derivative & step-jump checks)
  • Leaky-max accumulator S_k = max(z_k, 0.98 * S_{k-1}) -> shifted sigmoid w(S) in [0.05, 1.0]
  • Revocation report triggered when w <= 0.2 for 1 s (effective 1 s later)
        │ w, S
        ▼
[3. Graded Control, Dynamic Headway & Formal Safety Filter]
  • u = a_ACC(h) + w * K_ff * a_rep (radar-only if stale > 0.5 s)
  • h(w) = h_nom (0.6 s) + (1 - w)*(h_fail (1.6 s) - h_nom), slew-limited to 0.25 s/s (optional post-rev recovery h_post = 1.1 s)
  • Optional Radar-CBF safety filter (Theorem 1: u_cmd <= u_CBF, guaranteeing d_i >= 0.8 m) & Theorem 2 CQLF L2 stability
  • Output jerk limiter 3.8 m/s^3 (bypassed on emergency or CBF activation), clip [-8, +3] m/s^2
```
