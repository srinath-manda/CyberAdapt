# CyberAdapt Test Suite

## Automated Test Modules

### Native Rust Crate (`native/`)
- `cargo test --release`: Ristretto255 ZK-TAT proof/verification, RSU certificate issue/verify, nonce-reuse attack verification, FFI boundary tests, and Dudect-style constant-time Welch's t-test (`|t| < 4.5`) + trimmed timing CV check.

### Python Simulation, Integration & Safety Tests (`tests/`)
- `tests/test_sim.py` & `tests/verify_fast.py`: Core kinematic platoon simulation, `CFG` checks, SSE stream framing, and scenario validation.
- `tests/test_sim_integrated.py`: Coupled FFI crypto gate + `TrustSupervisor` + `SafetyMetricsCollector` across insider, outsider, and benign scenarios.
- `tests/test_ffi_integration.py`: Python–Rust `ctypes` FFI bindings (`cyberadapt_native.dll`).
- `tests/test_backend_fallback.py`: Graceful fallback to pure-Python secp256k1 when native library is unavailable.
- `tests/test_simulator_adapters.py`: `SimulatorAdapter`, `PythonSimAdapter`, `SUMOAdapter` (`netconvert` + TraCI), and `SimulatorFactory`.
- `tests/test_dashboard.py`: Local HTTP API and dashboard data aggregation tests.
- `tests/test_safety_metrics_api.py` & `tests/test_safety_metrics_integration.py`: `SafetyMetricsCollector` API & end-to-end safety differentiation tests.
- `tests/test_statistical_analysis.py`: `SubThresholdAnalyzer` statistical analysis (Welch's t-test, Bonferroni correction, Cohen's d).

## Verification Commands
```bash
python scripts/run_all.py
python scripts/sync_submission.py
python validation/sumo_eval.py
python validation/ns3_eval.py
python validation/out_of_sample_eval.py
python validation/cusum_eval.py
python validation/limitations_eval.py
python validation/advanced_closures_eval.py
python validation/fair_baselines_eval.py
```

`python scripts/run_all.py` executes:
1. `cd native && cargo test --release` (14 passed, 2 ignored)
2. `python -m pytest tests/ -v` (60 passed, 4 skipped, 18 subtests passed)
3. `python tests/verify_fast.py` (25/25 passed)
4. `python scripts/verify_ablation.py`
5. `python scripts/verify_integrity.py`
