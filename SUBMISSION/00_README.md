# CyberAdapt: Cross-Layer Trust Framework Against Authenticated Insider Attacks in V2X Platooning

**Research Paper Title:** *CyberAdapt: Cross-Layer Trust Framework Against Authenticated Insider Attacks in V2X Platooning*

## Package Contents

1. **00_README.md** - Package overview and reproduction commands
2. **01_VALIDATION_REPORT.md** - Comprehensive validation report (synced with `docs/VALIDATION_REPORT.md`)
3. **02_SIMULATION_RESULTS.json** - Canonical simulation data (64 scenario/defense groups x 20 seeds = 1,280 runs)
4. **03_SCENARIO_RESULTS.md** - Scenario-by-scenario descriptive margin & collision analysis
5. **04_CODE_SUMMARY.md** - Code statistics and structure
6. **05_ARCHITECTURE.md** - System architecture documentation
7. **06_IMPLEMENTATION.md** - Implementation phases summary
8. **07_TEST_RESULTS.md** - Verified test commands and suites
9. **08_RESEARCH_PAPER.tex / .pdf** - Final research paper (synchronized with `paper/paper.tex`)
10. **09_PERFORMANCE.md** - Verified native Rust crypto, live-FFI, SUMO TraCI, ns-3.46, OOS & CUSUM benchmarks

## Quick Start

### Run Simulations & Verification
```bash
# Main 1,280-run kinematic benchmark & table/figure regeneration
cd sim
python runpart.py L1_normal L2_legit_brake L3_moderate_brake A1_false_brake A2_false_accel A3_stealth_ramp A4_replay A5_forged
python report.py
python gen.py
cd ..

# Verification & sync scripts
python scripts/run_all.py
python scripts/sync_submission.py
python scripts/verify_ablation.py
python scripts/verify_integrity.py
```

### Run Tests
```bash
# Native Rust Ristretto255 + constant-time Dudect tests
cd native && cargo test --release && cd ..

# Core Python tests
python tests/test_sim.py
python tests/test_dashboard.py
python tests/test_ffi_integration.py
python tests/test_simulator_adapters.py
python tests/test_sim_integrated.py
```

## Key Verified Results

- **A2 (False Acceleration)**: Collisions drop from 20/20 (`D0`, `D1`, `D2`, `D2b`, `CA-NC`) to `0/20` under `CA_full`, with `20/20` detection (mean delay `0.34 s`) and `9.86 m` mean minimum gap; all `1,280` main runs and `400` $J_{\rm lim}$ sweep runs (`1,520` gated runs, `10,594,776` live beacons in `sim_results.json`) run directly via live Python–Rust FFI (`sim_integrated.py`), replicated across **60 calibrated SUMO TraCI runs** (`3/3` baseline collisions vs `0/3` under `CA`, `9.35 m` gap).
- **L2 (Severe Legitimate Braking)**: Binary switching (`D2`, `D2b`) collides in `20/20` custom (`3/3` SUMO) runs; `CA_full` achieves `0/20` (`0/3` SUMO) and `0/20` false revocations (`1.19 m` gap). **Radar-CBF (Theorem 1)** eliminates the `1/10` tight-margin crash at `10 m/s` (`0/10`, `0.85 m`) and a `10/10` undetectable-bias crash (`0/10`, `2.85 m`).
- **Energy-EWMA CUSUM (`cusum_results.json`)**: `10/10` detection across all `0.4–1.4 m/s^2` constant (`6.37–0.46 s`), ramp (`13.59–5.28 s`), and zero-mean `0.1 Hz` sine (`21.38–1.65 s`) biases (`120/120`, deadzone floor `~0.30 m/s^2`) with `0/60` benign false alarms.
- **Native Rust Gate, ECDH, ns-3.46 & Same-CPU IEEE 1609.2 (`native_results.json`, `advanced_closures.json`, `fair_baselines_results.json`, `ns3_results.json`)**: `72.99 us` prove, `61.90 us` ZK verify (`~104.7 us` uncached w/ `42.26 us` RSU Schnorr cert + `0.252 us` HMAC — same latency class as OpenSSL ECDSA-P256 `106.98 us`: `62.4 vs 107.0 us` cached, `~104.7 vs ~214 us` uncached; JDK 25 `884.74 us` on JVM), `0.144 us` H-PO, `0.098 us` Bloom, and Ristretto255 ECDH key agreement (`28.56 us` keygen, `62.55 us` agree, `288 B` serialized beacon); plus **Theorem 2 CQLF $L_\infty$ ISS ($\alpha_V=0.0799\,\text{s}^{-1}$) & $L_2$ switching stability certificate** ($\mu = 0.1266 > 0$), **equal-footing CBF/ACC/bounded-authority & consistent-`(v,a)` benchmarks (`-9.0 m/s^2` out-of-envelope: `20/20` un-filtered `D0/CA`; `0/20` on `(2,3)` for all CBFs; upstream `(0,1)` `16/20` / `15/20` vs `0/20` for `D2b/D2c/Bounded/h=1.6` and `1/20` at `0.85 s` pre-brake TG for `CA+CBF`; slow-ramp `2.30 s`, bounded-$\Delta v$ `5.70 s`, and discrete `iota_k=0` near-corner `3.51 m/s^2` `4.09 s` detection)**, **15 discrete-event `ns-3.46` IEEE 802.11p simulations (`0/5` collisions across `0/40/90` neighbors + `0/3` collisions in joint SUMO + `ns-3` Nakagami fading)**, **802.11p GE burst-drop resilience**, **multi-attacker `{0,2,4}`**, and **Radar Guard (`A8`)**.
