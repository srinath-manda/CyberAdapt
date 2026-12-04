# CyberAdapt: Cross-Layer Trust Framework Against Authenticated Insider Attacks in V2X Platooning

**Authors:** Srinath Manda, Shivaram More, Krishna Koushik  
**Guide:** P. Vimala Manohara Ruth, Asst. Prof.  
**Institution:** Chaitanya Bharathi Institute of Technology (A), Hyderabad  

---

## Key Verified Results
- **A2 (False-Acceleration Insider):** `0/20` collisions under `CA_full` (`9.86 m` min gap, `20/20` detected in `0.34 s` mean delay, `20/20` revoked) vs `20/20` collisions across baselines (`D0`, `D1`, `D2`, `D2b`, `CA_noconsist`). All `1,280` main runs and `400` $J_{\rm lim}$ sweep runs (`1,520` gated runs, **`10,594,776` live FFI beacons** in `results/sim_results.json`) now execute directly via `sim_integrated.py` → `cyberadapt_native.dll` (`100.0%` benign/insider pass rate; `A4` `0.9449` & `A5` `0.8956` per-beacon outsider blocking), replicated across **60 calibrated SUMO TraCI runs** (`sumo_results.json`: `3/3` baseline collisions vs `0/3` under `CA`, `9.35 m` gap).
- **L2 (Severe Legitimate Braking):** `0/20` collisions and `0/20` false revocations under `CA_full` (`1.19 m` min gap) vs `20/20` collisions under binary switching (`D2`, `D2b`; `3/3` in SUMO TraCI). Adding the **Radar-CBF Safety Filter (Theorem 1)** also eliminates the `1/10` tight-margin braking collision at $V_0 = 10\,\text{m/s}$ (`0/10`, `0.85 m`) and a `10/10` undetectable stealth-bias crash (`0/10`, `2.85 m`).
- **A4 / A5 (Replay / Forged Outsider):** 100% hard-rejected at the cryptographic gate (`0` supervisor intrusion).
- **Cryptographic Cost & ECDH Key Agreement (`results/native_results.json`, `results/advanced_closures.json`):** `72.99 µs` prove, `61.90 µs` ZK-TAT verify (`42.26 µs` RSU Schnorr cert verify + `0.252 µs` HMAC; `~104.7 µs` uncached vs `~214 µs` uncached OpenSSL ECDSA-P256, or `~62.4 µs` vs `107.0 µs` cached per commitment; JDK 25 `884.74 µs` on a JVM stack). Ristretto255 ECDH wraps per-epoch H-PO secrets and derives pairwise V2V link MAC keys (`28.56 µs` keygen, `62.55 µs` agree).
- **Energy-EWMA + Bounded-CUSUM & Fair Baselines (`results/cusum_results.json`, `results/fair_baselines_results.json`):** `10/10` detection across **all** `0.4–1.4 m/s²` constant (`6.37–0.46 s`), ramp (`13.59–5.28 s`), and zero-mean `0.1 Hz` sinusoidal (`21.38–1.65 s`) biases (`120/120`, detection floor `~0.30 m/s²` deadzone / `~0.36 m/s²` rms EWMA) with `0/60` benign false detections/revocations. Equal-footing CBF baselines prevent nominal braking collisions, yet unbounded `D0/D1+CBF` suffer `A1` phantom deceleration (`3.17 m/s²`), binary `L2` jerks (`13.84–27.94 m/s³`), `0/20` insider detection, and `16/20` (`15/20` at `b_max=9`) collisions under `-9.0 m/s²` panic braking (`tau = 0.25 s`, `pair (0,1)`, `0/20` on `(2,3)`) vs `0/20` for `D2b/D2c/Bounded/h=1.6` (`0.96 / 1.10 / -- / 1.49 s` pre-brake TG) and `1/20` (`0/20` at `(2,3)`, `0.85 s` pre-brake TG) for `CA+CBF`; against bounded-authority CBF (`0.86 m/s²`, `0/20` det.), `CA+CBF` halves residual `A1` decel/jerk (`0.39 m/s²` / `2.81 m/s³`) while adding `20/20` detection. Step (`+3.0`), slow-ramp (`J <= 10, iota = 0`), oscillatory (`0.8 m/s²`, `|dv|<1.5`), and discrete near-corner (`A=1.35, omega=2.60 rad/s, 3.51 m/s², iota_k=0`) spoofers are caught `20/20` in `0.095 s`, `3.06 s / 2.30 s`, `5.70 s`, and `4.09 s` (while `D0+CBF` hits `31.37 m/s³` CBF jerk on the near-corner attack; without CBF under `-9.0 m/s²` panic braking, `D0` and `CA` collide `20/20` at `-24.45 m` / `-7.82 m` vs `1/20` / `0/20` at `(2,3)` with CBF).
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
