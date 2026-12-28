# CyberAdapt: Cross-Layer Trust Framework Against Authenticated Insider Attacks in V2X Platooning

**Authors:** Srinath Manda (`mandasrinath16@gmail.com`, Corresponding Author), Shivaram More, P. Vimala Manohara Ruth, Krishna Koushik  
**Affiliation:** Department of Computer Science and Engineering (IoT and Cyber Security including Blockchain Technology), Chaitanya Bharathi Institute of Technology (A), Hyderabad, Telangana 500075, India  
**Manuscript:** [paper/paper.tex](paper/paper.tex) / [paper/paper.pdf](paper/paper.pdf) (Elsevier *Vehicular Communications* `elsarticle` format)

---

## Overview

CyberAdapt is a receiver-side defense pipeline for Cooperative Adaptive Cruise Control (CACC) platoons facing both external packet attackers and compromised insider vehicles holding valid cryptographic credentials. It combines:

1. **Ristretto255 Authentication Gate (`native/`, `sim/crypto_native_bridge.py`):** Four-stage admission check combining timestamp freshness, V2V HMAC-SHA256 link MAC, O(1) Bloom revocation filter, RSU Schnorr certificate + ZK-TAT knowledge proof, and H-PO role-policy binding.
2. **Continuous Radar-Verified Trust Supervisor (`sim/sim.py`, `sim/trust_supervisor.py`):** Evaluates kinematic jerk, reported-vs-radar velocity error, kinematic consistency ($\iota_k$), range-derivative sanity, and optional temporal **Bounded-CUSUM + Energy-EWMA** drift accumulation to modulate feedforward weight $w_k \in [0,1]$ and slew-limited target headway $h(w_k)$ before revoking detected insiders.
3. **Radar Control Barrier Function Safety Filter (`sim/sim.py`):** Enforces forward collision invariance within bounded braking assumptions while keeping trust-filtered acceleration transitions smooth.

---

## Key Verified Results

- **Main Longitudinal Benchmark & FFI Gate (`results/sim_results.json`):** Across `1,280` canonical runs (`8` scenarios × `8` defense variants × `20` seeds) plus `400` $J_{\rm lim}$ sweep runs (`1,520` gated runs; `10,594,776` live FFI beacons), core `CA` (`CA_full`) records `0/20` collisions on nominal false-acceleration (`A2`, `9.86 m` min gap, `20/20` detected in `0.34 s` mean delay) vs `20/20` collisions in `D0`/`D1`/`D2`/`D2b`/`CA_noconsist`, and `0/20` collisions or false revocations on severe braking (`L2`, `1.19 m` min gap) vs `20/20` collisions for binary switching (`D2`/`D2b`).
- **Cryptographic Latency (`results/native_results.json`, `results/advanced_closures.json`):** `72.99 µs` ZK-TAT prove, `61.90 µs` verify (`42.26 µs` RSU Schnorr certificate + `0.252 µs` HMAC; `~104.7 µs` uncached / `~62.4 µs` cached vs `~214 µs` uncached / `107.0 µs` cached OpenSSL ECDSA-P256 on the same CPU), plus Ristretto255 ECDH key agreement (`28.56 µs` keygen, `62.55 µs` agree).
- **Sub-Threshold Drift Detection (`results/cusum_results.json`):** `CA+CUSUM+E` (without CBF) detects `10/10` runs across all `0.4–1.4 m/s²` constant (`6.37–0.46 s`), ramp (`13.59–5.28 s`), and `0.1 Hz` sinusoidal (`21.38–1.65 s`) biases (`120/120` runs) with `0/60` benign false detections/revocations.
- **CBF & Consistent-$(v,a)$ Baselines (`results/fair_baselines_results.json`):** With predecessor deceleration $\le 7\text{ m/s}^2$, `CA+CBF` records `0` collisions, lowers `A1` phantom deceleration from `3.17 m/s²` (`D0+CBF`) and `0.86 m/s²` (bounded-feedforward CBF) to `0.39 m/s²`, and detects `20/20` nominal insider runs vs `0/20` for tested CBF baselines. Under a `-9.0 m/s²` panic stop ($\tau = 0.25\text{ s}$), `CA+CBF` records `1/20` collisions on pair `(0,1)` (`0/20` on `(2,3)`), while `CA+CUSUM+E` catches step (`0.095 s`), slow-ramp (`3.06 s / 2.30 s`), oscillatory (`5.70 s`), and discrete near-corner (`4.09 s`) consistent-$(v,a)$ spoofers `20/20`.
- **SUMO, `ns-3.46` IEEE 802.11p & Adversarial Closures (`results/sumo_results.json`, `results/ns3_results.json`, `results/limitations_eval.json`, `results/advanced_closures.json`):** Replicated across `60` Eclipse SUMO TraCI runs (`0/3` CA crashes on A2/L2 vs `3/3` baseline crashes), `15` `ns-3.46` 802.11p runs (`99.91% / 96.60% / 83.07%` PDR, `0` crashes), `3` joint SUMO + `ns-3.46` runs (`9.52 m` A2 gap vs `3/3` D0 crashes), Markov Gilbert–Elliott burst drops (`25.4%` loss, `0/10` crashes with CBF), multi-attacker `{0,2,4}` runs (`0/10` crashes with CBF), and Radar Guard spoofs (`0/10` crashes & `0/10` false revocations).
- **Recorded OpenACC Leader-Motion Replay (`results/openacc_replay_results.json`):** Replays `8` independent Ultra-AV OpenACC AstaZero platoon drives (`2.92 h` benign driving, `99` non-overlapping `100 s` attack windows × `4` attacks = `396` attack runs per configuration) with simulated followers, radar, beacons, and frozen thresholds:
  - **Benign (`2.92 h`):** `0` collisions and `0` false revocations across `D0`, `CA`, `CA+CUSUM+E`, and `CA+CBF`.
  - **Attack Windows (`396` runs/config):** `D0` collides `99/396` times (`99/99` on `A2`); `CA`, `CA+CUSUM+E`, and `CA+CBF` record `0/396` collisions; `CA+CUSUM+E` detects `396/396` attacks (`A1`, `A2`, `A3`, and `0.4 m/s²` drift).

---

## Repository Structure

```
CyberAdapt/
├── README.md                  # Project overview, third-party data notes & run steps
├── QUICK_START.md             # Quick command reference & Python analysis API
├── requirements.txt           # Python package dependencies
├── .gitignore                 # Excludes build artifacts, local drafts & OpenACC CSVs
│
├── native/                    # Rust crate (Ristretto255 ZK-TAT, RSU Schnorr cert, Bloom, H-PO, FFI)
├── sim/                       # Coupled FFI simulator (sim_integrated.py), core engine (sim.py), V2X channel, figure/table scripts
├── validation/                # CUSUM, fair baselines, limitations, advanced closures, OOS, SUMO, ns-3 & OpenACC replay scripts
├── integration/               # SimulatorAdapter, SUMOAdapter (TraCI), platoon SUMO XMLs, ns3_v2x_platoon.cc
├── src/                       # Reusable result loading, filtering & metrics utilities
├── scripts/                   # Unified test runner (run_all.py) & verification scripts
├── dashboard/                 # Interactive local web dashboard (server.py)
├── results/                   # Saved JSON/Markdown outputs backing tables & figures in the paper
├── paper/                     # Elsevier elsarticle manuscript (paper.tex, paper.pdf, tab_*.tex, nums.tex, figs/)
└── tests/                     # Unit, FFI, fallback, adapter, leader-trace, dashboard & safety tests (+ synthetic CSV fixtures)
```

---

## Setup & Reproduction

### 1. Prerequisites
- **Python 3.10+** with packages from `requirements.txt`:
  ```bash
  pip install -r requirements.txt
  ```
- **Rust / Cargo** (tested with `rustc 1.100.0` / `cargo 1.100.0`) to build `native/` into `native/target/release/cyberadapt_native.{dll,so,dylib}`.
- **Optional external simulators:**
  - **Eclipse SUMO** (`sumo`, `traci`, `sumolib`) for `validation/sumo_eval.py` and joint SUMO+`ns-3` tests.
  - **`ns-3.46`** (Linux/WSL C++ build using `integration/ns3_v2x_platoon.cc`) for `validation/ns3_eval.py`.
  - **LaTeX (`pdflatex`)** for compiling `paper/paper.tex`.

### 2. Build Native Library & Run All Tests
```bash
cd native
cargo build --release
cargo test --release
cd ..

python scripts/run_all.py
```
`scripts/run_all.py` runs `cargo test --release`, `pytest tests/ -v`, `tests/verify_fast.py`, `scripts/verify_ablation.py`, and `scripts/verify_integrity.py`.

### 3. Re-run Validation Suites
```bash
python validation/cusum_eval.py
python validation/fair_baselines_eval.py
python validation/limitations_eval.py
python validation/advanced_closures_eval.py
python validation/out_of_sample_eval.py
python validation/sumo_eval.py              # requires Eclipse SUMO
python validation/ns3_eval.py               # requires ns-3.46 + SUMO
```

### 4. Third-Party OpenACC Trajectory Data (Not Redistributed)
The recorded leader trajectories used by `validation/openacc_replay.py` come from the **Ultra-AV** cleaned release of the **JRC OpenACC AstaZero** dataset and are **not redistributed** in this repository (`data/` is gitignored):

- **Ultra-AV Figshare archive:** <https://figshare.com/articles/dataset/Ultra-AV_A_unified_longitudinal_trajectory_dataset_for_automated_vehicle/26339512>
- **Original JRC OpenACC Database:** <https://data.europa.eu/data/datasets/9702c950-c80f-4d2f-982f-44d06ea0009f>

To re-run the OpenACC replay:
1. Download the Ultra-AV dataset from Figshare (`step3_ASta.csv` from the AstaZero car-following data).
2. Place `step3_ASta.csv` at `data/openacc/step3_ASta.csv`.
3. Run:
   ```bash
   python validation/openacc_replay.py
   ```

### 5. Compile the Manuscript & Launch Dashboard
```bash
# Compile Elsevier manuscript PDF (requires pdflatex)
cd paper
pdflatex -interaction=nonstopmode paper.tex
pdflatex -interaction=nonstopmode paper.tex
cd ..

# Launch interactive results dashboard at http://127.0.0.1:8765
python dashboard/server.py
```
