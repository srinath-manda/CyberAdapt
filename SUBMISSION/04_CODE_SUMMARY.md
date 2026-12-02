# CyberAdapt Code Summary

## Key Implemented Modules

### 1. Simulation & Cryptographic Gate (`sim/`)
- `sim_integrated.py` & `runpart.py`: End-to-end simulation integrating native Rust FFI ZK-TAT/RSU certificates (`OnceLock`), `RevocationBloomFilter`, `HPO`, `TrustSupervisor`, and `SafetyMetricsCollector` — now powering all `1,280` main runs and `400` $J_{\rm lim}$ sweep runs (`1,520` gated runs, `10,594,776` live beacons) in `results/sim_results.json`.
- `sim.py`: Parity kinematic simulator and extension engine (`cbf`, Energy-EWMA `cusum`, `radar_guard`, `post_rev_headway`, `extra_attackers`, `v2x_channel`) used for out-of-sample, CUSUM, and replay extensions.
- `gen.py` & `report.py`: Generates canonical LaTeX tables/macros (`paper/tab_*.tex`, `paper/nums.tex`), figures (`mapping.pdf`, `a2.pdf`, `l2.pdf`), and descriptive scenario report (`results/scenario_results.md`).

### 2. Native Cryptographic Layer (`native/`)
- Rust implementation on Ristretto255 (`curve25519-dalek` 4.1.3): ZK-TAT prove/verify, Schnorr RSU certificates, `OnceLock` cached FFI context, constant-time vs SMBP vs naive scalar multiplication benchmarks, H-PO tags, and Bloom filter.

### 3. Validation, Adapters & Sweeps (`validation/`, `integration/`, `parameter_sweep/`)
- `validation/`: `sumo_eval.py`, `ns3_eval.py`, `out_of_sample_eval.py`, `cusum_eval.py`, `limitations_eval.py`, `advanced_closures_eval.py` (CQLF Theorem 2, Radar Guard A8, same-CPU ECDSA-P256), sub-threshold runner, and `SafetyMetricsCollector`.
- `integration/`: Unified `SimulatorAdapter` / `SimulatorFactory`, `PythonSimAdapter`, headless `SUMOAdapter` (`netconvert` + TraCI), and C++ `ns-3.46` IEEE 802.11p simulator (`ns3_v2x_platoon.cc`).
- `parameter_sweep/`: Configurable parameter grids and multi-run sweep analyzer.

### 4. Web Dashboard & Automation (`dashboard/`, `scripts/`, `src/`)
- `dashboard/`: Python HTTP + SSE (`/api/stream`) live visualization server and web UI.
- `tests/`: Automated unit, FFI, dashboard HTTP, fallback, SUMO/Phase 3, safety-metrics, and statistical tests.
