# Quick Start Guide

## What You Have

- **Main Benchmark (`results/sim_results.json`)**: `1,280` main runs (`8` scenarios × `8` defense variants × `20` seeds) + `400` $J_{\rm lim}$ sweep runs executed end-to-end via live Python–Rust FFI (`sim_integrated.py`, `1,520` gated runs, `10,594,776` live cryptographic beacons)
- **Native Rust Crypto (`native/target/release/cyberadapt_native.dll`)**: Constant-time Ristretto255 ZK-TAT, RSU certs, Bloom filter, H-PO with `OnceLock` FFI caching
- **Coupled Simulators (`sim/sim_integrated.py`, `integration/sumo_adapter.py`, `integration/ns3_v2x_platoon.cc`)**: Live FFI crypto gate + TrustSupervisor + Radar-CBF + Radar Guard + calibrated headless SUMO TraCI (`sumo_eval.py`) + real discrete-event `ns-3.46` IEEE 802.11p (`ns3_eval.py`)
- **Research Extensions (`validation/`, `sim/v2x_channel.py`)**: Out-of-sample (`out_of_sample_eval.py`), Energy-EWMA CUSUM (`cusum_eval.py`), Markov 802.11p GE & multi-attacker closures (`limitations_eval.py`), and CQLF $L_2$ + Radar Guard + same-CPU ECDSA-P256 (`advanced_closures_eval.py`)
- **Live Dashboard (`dashboard/server.py`)**: `python dashboard/server.py` → `http://127.0.0.1:8765`

## Common Workflows

### 1. Regenerate Tables, Figures, Reports & Sync Submission Package
```bash
cd E:\final_proj_implementation\CyberAdapt_Final
python scripts/sync_submission.py
```
*(Runs `sim/gen.py`, `sim/report.py`, `scripts/generate_validation_report.py`, compiles `paper/paper.tex`, and mirrors outputs to `SUBMISSION/`.)*

### 2. Run Verification & Full Test Suite
```bash
python scripts/run_all.py
```
*(Runs `cargo test --release`, `pytest tests/`, `tests/verify_fast.py`, `scripts/verify_ablation.py`, and `scripts/verify_integrity.py`.)*

### 3. Run SUMO, ns-3.46, Out-of-Sample, CUSUM & Closure Evaluations
```bash
python validation/sumo_eval.py              # Saves results/sumo_results.json (60 TraCI runs)
python validation/ns3_eval.py               # Runs ns-3.46 (WSL) + joint SUMO+ns3 -> results/ns3_results.json
python validation/out_of_sample_eval.py     # Saves results/out_of_sample_results.json
python validation/cusum_eval.py             # Saves results/cusum_results.json
python validation/limitations_eval.py       # Saves results/limitations_eval.json
python validation/advanced_closures_eval.py # Saves results/advanced_closures.json
python validation/fair_baselines_eval.py    # Saves results/fair_baselines_results.json (24-core parallel)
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

## Reference Documents
- [README.md](README.md) — Clean project map and quick commands
- [docs/COMPLETE_PROJECT_DOCUMENT.md](docs/COMPLETE_PROJECT_DOCUMENT.md) — Comprehensive technical & audit reference
- [docs/VALIDATION_REPORT.md](docs/VALIDATION_REPORT.md) — Generated 64-config validation metrics
- [paper/paper.tex](paper/paper.tex) — Primary IEEE TVT manuscript source
- [SUBMISSION/00_README.md](SUBMISSION/00_README.md) — Canonical submission bundle index
