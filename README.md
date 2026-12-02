# CyberAdapt: Cross-Layer Trust Framework Against Authenticated Insider Attacks in V2X Platooning

**Authors:** Srinath Manda, Shivaram More, Krishna Koushik  
**Guide:** P. Vimala Manohara Ruth, Asst. Prof.  
**Institution:** Chaitanya Bharathi Institute of Technology (A), Hyderabad  

---

## Key Verified Results
- **A2 (False-Acceleration Insider):** `0/20` collisions under `CA_full` (`9.86 m` min gap, `20/20` detected in `0.34 s` mean delay, `20/20` revoked) vs `20/20` collisions across baselines (`D0`, `D1`, `D2`, `D2b`, `CA_noconsist`). All `1,280` main runs and `400` $J_{\rm lim}$ sweep runs (`1,520` gated runs, **`10,594,776` live FFI beacons** in `results/sim_results.json`) now execute directly via `sim_integrated.py` → `cyberadapt_native.dll` (`100.0%` benign/insider pass rate; `A4` `0.9449` & `A5` `0.8956` per-beacon outsider blocking), replicated across **60 calibrated SUMO TraCI runs** (`sumo_results.json`: `3/3` baseline collisions vs `0/3` under `CA`, `9.35 m` gap).
- **L2 (Severe Legitimate Braking):** `0/20` collisions and `0/20` false revocations under `CA_full` (`1.19 m` min gap) vs `20/20` collisions under binary switching (`D2`, `D2b`; `3/3` in SUMO TraCI). Adding the **Radar-CBF Safety Filter (Theorem 1)** also eliminates the `1/10` tight-margin braking collision at $V_0 = 10\,\text{m/s}$ (`0/10`, `0.85 m`) and a `10/10` undetectable stealth-bias crash (`0/10`, `2.85 m`).
- **A4 / A5 (Replay / Forged Outsider):** 100% hard-rejected at the cryptographic gate (`0` supervisor intrusion).
- **Cryptographic Cost (`results/native_results.json`, `results/advanced_closures.json`):** `72.99 µs` prove, `61.90 µs` ZK-TAT verify (`42.26 µs` RSU cert verify; `~104.4 µs` uncached verifier sum or `~62.1 µs` when RSU certs are cached per commitment — in the **same latency class as OpenSSL C ECDSA-P256 `106.98 µs`** while adding commitment blinding, and `~8.5×` faster than Java JDK 25 ECDSA-P256 `884.74 µs` on the exact same `i7-14650HX` CPU).
- **Energy-EWMA + Bounded-CUSUM (`results/cusum_results.json`):** `10/10` detection across **all** `0.4–1.4 m/s²` constant, ramp, and zero-mean `0.1 Hz` sinusoidal biases (`120/120` runs) with `0/60` false detections/revocations across benign `L1–L3` driving.
- **Additional Closures & ns-3.46 802.11p (`limitations_eval.json`, `advanced_closures.json`, `ns3_results.json`):** Theorem 2 common quadratic Lyapunov stability across switching headways ($\mu = 0.1266 > 0$; $N=12$ $\|e_{11}\|_{L_2}/\|e_1\|_{L_2} = 0.48$–$0.54$); **`0/5` collisions across 15 real discrete-event `ns-3.46` IEEE 802.11p simulations (`99.91% / 96.60% / 83.07%` PDR, up to `90` competing neighbors & Nakagami fading) plus `0/3` collisions in joint Eclipse SUMO TraCI + `ns-3.46` (`9.52 m` A2 gap vs `3/3` D0 crash)**; `0/10` collisions under Markov GE burst loss (`25.4%` drops, `19`-beacon bursts); `0/10` collisions under simultaneous multi-attacker collusion `{0, 2, 4}`; `0/10` crashes & `0/10` false revocations under radar velocity/range spoofing; and `0.965 s → 0.889 s` post-revocation time-gap recovery.

---

## Project Structure

```
CyberAdapt_Final/
├── README.md                       # Entry point & layout overview
├── QUICK_START.md                  # Step-by-step commands & API examples
├── requirements.txt                # Python dependencies
│
├── native/                         # Rust Ristretto255 ZK-TAT, RSU Cert, Bloom, H-PO & C FFI DLL
├── sim/                            # Coupled live-FFI runner (sim_integrated.py, runpart.py), parity/extension engine (sim.py + CBF/RadarGuard), 802.11p channel (v2x_channel.py), gen.py, report.py
├── validation/                     # Sub-threshold runner, safety metrics, SUMO/ns-3/OOS/CUSUM/closure evaluations
├── integration/                    # SimulatorAdapter, PythonSimAdapter, SUMOAdapter (TraCI), ns3_v2x_platoon.cc
├── parameter_sweep/                # Parameter grid & multi-run sweep analyzer
├── src/                            # Reusable result normalization & analysis library (analysis.py, metrics.py)
├── scripts/                        # Analysis, figure/table generation, and verification CLI scripts
├── dashboard/                      # Interactive web dashboard (http://127.0.0.1:8765)
├── results/                        # Simulation JSONs (main, native, SUMO, ns-3, OOS, CUSUM, limitations_eval, advanced_closures)
├── docs/                           # Complete technical reference, validation report, & Word/PDF project document
├── paper/                          # Primary IEEE TVT LaTeX manuscript (paper.tex), macros, tables, figures
├── SUBMISSION/                     # Self-contained submission package mirror
└── tests/                          # Unit, FFI, fallback, adapter, dashboard, safety, and statistics tests
```

---

## Quick Start

1. **Launch Web Dashboard:**
   ```bash
   python dashboard/server.py
   # Open http://127.0.0.1:8765
   ```
2. **Verify Ablation & Data Integrity:**
   ```bash
   python scripts/verify_ablation.py
   python scripts/verify_integrity.py
   python scripts/generate_validation_report.py
   ```
3. **Run Rust & Python Tests:**
   ```bash
   python scripts/run_all.py
   ```
   *(Or individually: `cd native && cargo test --release`, `python -m pytest tests/`, `python tests/verify_fast.py`)*
4. **Sync Paper, Tables & Submission Bundle:**
   ```bash
   python scripts/sync_submission.py
   ```
