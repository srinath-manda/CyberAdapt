# Quick Start Guide

## What You Have

- **Main Benchmark (`results/sim_results.json`)**: `1,280` main runs (`8` scenarios × `8` defense variants × `20` seeds) + `400` $J_{\rm lim}$ sweep runs executed end-to-end via live Python–Rust FFI (`sim/sim_integrated.py`, `1,520` gated runs, `10,594,776` live cryptographic beacons).
- **Native Rust Crypto (`native/src/`)**: Constant-time Ristretto255 ZK-TAT, RSU Schnorr certificates, Bloom revocation filter, H-PO tags, and ECDH key agreement compiled as `native/target/release/cyberadapt_native.dll` (or `.so`/`.dylib`).
- **Coupled & Replay Validators (`validation/`, `integration/`)**:
  - `validation/cusum_eval.py` — Energy-EWMA + Bounded-CUSUM sub-threshold drift evaluation
  - `validation/fair_baselines_eval.py` — Equal-footing CBF, bounded-authority, and consistent-$(v,a)$ spoofer benchmarks
  - `validation/limitations_eval.py` — Markov Gilbert–Elliott burst packet loss & multi-attacker collusion tests
  - `validation/advanced_closures_eval.py` — Common quadratic Lyapunov $L_2$ switching stability, Radar Guard, & OpenSSL ECDSA-P256 timing
  - `validation/out_of_sample_eval.py` — Randomized parameter & scenario generalization suite
  - `validation/sumo_eval.py` — Calibrated Eclipse SUMO TraCI replication (`60` runs)
  - `validation/ns3_eval.py` — Discrete-event `ns-3.46` IEEE 802.11p & joint SUMO + `ns-3` validation
  - `validation/openacc_replay.py` — Replay driven by recorded Ultra-AV / OpenACC AstaZero leader motion (`1,616` runs across 8 drives; requires external `data/openacc/step3_ASta.csv`)
- **Live Dashboard (`dashboard/server.py`)**: Run `python dashboard/server.py` and open `http://127.0.0.1:8765`.

## Common Workflows

### 1. Build Native Rust Gate & Run Full Test Suite
```bash
cd /path/to/CyberAdapt
pip install -r requirements.txt
cd native && cargo build --release && cd ..
python scripts/run_all.py
```
*(Runs `cargo test --release`, `pytest tests/ -v`, `tests/verify_fast.py`, `scripts/verify_ablation.py`, and `scripts/verify_integrity.py`.)*

### 2. Run Validation Evaluations
```bash
python validation/cusum_eval.py              # -> results/cusum_results.json
python validation/fair_baselines_eval.py     # -> results/fair_baselines_results.json
python validation/limitations_eval.py        # -> results/limitations_eval.json
python validation/advanced_closures_eval.py  # -> results/advanced_closures.json
python validation/out_of_sample_eval.py      # -> results/out_of_sample_results.json
python validation/sumo_eval.py               # Requires Eclipse SUMO -> results/sumo_results.json
python validation/ns3_eval.py                # Requires ns-3.46 (+ SUMO) -> results/ns3_results.json
python validation/openacc_replay.py          # Requires data/openacc/step3_ASta.csv -> results/openacc_replay_results.json
```

### 3. Compile the Manuscript PDF
```bash
cd paper
pdflatex -interaction=nonstopmode paper.tex
pdflatex -interaction=nonstopmode paper.tex
```

### 4. Programmatic Usage (`src/analysis.py` & `src/metrics.py`)
```python
import sys
sys.path.insert(0, "src")

from analysis import load_results, filter_runs, compare_configs
from metrics import compute_metrics

results = load_results()
a2_ca = filter_runs(results, scenario="A2", config="CA")
stats = compute_metrics(a2_ca)
print(f"Mean gap: {stats['gap']['mean']:.2f}m, Mean headway: {stats['headway']['mean']:.2f}s, Collisions: {stats['collisions']}")

comp = compare_configs(results, "A2", "D0", "CA", "gap_m")
print(f"Diff: {comp['difference']:.2f}m, p={comp['p_value']:.4e}")
```

## Key Files
- [README.md](README.md) — Project overview, verified results, third-party dataset download links, and setup steps
- [paper/paper.tex](paper/paper.tex) — *Vehicular Communications* (`elsarticle`) manuscript LaTeX source
- [paper/paper.pdf](paper/paper.pdf) — Compiled manuscript PDF
- [results/](results/) — Saved simulation and validation JSON outputs backing the paper
