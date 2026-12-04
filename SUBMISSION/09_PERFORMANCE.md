# CyberAdapt Measured Performance Benchmarks

All timing values below are measured directly from `results/native_results.json` on Windows 11 (Intel Core i7-14650HX, `curve25519-dalek` 4.1.3 release build) and the 1,280-run kinematic benchmark in `results/sim_results.json`.

## Cryptographic Gate Performance (`results/native_results.json`)

| Operation | Mean (us) | p95 (us) | Iterations |
|-----------|-----------|----------|------------|
| ZK-TAT Prove | 72.99 | 77.00 | 3,000 |
| ZK-TAT Verify | 61.90 | 67.90 | 3,000 |
| RSU Cert Issue | 25.98 | -- | 3,000 |
| RSU Cert Verify | 42.26 | 43.00 | 3,000 |
| SMBP w=1 Scalar Mult | 19.59 | 21.50 | 3,000 |
| Naive Double-and-Add | 59.89 | 62.70 | 3,000 |
| Library Variable-Base | 29.91 | 32.70 | 3,000 |
| Library Fixed-Base | 12.68 | 12.60 | 3,000 |
| H-PO SHA-256 Tag | 0.144 | -- | 200,000 |
| H-PO HMAC Tag | 0.252 | -- | 200,000 |
| H-PO HMAC 16-Attr Match | 3.420 | -- | 50,000 |
| Bloom Filter Query (4 KiB) | 0.098 | -- | 200,000 |

- Verifier-side ZK-TAT + H-PO + HMAC (`0.252 us`) + Bloom stages total ~62.4 us (0.062% of the 100 ms 10 Hz beacon period; ~104.7 us including RSU certificate verification).
- Bloom filter false positives: 29 / 2,000,000 queries (1.45e-5 vs theoretical 1.23e-5).

## Kinematic Benchmark Suite (`results/sim_results.json`)

| Metric | Value |
|--------|-------|
| Scenarios | 8 (L1, L2, L3, A1, A2, A3, A4, A5) |
| Defense Configurations | 8 (D0, D1, D2, D2b, CA, CA-NR, CA-FH, CA-NC) |
| Scenario x Defense Groups | 64 |
| Seeds per Group | 20 (seeds 1..20) |
| Total Main Benchmark Runs (`main` + `jsweep`) | `1,280` main + `400` `jsweep` = `1,680` runs (`1,520` live-FFI gated runs) |
| Live FFI Beacons Executed (`sim_results.json`) | `10,594,776` packets (`7,850,892` main + `2,743,884` `jsweep`, 16-worker batch in `893.5 s`) |
| 16-Worker Batch FFI Latencies (840 benign/insider) | `414.54 us` prove, `371.70 us` verify, `16.02 us` H-PO, `37.05 us` Bloom (`100.0%` pass) |
| Outsider Gate Rejection (`sim_results.json`) | `A4_replay`: `0.9449` pass (`7,254` pkts/run); `A5_forged`: `0.8956` (`7,654` pkts/run) |

## Single-Process Coupled FFI, SUMO TraCI, Out-of-Sample, CUSUM & Limitation-Closure Suites

| Suite | Scope | Key Verified Measurements |
|---|---|---|
| Single-Process Coupled FFI (`limitations_eval.json`) | 20 seeds each on `A2` & `L2` (40 x 100 s runs, ~6,860 pkts/run) | `A2`: `0/20` coll. (`9.86 m`), `20/20` det (`0.34 s`); `L2`: `0/20` (`1.19 m`); `107.3 us` prove, `99.5 us` verify, `100.0%` pass |
| Headless SUMO TraCI (`sumo_results.json`) | 60 runs (`L1, L2, A1, A2, A3` x 4 configs x 3 seeds, `45 s`) | `A2`: `3/3` coll. (`D0/D2b/CA-NC`), `0/3` (`9.35 m`, `CA`); `L2`: `3/3` coll. (`D2b`), `0/3` (`0.87 m`, `CA`) |
| Out-of-Sample (`out_of_sample_results.json`) | 360 runs (`V0 in {10..28}`, `N in {5,8,12}`, `idx in {0..4}`) | `0/10` coll. across `14-28 m/s`, `N in {5,8,12}`, all attacker idx; `1/10` `L2@10 m/s` resolved to `0/10` with Radar-CBF (`0.85 m`) |
| Energy-EWMA CUSUM (`cusum_results.json`) | 240 runs (`k_ref=0.25, H=4.0`, `E_k` on `r_ic^2+r_v^2`) | `0/60` benign false alarms (`min_w=0.971`); **`10/10` detection across ALL `0.4-1.4 m/s^2` constant, ramp, & sine biases (including `sine 0.4` at `21.38 s`)** |
| Fair Baselines & Bounded-Residual (`fair_baselines_results.json`) | Equal-footing CBF/ACC, Bounded (`\|a_ff\|<=1.5`), `-9 m/s^2`, `iota_k=0` insiders | Bounded+CBF `A1`: `0.86/6.31` vs `CA+CBF` **`0.39/2.81`**; `-9 m/s^2`: `D0/CA no CBF` `20/20`, all CBF `0/20` at `(2,3)`, `CA+CBF` `1/20` @ `0.85 s` pre-brake TG vs `1.49 s` `h=1.6`; near-corner (`A=1.35`): **`20/20` in `4.09 s`** vs `31.37` CBF jerk |
| 802.11p Markov GE Channel (`limitations_eval.json`) | `nominal`, `moderate` (`12%` drop), `heavy` (`25.4%` drop, 19-burst) | **`0/10` L2 & `0/10` A2 collisions** across all 3 channel profiles (`9.92-10.04 m`) |
| Discrete-Event `ns-3.46` (`ns3_results.json`) | 15 x 100 s `5.9 GHz` 802.11p runs (`0/40/90` nb, Nakagami fade) | `99.91% / 96.60% / 83.07%` PDR (7-burst); **`0/5` coll.** across `L2, A1-A3` vs `5/5` `D0` A2 crash |
| Joint SUMO + `ns-3.46` (`ns3_results.json`) | Dense `90`-neighbor Nakagami fade (`16.93%` drop) on TraCI | `L2`: `0/3` (`0.67 m`); `A2`: `0/3` (`9.52 m`, `3/3` det) vs `3/3` `D0` crash (`-4.50 m`) |
| Multi-Attacker & Recovery (`limitations_eval.json`) | Simultaneous `{0,2,4}` & `post_rev_headway=1.1 s` | Multi-attacker: **`0/10` coll.** (`9.21 m` vs `10/10` `D0`); Recovery: `A2` TG **`0.965 s -> 0.889 s`** (`0/20` coll.) |
| Radar Guard & CQLF $L_2$ (`advanced_closures.json`) | Radar vel `+5 m/s` / range `+8 m`; $N=12$ $L_2$ CQLF | **`0/10` coll. & `0/10` false rev.** (`3.15 m`); CQLF `mu = 0.1266 > 0`, `\|\|e_11\|\|/\|\|e_1\|\| = 0.482-0.535` |
| Same-CPU IEEE 1609.2 (`advanced_closures.json`) | `i7-14650HX` OpenSSL & JDK 25 ECDSA-P256 (`n=3000`) | OpenSSL: `40.2 / 107.0 us`; JDK 25: `273.3 / 884.7 us` (ZK verify `61.90 us`; `~104.7 us` uncached w/ RSU cert + MAC) |
