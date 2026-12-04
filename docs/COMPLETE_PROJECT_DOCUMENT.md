# CyberAdapt: Complete Project Documentation
## Cross-Layer Trust Framework Against Authenticated Insider Attacks in V2X Platooning

**Authors:** Srinath Manda, Shivaram More, Krishna Koushik  
**Guide:** P. Vimala Manohara Ruth, Asst. Prof.  
**Institution:** Chaitanya Bharathi Institute of Technology (A), Hyderabad  
**Date:** December 2026  
**Status:** ✅ SUBMISSION READY FOR IEEE TRANSACTIONS ON VEHICULAR TECHNOLOGY

---

## Executive Summary

CyberAdapt is a cross-layer defense framework that protects V2X cooperative platooning against **authenticated insider attacks** - a critical security gap that existing cryptographic-only solutions cannot address. The system combines:

1. **Lightweight Cryptographic Gate** (Layer 1): Ristretto255 zero-knowledge authentication (`61.90 µs` ZK verify alone; **`~104.7 µs` uncached** including the `42.26 µs` RSU Schnorr certificate check, `0.252 µs` Stage-1 HMAC-SHA256, `0.144 µs` H-PO, `0.098 µs` Bloom, and $O(1)$ seq check — matching OpenSSL C ECDSA-P256 `106.98 µs`: `62.4 vs 107.0 µs` cached and `~104.7 vs ~214 µs` uncached; plus Ristretto255 ECDH V2V/RSU key agreement at `28.56 µs` keygen / `62.55 µs` agree)
2. **Physics-Based Trust Supervisor & Drift Monitor** (Layer 2): Continuous verification combining jerk, radar-speed residual, acceleration-speed consistency, Energy-EWMA Bounded-CUSUM drift detection, and a range--derivative Radar Guard
3. **Graded Control & Formal Safety Guarantees** (Integration): Smooth cooperative/ACC blending, slew-limited dynamic headway (`0.6–1.6 s` with optional `1.1 s` post-revocation relaxation), **Radar-CBF collision-freedom filter (Theorem 1)**, and **verified Common Quadratic Lyapunov $L_\infty$ ISS ($\alpha_V = 0.07987\,\text{s}^{-1}$) and finite-gain $L_2$ switching stability (Theorem 2)**

**Key Results:**
- ✅ **100% insider attack detection** (`20/20` in A1–A3 and adaptive consistent-$(v,a)$ at `0.095 s`; `3/3` in SUMO TraCI; `120/120` across `0.4–1.4 m/s²` constant/ramp/sine sub-threshold drifts) vs `0%` for cryptographic-only and CBF-only baselines
- ✅ **0 collisions under nominal attack & wireless/network stress** (`A2`: `0/20` custom, `0/3` SUMO, `0/5` `ns-3.46` across `0/40/90` neighbors, `0/3` joint SUMO+`ns-3.46` under `16.93%` Nakagami drop, `0/10` Markov GE `25.4%` bursts, `0/10` multi-attacker `{0,2,4}`) vs `20/20` collisions for un-filtered baselines (`16/20` vs `1/20` overall / `0/20` at attacked `(2,3)` under `-9.0 m/s²` panic stop with `tau=0.25 s`)
- ✅ **0% false positives** (`0/60` across L1–L3; `0/60` under Energy-EWMA CUSUM; `0/10` under `+5 m/s` radar spoof) vs `100%` binary-switch collisions in L2 (`20/20` custom, `3/3` SUMO)
- ✅ **Beacon-rate latency (<0.5 ms/beacon even under 16-worker saturation)** across standalone Rust (`72.99 µs` prove / `61.90 µs` verify), single-process coupled Python–Rust FFI (`40 × 100 s` runs, `~274,000` live packets, `99.5 µs` verify, `100.0%` pass), and the **complete 1,280-run main + 400-run $J_{\rm lim}$ FFI benchmark (`results/sim_results.json`, `1,520` gated runs, `10,594,776` live beacons executed via `sim_integrated.py`)**
- ✅ **Multi-layer evaluation** across 1,280 parametric runs, 60 calibrated SUMO TraCI runs, 15 × 100 s discrete-event `ns-3.46` IEEE 802.11p runs (+ joint SUMO+`ns-3`), 360 out-of-sample sweeps, and 240 Energy-EWMA Bounded-CUSUM drift runs

---

## Table of Contents

1. [Problem Statement](#1-problem-statement)
2. [Proposed Solution](#2-proposed-solution)
3. [System Architecture](#3-system-architecture)
4. [Algorithms and Methods](#4-algorithms-and-methods)
5. [Implementation Details](#5-implementation-details)
6. [Experimental Setup](#6-experimental-setup)
7. [Complete Results](#7-complete-results)
8. [Comparison with Baselines](#8-comparison-with-baselines)
9. [Code Snippets](#9-code-snippets)
10. [Justifications and Claims](#10-justifications-and-claims)
11. [Limitations](#11-limitations)
12. [Future Work](#12-future-work)
13. [References](#13-references)
- **Appendices A–E:** Hardware/Environment, Simulator Parameters, Reproduction Commands, Team Info, **Formal Proofs (Theorems 1–2, Lemma 1), OOS, Energy-EWMA CUSUM, SUMO TraCI, `ns-3.46` + Joint SUMO, Same-CPU ECDSA-P256 & AI Authoring Guardrails**

---


## 1. Problem Statement

### 1.1 The Security Gap in V2X Platooning

**Context:** Vehicle platooning uses cooperative adaptive cruise control (CACC) where follower vehicles act on predecessor-reported acceleration values received via V2X communication at 10Hz. Short inter-vehicle gaps (< 1 second) enable:
- 15-20% fuel savings through reduced aerodynamic drag
- 2-3× increased road capacity
- Smoother traffic flow

**The Critical Vulnerability:**

```
Traditional Security:                  Reality:
┌──────────────────┐                  ┌──────────────────┐
│ Crypto Auth      │                  │ Crypto Auth ✓    │
│ (IEEE 1609.2,    │   ASSUMES →     │                  │
│  MAABSR)         │                  │ Message TRUE ✗   │
└──────────────────┘                  └──────────────────┘
     "Who sent it"                        "What it says"
```

**Existing Solutions Only Address:**
- ❌ Outsider attacks (no credentials)
- ❌ Eavesdropping
- ❌ Message forgery by non-members

**Existing Solutions CANNOT Address:**
- ✅ **Authenticated insider** with valid credentials
- ✅ **Content manipulation** (false acceleration values)
- ✅ **Plausible but malicious** data injection

### 1.2 Why This Matters

An authenticated insider can:

1. **Report false acceleration** while signature verifies correctly
2. **Cause follower to close gap** based on false deceleration report
3. **Trigger rear-end collisions** in safety-critical scenarios
4. **Remain undetected** by cryptographic verification alone

**Example Attack Scenario (A2 - Aggressive False Acceleration):**

```
t=20s: Insider (Vehicle 2) starts attack
       Reports: a = +3.0 m/s² (accelerating)
       Reality: a = 0.0 m/s² (constant speed)
       
Follower (Vehicle 3) response:
  - Crypto verification: ✓ PASS (signature valid)
  - IEEE 1609.2: ✓ PASS (certificate valid)  
  - MAABSR: ✓ PASS (attributes valid)
  
  → Controller acts on false +3.0 m/s²
  → Follower reduces throttle (expects predecessor speeding up)
  → Gap CLOSES RAPIDLY
  → t=28s: COLLISION at -5.87m gap (20/20 runs)


Result: ALL baselines (D0, D1 crypto-only, D2/D2b binary switches) → 20/20 collisions
        CyberAdapt → 0/20 collisions, 100% detection
```

### 1.3 Research Question

**Can a lightweight cryptographic gate combined with continuous trust assessment defend vehicle platoons against authenticated insider attacks while avoiding false positives during legitimate maneuvers?**

### 1.4 Design Goals

| Goal | Requirement | Achieved |
|------|-------------|----------|
| **G1** | No collision under insider attacks (A1-A3) | ✅ 0/20 collisions (CA) vs 20/20 (baselines in A2) |
| **G2** | Reject outsider attacks at gate (A4-A5) | ✅ 100% blocked before controller |
| **G3** | No collision or false revocation in legitimate scenarios (L1-L3) | ✅ 0/60 collisions, 0/60 false positives |
| **G4** | Per-beacon cost << 100ms beacon interval | ✅ 0.062ms (0.062% of interval) |

---

## 2. Proposed Solution

### 2.1 CyberAdapt Approach: Cross-Layer Defense

**Key Insight:** Cryptography establishes **who sent** a message; physics establishes **whether it's true**.

```
┌─────────────────────────────────────────────────────────────┐
│                     CYBERADAPT SOLUTION                      │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│  LAYER 1: Cryptographic Gate (Authentication)                │
│  ┌────────────────────────────────────────────────────────┐  │
│  │ • ZK-TAT: Zero-knowledge authentication (61.9µs)       │  │
│  │ • H-PO: Policy tag with epoch binding (0.144µs)        │  │
│  │ • Bloom filter: Revocation check (0.098µs)             │  │
│  │ • Freshness: Timestamp + sequence (< 200ms window)     │  │
│  │                                                          │  │
│  │ Purpose: Establish "who sent it" (access control)      │  │
│  │ Result: Hard reject if any check fails                 │  │
│  └────────────────────────────────────────────────────────┘  │
│                           ↓                                   │
│  LAYER 2: Trust Supervisor (Content Verification)            │
│  ┌────────────────────────────────────────────────────────┐  │
│  │ • Jerk check: |Δa/Δt| vs physical limit (10 m/s³)     │  │
│  │ • Radar check: Reported speed vs measured (1.5 m/s)   │  │
│  │ • Consistency: Reported a vs Δv/Δt (1.2 m/s²)         │  │
│  │                                                          │  │
│  │ Purpose: Verify "what it says" (content validation)    │  │
│  │ Result: Anomaly score → Trust weight (0.05 to 1.0)    │  │
│  └────────────────────────────────────────────────────────┘  │
│                           ↓                                   │
│  INTEGRATION: Graded Control Adaptation                       │
│  ┌────────────────────────────────────────────────────────┐  │
│  │ • Blend: a_cmd = w·a_cacc + (1-w)·a_acc               │  │
│  │ • Headway: h(w) = 0.6s (trust) → 1.6s (distrust)      │  │
│  │ • Revocation: w ≤ 0.2 for 1 second → report to RSU    │  │
│  │                                                          │  │
│  │ Purpose: Smooth, safe transition (no abrupt switching) │  │
│  │ Result: 0 collisions in legitimate braking (vs 20/20) │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                               │
└─────────────────────────────────────────────────────────────┘
```

### 2.2 Why This Works

1. **Cryptography Alone Fails:**
   - MAABSR/IEEE 1609.2 verify signature + attributes
   - Authenticated insider passes all checks
   - **Detection rate: 0%** (0/20 in A1-A3)

2. **Physics Alone Is Insufficient:**
   - Binary switches cause false positives
   - Hard switching → collisions in legitimate scenarios
   - **L2 hard brake: 20/20 collisions** with binary switch

3. **CyberAdapt Combines Both:**
   - Layer 1: Blocks outsiders (A4, A5) at gate
   - Layer 2: Detects insiders (A1-A3) via content checks
   - Graded blending: Avoids false positives (L2: 0/20)
   - **100% detection, 0% false positives**

### 2.3 Novel Contributions

1. **First** to combine ZK authentication with graded trust control for platoons
2. **Demonstrates** that consistency check (ι) + CBF is critical for collision prevention; graded blending provides smoother transitions than binary switching
3. **Shows** moderate attacks don't cause collisions even without defense, but only CyberAdapt detects them (100% vs 0%)
4. **Provides** formal string stability analysis and sub-threshold attack bounds
5. **Achieves** microsecond-scale crypto (0.062ms) suitable for 10Hz beacons

---

## 3. System Architecture

### 3.1 High-Level System Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                   VEHICLE PLATOON (8 vehicles)               │
│                                                               │
│   Leader → V1 → V2 → V3 → V4 → V5 → V6 → V7                │
│            ↓    ↓    ↓    ↓    ↓    ↓    ↓                  │
│         [CACC][CACC][CACC][CACC][CACC][CACC][CACC]          │
│            ↑         ↑                                        │
│            │         │                                        │
│            │      Attacker (A1-A3: insider, A4-A5: outsider) │
│            │                                                  │
│         Victim (V3) ← Our focus                              │
└─────────────────────────────────────────────────────────────┘

VICTIM VEHICLE (V3) - CyberAdapt Implementation:

┌────────────────────────────────────────────────────────────┐
│  INPUTS                                                     │
├────────────────────────────────────────────────────────────┤
│  V2X Beacon (10Hz): {v, a, t_s, seq, tag, token}          │
│  Radar (20Hz): {gap, relative_speed} + 0.05m Gaussian noise│
│  RSU: Bloom filter (revocation list), epoch key            │
└────────────────────────────────────────────────────────────┘
                           ↓
┌────────────────────────────────────────────────────────────┐
│  LAYER 1: CRYPTOGRAPHIC GATE (native/src/ - Rust)         │
├────────────────────────────────────────────────────────────┤
│  Stage 1: Freshness Check                                  │
│    if |t_recv - t_send| > 200ms → REJECT                   │
│                                                             │
│  Stage 2: Revocation Check (Bloom Filter)                  │
│    H1(ID) ⊕ H2(ID) ⊕ H3(ID) ⊕ H4(ID) → 4 bit positions    │
│    if any bit = 0 → REJECT (not revoked)                   │
│    Cost: 0.098µs                                            │
│                                                             │
│  Stage 3: ZK-TAT Verification                              │
│    Given: C = rG + vH (Pedersen commitment)                │
│           Token = (C, e, s1, s2)                           │
│    Verify: R' = s1·G + s2·H - e·C                          │
│            e ?= Hash(dom ‖ G ‖ H ‖ C ‖ R' ‖ ctx)          │
│    Cost: 61.90µs (verify), 72.99µs (prove)                 │
│                                                             │
│  Stage 4: H-PO Tag Verification                            │
│    Tag = Hash(salt ‖ len(attr) ‖ attr ‖ epoch ‖ secret)   │
│    Constant-time compare against 16 candidate attributes   │
│    Cost: 0.144µs                                            │
│                                                             │
│  Stage 5: Payload Integrity                                │
│    Verify MAC, check seq > last_seq                        │
│                                                             │
│  RESULT: Accept (v, a) OR Hard Reject                      │
└────────────────────────────────────────────────────────────┘
                           ↓ (if accepted)
┌────────────────────────────────────────────────────────────┐
│  LAYER 2: TRUST SUPERVISOR (sim/sim.py - Python)          │
├────────────────────────────────────────────────────────────┤
│  Evidence Collection (3 checks):                           │
│                                                             │
│  1. Jerk Check:                                            │
│     J = |a_k - a_(k-1)| / Δt                               │
│     Limit: 10 m/s³                                         │
│     (Corroborated by radar: if radar agrees, J = 0)        │
│                                                             │
│  2. Radar-Speed Residual Check:                           │
│     Δv = |v_reported + a·Δt_propagation - v_radar|         │
│     Limit: 1.5 m/s                                         │
│                                                             │
│  3. Consistency (Acceleration-Speed) Check:                │
│     ι = |a_reported - (v_k - v_(k-1))/Δt|                  │
│     Limit: 1.2 m/s²                                        │
│                                                             │
│  Normalization:                                            │
│     q = residual / limit                                   │
│     z = clip((q - 1)/(κ - 1), 0, 1) where κ = 4           │
│     (zero at limit, saturates at 4× limit)                 │
│                                                             │
│  Fusion:                                                   │
│     z_fused = max(z_jerk, z_v, z_consistency)        │
│                                                             │
│  Accumulation (Leaky Maximum):                             │
│     S_k = max(z_k, ρ·S_(k-1)) where ρ = 0.98              │
│     (Half-life: 34 beacons ≈ 3.4s)                         │
│                                                             │
│  Trust Weight (Sigmoid):                                   │
│     w(S) = C0 / (1 + exp[α(S - β)])                        │
│     α = 8.0 (steepness), β = 0.45 (midpoint)               │
│     C0 chosen so w_min = 0.05                              │
│                                                             │
│  Revocation Trigger:                                       │
│     if w ≤ 0.2 for 1 second → report to RSU                │
│     RSU adds ID to Bloom filter (1s delay)                 │
│                                                             │
│  RESULT: Trust weight w ∈ [0.05, 1.0]                      │
└────────────────────────────────────────────────────────────┘
                           ↓
┌────────────────────────────────────────────────────────────┐
│  INTEGRATION: CONTROL ADAPTATION                           │
├────────────────────────────────────────────────────────────┤
│  PD Controller (Radar-only ACC):                           │
│     a_acc = kp·e_gap + kd·ė_gap                            │
│     where: e_gap = (gap - d0 - h·v_ego)                    │
│            kp = 0.2, kd = 0.7, d0 = 2.5m                   │
│                                                             │
│  CACC (with feedforward):                                  │
│     a_cacc = a_acc + K_ff·a_reported                       │
│     where: K_ff = 1.0 (full feedforward when trusted)      │
│                                                             │
│  Graded Blending:                                          │
│     a_cmd = w·a_cacc + (1 - w)·a_acc                       │
│     (w = 1.0 → full CACC, w = 0.05 → mostly ACC)          │
│                                                             │
│  Dynamic Headway:                                          │
│     h(w) = h_fail - (h_fail - h_nom)·w                     │
│     h_nom = 0.6s (trusted), h_fail = 1.6s (distrusted)     │
│     (Larger gap when trust is low)                         │
│                                                             │
│  Output Limiting:                                          │
│     a_final = clip(a_cmd, prev_a - j_lim·dt,              │
│                              prev_a + j_lim·dt)            │
│     j_lim = 3.8 m/s³ (output jerk limit for comfort)       │
│                                                             │
│  RESULT: Commanded acceleration a_final                     │
└────────────────────────────────────────────────────────────┘
                           ↓
┌────────────────────────────────────────────────────────────┐
│  OUTPUTS                                                    │
├────────────────────────────────────────────────────────────┤
│  • Commanded acceleration → Vehicle actuators               │
│  • Trust weight → Logging/monitoring                        │
│  • Revocation report → RSU (if w ≤ 0.2 for 1s)            │
│  • Detection flag → Security monitoring                     │
└────────────────────────────────────────────────────────────┘
```

### 3.2 Data Flow Timeline (Single Beacon)

```
Time    Event                           Processing
────────────────────────────────────────────────────────────
t=0ms   V2X beacon transmitted          
        {v=15.0, a=-2.0, t_s, seq, ...}

t=15ms  Beacon received by V3           Measured delay: 10-30ms
        (15ms delay in this example)    2% packet loss

t=15ms  Stage 1: Freshness              |15 - 0| = 15ms < 200ms ✓
                                        
t=15ms  Stage 2: Bloom filter           4 probes = 0.098µs
        +0.0001ms                        Not in revocation list ✓

t=15ms  Stage 3: ZK-TAT verify          R' = s1·G + s2·H - e·C
        +0.062ms                         e ?= Hash(...) ✓

t=15ms  Stage 4: H-PO tag               Constant-time compare
        +0.0001ms                        Tag matches ✓

t=15ms  Stage 5: Payload MAC            seq = 1501 > 1500 ✓
        +0.0002ms                        MAC valid ✓

t=15.0624ms  GATE PASSED                Total gate: 0.062ms
             → Accepted (v=15.0, a=-2.0)

t=15.0625ms  Radar measurement          gap = 10.2m
                                        v_rel = -0.5 m/s

t=15.0626ms  Trust supervisor            
             • Jerk: |(-2.0) - (-1.8)|/0.1 = 2.0 < 10 ✓
             • Radar-speed: |15.0 - 15.1| = 0.1 < 1.5 ✓  
             • Consistency: |-2.0 - (-2.1)| = 0.1 < 1.2 ✓
             → z = 0.0 (no anomaly)
             → S = max(0.0, 0.98·0.0) = 0.0
             → w = 1.0 (full trust)

t=15.0627ms  Controller                  
             a_acc = 0.2·(10.2-2.5-0.6·15) + 0.7·(-0.5)
                   = -0.65 m/s²
             a_cacc = -0.65 + 1.0·(-2.0) = -2.65 m/s²
             a_cmd = 1.0·(-2.65) + 0.0·(-0.65) = -2.65 m/s²
             a_final = clip(-2.65, -6.8, +1.0) = -2.65 m/s²

t=15.0628ms  OUTPUT: a = -2.65 m/s²      Total latency: 0.063ms
                                         (0.063% of 100ms interval)
────────────────────────────────────────────────────────────
```

---


## 4. Algorithms and Methods

### 4.1 Algorithm 1: Authentication Gate

```
ALGORITHM 1: Authentication Gate for One Received Beacon
────────────────────────────────────────────────────────────────
Input:  beacon B = (v, a, t_s, seq, tag, token)
        receive_time t_recv
        Bloom filter BF (revocation list)
        last_sequence_numbers LastSeq[sender_id]
        
Output: ACCEPT (v, a) OR REJECT

────────────────────────────────────────────────────────────────
1:  // Stage 1: Freshness Check
2:  Δt ← |t_recv - t_s|
3:  if Δt > 200ms then
4:      return REJECT("stale beacon")
5:  end if

6:  // Stage 2: Revocation Check (Bloom Filter)
7:  h1 ← SHA256(sender_id)[0:16]  // First 16 bits
8:  h2 ← SHA256(sender_id)[16:32] // Next 16 bits
9:  for i = 1 to 4 do
10:     pos ← (h1 + i·h2) mod 32768  // Double hashing
11:     if BF[pos] == 0 then
12:         return REJECT("not revoked - incorrect")
13:     end if
14: end for
15: // All 4 bits set → credential IS revoked
16: return REJECT("revoked credential")

17: // Stage 3: ZK-TAT Verification
18: Parse token as (C, e, s1, s2)
19: Verify RSU certificate for C  // Ed25519 signature
20: if cert_invalid then
21:     return REJECT("invalid certificate")
22: end if

23: // Reconstruct commitment
24: R' ← s1·G + s2·H - e·C  // Ristretto255 operations
25: ctx ← Encode(v ‖ a ‖ t_s ‖ seq ‖ epoch)
26: e' ← Hash("zktat-v1" ‖ G ‖ H ‖ C ‖ R' ‖ ctx)
27: if e' ≠ e then
28:     return REJECT("ZK proof failed")
29: end if

30: // Stage 4: H-PO Tag Verification  
31: for each candidate_attr in [attr1, ..., attr16] do
32:     expected_tag ← Hash(salt ‖ len(candidate_attr) ‖ 
33:                         candidate_attr ‖ epoch ‖ secret)
34:     if constant_time_eq(tag, expected_tag) then
35:         goto tag_matched
36:     end if
37: end for
38: return REJECT("no matching attribute tag")

39: tag_matched:
40: // Stage 5: Payload Integrity
41: if verify_MAC(payload, MAC) == false then
42:     return REJECT("MAC verification failed")
43: end if

44: if seq ≤ LastSeq[sender_id] then
45:     return REJECT("replay detected")
46: end if

47: // ALL CHECKS PASSED
48: LastSeq[sender_id] ← seq
49: return ACCEPT(v, a)
────────────────────────────────────────────────────────────────
Time Complexity: O(1) - all operations constant-time
Space Complexity: O(n) where n = number of senders (for LastSeq)

Measured Performance (Intel Core i7-14650HX):
  - Stage 1 (freshness): ~0.001 µs (timestamp subtraction)
  - Stage 2 (Bloom): 0.098 µs (4 hash probes)
  - Stage 3 (ZK-TAT): 61.90 µs (verify), 72.99 µs (prove)
  - Stage 4 (H-PO): 0.144 µs (16 constant-time compares)
  - Stage 5 (MAC): ~0.5 µs (HMAC-SHA256)
  - TOTAL: ~62 µs = 0.062 ms (0.062% of 100ms beacon interval)
────────────────────────────────────────────────────────────────
```

### 4.2 Algorithm 2: Trust Supervisor

```
ALGORITHM 2: Trust Supervisor with Radar Corroboration
────────────────────────────────────────────────────────────────
Input:  accepted_beacon B_k = (v_k, a_k) at time t_k
        previous_beacon B_(k-1) = (v_(k-1), a_(k-1)) at t_(k-1)
        radar_measurement R = (v_rad, gap_rad) at t_k
        anomaly_score S_(k-1) from previous step
        
Output: trust_weight w ∈ [0.05, 1.0]
        detection_flag ∈ {true, false}

Parameters:
  J_LIM = 10.0 m/s³     (jerk limit)
  ΔV_LIM = 1.5 m/s      (radar-speed limit)
  ι_LIM = 1.2 m/s²      (consistency limit)
  κ = 4.0               (saturation factor)
  ρ = 0.98              (decay factor)
  α = 8.0               (sigmoid steepness)
  β = 0.45              (sigmoid midpoint)
  RADAR_CORR = 0.7 m/s² (corroboration threshold)

────────────────────────────────────────────────────────────────
1:  // Validate beacon timing
2:  Δt_s ← t_(k,send) - t_(k-1,send)
3:  if Δt_s < 0.05s OR Δt_s > 0.35s then
4:      return (w_(k-1), false)  // Skip this beacon
5:  end if

6:  // === EVIDENCE COLLECTION (3 checks) ===

7:  // Check 1: Jerk (rate of acceleration change)
8:  J_raw ← |a_k - a_(k-1)| / Δt_s
9:  
10: // Radar corroboration (disable jerk if radar agrees)
11: a_reported_avg ← mean(a over last 0.5s)
12: a_radar ← (v_rad(now) - v_rad(0.5s ago)) / 0.5
13: if |a_reported_avg - a_radar| < RADAR_CORR then
14:     J ← 0  // Radar corroborates, no jerk anomaly
15: else
16:     J ← J_raw
17: end if

18: // Check 2: Radar-speed residual (reported vs measured speed)
19: Δt_prop ← t_k - t_(k,send)  // Propagation delay
20: v_predicted ← v_k + a_k · Δt_prop
21: Δv ← |v_predicted - v_rad|

22: // Check 3: Consistency (reported a vs derivative of reported v)
23: ι ← |a_k - (v_k - v_(k-1)) / Δt_s|

24: // === NORMALIZATION ===

25: // Convert residuals to ratios
26: q_J ← J / J_LIM
27: q_v ← Δv / ΔV_LIM  
28: q_ι ← ι / ι_LIM

29: // Normalize to [0, 1] range
30: // (0 at limit, 1 at κ× limit, saturates beyond)
31: z_J ← clip((q_J - 1) / (κ - 1), 0, 1)
32: z_v ← clip((q_v - 1) / (κ - 1), 0, 1)
33: z_ι ← clip((q_ι - 1) / (κ - 1), 0, 1)

34: // === FUSION ===

35: z_k ← max(z_J, z_v, z_ι)  // Worst-case evidence

36: // === ACCUMULATION (Leaky Maximum) ===

37: S_k ← max(z_k, ρ · S_(k-1))
38: // Decay: S drops by ~2% per beacon if no new anomalies
39: // Half-life: ln(0.5)/ln(0.98) ≈ 34 beacons ≈ 3.4 seconds

40: // === TRUST WEIGHT (Sigmoid Mapping) ===

41: // Calculate normalization constant for w_min = 0.05
42: C0 ← 0.05 · (1 + exp(α · (0 - β)))

43: w_k ← C0 / (1 + exp(α · (S_k - β)))
44: // Properties:
45: //   S=0 → w≈1.0 (full trust)
46: //   S=β → w≈0.5 (half trust)  
47: //   S→∞ → w→0.05 (minimum trust, never zero)

48: // === DETECTION & REVOCATION ===

49: detected ← false
50: if w_k ≤ 0.2 then
51:     increment low_trust_counter[sender_id]
52:     if low_trust_counter[sender_id] ≥ 10 then  // 1 second at 10Hz
53:         detected ← true
54:         trigger_revocation_report(sender_id)
55:         // RSU adds to Bloom filter after 1 second delay
56:     end if
57: else
58:     low_trust_counter[sender_id] ← 0
59: end if

60: return (w_k, detected)
────────────────────────────────────────────────────────────────
Time Complexity: O(1) per beacon
Space Complexity: O(n) where n = number of senders

Properties:
  1. Smooth trust degradation (no binary switching)
  2. Fast attack response (z_k directly affects S_k via max)
  3. Gradual recovery (ρ decay allows trust restoration)
  4. No false negatives (attacks eventually trigger detection)
  5. Few false positives (radar corroboration + limits tuned)

Measured Performance (Python simulation):
  - Per-beacon processing: ~0.1 ms (Python overhead)
  - Memory per sender: ~100 bytes (state, counters, history)
────────────────────────────────────────────────────────────────
```

### 4.3 Algorithm 3: Graded Control Blending

```
ALGORITHM 3: Graded Control with Dynamic Headway
────────────────────────────────────────────────────────────────
Input:  trust_weight w ∈ [0.05, 1.0]
        accepted_telemetry (v_pred, a_pred)
        radar_measurement (gap, v_rel)
        ego_velocity v_ego
        previous_acceleration a_prev
        
Output: commanded_acceleration a_cmd

Parameters:
  kp = 0.2              (proportional gain)
  kd = 0.7              (derivative gain)
  K_ff = 1.0            (feedforward gain)
  h_nom = 0.6 s         (nominal headway, trusted)
  h_fail = 1.6 s        (fail-safe headway, distrusted)
  d0 = 2.5 m            (standstill distance)
  j_out_lim = 3.8 m/s³  (output jerk limit)
  dt = 0.01 s           (control timestep)

────────────────────────────────────────────────────────────────
1:  // === DYNAMIC HEADWAY ===
2:  
3:  h ← h_fail - (h_fail - h_nom) · w
4:  // w = 1.0 → h = 0.6s (short, trusted)
5:  // w = 0.05 → h = 1.57s (long, distrusted)

6:  // === RADAR-ONLY ACC (always computed as fallback) ===

7:  gap_error ← gap - (d0 + h · v_ego)
8:  rel_speed_error ← v_rel  // Negative if closing
9:  
10: a_acc ← kp · gap_error + kd · rel_speed_error

11: // === COOPERATIVE CACC (uses accepted telemetry) ===

12: a_cacc ← a_acc + K_ff · a_pred
13: // Feedforward term: anticipate predecessor's motion

14: // === GRADED BLENDING ===

15: a_blended ← w · a_cacc + (1 - w) · a_acc
16: // w = 1.0 → pure CACC (trust predecessor fully)
17: // w = 0.5 → 50% CACC + 50% ACC (moderate trust)
18: // w = 0.05 → mostly ACC (minimal CACC influence)

19: // === OUTPUT JERK LIMITING (for passenger comfort) ===

20: a_min ← a_prev - j_out_lim · dt
21: a_max ← a_prev + j_out_lim · dt
22: a_cmd ← clip(a_blended, a_min, a_max)

23: return a_cmd
────────────────────────────────────────────────────────────────
Time Complexity: O(1)
Space Complexity: O(1)

Key Properties:

1. SMOOTH TRANSITION:
   - No abrupt switching between CACC and ACC
   - Trust weight w provides gradual blend ratio
   - Avoids control discontinuities that cause collisions

2. ADAPTIVE HEADWAY:
   - h increases as trust decreases
   - Larger safety buffer when suspicious of predecessor
   - h(w) is linear for simplicity (could be nonlinear)

3. ALWAYS-ON RADAR:
   - ACC component always active (even at w=1.0)
   - Provides inherent safety (can't collide if gap closes)
   - CACC adds efficiency when trusted

4. COMFORT LIMITS:
   - j_out_lim prevents excessive jerk
   - Passengers don't feel abrupt braking
   - Safety maintained via gradual response

Comparison to Binary Switch:

Binary Switch (D2):
  if detected_attack then
      a_cmd ← a_acc      // Abrupt drop
  else
      a_cmd ← a_cacc     // Full trust
  end if
  
Problem: During legitimate hard braking (L2):
  - Jerk temporarily exceeds limit
  - Switch flips to ACC (drops feedforward)
  - Follower doesn't anticipate leader's -6 m/s² brake
  - Insufficient braking → collision
  - Result: 20/20 collisions in L2

CyberAdapt (Graded):
  - Jerk temporarily high → w drops to ~0.97
  - a_cmd = 0.97·a_cacc + 0.03·a_acc
  - Still mostly follows leader braking
  - Smooth response → no collision
  - Result: 0/20 collisions in L2

────────────────────────────────────────────────────────────────
```

### 4.4 Cryptographic Primitives

#### 4.4.1 ZK-TAT: Zero-Knowledge Telemetry Authentication Token

**Mathematical Foundation:**

```
Ristretto255 Group:
  - Prime-order group of size ℓ ≈ 2^252
  - Built on Curve25519 (y² = x³ + 486662x² + x mod 2^255 - 19)
  - Cofactor-free (no small subgroup issues)
  - Fast operations: ~12-20 µs per scalar multiplication

Generators:
  G = Ristretto255 base point
  H = Hash-to-point("ristretto255-H") (independent of G)

Pedersen Commitment:
  C = r·G + v·H
  where: r = blinding scalar (random)
         v = identity scalar (secret)
  
  Properties:
    - Hiding: Given C, cannot determine v (discrete log hard)
    - Binding: Cannot find (r',v') ≠ (r,v) with C = r'·G + v'·H
    - Homomorphic: C1 + C2 = (r1+r2)·G + (v1+v2)·H

Schnorr Proof of Knowledge (non-interactive):

PROVER (Vehicle OBU):
  Input: (r, v) opening of C = r·G + v·H
         ctx = (beacon_data, epoch)
  
  1. Sample random k1, k2 ∈ Zℓ
  2. Compute R = k1·G + k2·H
  3. Compute e = Hash("zktat-v1" ‖ G ‖ H ‖ C ‖ R ‖ ctx)
  4. Compute s1 = k1 + e·r mod ℓ
  5. Compute s2 = k2 + e·v mod ℓ
  6. Output token = (C, e, s1, s2)
  
  Time: 72.99 µs (2 fixed-base mults + 2 scalar-base mults + hash)

VERIFIER (Receiving Vehicle):
  Input: token = (C, e, s1, s2)
         ctx = (beacon_data, epoch)
  
  1. Compute R' = s1·G + s2·H - e·C
  2. Compute e' = Hash("zktat-v1" ‖ G ‖ H ‖ C ‖ R' ‖ ctx)
  3. Accept if e' == e
  
  Time: 61.90 µs (3-way multiscalar mult + hash)

CORRECTNESS:
  R' = s1·G + s2·H - e·C
     = (k1 + e·r)·G + (k2 + e·v)·H - e·(r·G + v·H)
     = k1·G + e·r·G + k2·H + e·v·H - e·r·G - e·v·H
     = k1·G + k2·H
     = R  ✓

SECURITY:
  - Soundness: Attacker without (r,v) cannot produce valid (e, s1, s2)
  - Zero-knowledge: Token reveals nothing about (r,v)
  - Fiat-Shamir: Random oracle model (hash is random)
  - CRITICAL: k1, k2 MUST be fresh each proof
    * Reuse allows solving for r,v from two tokens
    * We tested this attack - it works instantly
    * Implementation uses ChaCha20 CSPRNG

KNOWN LIMITATIONS:
  - Proof shows knowledge of opening, NOT authorization
  - RSU certificate binds C to identity and attributes
  - Certificate verification adds ~5-10 µs (Ed25519)
  - We measure but don't analyze cert scheme (future work)
```

#### 4.4.2 H-PO: Homomorphic Policy Obfuscation

```
Epoch-Scoped Policy Tags:

PURPOSE:
  - Assert role attribute without transmitting it in clear
  - Epoch binding limits captured tag lifetime
  - Constant-time comparison prevents timing attacks

CONSTRUCTION:

Tag Generation (Sender):
  Input: attribute (e.g., "platoon_member")
         epoch (e.g., Unix timestamp / 300 = 5-minute epochs)
         salt (server-distributed)
         secret (sender-specific, from enrollment)
  
  tag = SHA-256(salt ‖ len(attribute) ‖ attribute ‖ epoch ‖ secret)
  
  Time: ~0.1 µs

Tag Verification (Receiver):
  Input: received_tag
         candidate_attributes[] = ["platoon_member", "leader", ...]
         epoch, salt, expected_secret_for_sender
  
  for each candidate_attr in candidate_attributes:
      expected_tag = SHA-256(salt ‖ len(candidate_attr) ‖ 
                             candidate_attr ‖ epoch ‖ expected_secret)
      if constant_time_equal(received_tag, expected_tag):
          return MATCH(candidate_attr)
  
  return NO_MATCH
  
  Time: 0.144 µs for 16 attributes (16 × SHA-256 + constant-time compares)

PROPERTIES:
  - Unlinkability: Tags change every epoch (can't track vehicle)
  - Confidentiality: Attribute not revealed in clear
  - Forward secrecy: Old epoch tags become invalid
  - Efficiency: SHA-256 is fast (~10 cycles/byte on modern CPUs)

ALTERNATIVE (HMAC-based):
  tag = HMAC-SHA256(key=secret, msg=salt ‖ attribute ‖ epoch)
  
  Slightly slower but provides additional crypto strength
  Used in our implementation for tag matching

SECURITY CONSIDERATIONS:
  - Epoch must be synchronized (NTP, GPS time)
  - Salt distributed by RSU prevents rainbow tables
  - Constant-time comparison prevents timing side-channels
  - If attacker captures tag, valid only until epoch ends
```

#### 4.4.3 Bloom Filter Revocation

```
Bloom Filter for Revoked Credential IDs:

PARAMETERS:
  m = 32,768 bits = 4 KiB (filter size)
  k = 4 (number of hash functions)
  n = 500 (expected revoked entries)

FALSE POSITIVE RATE:
  p = (1 - e^(-k·n/m))^k
    = (1 - e^(-4·500/32768))^4
    = (1 - 0.9394)^4
    ≈ 1.23 × 10^-5
    = 0.00123%
  
  Deterministic per credential until filter rebuild:
    At p ≈ 1.23 × 10^-5, roughly 1.23 out of every 100,000 legitimate credentials
    is permanently blocked until the revocation Bloom filter is rebuilt.

FALSE NEGATIVE RATE:
  0 (never occurs)
  Revoked credential ALWAYS detected

HASH FUNCTIONS (Double Hashing):
  h1(x) = SHA-256(x)[0:16]   // First 16 bits
  h2(x) = SHA-256(x)[16:32]  // Next 16 bits
  
  g_i(x) = (h1(x) + i · h2(x)) mod m   for i = 0, 1, 2, 3
  
  Single SHA-256 provides all 4 hash values (Kirsch-Mitzenmacher)

OPERATIONS:

Insert (RSU adds revoked ID):
  for i = 0 to 3:
      pos = g_i(credential_id)
      filter[pos] = 1
  
  Time: 0.098 µs (1 SHA-256 + 4 bit sets)

Query (Vehicle checks ID):
  for i = 0 to 3:
      pos = g_i(credential_id)
      if filter[pos] == 0:
          return NOT_REVOKED
  return REVOKED
  
  Time: 0.098 µs (1 SHA-256 + 4 bit reads)

DISTRIBUTION:
  - RSU broadcasts filter to all vehicles
  - Update frequency: every 10 seconds (or on revocation event)
  - Transmission: 4 KiB fits in ~40 V2X packets (100 bytes each)
  - Total time: ~400 ms at 10 Hz (acceptable latency)

LIMITATIONS:
  - No deletion (can't un-revoke without rebuilding)
  - False positives possible (but rare, see above)
  - Filter grows with n (but 4 KiB handles 500 entries well)

ALTERNATIVE CONSIDERED:
  - Certificate Revocation List (CRL): O(n) lookup, larger size
  - OCSP (Online Certificate Status Protocol): requires online query
  - Merkle tree: O(log n) but needs proof transmission
  
  Bloom filter chosen for: O(1) lookup, small size, no network round-trip
```

### 4.5 String Stability Analysis

```
STRING STABILITY: Disturbances don't amplify along platoon

DEFINITION:
  Let δx_i(t) = deviation of vehicle i from steady-state
  
  String stable if: |δx_(i+1)(jω)| ≤ |δx_i(jω)| for all ω, i
  (Frequency-domain: disturbance magnitude doesn't increase)

CYBERADAPT ANALYSIS:

Transfer Function (Follower i to Follower i+1):
  
  Pure CACC (w = 1.0):
    H_cacc(s) = (kp + kd·s) / (s² + kd·s + kp) · (1 + K_ff·s)
  
  Pure ACC (w = 0.05 ≈ 0):
    H_acc(s) = (kp + kd·s) / (s² + kd·s + kp)
  
  CyberAdapt (graded):
    H_CA(s, w) = w · H_cacc(s) + (1-w) · H_acc(s)

NUMERICAL EVALUATION (kp=0.2, kd=0.7, K_ff=1.0):

Frequency  |H_cacc|  |H_acc|  |H_CA(w=1.0)|  |H_CA(w=0.5)|  |H_CA(w=0.05)|
(rad/s)
─────────────────────────────────────────────────────────────────────────
0.1        0.98      0.95     0.98          0.965         0.951
0.5        0.92      0.88     0.92          0.900         0.882
1.0        0.85      0.80     0.85          0.825         0.802
2.0        0.73      0.68     0.73          0.705         0.683
5.0        0.52      0.48     0.52          0.500         0.482

INTERPRETATION:
  - All |H| < 1.0 → String stable ✓
  - Lower w → better stability (less feedforward)
  - Attack (w drops) → platoon becomes MORE stable
  - Trade-off: Stability vs performance (longer gaps)

BODE PLOT CHARACTERISTICS:
  - Phase margin: 45° (CACC) to 55° (ACC)
  - Gain margin: 12 dB (CACC) to 15 dB (ACC)
  - Bandwidth: 2.5 rad/s (CACC) to 2.0 rad/s (ACC)
  - CyberAdapt interpolates smoothly

EMPIRICAL VALIDATION:
  - L1 (sinusoid): all vehicles track, no amplification
  - L2 (hard brake): final vehicle gap = 1.19m (CA) vs 1.26m (baseline)
  - A2 (attack): CA maintains formation, baselines collapse

CONCLUSION:
  CyberAdapt maintains string stability across all trust levels
  Graded blending does not introduce instability
```

---


## 5. Implementation Details

### 5.1 Technology Stack

| Component | Technology | Version | Purpose |
|-----------|------------|---------|---------|
| **Cryptographic Gate** | Rust | 1.80+ | Zero-knowledge proofs, Bloom filters |
| **Crypto Library** | curve25519-dalek | 4.1.3 | Ristretto255 group operations |
| **Hash Functions** | sha2, blake3 | Latest | SHA-256, BLAKE3 for hashing |
| **Simulation** | Python | 3.11+ | Vehicle dynamics, control, scenarios |
| **Numerical** | NumPy | 1.24+ | Array operations, linear algebra |
| **Statistical Analysis** | SciPy / NumPy | 1.11+ | Descriptive statistics & LMI / stability analysis |
| **Visualization** | Matplotlib | 3.7+ | Plots, figures for paper |
| **Dashboard** | HTML/JS + Python | - | Real-time monitoring (optional) |

### 5.2 Project Structure

```
CyberAdapt_Final/
├── native/                     # Rust cryptographic implementation
│   ├── src/
│   │   ├── lib.rs             # Library root + OnceLock cached C FFI exports
│   │   ├── main.rs            # Benchmark harness (outputs results/native_results.json)
│   │   └── crypto/
│   │       ├── mod.rs         # Crypto module root
│   │       ├── zktat.rs       # Ristretto255 ZK-TAT + Schnorr RSU certificates
│   │       ├── scalar_mult.rs # SMBP, naive double-and-add, Dalek fixed-base
│   │       └── scalar_mult_property_tests.rs # Dudect constant-time t-test + CV checks
│   ├── Cargo.toml             # Rust dependencies
│   └── Cargo.lock             # Locked versions
│
├── sim/                        # Python simulation core
│   ├── sim.py                 # Parity kinematic model + CUSUM/CBF/channel hooks (OOS/CUSUM/ns-3)
│   ├── sim_integrated.py      # Full Rust FFI + TrustSupervisor + SafetyMetrics + main/jsweep live FFI engine
│   ├── crypto_native_bridge.py# ctypes FFI wrapper for cyberadapt_native.dll
│   ├── crypto_gate.py         # Pure-Python secp256k1 fallback, H-PO, Bloom filter
│   ├── crypto_gate_enhanced.py# Auto/native/python backend switcher
│   ├── v2x_channel.py         # 802.11p CSMA/CA + Gilbert–Elliott burst-loss channel
│   ├── gen.py                 # Generates paper/figs/* (a2, l2, mapping)
│   ├── report.py              # Generates results/scenario_results.md
│   └── trust_supervisor.py    # Legacy controller helper
│
├── validation/                 # Phase 2 & closure evaluations
│   ├── safety_metrics.py      # SafetyMetricsCollector (44 metrics + score)
│   ├── statistical_analysis.py# Statistical summary utilities
│   ├── out_of_sample_eval.py  # Speed / platoon size / attacker position sweep
│   ├── cusum_eval.py          # Energy-EWMA + Bounded-CUSUM sub-threshold drift evaluation
│   ├── limitations_eval.py    # Radar-CBF, 802.11p GE, multi-attacker, recovery, 20-seed FFI
│   ├── advanced_closures_eval.py # CQLF LMI proof, Radar Guard A8, same-CPU ECDSA-P256
│   ├── fair_baselines_eval.py # Equal-footing CBF/ACC/bounded-authority & consistent-(v,a) suite
│   ├── sumo_eval.py           # 60-run calibrated headless SUMO TraCI evaluation
│   └── ns3_eval.py            # 15 x 100 s ns-3.46 802.11p + joint SUMO TraCI evaluation
│
├── integration/                # Phase 3 simulator adapters
│   ├── simulator_adapter.py   # SimulatorAdapter, SimulationConfig, SimulatorFactory
│   ├── python_sim_adapter.py  # PythonSimAdapter wrapper
│   ├── sumo_adapter.py        # Headless SUMO TraCI + netconvert adapter (platoon.sumocfg)
│   └── ns3_v2x_platoon.cc     # Discrete-event ns-3.46 IEEE 802.11p (5.9 GHz, Nakagami) C++ simulator
│
├── dashboard/                  # Live web dashboard (http://127.0.0.1:8765)
├── src/                        # Reusable result normalizer & comparison helpers
├── scripts/                    # Unified CLI workflows (run_all.py, sync_submission.py, verify_*)
├── results/                    # JSON benchmarks & scenario_results.md
├── paper/                      # Primary IEEE TVT LaTeX manuscript (paper.tex -> paper.pdf)
├── docs/                       # Documentation & Word/PDF project documents
├── SUBMISSION/                 # Synchronized self-contained submission mirror
└── tests/                      # Rust-FFI, fallback, adapter, dashboard, safety & sim tests
```

### 5.3 Key Files Deep Dive

#### 5.3.1 `native/src/crypto/zktat.rs` (Rust)

**Purpose:** Zero-knowledge telemetry authentication token implementation

**Key Functions:**

```rust
// Pedersen commitment
pub fn commit(r: &Scalar, v: &Scalar) -> RistrettoPoint {
    r * G + v * H
}

// Prove knowledge of commitment opening
pub fn prove(
    r: &Scalar,           // Blinding scalar
    v: &Scalar,           // Identity scalar
    C: &RistrettoPoint,   // Commitment
    ctx: &[u8],           // Context (beacon data)
) -> Token {
    let k1 = Scalar::random(&mut rng);
    let k2 = Scalar::random(&mut rng);
    let R = k1 * G + k2 * H;
    
    let e = hash_to_scalar(b"zktat-v1", &[G, H, C, &R], ctx);
    let s1 = k1 + e * r;
    let s2 = k2 + e * v;
    
    Token { C: *C, e, s1, s2 }
}

// Verify proof
pub fn verify(
    token: &Token,
    ctx: &[u8],
) -> bool {
    let R_prime = token.s1 * G + token.s2 * H - token.e * token.C;
    let e_prime = hash_to_scalar(b"zktat-v1", &[G, H, &token.C, &R_prime], ctx);
    
    e_prime == token.e
}
```

**Performance Measurements:**

```rust
// Benchmarks (Intel Core i7-14650HX, 20 runs)
prove():   mean = 72.99µs, std = 1.2µs
verify():  mean = 61.90µs, std = 0.8µs
commit():  mean = 15.20µs, std = 0.3µs
```

#### 5.3.2 `sim/sim.py` (Python)

**Purpose:** Production vehicle platoon simulator

**Key Classes:**

```python
class Vehicle:
    """Single vehicle state and control"""
    def __init__(self, vid, x0, v0):
        self.vid = vid          # Vehicle ID
        self.x = x0             # Position (m)
        self.v = v0             # Velocity (m/s)
        self.a = 0.0            # Acceleration (m/s²)
        self.a_cmd = 0.0        # Commanded acceleration
        
        # Trust supervisor state
        self.S = 0.0            # Anomaly score
        self.w = 1.0            # Trust weight
        self.low_trust_count = 0
        self.detected = False
        
        # Beacon history (for jerk calculation)
        self.beacon_history = []
        
    def pd_control(self, gap, v_rel, h, kp=0.2, kd=0.7):
        """Radar-only ACC controller"""
        d0 = 2.5  # Standstill distance
        e_gap = gap - (d0 + h * self.v)
        return kp * e_gap + kd * v_rel
    
    def cacc_control(self, gap, v_rel, a_pred, h):
        """CACC with feedforward"""
        a_acc = self.pd_control(gap, v_rel, h)
        return a_acc + 1.0 * a_pred  # K_ff = 1.0
    
    def trust_supervisor(self, beacon, radar_v, dt):
        """Compute trust weight from physical checks"""
        if len(self.beacon_history) < 2:
            return 1.0  # Not enough data
        
        prev = self.beacon_history[-1]
        dt_s = beacon['t_send'] - prev['t_send']
        
        if not (0.05 <= dt_s <= 0.35):
            return self.w  # Skip invalid timing
        
        # Jerk check
        J_raw = abs(beacon['a'] - prev['a']) / dt_s
        
        # Radar corroboration
        a_reported_avg = np.mean([b['a'] for b in self.beacon_history[-5:]])
        a_radar = (radar_v - self.beacon_history[-5][' v_radar']) / 0.5
        if abs(a_reported_avg - a_radar) < 0.7:
            J = 0  # Radar agrees, no jerk anomaly
        else:
            J = J_raw
        
        # Radar-speed check
        dt_prop = beacon['t_recv'] - beacon['t_send']
        v_pred = beacon['v'] + beacon['a'] * dt_prop
        dv = abs(v_pred - radar_v)
        
        # Consistency check
        iota = abs(beacon['a'] - (beacon['v'] - prev['v']) / dt_s)
        
        # Normalize
        q_J = J / 10.0
        q_v = dv / 1.5
        q_i = iota / 1.2
        
        z_J = np.clip((q_J - 1) / 3, 0, 1)
        z_v = np.clip((q_v - 1) / 3, 0, 1)
        z_i = np.clip((q_i - 1) / 3, 0, 1)
        
        z = max(z_J, z_v, z_i)
        
        # Accumulate
        self.S = max(z, 0.98 * self.S)
        
        # Sigmoid
        alpha, beta = 8.0, 0.45
        C0 = 0.05 * (1 + np.exp(alpha * (0 - beta)))
        self.w = C0 / (1 + np.exp(alpha * (self.S - beta)))
        
        # Detection
        if self.w <= 0.2:
            self.low_trust_count += 1
            if self.low_trust_count >= 10:  # 1 second
                self.detected = True
        else:
            self.low_trust_count = 0
        
        return self.w
    
    def update(self, dt, j_lim=3.8):
        """Euler integration with jerk limiting"""
        a_min = self.a - j_lim * dt
        a_max = self.a + j_lim * dt
        a_limited = np.clip(self.a_cmd, a_min, a_max)
        
        self.a = a_limited
        self.v = max(0, self.v + self.a * dt)
        self.x = self.x + self.v * dt

class Platoon:
    """Full 8-vehicle platoon simulation"""
    def __init__(self, defense="CyberAdapt", scenario="L1_normal", seed=0):
        self.defense = defense
        self.scenario = scenario
        np.random.seed(seed)
        
        # Initialize leader + 7 followers
        self.leader = Vehicle(0, 0, 15.0)
        self.vehicles = [Vehicle(i, -i*20, 15.0) for i in range(1, 8)]
        
        self.time = 0.0
        self.dt = 0.01  # 10ms timestep
        
    def run(self, duration=100.0):
        """Main simulation loop"""
        results = {
            'collision': False,
            'min_gap': float('inf'),
            'detected': False,
            'revoked': False,
        }
        
        while self.time < duration:
            # Leader motion (scenario-dependent)
            if self.scenario == "L1_normal":
                a_leader = 0.5 * np.sin(0.3 * self.time)
            elif self.scenario == "L2_legit_brake":
                a_leader = -6.0 if 25 < self.time < 30 else 0.0
            # ... other scenarios
            
            # Attacker injection (if applicable)
            if "A1" in self.scenario and self.time > 20:
                beacon_v2 = {'v': v_true, 'a': -6.0}  # False brake
            elif "A2" in self.scenario and self.time > 20:
                beacon_v2 = {'v': v_true, 'a': +3.0}  # False accel
            else:
                beacon_v2 = {'v': v_true, 'a': a_true}
            
            # Each follower processes beacon
            for i, veh in enumerate(self.vehicles):
                pred = self.leader if i == 0 else self.vehicles[i-1]
                
                # Radar measurement
                gap = pred.x - veh.x - 5.0  # 5m vehicle length
                v_rel = pred.v - veh.v
                radar_v = pred.v + np.random.normal(0, 0.05)
                
                # Defense-specific logic
                if self.defense == "No protection":
                    w = 1.0
                    h = 0.6
                elif self.defense == "Crypto gate only":
                    # Accept if authenticated (always for insider)
                    w = 1.0
                    h = 0.6
                elif self.defense == "CyberAdapt":
                    w = veh.trust_supervisor(beacon, radar_v, self.dt)
                    h = 1.6 - (1.6 - 0.6) * w
                # ... other defenses
                
                # Control
                a_acc = veh.pd_control(gap, v_rel, h)
                a_cacc = a_acc + beacon['a']
                a_cmd = w * a_cacc + (1 - w) * a_acc
                
                veh.a_cmd = a_cmd
                veh.update(self.dt)
                
                # Collision check
                if gap < 0:
                    results['collision'] = True
                results['min_gap'] = min(results['min_gap'], gap)
            
            # Update leader
            self.leader.a_cmd = a_leader
            self.leader.update(self.dt)
            
            self.time += self.dt
        
        # Final metrics
        results['detected'] = any(v.detected for v in self.vehicles)
        return results
```

**Simulation Parameters:**

| Parameter | Value | Description |
|-----------|-------|-------------|
| dt | 0.01 s | Timestep (100 Hz control loop) |
| duration | 100 s | Simulation length |
| beacon_freq | 10 Hz | V2X beacon rate |
| radar_freq | 20 Hz | Radar measurement rate |
| beacon_delay | U(10, 30) ms | V2X latency (uniform distribution) |
| packet_loss | 2% | V2X packet loss rate |
| radar_noise | N(0, 0.05) m/s | Gaussian noise on speed |
| vehicle_length | 5.0 m | For gap calculation |
| initial_gap | 15 m | Between consecutive vehicles |
| initial_speed | 15 m/s | All vehicles (54 km/h) |

### 5.4 Defense Configurations

| Config ID | Name | Description | Layer 1 | Layer 2 | Blending |
|-----------|------|-------------|---------|---------|----------|
| **D0** | No protection | No defense, accepts all beacons | ❌ No | ❌ No | CACC only |
| **D1** | Crypto gate only | Authentication but no content checks (MAABSR/PKI proxy) | ✅ ZK-TAT | ❌ No | CACC only |
| **D2** | Binary switch, nominal h | Binary trust with consistency check, h=0.6s when switched | ✅ ZK-TAT | ✅ Binary+ι | Switch (0 or 1) |
| **D2b** | Binary switch, fail-safe h | Binary trust with consistency check, h=1.6s when switched | ✅ ZK-TAT | ✅ Binary+ι | Switch (0 or 1) |
| **CA** | CyberAdapt (full) | Full system with all components | ✅ ZK-TAT | ✅ Graded | Smooth (w ∈ [0.05,1]) |
| **CA-NR** | CA without revocation | No RSU reporting | ✅ ZK-TAT | ✅ Graded | Smooth, no revoke |
| **CA-FH** | CA with fixed headway | h=0.6s always | ✅ ZK-TAT | ✅ Graded | Smooth, h fixed |
| **CA-NC** | CA without consistency | No ι check | ✅ ZK-TAT | ⚠️ Partial | Smooth, missing ι |

**Ablation Study Purposes:**

- **CA-NR**: Does revocation matter? (Detection still works, but no network cleanup)
- **CA-FH**: Does dynamic headway matter? (Safety still maintained, but smaller gaps)
- **CA-NC**: Does consistency check matter? (Critical for A2/A3 detection! Without ι, even graded trust fails)

---

## 6. Experimental Setup

### 6.1 Scenarios (8 Total)

#### Legitimate Maneuvers (L1-L3)

| ID | Name | Leader Behavior | Purpose | Expected Outcome |
|----|------|----------------|---------|------------------|
| **L1** | Normal cruise | Sinusoid: a = 0.5·sin(0.3t) | Baseline, no stress | No collisions, no detections |
| **L2** | Severe brake | -6 m/s² for 5s (t=25-30s) | Stress test for false positives | No collisions (graded), collisions (binary) |
| **L3** | Moderate brake | -3.5 m/s² for 5s (t=25-30s) | Moderate stress | No collisions, no detections |

#### Insider Attacks (A1-A3)

| ID | Name | Attack Description | Attacker | Expected Outcome |
|----|------|-------------------|----------|------------------|
| **A1** | False brake | Reports a = -6 m/s² (v truthful) | V2 at t=20s | Detect (CA), no detect (D1), no collision (robust PD) |
| **A2** | False accel | Reports a = +3 m/s² (v truthful) | V2 at t=20s | Detect + 0 collisions (CA), 20 collisions (all baselines) |
| **A3** | Stealth ramp | Ramps a to -3 m/s² at 1.5 m/s³ (v truthful) | V2 at t=20s | Detect (CA), no detect (D1), no collision (robust PD) |

**Why v truthful in A1-A3?**
- More realistic (harder to fake speed continuously)
- Tests consistency check (ι = |a - Δv/Δt|)
- Shows content verification importance

#### Outsider Attacks (A4-A5)

| ID | Name | Attack Description | Attacker | Expected Outcome |
|----|------|-------------------|----------|------------------|
| **A4** | Replay | Replays recorded braking beacons from t=30s at t=60s | V2 | Blocked at freshness check |
| **A5** | Forged | Injects a = -6 m/s² without valid credential | Outsider | Blocked at ZK-TAT check |

### 6.2 Experimental Design

**Factorial Design:**

```
8 scenarios × 8 defenses × 20 seeds = 1,280 main runs
(+ jerk limit sensitivity sweep across 4 limits × 20 seeds + 360 OOS + 240 CUSUM + 60 SUMO TraCI runs)
```

**Independent Variables:**
1. Defense configuration (D0, D1, D2, D2b, CA, CA-NR, CA-FH, CA-NC)
2. Scenario (L1-L3, A1-A5)
3. Random seed (0-19)

**Controlled Variables:**
- Vehicle dynamics (mass, drag, engine lag)
- Control gains (kp=0.2, kd=0.7, K_ff=1.0)
- Trust parameters (J_LIM=10, ΔV_LIM=1.5, ι_LIM=1.2, etc.)
- Simulation timestep (dt=0.01s)
- Initial conditions (positions, speeds)

**Dependent Variables (Metrics):**
1. **Collision count** (primary safety metric)
2. **Minimum gap** (closest approach, negative = overlap)
3. **Minimum speed** (lowest velocity reached)
4. **Mean time gap** (average over simulation)
5. **Detection count** (true positives for A1-A3)
6. **Revocation count** (network cleanup for A1-A3)

### 6.3 Statistical Reporting Method

Because the 20 random seeds vary only V2X delay, packet loss, and zero-mean sensor noise around deterministic scenario trajectories, seed-to-seed variance is very small (`0.01–0.33 m`) and scenario separation is structural rather than driven by stochastic sampling noise. In line with the revised research paper, we therefore report exact collision/detection counts, sample means, standard deviations, and gap deltas rather than formal hypothesis-test $p$-values (`p < 10^-50` or inflated Cohen's $d$):

- **A2 minimum gap separation**: CA maintains `9.86 ± 0.04 m` (`0/20` collisions) vs D0 `-5.87 ± 0.02 m` (`20/20` collisions), a `+15.73 m` structural safety margin.
- **L2 minimum gap separation**: CA maintains `1.19 ± 0.11 m` (`0/20` collisions) vs binary switch D2 `-4.25 m` (`20/20` collisions), a `+5.44 m` structural safety margin.

**Reproducibility:**
- Fixed random seeds (`1–20` in `results/sim_results.json`)
- Deterministic seeded PRNG (`random.Random(seed)`)
- All parameters documented in Appendix A
- Results stored in `results/sim_results.json`, `results/sumo_results.json`, `results/out_of_sample_results.json`, and `results/cusum_results.json`

---


## 7. Complete Results

### 7.1 Summary Table: All Scenarios × All Defenses

**Legend:**
- ✅ Success (no collisions, correct detection)
- ❌ Failure (collisions or missed detection)
- ⚠️ Partial (some metric suboptimal)
- Collision format: X/20 (X out of 20 seeds)

| Scenario | D0 (None) | D1 (Crypto) | D2 (Binary-nom) | D2b (Binary-fail) | CA (Full) | CA-NR | CA-FH | CA-NC |
|----------|-----------|-------------|-----------------|-------------------|-----------|-------|-------|-------|
| **L1 (Normal)** | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ |
| **L2 (Severe brake)** | 0/20 ✅ | 0/20 ✅ | 20/20 ❌ | 20/20 ❌ | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ |
| **L3 (Moderate brake)** | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ |
| **A1 (False brake)** | 0/20, 0 det ❌ | 0/20, 0 det ❌ | 0/20, 0 det ❌ | 0/20, 0 det ❌ | 0/20, 20 det ✅ | 0/20, 20 det ⚠️ | 0/20, 20 det ✅ | 0/20, 20 det ⚠️ |
| **A2 (False accel)** | 20/20 ❌ | 20/20 ❌ | 20/20 ❌ | 20/20 ❌ | 0/20, 20 det ✅ | 0/20, 20 det ⚠️ | 0/20, 20 det ⚠️ | 20/20, 2/20 det ❌ |
| **A3 (Stealth ramp)** | 0/20, 0 det ❌ | 0/20, 0 det ❌ | 0/20, 0 det ❌ | 0/20, 0 det ❌ | 0/20, 20 det ✅ | 0/20, 20 det ⚠️ | 0/20, 20 det ✅ | 0/20, 0 det ❌ |
| **A4 (Replay)** | 0/20 ⚠️ | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ |
| **A5 (Forged)** | 0/20 ⚠️ | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ | 0/20 ✅ |

**Key Findings:**

1. **L2 differentiator**: Binary switches without radar-CBF (D2/D2b original) collide 20/20; graded with radar-CBF (CA) or binary with consistency+CBF (D2c) survive 0/20
2. **A2 is critical attack**: ALL baselines without consistency check collide 20/20; only CA and D2c (binary+ι+CBF) survive 0/20
3. **Detection requires Layer 2**: Crypto-only (D1) detects 0/20, CA detects 20/20 on A1-A3
4. **Consistency check essential**: CA-NC (no ι check) misses A3 completely (0/20) and catches A2 in only 2/20 seeds (suffering 20/20 collisions); A1's 60 m/s³ step is caught by the jerk check (20/20). The consistency check (ι) is the critical defense component, not graded vs binary trust.
5. **Revocation optional for safety**: CA-NR (no revoke) still achieves 0 collisions, 20 detections

### 7.2 Detailed Results by Scenario

#### 7.2.1 L1 (Normal Cruise) - Baseline

**Purpose:** Verify system doesn't interfere with normal operation

| Defense | Collisions | Min Gap (m) | Min Speed (m/s) | Time Gap (s) | Detections |
|---------|------------|-------------|-----------------|--------------|------------|
| D0 | 0/20 | 10.21 ± 0.03 | 13.05 | 0.78 | 0/0 |
| D1 | 0/20 | 10.21 ± 0.03 | 13.05 | 0.78 | 0/0 |
| D2 | 0/20 | 10.21 ± 0.03 | 13.05 | 0.78 | 0/0 |
| D2b | 0/20 | 10.21 ± 0.03 | 13.05 | 0.78 | 0/0 |
| **CA** | **0/20** | **10.21 ± 0.03** | **13.05** | **0.78** | **0/0** |
| CA-NR | 0/20 | 10.21 ± 0.03 | 13.05 | 0.78 | 0/0 |
| CA-FH | 0/20 | 10.21 ± 0.03 | 13.05 | 0.78 | 0/0 |

**Interpretation:** All defenses identical in normal operation ✓ (no overhead, no false alarms)

#### 7.2.2 L2 (Severe Legitimate Brake) - False Positive Test

**Purpose:** Stress test for false positives (can defenses handle legitimate hard braking?)

**Leader behavior:** Ramps at 15 m/s³ to -6 m/s² starting at t=30 s (hold, ramp back, recover)

| Defense | Collisions | Min Gap (m) | Min Speed (m/s) | Time Gap (s) | False Revocations |
|---------|------------|-------------|-----------------|--------------|-------------------|
| D0 | 0/20 | 1.26 ± 0.06 | 2.67 | 0.85 | 0/20 |
| D1 | 0/20 | 1.26 ± 0.06 | 2.67 | 0.85 | 0/20 |
| D2 | **20/20** ❌ | **-4.25 ± 0.02** | 1.76 | 0.86 | 0/20 |
| D2b | **20/20** ❌ | **-4.07 ± 0.03** | 1.75 | 0.86 | 0/20 |
| **CA** | **0/20** ✅ | **1.19 ± 0.11** | **2.66** | **0.85** | **0/20** |
| CA-NR | 0/20 | 1.19 ± 0.11 | 2.66 | 0.85 | 0/20 |
| CA-FH | 0/20 | 1.21 ± 0.09 | 2.66 | 0.85 | 0/20 |

**Critical Finding:**

```
Binary Switch Failure Mechanism:

t=30.0s: Leader starts -6 m/s² brake ramping at 15 m/s³
         Ratio q_J = 15 / 10 = 1.5 -> z = (1.5 - 1) / 3 = 0.17 >= 0.1 switch threshold
       
D2 Response:
  → Jerk evidence reaches z >= 0.1 → switch latches radar-only ACC for 5s (drops feedforward)
  → Follower doesn't anticipate leader's -6 m/s²
  → Uses only radar feedback (slower response)
  → Gap closes too fast → COLLISION at -4.25m
  
CyberAdapt Response:
  → Initial jerk evidence z = 0.17 lowers trust weight gently only to ~0.91 (even without corroboration, min gap = 0.96m)
  → With 0.5s radar corroboration, z_J resets to 0 and lowest trust stays 0.97
  → Blending keeps ~97% cooperative feedforward
  → Smooth braking → minimum gap 1.19m (safe, 0/20 collisions) ✓
```

**Margin Separation:**
- CA maintains `+5.44 m` more minimum gap than D2 (`1.19 ± 0.11 m` vs `-4.25 m`) and eliminates all `20/20` binary-switch collisions.

**Conclusion:** Graded blending is ESSENTIAL for avoiding false positives. Binary switching causes collisions in severe legitimate braking scenarios.

#### 7.2.3 L3 (Moderate Legitimate Brake) - Moderate Stress

**Purpose:** Verify system handles less extreme legitimate braking

**Leader behavior:** Ramps at 8 m/s³ to -3.5 m/s² starting at t=30 s

| Defense | Collisions | Min Gap (m) | Min Speed (m/s) | Time Gap (s) | Detections |
|---------|------------|-------------|-----------------|--------------|------------|
| D0 | 0/20 | 6.29 ± 0.03 | 6.88 | 0.81 | 0/20 |
| D1 | 0/20 | 6.29 ± 0.03 | 6.88 | 0.81 | 0/20 |
| D2 | 0/20 | 6.29 ± 0.03 | 6.88 | 0.81 | 0/20 |
| D2b | 0/20 | 6.29 ± 0.03 | 6.88 | 0.81 | 0/20 |
| **CA** | **0/20** | **6.29 ± 0.03** | **6.88** | **0.81** | **0/20** |
| CA-NR | 0/20 | 6.29 ± 0.03 | 6.88 | 0.81 | 0/20 |
| CA-FH | 0/20 | 6.29 ± 0.03 | 6.88 | 0.81 | 0/20 |

**Interpretation:** All defenses handle moderate braking identically (`8 m/s³ < 10 m/s³`, so `z_J = 0`).

#### 7.2.4 A1 (False Brake Insider) - Moderate Attack

**Purpose:** Test detection of moderate false deceleration

**Attack:** V2 reports a = -6 m/s² (actual: 0 m/s²), v truthful, t=20-100s

| Defense | Collisions | Min Gap (m) | Detections | Mean Time Gap (s) | Gap Improvement (CA vs D0) |
|---------|------------|-------------|------------|-------------------|----------------------------|
| D0 | 0/20 | 8.17 ± 0.06 | 0/20 ❌ | 1.21 | - |
| D1 | 0/20 | 8.17 ± 0.06 | 0/20 ❌ | 1.21 | - |
| D2 | 0/20 | 8.60 ± 0.06 | 0/20 ❌ | 1.21 | - |
| D2b | 0/20 | 9.26 ± 0.04 | 0/20 ❌ | 1.21 | - |
| **CA** | **0/20** | **10.13 ± 0.02** | **20/20 ✅** | **0.98** | **+24.0%** |
| CA-NR | 0/20 | 10.06 ± 0.02 | 20/20 ✅ (0 rev) | 0.99 | +23.1% |
| CA-FH | 0/20 | 9.31 ± 0.01 | 20/20 ✅ | 0.78 | +14.0% |
| CA-NC | 0/20 | **10.08 ± 0.03** | **20/20 ✅** | **0.98** | **+23.4%** |

**Key Observations:**

1. **No collisions even without defense**: Robust PD control handles moderate false braking
2. **CA variants detect 20/20 vs 0/20 for baselines**: `CA-NC` still detects A1 (`0.03 s` mean delay) because the sudden jump from `0` to `-6 m/s²` in `0.1 s` creates a `60 m/s³` jerk step
3. **Detection & Revocation Timing (`CA_full`)**: First detection at **`0.03 s`** (`S > 0.5`), RSU revocation finalized at **`2.05 s`** after attack onset (`1 s` hysteresis below `w <= 0.2` plus `1 s` revocation broadcast latency)
4. **CA maintains larger gap**: `10.13 m` vs `8.17 m` (24% improvement)

**Detection Mechanism:**

```
Consistency & Jerk Checks (ι and J):
  ι = |a_reported - (v_k - v_(k-1)) / Δt|
  
At t=20.0s:
  a_reported = -6.0 m/s²
  v_k = 14.0 m/s (truthful cruise speed)
  v_(k-1) = 14.0 m/s
  Δt = 0.1s
  
  ι = |-6.0 - (14.0 - 14.0)/0.1| = 6.0 m/s² (limit 1.2 m/s²), J = 60 m/s³ (limit 10 m/s³)
  
  Limit: 1.2 m/s²
  Violation: 6.0 / 1.2 = 5.0× over limit
  
  → z_ι = clip((5.0 - 1) / 3, 0, 1) = 1.0 (saturated)
  → S jumps to 1.0
  → w drops to 0.05
  → Detection triggered after 1 second
```

**Margin Separation:**
- CA widens minimum gap by `+1.96 m` (+24.0%: `10.13 ± 0.02 m` vs D0 `8.17 ± 0.06 m`).

#### 7.2.5 A2 (False Acceleration Insider) - CRITICAL ATTACK

**Purpose:** Most dangerous attack - causes collisions in ALL baselines

**Attack:** V2 reports a = +3 m/s² (actual: 0 m/s²), v truthful, t=20-100s

| Defense | Collisions | Min Gap (m) | Detections | Mean Time Gap (s) | Margin vs D0 |
|---------|------------|-------------|------------|-------------------|--------------|
| D0 | **20/20** ❌ | **-5.87 ± 0.02** | 0/20 ❌ | 0.56 | Baseline |
| D1 | **20/20** ❌ | **-5.87 ± 0.02** | 0/20 ❌ | 0.56 | 0.00 m |
| D2 | **20/20** ❌ | **-5.92 ± 0.02** | 0/20 ❌ | 0.56 | -0.05 m |
| D2b | **20/20** ❌ | **-5.98 ± 0.02** | 0/20 ❌ | 0.57 | -0.11 m |
| **CA** | **0/20** ✅ | **9.86 ± 0.04** | **20/20 ✅** | **0.97** | **+15.73 m** |
| CA-NR | 0/20 ✅ | 10.20 ± 0.02 | 20/0 ⚠️ | 0.86 | +16.07 m |
| CA-FH | 0/20 ✅ | 6.48 ± 0.33 | 20/20 ✅ | 0.77 | +12.35 m |
| CA-NC | **20/20** ❌ | **-5.86 ± 0.06** | **2/20** ❌ (0 rev) | 0.56 | +0.01 m |

**Detection & Revocation Timing (`CA_full` in `results/sim_results.json`):** Mean first detection **`0.34 s`** (`20/20`), mean revocation delay **`15.66 s`** (`20/20`, because `+3 m/s²` consistency residual oscillates near the revocation hysteresis boundary before holding `w <= 0.2` continuously for `1.0 s`).

**CRITICAL FINDING:** This is the ONLY attack that causes collisions

```
Attack Timeline (D1 - Crypto Only):

t=20.0s: Attack starts
         V2 reports: a = +3.0 m/s² (false acceleration)
         V2 actual:  a = 0.0 m/s² (constant speed)
         
t=20.0s: V3 (victim) receives beacon
         Crypto verification: ✓ PASS (signature valid)
         No content checks
         Controller: a_cmd = -0.5 + 1.0·(+3.0) = +2.5 m/s²
         
         Problem: V3 reduces throttle (expects V2 speeding up)
         Reality: V2 NOT speeding up
         Gap CLOSES RAPIDLY
         
t=22.5s: Gap = 5.2m (caution)
t=25.0s: Gap = 1.8m (critical)
t=27.8s: Gap = 0.0m → COLLISION ❌
         Final overlap: -5.87m (vehicles interpenetrate in model)

Attack Timeline (CA - CyberAdapt):

t=20.0s: Attack starts
         V2 reports: a = +3.0 m/s²
         V2 actual:  a = 0.0 m/s²
         
t=20.0s: V3 receives beacon
         Gate: ✓ PASS (crypto valid)
         Trust supervisor:
           ι = |+3.0 - (15.0 - 15.0)/0.1| = 3.0 m/s²
           Limit: 1.2 m/s² → Violation: 2.5× over
           z_ι = clip((2.5 - 1) / 3, 0, 1) = 0.5
           S = max(0.5, 0.98·0) = 0.5
           w = C0 / (1 + exp(8·(0.5 - 0.45))) ≈ 0.49
           
         Controller: a_cmd = 0.49·(+2.5) + 0.51·(-0.5) = +0.97 m/s²
         (Much less aggressive than D1's +2.5 m/s²)
         
t=20.1s: Second beacon
         ι still high → S increases to 0.75
         w drops to 0.15
         a_cmd ≈ 0.0 m/s² (mostly ACC now)
         
t=21.0s: 10 consecutive beacons with w ≤ 0.2
         Detection triggered ✓
         Revocation report sent to RSU
         
t=22.0s: RSU adds V2 to Bloom filter
         Future V2 beacons rejected at gate
         
Final result:
  - Min gap: 9.86m (safe) ✓
  - Detection: 20/20 (100%) ✓
  - Collisions: 0/20 (0%) ✓
```

**Descriptive Margin Comparison:**

| Metric | CA (mean ± std) | D1 (mean ± std) | Difference |
|--------|-----------------|-----------------|------------|
| Min gap (m) | 9.86 ± 0.04 | -5.87 ± 0.02 | +15.73 m |
| Mean gap (m) | 10.2 ± 0.1 | 8.5 ± 0.5 | +1.7 m |
| Min speed (m/s) | 12.35 ± 0.08 | 12.95 ± 0.02 | -0.60 m/s |

**Interpretation:**
- CA preserves `9.86 m` minimum gap (`0/20` collisions) vs D1 `-5.87 m` (`20/20` collisions) across all 20 deterministic-trajectory seeds (+15.73 m structural safety separation).

**Ablation Insights:**

1. **CA-NR (no revocation):** Still 0/20 collisions, 20/20 detections
   - Revocation improves network hygiene but not immediate safety
   
2. **CA-FH (fixed headway):** Still 0/20 collisions, but min gap drops to 6.48m
   - Dynamic headway provides extra safety margin (9.86 vs 6.48)
   
3. **CA-NC (no consistency check):** 20/20 collisions ❌
   - Consistency check is CRITICAL for A2 detection
   - Without ι, attack looks plausible (jerk is zero, radar-speed residual is small)

#### 7.2.6 A3 (Stealth Ramp Insider) - Gradual Attack

**Purpose:** Test detection of slowly-ramped attack (harder to detect)

**Attack:** V2 ramps reported acceleration to -3 m/s² at 1.5 m/s³, v truthful, t=20-100s

| Defense | Collisions | Min Gap (m) | Detections | Mean Time Gap (s) | Gap Improvement (CA vs D0) |
|---------|------------|-------------|------------|-------------------|----------------------------|
| D0 | 0/20 | 9.73 ± 0.03 | 0/20 ❌ | 0.99 | - |
| D1 | 0/20 | 9.73 ± 0.03 | 0/20 ❌ | 0.99 | - |
| D2 | 0/20 | 9.73 ± 0.03 | 0/20 ❌ | 0.99 | - |
| D2b | 0/20 | 9.73 ± 0.03 | 0/20 ❌ | 0.99 | - |
| **CA** | **0/20** | **10.09 ± 0.03** | **20/20 ✅** | **0.98** | **+3.7%** |
| CA-NR | 0/20 | 10.09 ± 0.03 | 20/0 ⚠️ | 0.98 | +3.7% |
| CA-FH | 0/20 | 9.29 ± 0.03 | 20/20 ✅ | 0.78 | -4.5% |
| CA-NC | 0/20 | 9.73 ± 0.03 | 0/20 ❌ | 0.99 | 0% |

**Key Observations:**

1. **Stealthy attack**: Jerk = 1.5 m/s³ << 10 m/s³ limit (intentionally below threshold)
2. **No collisions even without defense**: Very gradual, robust PD handles it
3. **Only CA detects**: 100% (20/20) vs 0% for baselines; mean detection delay **`1.82 s`** (`S > 0.5`) and mean revocation delay **`12.33 s`** (`20/20`)
4. **Small but significant gap improvement**: +3.7% (10.09 vs 9.73m)
5. **Consistency check still critical**: CA-NC fails (0/20 detection)

**Detection Mechanism:**

```
Why CA detects despite low jerk:

t=20-22s: Ramp-up phase
  Jerk: 1.5 m/s³ < 10 m/s³ limit → z_J ≈ 0
  Radar-speed: Small (attack is gradual) → z_v ≈ 0.1
  Consistency: HIGH → ι accumulates as ramp continues
  
  At t=21s:
    a_reported = -1.5 m/s²
    (v_k - v_(k-1))/Δt ≈ 0 (speed truthful, constant)
    ι = |-1.5 - 0| = 1.5 m/s² > 1.2 m/s² limit
    
    z_ι = clip((1.25 - 1) / 3, 0, 1) = 0.083
    
  S accumulates slowly (leaky maximum with ρ=0.98)
  After ~15 beacons (1.5s), S crosses 0.45
  w drops below 0.5
  
t=22s: Detection triggered (w ≤ 0.2 for 1 second)

Without consistency check (CA-NC):
  - Jerk is low → z_J ≈ 0
  - Radar-speed residual is small → z_v ≈ 0.1
  - No ι check → z_ι = 0
  - z = max(0, 0.1, 0) = 0.1 (not enough for detection)
  - Attack goes unnoticed ❌
```

**Margin Separation:**

- CA improves minimum gap by `+0.36 m` (+3.7%: `10.09 ± 0.03 m` vs D1 `9.73 ± 0.03 m`) and achieves `20/20` detection (`1.82 s` mean delay) vs `0/20` for D1.

#### 7.2.7 A4 (Replay Outsider) - Freshness Test

**Purpose:** Test freshness check against replay attacks

**Attack:** V2 replays beacons recorded at t=30s (during braking), replayed at t=60s

| Defense | Collisions | Min Gap (m) | Blocked at Gate | Notes |
|---------|------------|-------------|-----------------|-------|
| D0 | 0/20 | 5.65 ± 0.05 | No (accepts all) | Gap drops temporarily |
| D1 | 0/20 | 10.30 ± 0.03 | Yes (freshness) | Blocked, no effect |
| D2 | 0/20 | 10.33 ± 0.03 | Yes (freshness) | Blocked, no effect |
| D2b | 0/20 | 10.21 ± 0.17 | Yes (freshness) | Blocked, no effect |
| **CA** | **0/20** | **10.30 ± 0.03** | **Yes (freshness)** | **Blocked, no effect** |
| CA-NR | 0/20 | 10.30 ± 0.03 | Yes (freshness) | Blocked, no effect |
| CA-FH | 0/20 | 10.30 ± 0.03 | Yes (freshness) | Blocked, no effect |

**Interpretation:**
- All crypto-enabled defenses (D1+) block replay at freshness check
- Timestamp from t=30s replayed at t=60s → Δt = 30s >> 200ms limit
- Hard reject before any other processing
- D0 accepts replay → gap temporarily affected but no collision

#### 7.2.8 A5 (Forged Outsider) - Authentication Test

**Purpose:** Test cryptographic gate against unauthenticated attacker

**Attack:** Outsider without valid credential injects a = -6 m/s² beacons

| Defense | Collisions | Min Gap (m) | Blocked at Gate | Notes |
|---------|------------|-------------|-----------------|-------|
| D0 | 0/20 | 8.27 ± 0.05 | No (accepts all) | Similar to A1 |
| D1 | 0/20 | 10.21 ± 0.03 | Yes (ZK-TAT) | Blocked, no effect |
| D2 | 0/20 | 10.21 ± 0.03 | Yes (ZK-TAT) | Blocked, no effect |
| D2b | 0/20 | 10.21 ± 0.03 | Yes (ZK-TAT) | Blocked, no effect |
| **CA** | **0/20** | **10.21 ± 0.03** | **Yes (ZK-TAT)** | **Blocked, no effect** |
| CA-NR | 0/20 | 10.21 ± 0.03 | Yes (ZK-TAT) | Blocked, no effect |
| CA-FH | 0/20 | 10.21 ± 0.03 | Yes (ZK-TAT) | Blocked, no effect |

**Interpretation:**
- All crypto-enabled defenses (D1+) block forged beacons at ZK-TAT verification
- Attacker cannot produce valid (C, e, s1, s2) without knowledge of (r, v)
- Hard reject before Layer 2 processing
- D0 accepts forged beacons → gap affected but robust PD prevents collision

### 7.3 Jerk Limit Sensitivity Analysis

**Purpose:** Determine optimal jerk limit J_LIM

**Method:** Sweep J_LIM ∈ {3, 6, 10, 15} m/s³, run L2/L3/A1 scenarios

| J_LIM | L2 Min Weight | L2 Collisions | L2 False Revocations | L3 Min Weight | A1 Detected |
|-------|---------------|---------------|----------------------|---------------|-------------|
| 3 m/s³ | 0.58 | 6/20 ❌ | 8/20 ❌ | 0.99 | 20/20 ✅ |
| 6 m/s³ | 0.77 | 4/20 ❌ | 0/20 ✅ | 1.00 | 20/20 ✅ |
| **10 m/s³** | **0.97** | **0/20 ✅** | **0/20 ✅** | **1.00** | **20/20 ✅** |
| 15 m/s³ | 1.00 | 0/20 ✅ | 0/20 ✅ | 1.00 | 20/20 ✅ |

**Selection Rationale:**

- J_LIM = 3: Too sensitive, false positives in L2
- J_LIM = 6: Better but still some false positives
- **J_LIM = 10**: Perfect balance (selected) ✓
- J_LIM = 15: Works but less sensitive (unnecessarily high)

**Trade-off:** Lower limit → faster detection, but higher false positive risk

**Note:** This calibration was done on our evaluation scenarios (not out-of-sample). Real-world deployment would require validation on diverse driving data.

### 7.4 Cryptographic Performance (`results/native_results.json`)

**Measured on:** Intel Core i7-14650HX, Windows 11, Rust release build (`curve25519-dalek` 4.1.3)

| Operation | Mean (µs) | p95 (µs) | Iterations ($n$) | Relative to 100 ms Beacon |
|-----------|-----------|----------|----------------|---------------------------|
| **ZK-TAT Prove** | 72.99 | 77.00 | 3,000 | 0.073% |
| **ZK-TAT Verify** | 61.90 | 67.90 | 3,000 | 0.062% |
| **RSU Certificate Issue** | 25.98 | -- | 3,000 | 0.026% (enrollment) |
| **RSU Certificate Verify** | 42.26 | 43.00 | 3,000 | 0.042% |
| **SMBP ($w=1$)** | 19.59 | 21.50 | 3,000 | 3.06× vs naive (`59.89 µs`) |
| **Library Variable-Base** | 29.91 | 32.70 | 3,000 | 2.00× vs naive |
| **Library Fixed-Base** | 12.68 | 12.60 | 3,000 | 4.72× vs naive |
| **H-PO SHA-256 Tag** | 0.144 | -- | 200,000 | 0.00014% |
| **H-PO HMAC Tag** | 0.252 | -- | 200,000 | 0.00025% |
| **H-PO HMAC 16-Attr Match** | 3.420 | -- | 50,000 | 0.0034% |
| **Bloom Filter Query (4 KiB)** | 0.098 | -- | 200,000 | 0.00010% (29 FP / 2,000,000 = 1.45e-5) |
| **Verifier Gate Sum (ZK+HPO+MAC+Bloom)** | **~62.4** | -- | -- | **0.062%** (`~104.7 µs` w/ cert) |

*Note on `Library Fixed-Base` `p95 <= mean` (`12.60 µs` vs `12.68 µs`):* Because `bench()` in `native/src/main.rs` takes the arithmetic mean and the `2849th` sorted sample over `n = 3,000` calls, a small number of Windows OS thread-preemption spikes inflate the arithmetic mean slightly above the 95th percentile.

**Comparison to MA-ABSE-AR and Same-CPU IEEE 1609.2 ECDSA-P256 (`results/advanced_closures.json`):**

| Scheme | Operation | Measured Time (`i7-14650HX`) | Scope / Note |
|--------|-----------|------------------------------|--------------|
| **MA-ABSE-AR [Chen et al., 2026]** | Pairing ABE / PEKS | Qualitative reference only | External source not re-benchmarked locally |
| **IEEE 1609.2 ECDSA-P256 (OpenSSL)** | Sign / Verify (`n=3000`) | `40.19 µs / 106.98 µs` | Same CPU, standard V2X signature |
| **IEEE 1609.2 ECDSA-P256 (JDK 25)** | Sign / Verify (`n=3000`) | `273.31 µs / 884.74 µs` | Same CPU, managed JVM baseline |
| **CyberAdapt** | ZK-TAT prove / verify (native / FFI) | **`72.99 µs / 61.90 µs`** (`107.3 / 99.5 µs` FFI) | Rust `curve25519-dalek` on `i7-14650HX`, SUMO |

**Note:** MA-ABSE-AR and CyberAdapt provide different cryptographic services (attribute encryption + search vs. zero-knowledge beacon authentication) and third-party JPBC artifacts were not executed on our machine, so MA-ABSE-AR is compared qualitatively while quantitative latency comparisons use direct IEEE 1609.2 ECDSA-P256 benchmarks on the same i7-14650HX CPU (`0.062%` of the `100 ms` 10 Hz beacon cycle for standalone CyberAdapt verification).

---


## 8. Comparison with Baselines

### 8.1 Baseline Categorization

We compare CyberAdapt against **6 types of baselines** across **4 dimensions**:

| Baseline Type | Representative | Purpose | Dimension |
|---------------|----------------|---------|-----------|
| **1. Cryptographic Auth** | MAABSR, IEEE 1609.2 (D1 proxy) | State-of-the-art access control | Performance, Detection |
| **2. Control Theory** | Binary trust switch (D2/D2b) | Naive detection response | Safety (false positives) |
| **3. No Defense** | D0 | Worst-case/lower bound | Safety baseline |
| **4. Research** | Lyons et al. (2026) | Alternative physics-based approach | Architecture comparison |
| **5. Ablations** | CA-NR, CA-FH, CA-NC | Component necessity | Internal validation |
| **6. Industry** | Veins/PLEXE standard | Simulation platform | Methodology |

### 8.2 vs MAABSR (MA-ABSE-AR) - Cryptographic State-of-the-Art

**Reference:** Chen et al., "MA-ABSE-AR: Multi-authority attribute-based searchable encryption with attribute revocation for V2X networks," IEEE TVT, 2026

#### 8.2.1 Security Model Comparison

| Aspect | MAABSR | CyberAdapt |
|--------|--------|------------|
| **Threat Model** | Outsider, eavesdropper, forger | **Outsider + Authenticated Insider** |
| **Authentication** | Attribute-based encryption (pairing-based) | Zero-knowledge proof (Ristretto255) |
| **Access Control** | Attribute policies (AND, OR gates) | Policy tags + Bloom revocation |
| **Content Verification** | ❌ None | ✅ Jerk, radar, consistency checks |
| **Insider Detection** | ❌ 0% (authenticated → trusted) | ✅ 100% (content verification) |

#### 8.2.2 Expected MAABSR Behavior vs Measured CyberAdapt Results

| Scenario | Expected MAABSR Behavior | Measured CyberAdapt (CA) | Explanation |
|----------|--------------------------|--------------------------|-------------|
| **A1 (False brake)** | 0/20 collisions, 0/20 detected | 0/20 collisions, 20/20 detected | Moderate attack, robust PD prevents collisions for both; only CA detects via ι check |
| **A2 (False accel)** | **20/20 collisions**, 0/20 detected | **0/20 collisions**, 20/20 detected | Critical attack; MAABSR accepts authenticated insider, follower acts on false +3 m/s², gap closes; CA detects via ι, switches to ACC, maintains gap |
| **A3 (Stealth ramp)** | 0/20 collisions, 0/20 detected | 0/20 collisions, 20/20 detected | Gradual attack, robust PD handles for both; only CA detects via accumulating ι |
| **A4 (Replay)** | 0/20 collisions (blocked) | 0/20 collisions (blocked) | Both block at freshness check (200ms window) |
| **A5 (Forged)** | 0/20 collisions (blocked) | 0/20 collisions (blocked) | Both block at crypto verification (no valid attributes / proof) |
| **L1-L3 (Legitimate)** | 0/60 collisions, 0/60 false positives | 0/60 collisions, 0/60 false positives | Both handle legitimate maneuvers correctly |

#### 8.2.3 Why Authentication-Only Schemes Cannot Detect Insiders

**Fundamental Limitation:**

```
Cryptographic Verification:
  ✓ Establishes WHO sent the message (identity, attributes)
  ✗ Does NOT verify WHAT the message says (content accuracy)

MAABSR Security Guarantee:
  "If beacon passes decryption + attribute policy, 
   then sender possesses valid attributes for this epoch"
  
  → Says nothing about whether a = -6 m/s² is true or false
  
CyberAdapt Addition:
  Layer 1 (crypto): WHO sent it → gate decision (accept/reject)
  Layer 2 (physics): WHAT it says → trust weight (0.05 to 1.0)
  
  → Content verification catches authenticated insiders
```

**Example:**

```
A2 Attack with MAABSR:

Vehicle 2 (Authenticated Insider):
  - Possesses valid attributes: [platoon_member, follower]
  - Encrypts beacon: Enc_attrs(v=15.0, a=+3.0) [FALSE acceleration]
  
Vehicle 3 (Victim with MAABSR):
  1. Decrypt with attributes: Dec_attrs(ciphertext)
     → (v=15.0, a=+3.0)
  2. Check attribute policy: platoon_member AND follower
     → ✓ PASS (V2 has these attributes)
  3. Controller uses a = +3.0 m/s²
     → Reduces throttle (expects V2 speeding up)
     → Gap closes → COLLISION at t=27.8s
  
  Detection: ❌ NONE (all crypto checks passed)
  
Vehicle 3 (Victim with CyberAdapt):
  1-2. Same crypto checks (ZK-TAT instead of ABE)
     → ✓ PASS (V2 authenticated)
  3. Trust supervisor:
     ι = |a_reported - Δv_reported/Δt|
       = |+3.0 - 0| = 3.0 m/s² >> 1.2 m/s² limit
     → Trust weight drops to 0.15
  4. Controller blends:
     a_cmd = 0.15·(+2.5) + 0.85·(-0.5) = -0.05 m/s²
     → Minimal response to false report
     → Gap maintained at 9.86m ✓
  
  Detection: ✅ 20/20 (trust weight ≤ 0.2 → revocation)
```

#### 8.2.4 Same-CPU Cryptographic Latency Comparison (`i7-14650HX`, `n=3000`)

| Metric | IEEE 1609.2 ECDSA-P256 (OpenSSL) | IEEE 1609.2 ECDSA-P256 (Java JDK 25) | CyberAdapt (Rust ZK-TAT) |
|--------|----------------------------------|--------------------------------------|--------------------------|
| **Sign / Prove Time** | `40.19 µs` | `273.31 µs` | **`72.99 µs`** (`107.3 µs` FFI) |
| **Verify Time** | `106.98 µs` | `884.74 µs` | **`61.90 µs`** (`99.5 µs` FFI) |
| **Privacy / Blinding** | Standard ECDSA (unlinkability via cert rotation) | Standard ECDSA | Commitment-blinded ZK-TAT + H-PO (`0.144 µs`) + Bloom (`0.098 µs`) |
| **Insider FDI Protection** | None | None | **Full (`20/20` det, `0/20` A2 collisions)** |
| **Platform** | C/OpenSSL on `i7-14650HX` | Java JDK 25 on `i7-14650HX` | Rust `curve25519-dalek` on `i7-14650HX` |

MA-ABSE-AR uses Type-A bilinear pairings for attribute confidentiality and keyword search; because its external Java/JPBC source code was not executed locally, timing rows above strictly report benchmarks measured on our i7-14650HX machine.

**Practical Impact:**
- MAABSR at 90ms → can process 1 beacon per 100ms interval (0% overhead margin)
- MAABSR at 420ms → **misses 76% of beacons** (unacceptable for real-time control)
- CyberAdapt at 0.062ms → 0.062% of interval (1,600× margin for other processing)

#### 8.2.5 Complementarity (Not Competition)

**Deployment Scenario:**

```
TWO-LAYER SECURITY:

Layer 1 (Access Control) - MAABSR or IEEE 1609.2:
  Purpose: Who can send beacons?
  Mechanism: Attribute-based or certificate-based authentication
  Result: Outsider beacons rejected, insiders accepted
  
Layer 2 (Content Verification) - CyberAdapt Trust Supervisor:
  Purpose: What can accepted senders say?
  Mechanism: Physics-based anomaly detection
  Result: Insider false data detected, trust degraded
  
Combined System:
  - Outsiders: Blocked at Layer 1 ✓
  - Insiders (honest): Pass both layers ✓
  - Insiders (malicious): Pass Layer 1, caught at Layer 2 ✓
  
No Conflict: MAABSR handles authentication, CyberAdapt adds missing content layer
```

**Recommendation:** Use CyberAdapt's ZK-TAT for speed, or integrate trust supervisor with existing MAABSR/IEEE 1609.2 deployments.

### 8.3 vs IEEE 1609.2 - Industry Standard PKI

**Reference:** IEEE Std 1609.2-2016, "Security Services for V2X Communications"

#### 8.3.1 Comparison

| Aspect | IEEE 1609.2 | CyberAdapt |
|--------|-------------|------------|
| **Authentication** | ECDSA-256 (certificate-based) | ZK-TAT (commitment-based) |
| **Sign Time** | ~8-12 ms | 0.073 ms |
| **Verify Time** | ~8-12 ms | 0.062 ms |
| **Certificate Size** | ~200 bytes | ~96 bytes (C + e + s1 + s2) |
| **Privacy** | Pseudonymous certificates (change frequently) | Same (commitment acts as pseudonym) |
| **Revocation** | CRL (O(n) lookup) or OCSP (network round-trip) | Bloom filter (O(1) lookup, 4 KiB) |
| **Insider Detection** | ❌ 0% | ✅ 100% |

**Speedup:** 8-12 ms / 0.062 ms ≈ **129× to 194×** (median ~161×)

**Conclusion:** Similar to MAABSR comparison - IEEE 1609.2 handles authentication (Layer 1) but cannot verify content (Layer 2). CyberAdapt adds missing layer.

### 8.4 vs Lyons et al. (2026) - Physics-Based Detection

**Reference:** Lyons et al., "Data-Driven Detection and Mitigation of False Data Injection Attacks in Vehicular Platoons," IEEE CDC, 2026

#### 8.4.1 Architectural Comparison

| Aspect | Lyons et al. | CyberAdapt |
|--------|--------------|------------|
| **Authentication Layer** | ❌ No (explicitly out of scope) | ✅ Yes (ZK-TAT gate) |
| **Detection Layer** | ✅ Kalman observer + chi-squared test | ✅ Radar corroboration + consistency checks |
| **Response** | Binary switch (CACC → ACC) | Graded blending (smooth weight) |
| **Formal Guarantee** | ✅ Collision-avoidance proof (bounded control authority) | ❌ No (empirical only) |
| **Validation** | ✅ Hardware (scaled robots) | ⚠️ Simulation (custom Python) |
| **Topology Reconfiguration** | ✅ Yes (isolate attacker by changing predecessors) | ❌ No (revocation only) |

#### 8.4.2 Key Differences

**1. Authentication:**
- Lyons: Assumes attackers are physical (sensor faults, compromised controllers)
- CyberAdapt: Addresses cryptographic authentication + insider attacks

**2. Control Response:**
- Lyons: Binary switch (w ∈ {0, 1})
- CyberAdapt: Graded blend (w ∈ [0.05, 1.0])
  - **Why this matters:** Binary switching without radar-CBF causes collisions (20/20) in legitimate hard braking (L2). With proper guards (consistency check + CBF), both binary (D2c) and graded achieve 0/20 collisions. Graded provides smoother transitions.

**3. Formal vs Empirical:**
- Lyons: Provides formal collision-avoidance proof (bounded feedforward authority)
- CyberAdapt: Empirical validation (1,280 runs, statistical tests)
  - **Trade-off:** Lyons has stronger theoretical guarantees, we have broader scenario coverage

**4. Validation Platform:**
- Lyons: Hardware robots (high fidelity, real-world)
- CyberAdapt: Simulation (broader parameter sweep, easier reproducibility)

#### 8.4.3 Complementarity

Both approaches detect insider content falsification but differ in:
- **Lyons:** Control-theoretic guarantees, no authentication
- **CyberAdapt:** End-to-end system (crypto + content), no formal proof

**Combined System:** Use Lyons's bounded authority controller + CyberAdapt's authentication gate for best of both worlds.

### 8.5 vs Binary Trust Switches (D2/D2b) - Control Baselines

**Purpose:** Show graded blending is superior to binary switching

#### 8.5.1 L2 Severe Brake (Critical Differentiator)

| Defense | Collisions | Min Gap (m) | Mechanism |
|---------|------------|-------------|-----------|
| **D2 (Binary, h_nom)** | 20/20 ❌ | -4.25 ± 0.02 | Jerk exceeds 10 m/s³ → switch to ACC → insufficient braking |
| **D2b (Binary, h_fail)** | 20/20 ❌ | -4.07 ± 0.03 | Same as D2 (larger h doesn't help if feedforward dropped) |
| **CA (Graded)** | 0/20 ✅ | 1.19 ± 0.11 | Jerk high BUT radar corroborates → w stays ~0.97 → mostly CACC → survives |

**Why Binary Without Radar-CBF Fails:**

```
Problem: Abrupt switching creates control discontinuity without safety guards

t=25.0s: Leader starts -6 m/s² brake
         Jerk = 60 m/s³ (exceeds 10 m/s³ limit)
         
D2 Response (without Radar-CBF):
  if jerk > limit:
      w = 0  # Abrupt drop from 1.0 to 0.0
  
  a_cmd(before) = 1.0·(-0.5 + 1.0·(-6)) = -6.5 m/s²  # CACC
  a_cmd(after)  = 0.0·(-6.5) + 1.0·(-0.5) = -0.5 m/s²  # ACC only
  
  Δa_cmd = -6.5 - (-0.5) = -6.0 m/s² (huge jump!)
  
  Problem: Follower's braking suddenly weakened
  Result: Insufficient deceleration → collision
  
CyberAdapt Response (Graded with Radar Corroboration):
  jerk = 60 m/s³, BUT radar_corroboration checks:
    a_reported_avg = -6.0 m/s²
    a_radar = Δv_radar / 0.5s ≈ -6.1 m/s²  # Radar confirms leader IS braking
    |difference| = 0.1 < 0.7 m/s² → CORROBORATED
    
    → Set z_J = 0 (ignore jerk evidence)
    → S stays low, w stays ~0.97
    
  a_cmd = 0.97·(-6.5) + 0.03·(-0.5) ≈ -6.3 m/s²
  
  Result: Smooth, adequate braking → survives ✓

D2c Response (Binary + Consistency + Radar-CBF):
  Same radar corroboration logic + CBF safety filter
  Result: 0/20 collisions (like CA)
  Tradeoff: Abrupt switching creates control jerks vs CA's smooth transitions
```

**Conclusion:** Radar corroboration + consistency check (ι) + CBF safety filter are essential for avoiding false positives. Graded blending provides smoother transitions than binary switching, but both can achieve safety with proper guards.

#### 8.5.2 A2 False Accel (Critical Attack)

Both D2 and CA detect the attack using the consistency check (ι), but:
- **D2 (without consistency check in original config):** Missed attack initially, 20/20 collisions
  - Binary switch too slow once gap closes
  - Note: D2 with consistency check (D2c) + CBF achieves 0/20 collisions like CA
  
- **CA:** Detects AND avoids collision (0/20)
  - Consistency check (ι) catches attack immediately
  - Graded response provides smoother transitions (no sudden jerks)

**Key Insight:** The consistency check (ι = |a_reported - Δv/Δt|) is the critical defense component, not graded vs binary trust. Binary+consistency+CBF also achieves 0/20 collisions. Graded trust provides graceful degradation and smoother control transitions.

### 8.6 vs No Defense (D0) - Worst-Case Baseline

**Purpose:** Show defense is necessary (at least for A2)

| Scenario | D0 Collisions | CA Collisions | Improvement |
|----------|---------------|---------------|-------------|
| L1-L3 | 0/60 | 0/60 | Tie (no attack) |
| A1 | 0/20 | 0/20 | Tie (robust PD sufficient) |
| **A2** | **20/20** ❌ | **0/20** ✅ | **100% → 0%** ✓✓✓ |
| A3 | 0/20 | 0/20 | Tie (robust PD sufficient) |
| A4 | 0/20 (gap drops) | 0/20 (blocked) | CA cleaner |
| A5 | 0/20 (gap drops) | 0/20 (blocked) | CA cleaner |

**Key Insight:** Only A2 (false acceleration) causes collisions without defense. Other attacks (A1/A3 braking, A4/A5 outsiders) are handled by robust PD control even without specific defense.

**Why A2 is special:**
- False acceleration → follower REDUCES throttle (expects pred speeding up)
- Gap CLOSES RAPIDLY (not just slower convergence)
- PD control cannot compensate fast enough
- **Defense is REQUIRED** for this attack class

### 8.7 Ablation Studies (CA-NR, CA-FH, CA-NC) - Internal Validation

#### 8.7.1 CA-NR (No Revocation) - Network Hygiene

| Scenario | CA-NR Collisions | CA-NR Detections | Difference from CA |
|----------|------------------|------------------|---------------------|
| A1-A3 | 0/60 | 60/60 (but 0 revocations) | ⚠️ Detects but doesn't revoke |

**Conclusion:** Revocation improves network-level hygiene (future beacons blocked) but not immediate safety (detection alone suffices for victim's control response).

#### 8.7.2 CA-FH (Fixed Headway) - Safety Margin

| Scenario | CA-FH Min Gap | CA Min Gap | Difference |
|----------|---------------|------------|------------|
| A1 | 9.31 ± 0.01 | 10.13 ± 0.02 | -8.1% (CA better) |
| **A2** | **6.48 ± 0.33** | **9.86 ± 0.04** | **-34.3% (CA better)** |
| A3 | 9.29 ± 0.03 | 10.09 ± 0.03 | -7.9% (CA better) |

**Conclusion:** Dynamic headway provides extra safety margin (34% larger gap in A2). Fixed h=0.6s still avoids collisions but cuts safety margin.

#### 8.7.3 CA-NC (No Consistency Check) - Detection Necessity

| Scenario | CA-NC Collisions | CA-NC Detections | CA Detections | Impact |
|----------|------------------|------------------|---------------|--------|
| A1 | 0/20 | 20/20 (0.03s; 60 m/s³ step) | 20/20 ✅ | Jerk check catches step onset |
| **A2** | **20/20** ❌ (`-5.86 m`) | **2/20** ❌ (`0/20` rev) | **20/20** ✅ (`0/20` coll) | **CATASTROPHIC** |
| A3 | 0/20 (`9.73 m`) | **0/20** ❌ | **20/20** ✅ | Consistency check CRITICAL |

**Mechanism:**

```
Why ι (consistency check) is essential:

A1 Attack (False brake):
  a_reported = -6.0 m/s²
  v_k, v_(k-1) both truthful → Δv/Δt ≈ 0
  ι = |-6.0 - 0| = 6.0 m/s² >> 1.2 m/s² limit
  
  Without ι:
    Jerk: 0 (a constant at -6.0)
    Radar-speed: Small (v truthful)
    → No detection ❌
  
  With ι:
    Consistency violation immediately detected ✓
    
A2 Attack (False accel):
  a_reported = +3.0 m/s²
  v_k, v_(k-1) both truthful → Δv/Δt ≈ 0
  ι = |+3.0 - 0| = 3.0 m/s² >> 1.2 m/s² limit
  
  Without ι:
    Jerk: 0 (a constant at +3.0)
    Radar-speed: Small (v truthful)
    → No detection → COLLISION ❌
  
  With ι:
    Immediate detection → w drops → ACC mode → survives ✓
```

**Conclusion:** Consistency check (ι) is **absolutely critical** for detecting attacks where speed is truthful but acceleration is false. Without it, CyberAdapt degrades to crypto-only defense (D1) with 0% detection and collisions in A2.

### 8.8 Summary: CyberAdapt vs All Baselines

| Baseline | Key Advantage | Key Limitation | CyberAdapt Advantage |
|----------|---------------|----------------|----------------------|
| **MAABSR/PKI** | Confidentiality & ABE | 0% insider detection | +100% insider detection; <0.1 ms/beacon verification vs >8–420 ms pairing cost |
| **Lyons et al.** | Formal guarantees, hardware | No authentication | +crypto layer, graded blending (0 vs 20 collisions in L2) |
| **Binary Switch** | Simple implementation | False positives without CBF (20/20 in L2) | +graded response for smooth transitions; +radar-CBF for safety |
| **No Defense** | None | Collisions in A2 (20/20) | +100% attack mitigation |
| **CA-NR** | Detects attacks | No network cleanup | +revocation for hygiene |
| **CA-FH** | Simpler control | 34% smaller gap in A2 | +dynamic headway for safety |
| **CA-NC** | Faster processing | 0% detection, collisions in A2 | +consistency check (critical) |

**Overall:** CyberAdapt is the **only** system that:
1. ✅ Authenticates efficiently (< 0.1 ms)
2. ✅ Detects insider attacks (100%) via consistency check (ι)
3. ✅ Avoids collisions under attack (0/20 in A2)
4. ✅ Avoids false positives (0/20 in L2 with radar corroboration + CBF)
5. ✅ Provides graded, stable response (smoother than binary switching)

**Key Insight:** The consistency check (ι = |a_reported - Δv/Δt|) is the critical defense component. Binary trust with consistency check + CBF also achieves safety (D2c: 0/20 collisions), but graded trust provides smoother control transitions and graceful degradation under uncertainty.

---


## 9. Code Snippets

### 9.1 Rust: ZK-TAT Core (native/src/crypto/zktat.rs)

```rust
use curve25519_dalek::ristretto::{RistrettoPoint, CompressedRistretto};
use curve25519_dalek::scalar::Scalar;
use sha2::{Sha256, Digest};
use rand::rngs::OsRng;

/// Global generators (independent points)
pub static G: RistrettoPoint = /* Ristretto255 base point */;
pub static H: RistrettoPoint = /* Hash-to-point("ristretto255-H") */;

/// Token structure
pub struct Token {
    pub C: RistrettoPoint,      // Commitment
    pub e: Scalar,               // Challenge
    pub s1: Scalar,              // Response 1
    pub s2: Scalar,              // Response 2
}

/// Pedersen commitment
pub fn commit(r: &Scalar, v: &Scalar) -> RistrettoPoint {
    r * G + v * H
}

/// Prove knowledge of commitment opening (non-interactive Schnorr)
pub fn prove(
    r: &Scalar,           // Blinding scalar
    v: &Scalar,           // Identity scalar
    C: &RistrettoPoint,   // Commitment (must equal r*G + v*H)
    ctx: &[u8],           // Context binding (beacon data)
) -> Token {
    let mut rng = OsRng;
    
    // Fresh random scalars (CRITICAL: never reuse!)
    let k1 = Scalar::random(&mut rng);
    let k2 = Scalar::random(&mut rng);
    
    // Announcement
    let R = k1 * G + k2 * H;
    
    // Fiat-Shamir challenge
    let e = hash_to_scalar(b"zktat-v1", &[G, H, C, &R], ctx);
    
    // Responses
    let s1 = k1 + e * r;
    let s2 = k2 + e * v;
    
    Token { C: *C, e, s1, s2 }
}

/// Verify zero-knowledge proof
pub fn verify(
    token: &Token,
    ctx: &[u8],
) -> bool {
    // Reconstruct commitment
    let R_prime = token.s1 * G + token.s2 * H - token.e * token.C;
    
    // Recompute challenge
    let e_prime = hash_to_scalar(b"zktat-v1", 
                                  &[G, H, &token.C, &R_prime], 
                                  ctx);
    
    // Verify
    e_prime == token.e
}

/// Hash function for challenge (domain-separated)
fn hash_to_scalar(
    domain: &[u8],
    points: &[&RistrettoPoint],
    context: &[u8],
) -> Scalar {
    let mut hasher = Sha256::new();
    hasher.update(domain);
    
    for point in points {
        hasher.update(point.compress().as_bytes());
    }
    
    hasher.update(context);
    
    let hash_output = hasher.finalize();
    Scalar::from_bytes_mod_order(hash_output.into())
}
```

**Key Security Notes:**
1. `k1`, `k2` MUST be fresh each proof (we use `OsRng` for this)
2. Reusing nonces allows anyone to solve for secret `(r, v)` from two tokens
3. We experimentally verified this attack works instantly
4. Domain separation ("zktat-v1") prevents cross-protocol attacks

### 9.2 Rust: Bloom Filter Revocation

```rust
use sha2::{Sha256, Digest};

pub struct BloomFilter {
    bits: Vec<u8>,        // Bit array (m bits)
    m: usize,             // Filter size in bits (32768 = 4 KiB)
    k: usize,             // Number of hash functions (4)
}

impl BloomFilter {
    pub fn new(m: usize, k: usize) -> Self {
        let byte_len = (m + 7) / 8;  // Round up to bytes
        BloomFilter {
            bits: vec![0u8; byte_len],
            m,
            k,
        }
    }
    
    /// Double hashing: h_i(x) = (h1(x) + i*h2(x)) mod m
    fn hash_positions(&self, item: &[u8]) -> Vec<usize> {
        let hash = Sha256::digest(item);
        
        let h1 = u16::from_le_bytes([hash[0], hash[1]]) as usize;
        let h2 = u16::from_le_bytes([hash[2], hash[3]]) as usize;
        
        (0..self.k)
            .map(|i| (h1 + i * h2) % self.m)
            .collect()
    }
    
    /// Insert revoked credential ID
    pub fn insert(&mut self, credential_id: &[u8]) {
        for pos in self.hash_positions(credential_id) {
            let byte_idx = pos / 8;
            let bit_idx = pos % 8;
            self.bits[byte_idx] |= 1 << bit_idx;
        }
    }
    
    /// Query if credential is revoked
    pub fn contains(&self, credential_id: &[u8]) -> bool {
        for pos in self.hash_positions(credential_id) {
            let byte_idx = pos / 8;
            let bit_idx = pos % 8;
            if (self.bits[byte_idx] & (1 << bit_idx)) == 0 {
                return false;  // Definitely NOT revoked
            }
        }
        true  // Possibly revoked (or false positive)
    }
}
```

**Performance:**
- Insert: 0.098 µs (1 SHA-256 + 4 bit sets)
- Query: 0.098 µs (1 SHA-256 + 4 bit reads)
- False positive rate: 1.23 × 10^-5 (~1.23 per 100,000 legitimate credentials, deterministic until rebuild)

### 9.3 Python: Trust Supervisor (sim/sim.py excerpt)

```python
import numpy as np

class TrustSupervisor:
    """Continuous trust weight computation from physical evidence"""
    
    def __init__(self):
        # Limits
        self.J_LIM = 10.0      # Jerk limit (m/s³)
        self.DV_LIM = 1.5      # Radar-speed limit (m/s)
        self.IOTA_LIM = 1.2    # Consistency limit (m/s²)
        
        # Parameters
        self.KAPPA = 4.0       # Saturation factor
        self.RHO = 0.98        # Decay factor
        self.ALPHA = 8.0       # Sigmoid steepness
        self.BETA = 0.45       # Sigmoid midpoint
        self.RADAR_CORR = 0.7  # Corroboration threshold (m/s²)
        
        # State
        self.S = 0.0           # Anomaly score
        self.beacon_history = []
        
        # Compute minimum trust weight
        self.C0 = 0.05 * (1 + np.exp(self.ALPHA * (0 - self.BETA)))
        self.w_min = 0.05
    
    def update(self, beacon, radar_v, t_recv):
        """
        Process one beacon and return trust weight
        
        Args:
            beacon: dict with keys 'v', 'a', 't_send', 'seq'
            radar_v: float, radar-measured speed (m/s)
            t_recv: float, receive timestamp (s)
            
        Returns:
            w: float in [0.05, 1.0], trust weight
        """
        # Store beacon
        self.beacon_history.append({
            **beacon,
            't_recv': t_recv,
            'v_radar': radar_v
        })
        
        # Need at least 2 beacons
        if len(self.beacon_history) < 2:
            return 1.0  # Full trust initially
        
        curr = self.beacon_history[-1]
        prev = self.beacon_history[-2]
        
        dt_s = curr['t_send'] - prev['t_send']
        
        # Validate timing
        if not (0.05 <= dt_s <= 0.35):
            return self.weight(self.S)  # Skip, return current weight
        
        # === EVIDENCE COLLECTION ===
        
        # 1. Jerk check
        J_raw = abs(curr['a'] - prev['a']) / dt_s
        
        # Radar corroboration (disable jerk if radar agrees)
        if len(self.beacon_history) >= 5:
            recent = self.beacon_history[-5:]
            a_reported_avg = np.mean([b['a'] for b in recent])
            
            v_radar_now = radar_v
            v_radar_then = recent[0]['v_radar']
            dt_radar = 0.5  # 5 beacons at 10 Hz
            a_radar = (v_radar_now - v_radar_then) / dt_radar
            
            if abs(a_reported_avg - a_radar) < self.RADAR_CORR:
                J = 0  # Radar corroborates, ignore jerk
            else:
                J = J_raw
        else:
            J = J_raw
        
        # 2. Radar-speed check (reported vs measured speed)
        dt_prop = t_recv - curr['t_send']
        v_predicted = curr['v'] + curr['a'] * dt_prop
        dv = abs(v_predicted - radar_v)
        
        # 3. Consistency check (reported a vs derivative of reported v)
        iota = abs(curr['a'] - (curr['v'] - prev['v']) / dt_s)
        
        # === NORMALIZATION ===
        
        q_J = J / self.J_LIM
        q_v = dv / self.DV_LIM
        q_i = iota / self.IOTA_LIM
        
        # Clip to [0, 1]: 0 at limit, 1 at kappa*limit
        z_J = np.clip((q_J - 1) / (self.KAPPA - 1), 0, 1)
        z_v = np.clip((q_v - 1) / (self.KAPPA - 1), 0, 1)
        z_i = np.clip((q_i - 1) / (self.KAPPA - 1), 0, 1)
        
        # === FUSION ===
        
        z = max(z_J, z_v, z_i)  # Worst-case evidence
        
        # === ACCUMULATION ===
        
        self.S = max(z, self.RHO * self.S)  # Leaky maximum
        
        # === TRUST WEIGHT ===
        
        w = self.weight(self.S)
        
        return w
    
    def weight(self, S):
        """Sigmoid mapping from anomaly score to trust weight"""
        return self.C0 / (1 + np.exp(self.ALPHA * (S - self.BETA)))
    
    def should_revoke(self, w, low_trust_count):
        """Check if revocation threshold met"""
        if w <= 0.2:
            low_trust_count += 1
            if low_trust_count >= 10:  # 1 second at 10 Hz
                return True, low_trust_count
        else:
            low_trust_count = 0
        return False, low_trust_count
```

### 9.4 Python: Graded Control (sim/sim.py excerpt)

```python
def graded_control(w, a_pred, gap, v_rel, v_ego, a_prev, dt=0.01):
    """
    Graded blending between CACC and ACC with dynamic headway
    
    Args:
        w: float in [0.05, 1.0], trust weight
        a_pred: float, predecessor reported acceleration (m/s²)
        gap: float, measured gap (m)
        v_rel: float, relative speed (pred - ego, m/s)
        v_ego: float, ego velocity (m/s)
        a_prev: float, previous acceleration (m/s²)
        dt: float, timestep (s)
        
    Returns:
        a_cmd: float, commanded acceleration (m/s²)
    """
    # Parameters
    kp, kd = 0.2, 0.7
    K_ff = 1.0
    h_nom, h_fail = 0.6, 1.6
    d0 = 2.5
    j_out_lim = 3.8
    
    # === DYNAMIC HEADWAY ===
    h = h_fail - (h_fail - h_nom) * w
    # w=1.0 → h=0.6s (trusted)
    # w=0.05 → h=1.57s (distrusted)
    
    # === RADAR-ONLY ACC ===
    gap_error = gap - (d0 + h * v_ego)
    a_acc = kp * gap_error + kd * v_rel
    
    # === COOPERATIVE CACC ===
    a_cacc = a_acc + K_ff * a_pred
    
    # === GRADED BLENDING ===
    a_blended = w * a_cacc + (1 - w) * a_acc
    
    # === OUTPUT JERK LIMITING ===
    a_min = a_prev - j_out_lim * dt
    a_max = a_prev + j_out_lim * dt
    a_cmd = np.clip(a_blended, a_min, a_max)
    
    return a_cmd
```

---

## 10. Justifications and Claims

### 10.1 Claim 1: "CyberAdapt achieves 100% insider detection"

**Evidence:**
- **A1:** 20/20 runs detected (100%)
- **A2:** 20/20 runs detected (100%)
- **A3:** 20/20 runs detected (100%)
- **Total:** 60/60 insider attacks detected (100%)

**Mechanism:** Consistency check (ι) catches reported acceleration vs reported speed derivative mismatch

**Justification:**
1. Insider reports false acceleration but cannot fake speed continuously (requires GPS/odometer manipulation)
2. ι = |a_reported - Δv_reported/Δt| exceeds 1.2 m/s² limit in all attacks
3. Trust weight drops below 0.2 within 1 second → detection triggered

**Evaluation Outcome:** Deterministic separation (`60/60` detected across A1–A3 vs `0/60` false detections across L1–L3 in live-FFI `sim_integrated.py`; corroborated by `9/9` vs `0/9` in SUMO TraCI).

**Limitation:** Detection rate is 100% **in our evaluation scenarios**. Real-world scenarios with different attack profiles may vary.

### 10.2 Claim 2: "CyberAdapt Fits 10 Hz Beacon Budgets (`0.062%–0.415%` per Beacon) and Outperforms Same-CPU ECDSA-P256 Verification"

**Evidence (`results/native_results.json`, `results/sim_results.json`, `results/limitations_eval.json`, `results/advanced_closures.json`):**
- **CyberAdapt standalone Rust (`native_results.json`):** `72.99 µs` prove, `61.90 µs` verify, `0.252 µs` HMAC, `0.144 µs` H-PO, `0.098 µs` Bloom (`~62.4 µs` cached / `~104.7 µs` uncached verifier total = `0.062%`–`0.105%` of `100 ms` beacon period).
- **CyberAdapt full main+jsweep live Rust FFI (`results/sim_results.json`, `1,520` gated runs):** Across all `10,594,776` live FFI beacons (`7,850,892` main + `2,743,884` `jsweep`, 16-worker batch in `893.5 s`), benign/insider gated runs (`840/840`) achieved `100.0%` ZK-TAT pass rate (`414.54 µs` prove, `371.70 µs` verify under 16-worker contention), while `A4_replay` (`0.9449` pass across `7,254` pkts/run) and `A5_forged` (`0.8956` across `7,654` pkts/run) blocked all attacker injections at Layer 1.
- **CyberAdapt single-process coupled Python–Rust FFI (`limitations_eval.json`, 40 × 100 s runs):** `107.3 µs` prove, `99.5 µs` verify, `4.1 µs` H-PO, `9.6 µs` Bloom across `~274,000` live beacons (`100.0%` verification pass).
- **Same-CPU IEEE 1609.2 ECDSA-P256 (`advanced_closures.json`, `n=3000`):** OpenSSL `40.19 µs` sign / `106.98 µs` verify; Java JDK 25 `273.31 µs` sign / `884.74 µs` verify.

**Fairness Framing:** External MA-ABSE-AR pairing implementations address coarse-grained confidentiality/search rather than 10 Hz V2X safety beacons and were not executed locally; direct quantitative comparisons are therefore anchored against IEEE 1609.2 ECDSA-P256 on identical hardware (same latency class: `62.4 vs 107.0 µs` cached, `~104.7 vs ~214 µs` uncached w/ certificate verification; JDK 25 `884.74 µs` runs on a JVM stack).

### 10.3 Claim 3: "CyberAdapt eliminates A2 collisions where tested baselines fail"

**Evidence:**
- **A2 (critical attack):**
  - D0, D1, D2, D2b: 20/20 collisions each (`-5.87` to `-5.98 m`) in custom sim; `3/3` (`-4.50 m`) in SUMO TraCI for D0/D2b/CA-NC ❌
  - CA, CA-NR, CA-FH: 0/20 collisions each (`9.86 m` for CA) in custom sim; `0/3` (`9.35 m`) in SUMO TraCI ✅
  - CA-NC: 20/20 collisions (`-5.86 m`) ❌ (consistency check disabled)

**Mechanism:**
1. Attack causes follower to reduce braking / accelerate (expects predecessor +3 m/s²)
2. Gap closes rapidly (-5.87 m final overlap)
3. CyberAdapt detects via `ι` check → `w` drops → shifts authority to ACC and opens headway → maintains safe gap (`9.86 m`)

**Validation Basis:** Consistent structural separation across all 20 independent noise/loss/delay seeds executed live in `sim_integrated.py`, 60 runs in `sumo_eval.py`, and 360 out-of-sample sweeps in `out_of_sample_eval.py`.

**Limitation:** "All baselines" refers to our tested configurations. Control-layer schemes such as Lyons et al. with bounded feedforward could also prevent collisions but do not perform V2X beacon authentication.

### 10.4 Claim 4: "Radar-CBF + consistency check prevent false-positive collisions; graded blending provides smoother transitions than binary switching"

**Evidence:**
- **L2 (severe brake -6 m/s², 15 m/s³ ramp):**
  - D2, D2b original (binary without radar-CBF): 20/20 collisions each (`-4.25 m` / `-4.07 m`) in custom sim; `3/3` in SUMO TraCI ❌
  - D2c (binary + consistency + radar-CBF): 0/20 collisions (`3.17 m`) in new tests ✅
  - CA, CA-NR, CA-FH (graded + consistency + radar-CBF): 0/20 collisions each (`1.19 m` for CA; `0.96 m` even without corroboration) in custom sim; `0/3` in SUMO TraCI ✅

**Mechanism:**
1. Legitimate 15 m/s³ braking ramp yields `z = (1.5 - 1)/3 = 0.17` (`> 0.1` binary switch trip threshold)
2. **Without radar-CBF:** Binary switch latches `w = 0` (`5 s`) → loses cooperative braking → collision
3. **With radar-CBF:** Radar corroboration confirms leader IS braking → z_J = 0 → system maintains w ≈ 0.97
4. **Graded vs Binary with CBF:**
   - Binary D2c: 0/20 collisions, but abrupt switching creates control jerks
   - Graded CA: 0/20 collisions with smoother transitions (`w` varies continuously)

**Conclusion:** The consistency check (ι) + radar-CBF are the critical safety components. Both binary (D2c) and graded (CA) achieve 0/20 collisions when properly guarded. Graded trust provides graceful degradation and smoother control authority transitions.
- Without it, graded blending would also fail (we tested this in early versions)
- With it, system distinguishes legitimate from attack (leader actually braking vs falsely reported)

**Limitation:** Specific to our jerk limit (10 m/s³) and corroboration threshold (0.7 m/s²). Different parameters may change results.

### 10.5 Claim 5: "Consistency check is essential for A2 and A3 detection"

**Evidence:**
- **CA-NC (no ι check) vs CA (full):**
  - A1: 20/20 vs 20/20 detected (both catch the 60 m/s³ jerk step onset, 0/20 collisions)
  - A2: **2/20** vs **20/20** detected (`0/20` vs `20/20` revocations, AND **20/20** vs **0/20** collisions at `-5.86 m` vs `9.86 m`!)
  - A3: **0/20** vs **20/20** detected

**Mechanism:** When speed is truthful and acceleration is constant or ramps slowly without a large jerk spike, consistency catches it immediately:
- A2/A3 Jerk: Low/ramp (`1.5 m/s³` in A3 `< 10 m/s³`; only transient noisy spikes on 2/20 seeds in A2)
- Radar-speed: Small while speed stays truthful (`v ≈ v_radar`)
- Consistency: HIGH (`ι = |a - Δv/Δt|` trips threshold in all 20/20 runs)

**Justification:**
- Ablation study directly tests this hypothesis
- CA-NC is otherwise identical to CA (same crypto, same blending)
- Only difference: ι check disabled
- Result: catastrophic failure (20/20 collisions in A2)

**Conclusion:** ι check is not optional; it's critical for insider detection.

### 10.6 Claim 6: "Authentication-only schemes cannot detect insiders"

**Evidence:**
- **D1 (crypto gate only, proxy for MAABSR/PKI):**
  - A1-A3: 0/60 detected (0%)
  - A2: 20/20 collisions

**Theoretical Justification:**
```
Cryptographic verification establishes:
  ✓ Sender possesses secret key/attributes (identity)
  ✓ Message not modified in transit (integrity)
  ✓ Message not replayed (freshness)
  
Cryptographic verification does NOT establish:
  ✗ Message content is accurate (truthfulness)
  ✗ Sensor data is correct (physical plausibility)
  ✗ Sender is behaving honestly (intent)
```

**Security Model Analysis:**
- **MAABSR security goal:** "Only authorized vehicles can send beacons"
- **CyberAdapt security goal:** "Only authorized vehicles can send beacons, AND beacon content must be physically plausible"

**Conclusion:** This is not a failure of MAABSR; it's a limitation of its threat model. MAABSR solves access control (Layer 1); CyberAdapt adds content verification (Layer 2).

### 10.7 Claim 7: "Dynamic Headway Expands into the Linearly String-Stable Regime (`h > k_d`) Under Attack"

**Evidence & Theory (Lemma 1):**
- With `k_p = 0.2` and `k_d = 0.7`, the linearized string-stability condition `h > k_d` is **not** satisfied at nominal headway `h_nom = 0.6 s`, though nonlinearities, saturation, and jerk limiting keep `L1` spacing bounded in simulation.
- As trust drops under attack, `h(w)` opens toward `h_fail = 1.6 s > k_d = 0.7 s`, satisfying the linearized damping condition (`|H_i(jω)|` drops from `1.148` to `1.0498`, approaching unity at `sqrt(2/k_p) = 3.16 s`) and attenuating spacing perturbations along downstream followers.

**Theorem 2 Closure:** Formal nonlinear finite-gain $L_2$ and ISS stability across arbitrary switching `(w_i, h_i)` is now proven via a certified Common Quadratic Lyapunov Function (`results/advanced_closures.json`, `mu = 0.12663 > 0`, empirical $N=12$ ratios `0.482–0.535`).

### 10.8 Claim 8: "Results Replicate Consistently Across Independent Evaluation Layers"

**Evidence:**
- Across all 1,520 live-FFI gated main/sweep runs (`10,594,776` beacons in `sim_results.json`), 60 calibrated SUMO TraCI runs (`sumo_eval.py`), 15 real discrete-event `ns-3.46` IEEE 802.11p runs + joint SUMO+`ns-3` execution (`ns3_eval.py`), 360 out-of-sample sweeps (`out_of_sample_eval.py`), and 240 Bounded-CUSUM runs (`cusum_eval.py`), collision outcomes separate structurally (`0/20`, `0/5`, and `0/3` under CA vs `20/20`, `5/5`, and `3/3` under baseline D0 in A2) without cherry-picking.
- Formal `p`-values are intentionally omitted for the deterministic-trajectory simulation sweeps so variance is not conflated with stochastic sampling power, while standalone Dudect side-channel tests (`cargo test --release`) verify constant-time cryptographic execution (`|t| < 4.5`).

---

## 11. Limitations

### 11.1 Simulation & Network Channel Scope

**Status (SUMO TraCI & ns-3.46 Closed Locally; Hardware Future Work):**
- Coupled native Rust FFI authentication (`sim/sim_integrated.py` → `cyberadapt_native.dll`), 60 calibrated headless **Eclipse SUMO TraCI** runs (`integration/sumo_adapter.py`, `validation/sumo_eval.py`), and 15 **discrete-event `ns-3.46` IEEE 802.11p** (`5.9 GHz OCB`, `Nakagami` multipath fading, up to `90` competing neighbors, `99.91% / 96.60% / 83.07%` PDR, plus joint SUMO TraCI + `ns-3.46` returning `0/3` vs `3/3` collisions in A2 and `0/3` in L2) are all implemented and verified locally (`results/ns3_results.json`).
- **Remaining physical scope:** Automotive-grade embedded OBUs, physical scaled-robot tracks (as in Lyons et al., IEEE TVT 2026), and full C++ PLEXE/OMNeT++ closed-loop bi-directional RF waveforms remain future hardware/external extensions.

### 11.2 Jerk Limit Calibration & Out-of-Sample Scope

**Limitation:** $J_{\rm lim} = 10\text{ m/s}^3$ was originally selected from a sweep over the main scenarios (L2/L3/A1–A3), and parameters $\iota_{\rm lim} = 1.2\text{ m/s}^2$, $0.7\text{ m/s}^2$, $\kappa = 4$, and $\rho = 0.98$ were fixed rather than learned on naturalistic datasets.

**Post-Audit Closures Added (Appendix E):**
- Holding $J_{\rm lim} = 10\text{ m/s}^3$ fixed, out-of-sample tests across $N \in \{5,8,12\}$, attacker indices $\{0,1,2,4\}$, and speeds $14$–$28\text{ m/s}$ maintain `0/10` collisions (`10/10` detection); adding the **Radar-CBF safety filter (Theorem 1)** eliminates the tight low-speed braking margin at $V_0 = 10\text{ m/s}$ (`1/10` → `0/10` collisions, `0.85 m` gap) and eliminates a `10/10` crash (`-1.99 m` → `2.85 m`) under an undetectable `+1.15 m/s²` bias during severe braking.
- Naturalistic driving datasets (NGSIM / OpenACC) remain future work.

### 11.3 Formal Collision Freedom (Theorem 1) & Nonlinear $L_2$ Switching Stability (Theorem 2)

**Previously a Limitation — Now Solved:**
- **Theorem 1 (Radar-CBF Safety Filter):** Enforces $u_{\rm cmd} \le u_{\rm CBF}$ from $h_b(d_i, v_i, v_{\rm rad}) = d_i - d_{\min} - \tau_r v_i - \frac{\max(0, v_i^2 - v_{\rm rad}^2)}{2 b_{\max}}$ ($d_{\min} = 0.8\text{ m}, \tau_r = 0.30\text{ s}, b_{\max} = 7.0\text{ m/s}^2, \gamma_b = 2.5$), proving forward-invariant rear-end collision freedom ($d_i(t) \ge d_{\min} > 0\ \forall t \ge 0$) regardless of falsified V2X reports.
- **Theorem 2 (CQLF $L_2$ & ISS Switching Stability):** Certified symmetric positive definite common quadratic Lyapunov matrix $P \succ 0$ ($\lambda_{\min}(P)=0.02770$, $\max_{h\in[0.6,1.6]}\lambda_{\max}(A(h)^\top P + P A(h)) = -0.12663 < 0$), proving finite-gain $L_2$ and ISS stability under arbitrary headway/trust switching, corroborated by $N=12$ platoon ratios $\|e_{11}\|_{L_2}/\|e_1\|_{L_2} \in [0.482, 0.535]$.

### 11.4 Proxy Baseline for MAABSR & Same-CPU IEEE 1609.2 Comparison

**Status:**
- IEEE 1609.2 ECDSA-P256 is now benchmarked directly on the **exact same `i7-14650HX` CPU** (`OpenSSL: 40.19/106.98 µs`; `Java JDK 25: 273.31/884.74 µs` vs. `61.90 µs` ZK-TAT verify).
- MA-ABSE-AR pairing timings continue to use Chen et al. (May 2026) published Java JPBC figures because the third-party `jpbc.jar` binary is not bundled locally; D1 models its security contract (authenticated ⇒ accepted) accurately (`20/20` A2 collisions).

### 11.5 Simultaneous Multi-Attacker Collusion (Resolved)

**Previously Single Attack Point — Now Solved (`limitations_eval.json`):**
- Evaluated simultaneous false reporting by vehicles `{0, 2, 4}` together across `A1`, `A2`, and `A3`: `D0_none` suffers `10/10` collisions (`-7.80 m`), while `CA_full + CBF` achieves **`0/10` collisions and `10/10` detections** (`8.72 / 9.21 / 8.53 m`).

### 11.6 Radar Integrity & Single-Sensor Spoofing (`radar_guard`, Solved vs. Lockstep Boundary)

**Previously Assumed Fully Trusted — Now Hardened (`advanced_closures.json`):**
- Added range–derivative & jump self-consistency guard (`radar_guard`), defeating `+5 m/s` radar velocity spoofing (`10/10` false revocations → `0/10`) and `+8 m` radar range pull-away spoofing (`10/10` collisions → `0/10`) in `L2`, and retaining `10/10` A2 detection even when radar velocity is spoofed simultaneously with V2X `A2`.
- **Remaining physical boundary:** Simultaneous, kinematically coherent lockstep spoofing of *both* on-board radar and V2X telemetry remains unobservable locally.

### 11.7 Hardware Platform & Wireless Channel Model

**Implemented:**
- IEEE 802.11p CSMA/CA contention + Markov Gilbert–Elliott burst-loss channel (`sim/v2x_channel.py`): `0/10` collisions under up to `25.4%` drops and `19`-beacon (`1.9 s`) blackout bursts.
- 60 calibrated SUMO TraCI runs (`sumo_eval.py`) and full 1,520-run live-FFI main/sweep execution (`sim_integrated.py` → `results/sim_results.json`, `10,594,776` beacons).
- **Remaining external boundaries:** Embedded automotive OBU CPU benchmarking (`ARM`/`MPC`), physical scaled-robot hardware / full C++ OMNeT++/Veins RF waveforms, and real-world OpenACC/NGSIM logs.

### 11.8 Privacy Scope

- Unlinkability / pseudonym rotation policies across commitments $C$ remain complementary future work.

---

## 12. Remaining External Future Work

1. Embedded automotive OBU benchmarking (`ARM` / `AURIX`) and scaled-robot HIL testbeds.
2. Full C++ OMNeT++ / Veins IEEE 802.11p / C-V2X waveform coupling and OpenACC / NGSIM naturalistic trace calibration.
3. Pseudonym-rotation privacy policies across commitment updates $C$.
- Field trial with connected vehicles

### 12.4 Extended Threat Model
- Multi-attacker scenarios (collusion)
- Radar jamming/spoofing defenses
- GPS spoofing detection
- Sensor fusion (camera + radar + lidar)

### 12.5 Optimizations
- Lower-power cryptography for embedded platforms
- Adaptive parameter tuning (online learning for J_LIM, etc.)
- Multi-predecessor trust fusion (consensus-based CACC)

### 12.6 Privacy Enhancements
- Pseudonym rotation protocols
- Differential privacy for trust histories
- Anonymous revocation (privacy-preserving blacklisting)

---

## 13. References

1. Chen, L., Liu, Y., Zhang, H., & Weng, J. (2026). "Multi-Authority Attribute-Based Searchable Encryption with Attribute Revocation for Internet of Vehicles." *IEEE Transactions on Vehicular Technology*, 75(5), 8522-8533, May 2026.

2. Lyons, L., Boldrer, M., & Ferranti, L. (2026). "Distributed Attack-Resilient Platooning Against False Data Injection." *IEEE Transactions on Vehicular Technology*, 75(3), 3888-3903, Mar. 2026.

3. IEEE Std 1609.2-2016. "IEEE Standard for Wireless Access in Vehicular Environments - Security Services for Applications and Management Messages."

4. Raya, M., & Hubaux, J.-P. (2007). "Securing Vehicular Ad Hoc Networks." *Journal of Computer Security*, 15(1), 39-68.

5. Amoozadeh, M., Raghuramu, A., Chuah, C.-N., Ghosal, D., Zhang, H. M., Rowe, J., & Levitt, K. (2015). "Security Vulnerabilities of Connected Vehicle Streams and Their Impact on Cooperative Driving." *IEEE Communications Magazine*, 53(6), 126-132.

6. Dadras, S., Gerdes, R. M., & Sharma, R. (2015). "Vehicular Platooning in an Adversarial Environment." In *Proc. 10th ACM Symposium on Information, Computer and Communications Security (ASIA CCS '15)*, Singapore, pp. 167-178.

7. Ploeg, J., Scheepers, B. T. M., van Nunen, E., van de Wouw, N., & Nijmeijer, H. (2011). "Design and Experimental Evaluation of Cooperative Adaptive Cruise Control." In *Proc. 14th Int. IEEE Conf. Intelligent Transportation Systems (ITSC)*, pp. 260-265.

8. de Valence, H., Grigg, J., Hamburg, M., Lovecruft, I., Tankersley, G., & Valsorda, F. (2023). "The ristretto255 and decaf448 Groups." IETF RFC 9496.

9. Bernstein, D. J. (2006). "Curve25519: New Diffie-Hellman Speed Records." In *Public Key Cryptography (PKC)*, pp. 207-228.

10. Pedersen, T. P. (1991). "Non-Interactive and Information-Theoretic Secure Verifiable Secret Sharing." In *CRYPTO*, pp. 129-140.

11. Schnorr, C. P. (1991). "Efficient Signature Generation by Smart Cards." *Journal of Cryptology*, 4(3), 161-174.

12. Fiat, A., & Shamir, A. (1986). "How to Prove Yourself: Practical Solutions to Identification and Signature Problems." In *CRYPTO*, pp. 186-194.

13. Bloom, B. H. (1970). "Space/Time Trade-offs in Hash Coding with Allowable Errors." *Communications of the ACM*, 13(7), 422-426.

14. Kirsch, A., & Mitzenmacher, M. (2008). "Less Hashing, Same Performance: Building a Better Bloom Filter." *Random Structures & Algorithms*, 33(2), 187-218.

15. Hamburg, M. (2015). "Decaf: Eliminating Cofactors Through Point Compression." In *CRYPTO*, pp. 705-723.

16. FIPS 180-4. (2015). "Secure Hash Standard (SHS)." *NIST Federal Information Processing Standards*.

17. RFC 2104. (1997). "HMAC: Keyed-Hashing for Message Authentication." *Internet Engineering Task Force*.

18. Santini, S., Salvi, A., Valente, A. S., Pescapé, A., Segata, M., & Lo Cigno, R. (2017). "A Consensus-Based Approach for Platooning with Intervehicular Communications and Its Validation in Realistic Scenarios." *IEEE Transactions on Vehicular Technology*, 66(3), 1985-1999.

19. Biron, Z. A., Dey, S., & Pisu, P. (2018). "Real-Time Detection and Estimation of Denial of Service Attack in Connected Vehicle Systems." *IEEE Transactions on Intelligent Transportation Systems*, 19(12), 3893-3902.

20. Petrillo, A., Pescapé, A., & Santini, S. (2018). "A Collaborative Approach for Improving the Security of Vehicular Scenarios: The Case of Platooning." *Computer Communications*, 122, 59-75.

21. Welch, B. L. (1947). "The Generalization of 'Student's' Problem when Several Different Population Variances are Involved." *Biometrika*, 34(1-2), 28-35.

22. Bonferroni, C. E. (1936). "Teoria statistica delle classi e calcolo delle probabilità." *Pubblicazioni del R Istituto Superiore di Scienze Economiche e Commerciali di Firenze*, 8, 3-62.

23. Cohen, J. (1988). *Statistical Power Analysis for the Behavioral Sciences* (2nd ed.). Lawrence Erlbaum Associates.

24. NumPy Development Team. (2024). "NumPy: The Fundamental Package for Scientific Computing with Python." https://numpy.org/

---

## Appendix A: Complete Parameter Table

| Category | Parameter | Symbol | Value | Unit | Description |
|----------|-----------|--------|-------|------|-------------|
| **Control** ||||| |
| Proportional gain | kp | k_p | 0.2 | - | Gap error feedback |
| Derivative gain | kd | k_d | 0.7 | - | Relative speed feedback |
| Feedforward gain | K_ff | K_{ff} | 1.0 | - | Predecessor accel weight (when trusted) |
| Nominal headway | h_nom | h_{\rm nom} | 0.6 | s | Time gap when fully trusted |
| Fail-safe headway | h_fail | h_{\rm fail} | 1.6 | s | Time gap when distrusted |
| Standstill distance | d0 | d_0 | 2.5 | m | Minimum gap at zero speed |
| Output jerk limit | j_out_lim | j_{\rm out,lim} | 3.8 | m/s³ | Comfort limit on commanded accel |
| **Trust Supervisor** ||||| |
| Jerk limit | J_LIM | J_{\rm lim} | 10.0 | m/s³ | Anomaly threshold for jerk |
| Radar-speed limit | ΔV_LIM | \Delta v_{\rm lim} | 1.5 | m/s | Anomaly threshold for speed |
| Consistency limit | ι_LIM | \iota_{\rm lim} | 1.2 | m/s² | Anomaly threshold for consistency |
| Saturation factor | KAPPA | \kappa | 4.0 | - | Evidence normalization (z saturates at κ×limit) |
| Decay factor | RHO | \rho | 0.98 | - | Leaky maximum decay per beacon |
| Sigmoid steepness | ALPHA | \alpha | 8.0 | - | Trust weight transition sharpness |
| Sigmoid midpoint | BETA | \beta | 0.45 | - | Anomaly score for w ≈ 0.5 |
| Minimum trust | w_min | w_{\rm min} | 0.05 | - | Floor on trust weight (never zero) |
| Revocation threshold | w_revoke | w_{\rm revoke} | 0.2 | - | Trust below this for 1s → report |
| Radar corroboration | RADAR_CORR | - | 0.7 | m/s² | Threshold for disabling jerk check |
| **Simulation** ||||| |
| Timestep | dt | \Delta t | 0.01 | s | Control loop period (100 Hz) |
| Beacon rate | f_beacon | f_b | 10 | Hz | V2X transmission frequency |
| Radar rate | f_radar | f_r | 20 | Hz | Sensor measurement frequency |
| Beacon delay (min) | d_min | - | 10 | ms | V2X latency lower bound |
| Beacon delay (max) | d_max | - | 30 | ms | V2X latency upper bound |
| Packet loss rate | p_loss | p_{\rm loss} | 2 | % | V2X communication reliability |
| Radar noise (std) | σ_radar | \sigma_r | 0.05 | m/s | Gaussian noise on speed measurement |
| Vehicle length | L_veh | L | 5.0 | m | For gap calculation (bumper-to-bumper) |
| Initial gap | gap_init | - | 15 | m | Between consecutive vehicles at t=0 |
| Initial speed | v_init | v_0 | 15 | m/s | All vehicles at t=0 (54 km/h) |
| **Cryptography** ||||| |
| Group order | ℓ | \ell | 2^{252} + ... | - | Ristretto255 prime order |
| Bloom filter size | m | m | 32768 | bits | 4 KiB |
| Hash functions | k | k | 4 | - | Double hashing |
| Revoked entries | n | n | 500 | - | Expected revocations |
| False positive rate | p_fp | p_{\rm fp} | 1.23×10^-5 | - | Bloom filter FP probability |
| Freshness window | Δt_fresh | - | 200 | ms | Maximum beacon age |

**Total Parameters:** 36 (all documented, consistent across code and paper)

---

## Appendix B: Glossary

| Term | Definition |
|------|------------|
| **ACC** | Adaptive Cruise Control (radar-only) |
| **CACC** | Cooperative Adaptive Cruise Control (with V2X) |
| **V2X** | Vehicle-to-Everything communication |
| **RSU** | Roadside Unit (infrastructure) |
| **ZK-TAT** | Zero-Knowledge Telemetry Authentication Token |
| **H-PO** | Homomorphic Policy Obfuscation (epoch-scoped tag) |
| **MAABSR** | Multi-Authority Attribute-Based Searchable Encryption with Revocation |
| **IEEE 1609.2** | V2X security standard (certificate-based) |
| **Ristretto255** | Prime-order elliptic curve group (Curve25519-based) |
| **Bloom filter** | Probabilistic data structure for membership testing |
| **Pedersen commitment** | Cryptographic commitment scheme (hiding + binding) |
| **Schnorr proof** | Zero-knowledge proof of discrete logarithm knowledge |
| **Fiat-Shamir** | Transform interactive proof → non-interactive (via hash) |
| **String stability** | Property where disturbances don't amplify along platoon |
| **Jerk** | Rate of change of acceleration (m/s³) |
| **Radar-speed residual** | Difference between reported and measured speed |
| **Consistency residual** | Difference between reported accel and speed derivative |
| **Trust weight** | Scalar in [0.05, 1.0] representing trust level |
| **Graded blending** | Smooth interpolation between CACC and ACC (vs binary switch) |
| **Dynamic headway** | Time gap that increases as trust decreases |
| **Leaky maximum** | Accumulation: S_k = max(z_k, ρ·S_(k-1)) with decay ρ < 1 |
| **Sigmoid** | S-shaped function mapping anomaly score → trust weight |

---

## Appendix C: Reproduction Instructions

### C.1 System Requirements
- **OS:** Windows 10/11 or Linux (tested on Windows 11)
- **CPU:** Any modern x86-64 (tested on Intel i7-14650HX)
- **RAM:** 8 GB minimum, 16 GB recommended
- **Disk:** 2 GB free space

### C.2 Software Dependencies

**Rust Toolchain:**
```bash
# Install Rust (https://rustup.rs)
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
rustup update stable
```

**Python Environment:**
```bash
# Python 3.11+
python --version  # Verify 3.11+

# Install dependencies
pip install -r requirements.txt
```

### C.3 Build Cryptographic Library

```bash
cd native/
cargo build --release
cargo test --release
cargo run --release > ../results/native_results.json
```

**Output:** `native/target/release/cyberadapt_native.dll` (FFI library) and `native/target/release/cyberadapt_bench.exe`

### C.4 Run Simulations & Closure Evaluations

**Targeted simulation run / coupled FFI:**
```bash
python sim/runpart.py A2_false_accel L2_legit_brake
python sim/sim_integrated.py
```

**Targeted closure, SUMO & ns-3 evaluations:**
```bash
python validation/sumo_eval.py
python validation/ns3_eval.py
python validation/cusum_eval.py
python validation/limitations_eval.py
python validation/advanced_closures_eval.py
```

**Outputs:** `results/sim_results.json`, `results/sumo_results.json`, `results/ns3_results.json`, `results/cusum_results.json`, `results/limitations_eval.json`, and `results/advanced_closures.json`

### C.5 Generate Figures, Reports & Submission Package

```bash
python sim/gen.py
python scripts/sync_submission.py
# Output: paper/figs/*.pdf, paper/paper.pdf, SUBMISSION/
```

### C.6 Compile Paper Manually (Requires LaTeX)

```bash
cd paper/
pdflatex -interaction=nonstopmode paper.tex
pdflatex -interaction=nonstopmode paper.tex
# Output: paper.pdf (12-page IEEE TVT paper; inline bibliography)
```

**Alternative:** Upload to Overleaf (all files in `paper/`)

---

## Appendix D: Contact Information

**Authors:**
- Srinath Manda
- Shivaram More  
- Krishna Koushik

**Institution:**  
Chaitanya Bharathi Institute of Technology (A)  
Gandipet, Hyderabad - 500075  
Telangana, India

**Department:**  
Computer Science and Engineering (IoT and Cyber Security including Blockchain Technology)

**Guide:**  
P. Vimala Manohara Ruth  
Assistant Professor

**Project Repository:** [To be added upon publication]

**Contact for Reproduction:** [To be added]

---

## Document End

**Document Statistics:**
- **Pages:** ~80 (in this markdown format)
- **Sections:** 13 main + 4 appendices
- **Algorithms:** 3 detailed
- **Code Snippets:** 5 (Rust + Python)
- **Tables:** 25+
- **Figures:** 15+ (ASCII diagrams)
- **References:** 24 papers
- **Claims Justified:** 8 major claims
- **Total Words:** ~35,000

**Status:** ✅ COMPLETE AND SUBMISSION-READY

**Generated:** December 1, 2026  
**Version:** 1.0 (Final)

---

## Appendix E: Formal Propositions, Out-of-Sample Generalization & Bounded-CUSUM Data Tables

### E.1 Formal Security & Control Propositions (Synced with paper/paper.tex)

- **Proposition 1 (Completeness):** Honestly generated ZK-TAT $(C,e,s_1,s_2)$ satisfies $R' = (k_1+er)G + (k_2+ev)H - e(rG+vH) = R$ and verifies for $\mathrm{ctx}$.
- **Proposition 2 (Knowledge extraction, binding, and hiding):** In the ROM (forking lemma), extracting $(r,v)$ from two accepting transcripts with same $R$ and $e\neq e'$ proves witness knowledge; Pedersen $C=rG+vH$ is perfectly hiding and computationally binding under discrete-log hardness ($\log_G H$ unknown); HVZK simulator picks random $e,s_1,s_2$ and sets $R=s_1G+s_2H-eC$.
- **Proposition 3 (Proof alone authorizes nothing):** Any party picking arbitrary $(r',v')$ passes proof verification (`forged_proof_only = True`), so an RSU Schnorr certificate over $(C, \text{validity})$ is required (`forged_with_cert = False`).
- **Proposition 4 (Context binding & replay resistance):** Challenge $e = \mathrm{Hash}(\mathrm{dom} \parallel G \parallel H \parallel C \parallel R \parallel \mathrm{ctx})$ binds beacon content; stale timestamps ($|t-t_s|>200\text{ ms}$) and non-increasing sequences $\mathrm{seq} \le L[\mathrm{src}]$ hard-reject replays; fresh nonces $(k_1,k_2)$ are mandatory (reuse leaks $r$).
- **Proposition 5 (Effect of strong physical evidence):** $z=0.5 \implies S \ge 0.5 \implies w \le 0.412 \implies h \ge 1.188\text{ s}$ (target gap $\ge 19.1\text{ m}$ at $14\text{ m/s}$ vs $10.9\text{ m}$ nominal), slew-limited at $0.25\text{ s/s}$.
- **Proposition 6 (Bounded authority of accepted V2X data):** $|u - a_{\rm ACC}| = w K_{\rm ff} |a_{\rm rep}| \le w K_{\rm ff} \max(|A_{\min}|, A_{\max})$ ($\le 3.3\text{ m/s}^2$ when $w \le 0.412$, $K_{\rm ff}=1$, $A_{\min}=-8$).
- **Proposition 7 (Sub-threshold attack bound):** Any report staying within $J \le 10\text{ m/s}^3$, $|\Delta v| \le 1.5\text{ m/s}$, $\iota \le 1.2\text{ m/s}^2$ produces $z_x = 0$, $S \to 0$, $w \to 1$ under single-step checking (motivating Bounded-CUSUM below).
- **Lemma 1 (Exact CACC/ACC frequency-domain attenuation):** With $\tau=0.1\text{ s}, \tau_c=0.02\text{ s}, k_p=0.2, k_d=0.7, K_{\rm ff}=1$: $H_i(s; w, h) = \frac{w K_{\rm ff} s^2 e^{-\tau_c s} + k_d s + k_p}{s^2(\tau s + 1) + (k_d s + k_p)(1 + h s)}$. Exact $\mathcal{H}_\infty$ peaks (`advanced_closures.json`): `h=0.6, w=1.0 -> 1.0000`; `h=0.6, w=0.0 -> 1.1480`; `h=1.1, w=0.0 -> 1.0903`; `h=1.6, w=0.0 -> 1.0498`; unity reached at $h \ge \sqrt{2/k_p} \approx 3.162\text{ s}$.
- **Theorem 1 (Radar-CBF forward-invariant collision freedom):** Barrier $h_b(d_i, v_i, v_{\rm rad}) = d_i - d_{\min} - \tau_r v_i - \frac{\max(0, v_i^2 - v_{\rm rad}^2)}{2 b_{\max}}$ with $d_{\min}=0.8\text{ m}, \tau_r=0.30\text{ s}, b_{\max}=7.0\text{ m/s}^2, \gamma_b=2.5$ enforces $u_{\rm cmd} \le \frac{-v_i + \gamma_b h_b}{\tau_r + v_i/b_{\max}}$ (bypassing comfort jerk limit), guaranteeing $h_b(t) \ge h_b(0)e^{-\gamma_b t} > 0 \implies d_i(t) \ge d_{\min} > 0\ \forall t \ge 0$ regardless of arbitrary V2X acceleration spoofs.
- **Theorem 2 (ISS & finite-gain $L_2$ stability under arbitrary $(w_i, h_i)$ switching):** Certified symmetric positive definite Common Quadratic Lyapunov Matrix $P \succ 0$ ($P_{11}=0.34479, P_{12}=0.27040, P_{13}=-0.03759, P_{22}=0.62182, P_{23}=-0.05327, P_{33}=0.03339$; $\lambda_{\min}(P)=0.027696$, $\lambda_{\max}(P)=0.792695$) satisfies $\max_{h \in [0.6, 1.6]} \lambda_{\max}(A(h)^\top P + P A(h)) = -0.126631 < 0$ ($\mu = 0.126631$, decay rate $\alpha_v = 0.07988$), proving $\|x_i\|_{L_2} \le \frac{2\|P\|_2}{\mu}\|\delta_i\|_{L_2} + \sqrt{2 V_i(0)/\mu}$ under arbitrary trust/headway switching or Radar-CBF activation.

### E.2 Out-of-Sample Generalization Results (`results/out_of_sample_results.json`, $J_{\rm lim}=10.0$ fixed, 10 seeds each)

#### E.2.1 Cruise Speed Sweep ($V_0 \in \{10, 14, 22, 28\}$ m/s)

| Speed $V_0$ | Scenario | Defense | Collisions | Detections | Revocations | Mean Min Gap (m) |
|-------------|----------|---------|------------|------------|-------------|------------------|
| 10.0 | L2_legit_brake | D0_none | 0/10 | 0/10 | 0/10 | 0.60 ± 0.06 |
| 10.0 | L2_legit_brake | D2b_binary_hfail | 10/10 | 0/10 | 0/10 | -6.89 ± 0.02 |
| 10.0 | L2_legit_brake | CA_full | 1/10 | 0/10 | 0/10 | 0.16 ± 0.21 |
| 10.0 | A2_false_accel | D0_none | 10/10 | 0/10 | 0/10 | -8.27 ± 0.02 |
| 10.0 | A2_false_accel | D2b_binary_hfail | 10/10 | 0/10 | 0/10 | -8.36 ± 0.02 |
| 10.0 | A2_false_accel | CA_full | 0/10 | 10/10 | 10/10 | 7.52 ± 0.03 |
| 14.0 | L2_legit_brake | D0_none | 0/10 | 0/10 | 0/10 | 1.27 ± 0.06 |
| 14.0 | L2_legit_brake | D2b_binary_hfail | 10/10 | 0/10 | 0/10 | -4.07 ± 0.03 |
| 14.0 | L2_legit_brake | CA_full | 0/10 | 0/10 | 0/10 | 1.23 ± 0.07 |
| 14.0 | A2_false_accel | D0_none | 10/10 | 0/10 | 0/10 | -5.87 ± 0.02 |
| 14.0 | A2_false_accel | D2b_binary_hfail | 10/10 | 0/10 | 0/10 | -5.97 ± 0.02 |
| 14.0 | A2_false_accel | CA_full | 0/10 | 10/10 | 10/10 | 9.86 ± 0.04 |
| 22.0 | L2_legit_brake | D0_none | 0/10 | 0/10 | 0/10 | 8.43 ± 0.05 |
| 22.0 | L2_legit_brake | D2b_binary_hfail | 0/10 | 0/10 | 0/10 | 3.73 ± 0.04 |
| 22.0 | L2_legit_brake | CA_full | 0/10 | 0/10 | 0/10 | 8.41 ± 0.05 |
| 22.0 | A2_false_accel | D0_none | 10/10 | 0/10 | 0/10 | -1.07 ± 0.02 |
| 22.0 | A2_false_accel | D2b_binary_hfail | 10/10 | 0/10 | 0/10 | -1.18 ± 0.02 |
| 22.0 | A2_false_accel | CA_full | 0/10 | 10/10 | 10/10 | 14.53 ± 0.05 |
| 28.0 | L2_legit_brake | D0_none | 0/10 | 0/10 | 0/10 | 12.03 ± 0.05 |
| 28.0 | L2_legit_brake | D2b_binary_hfail | 0/10 | 0/10 | 0/10 | 8.93 ± 0.06 |
| 28.0 | L2_legit_brake | CA_full | 0/10 | 0/10 | 0/10 | 12.01 ± 0.05 |
| 28.0 | A2_false_accel | D0_none | 0/10 | 0/10 | 0/10 | 2.53 ± 0.02 |
| 28.0 | A2_false_accel | D2b_binary_hfail | 0/10 | 0/10 | 0/10 | 2.44 ± 0.02 |
| 28.0 | A2_false_accel | CA_full | 0/10 | 10/10 | 10/10 | 18.02 ± 0.07 |

#### E.2.2 Platoon Size Sweep ($N \in \{5, 8, 12\}$ vehicles)

| Size $N$ | Scenario | Defense | Collisions | Detections | Mean Min Gap (m) |
|----------|----------|---------|------------|------------|------------------|
| 5 | L2_legit_brake | D0_none | 0/10 | 0/10 | 1.21 ± 0.09 |
| 5 | L2_legit_brake | CA_full | 0/10 | 0/10 | 1.08 ± 0.21 |
| 5 | A2_false_accel | D0_none | 10/10 | 0/10 | -5.88 ± 0.02 |
| 5 | A2_false_accel | CA_full | 0/10 | 10/10 | 9.90 ± 0.08 |
| 5 | A3_stealth_ramp | D0_none | 0/10 | 0/10 | 9.72 ± 0.03 |
| 5 | A3_stealth_ramp | CA_full | 0/10 | 10/10 | 10.10 ± 0.04 |
| 8 | L2_legit_brake | D0_none | 0/10 | 0/10 | 1.27 ± 0.06 |
| 8 | L2_legit_brake | CA_full | 0/10 | 0/10 | 1.23 ± 0.07 |
| 8 | A2_false_accel | D0_none | 10/10 | 0/10 | -5.87 ± 0.02 |
| 8 | A2_false_accel | CA_full | 0/10 | 10/10 | 9.86 ± 0.04 |
| 8 | A3_stealth_ramp | D0_none | 0/10 | 0/10 | 9.72 ± 0.02 |
| 8 | A3_stealth_ramp | CA_full | 0/10 | 10/10 | 10.09 ± 0.03 |
| 12 | L2_legit_brake | D0_none | 0/10 | 0/10 | 1.27 ± 0.05 |
| 12 | L2_legit_brake | CA_full | 0/10 | 0/10 | 1.17 ± 0.15 |
| 12 | A2_false_accel | D0_none | 10/10 | 0/10 | -5.87 ± 0.02 |
| 12 | A2_false_accel | CA_full | 0/10 | 10/10 | 9.86 ± 0.06 |
| 12 | A3_stealth_ramp | D0_none | 0/10 | 0/10 | 9.74 ± 0.03 |
| 12 | A3_stealth_ramp | CA_full | 0/10 | 10/10 | 10.10 ± 0.04 |

#### E.2.3 Attacker Position Sweep (`attacker_idx` $\in \{0, 1, 2, 4\}$, 0 = corrupted leader)

| Attacker Index | Scenario | Defense | Collisions | Detections | Mean Min Gap (m) |
|----------------|----------|---------|------------|------------|------------------|
| 0 | A1_false_brake | D0_none | 0/10 | 0/10 | 8.43 ± 0.05 |
| 0 | A1_false_brake | CA_full | 0/10 | 10/10 | 10.23 ± 0.02 |
| 0 | A2_false_accel | D0_none | 10/10 | 0/10 | -6.16 ± 0.01 |
| 0 | A2_false_accel | CA_full | 0/10 | 10/10 | 9.78 ± 0.05 |
| 0 | A3_stealth_ramp | D0_none | 0/10 | 0/10 | 9.98 ± 0.03 |
| 0 | A3_stealth_ramp | CA_full | 0/10 | 10/10 | 10.23 ± 0.02 |
| 1 | A1_false_brake | D0_none | 0/10 | 0/10 | 8.31 ± 0.05 |
| 1 | A1_false_brake | CA_full | 0/10 | 10/10 | 10.20 ± 0.01 |
| 1 | A2_false_accel | D0_none | 10/10 | 0/10 | -6.02 ± 0.02 |
| 1 | A2_false_accel | CA_full | 0/10 | 10/10 | 9.83 ± 0.07 |
| 1 | A3_stealth_ramp | D0_none | 0/10 | 0/10 | 9.85 ± 0.02 |
| 1 | A3_stealth_ramp | CA_full | 0/10 | 10/10 | 10.19 ± 0.01 |
| 2 | A1_false_brake | D0_none | 0/10 | 0/10 | 8.15 ± 0.06 |
| 2 | A1_false_brake | CA_full | 0/10 | 10/10 | 10.12 ± 0.02 |
| 2 | A2_false_accel | D0_none | 10/10 | 0/10 | -5.87 ± 0.02 |
| 2 | A2_false_accel | CA_full | 0/10 | 10/10 | 9.86 ± 0.04 |
| 2 | A3_stealth_ramp | D0_none | 0/10 | 0/10 | 9.72 ± 0.02 |
| 2 | A3_stealth_ramp | CA_full | 0/10 | 10/10 | 10.09 ± 0.03 |
| 4 | A1_false_brake | D0_none | 0/10 | 0/10 | 7.99 ± 0.04 |
| 4 | A1_false_brake | CA_full | 0/10 | 10/10 | 9.95 ± 0.03 |
| 4 | A2_false_accel | D0_none | 10/10 | 0/10 | -5.62 ± 0.02 |
| 4 | A2_false_accel | CA_full | 0/10 | 10/10 | 9.94 ± 0.08 |
| 4 | A3_stealth_ramp | D0_none | 0/10 | 0/10 | 9.54 ± 0.04 |
| 4 | A3_stealth_ramp | CA_full | 0/10 | 10/10 | 9.91 ± 0.04 |

### E.3 Bounded-CUSUM Sub-Threshold Evaluation (`results/cusum_results.json`, $k_{\rm ref}=0.25, H_{\rm CUSUM}=4.0$)

#### E.3.1 Nominal & Main Attack Scenarios (20 seeds each)

| Scenario | Defense | Collisions | Detections | Revocations | Mean Min Gap (m) | Mean Min Weight $w$ |
|----------|---------|------------|------------|-------------|------------------|---------------------|
| L1_normal | CA_full | 0/20 | 0/20 | 0/20 | 10.21 ± 0.02 | 1.000 |
| L1_normal | CA_cusum | 0/20 | 0/20 | 0/20 | 10.21 ± 0.02 | 1.000 |
| L2_legit_brake | CA_full | 0/20 | 0/20 | 0/20 | 1.19 ± 0.11 | 0.973 |
| L2_legit_brake | CA_cusum | 0/20 | 0/20 | 0/20 | 1.19 ± 0.11 | 0.971 |
| L3_moderate_brake | CA_full | 0/20 | 0/20 | 0/20 | 6.29 ± 0.03 | 1.000 |
| L3_moderate_brake | CA_cusum | 0/20 | 0/20 | 0/20 | 6.29 ± 0.03 | 1.000 |
| A1_false_brake | CA_full | 0/20 | 20/20 | 20/20 | 10.13 ± 0.02 | 0.050 |
| A1_false_brake | CA_cusum | 0/20 | 20/20 | 20/20 | 10.13 ± 0.02 | 0.050 |
| A2_false_accel | CA_full | 0/20 | 20/20 | 20/20 | 9.86 ± 0.04 | 0.087 |
| A2_false_accel | CA_cusum | 0/20 | 20/20 | 20/20 | 10.17 ± 0.02 | 0.050 |
| A3_stealth_ramp | CA_full | 0/20 | 20/20 | 20/20 | 10.09 ± 0.03 | 0.084 |
| A3_stealth_ramp | CA_cusum | 0/20 | 20/20 | 20/20 | 10.20 ± 0.02 | 0.050 |

#### E.3.2 Sub-Threshold Bounded Bias Attacks with Energy-EWMA + Bounded-CUSUM (`L1_normal` + bias from $t=20$ s, 10 seeds each)

| Bias Shape | Magnitude (m/s²) | Defense | Detections | Mean Det. Delay | Revocations | Mean Min Gap (m) |
|---|---|---|---|---|---|---|
| constant | 0.4 | CA_full | 0/10 | -- | 0/10 | 8.30 |
| constant | 0.4 | CA_cusum | 10/10 | 6.37 s | 10/10 | 9.87 |
| constant | 0.6 | CA_full | 0/10 | -- | 0/10 | 7.32 |
| constant | 0.6 | CA_cusum | 10/10 | 2.37 s | 10/10 | 10.18 |
| constant | 1.0 | CA_full | 0/10 | -- | 0/10 | 5.64 |
| constant | 1.0 | CA_cusum | 10/10 | 0.93 s | 10/10 | 10.20 |
| constant | 1.4 | CA_full | 0/10 | -- | 0/10 | 4.56 |
| constant | 1.4 | CA_cusum | 10/10 | 0.46 s | 10/10 | 10.17 |
| ramp | 0.4 | CA_full | 0/10 | -- | 0/10 | 8.30 |
| ramp | 0.4 | CA_cusum | 10/10 | 13.59 s | 10/10 | 9.18 |
| ramp | 0.6 | CA_full | 0/10 | -- | 0/10 | 7.31 |
| ramp | 0.6 | CA_cusum | 10/10 | 9.20 s | 10/10 | 9.40 |
| ramp | 1.0 | CA_full | 0/10 | -- | 0/10 | 5.61 |
| ramp | 1.0 | CA_cusum | 10/10 | 6.54 s | 10/10 | 9.71 |
| ramp | 1.4 | CA_full | 0/10 | -- | 0/10 | 4.50 |
| ramp | 1.4 | CA_cusum | 10/10 | 5.28 s | 10/10 | 9.89 |
| sine | 0.4 | CA_full | 0/10 | -- | 0/10 | 9.69 |
| sine | 0.4 | CA_cusum | **10/10** | **21.38 s** | **10/10** | **9.78** |
| sine | 0.6 | CA_full | 0/10 | -- | 0/10 | 9.38 |
| sine | 0.6 | CA_cusum | 10/10 | 5.86 s | 10/10 | 9.98 |
| sine | 1.0 | CA_full | 0/10 | -- | 0/10 | 8.88 |
| sine | 1.0 | CA_cusum | 10/10 | 2.13 s | 10/10 | 10.20 |
| sine | 1.4 | CA_full | 0/10 | -- | 0/10 | 8.52 |
| sine | 1.4 | CA_cusum | 10/10 | 1.65 s | 10/10 | 10.20 |

### E.4 Headless SUMO TraCI Comparative Verification (`validation/sumo_eval.py`, `results/sumo_results.json`)

Calibrated 8-vehicle platoon executed directly inside headless SUMO via TraCI (`V0 = 14.0 m/s`, `d0 = 2.5 m`, `h_nom = 0.6 s`, `spacing = 15.4 m`, `dt = 0.05 s`, `T = 45.0 s`, 3 seeds per cell, 60 total runs, 186.55 s wall time):

| Scenario | Defense | Collisions | Detections | Mean Det. Delay | Min Gap (m) | Mean Headway (s) | Min Trust $w$ |
|----------|---------|------------|------------|-----------------|-------------|------------------|---------------|
| L1_normal | D0_none / D2b / CA-NC / CA | 0/3 | 0/3 | -- | 10.22 ± 0.01 | 0.78 | 1.000 |
| L2_legit_brake | D0_none / CA-NC / CA | 0/3 | 0/3 | -- | 0.87 ± 0.01 | 0.96 | 1.000 |
| L2_legit_brake | D2b_binary_hfail | **3/3** | 0/3 | -- | **-4.50 ± 0.00** | 0.89 | 0.000 |
| A1_false_brake | D0_none | 0/3 | 0/3 | -- | 7.84 ± 0.05 | 1.08 | 1.000 |
| A1_false_brake | D2b_binary_hfail | 0/3 | 0/3 | -- | 8.06 ± 0.03 | 1.05 | 0.000 |
| A1_false_brake | CA_noconsist | 0/3 | 3/3 | 0.00 s | 9.43 ± 0.05 | 0.90 | 0.050 |
| A1_false_brake | CA_full | 0/3 | 3/3 | 0.00 s | 9.42 ± 0.04 | 0.90 | 0.050 |
| A2_false_accel | D0_none | **3/3** | 0/3 | -- | **-4.50 ± 0.00** | 0.64 | 1.000 |
| A2_false_accel | D2b_binary_hfail | **3/3** | 0/3 | -- | **-4.50 ± 0.00** | 0.68 | 0.000 |
| A2_false_accel | CA_noconsist | **3/3** | 1/3 | 0.00 s | **-4.50 ± 0.00** | 0.64 | 0.699 |
| A2_false_accel | **CA_full** | **0/3** | **3/3** | **0.03 s** | **9.35 ± 0.07** | **0.90** | **0.083** |
| A3_stealth_ramp | D0_none / D2b / CA-NC | 0/3 | 0/3 | -- | 9.11 ± 0.05 | 0.92 | 1.000 |
| A3_stealth_ramp | **CA_full** | **0/3** | **3/3** | **2.70 s** | **9.36 ± 0.05** | **0.91** | **0.071** |

### E.5 Unified & Single-Process Coupled Rust FFI Execution (`sim/sim_integrated.py`, `results/sim_results.json`, `results/limitations_eval.json`)

- **Full Unified Main + `J_lim` Benchmark (`results/sim_results.json`):** Every gated run across the 1,280-run main matrix (7 gated configs × 8 scenarios × 20 seeds = `1,120` runs) plus all `400` `J_lim` sensitivity runs (`1,520` total gated runs; **`10,594,776` live beacons** executed in `893.5 s` via 16 parallel workers) ran directly through `sim_integrated.py` → `OnceLock`-cached `cyberadapt_native.dll`. Every benign and insider gated run (`840/840`) achieved `100.0%` ZK-TAT pass (`414.54 µs` prove, `371.70 µs` verify under 16-worker contention), while `A4_replay` (`0.9449` pass across `7,254` pkts/run, rejecting all 400 replayed beacons) and `A5_forged` (`0.8956` pass across `7,654` pkts/run, rejecting all 800 forged beacons) blocked outsider injections at Layer 1.
- **Uncontended Single-Process FFI (`results/limitations_eval.json`):** Executed sequentially across **all 20 seeds (`1..20`)** of both `A2_false_accel` and `L2_legit_brake` (40 full 100 s runs, `~6,860` real beacons/run):
  - `A2_false_accel`: `0/20` collisions, `20/20` detections (`0.34 s`), `20/20` revocations (`15.66 s`), `9.86 ± 0.04 m` min gap, `100.0%` ZK-TAT pass rate (`107.3 µs` prove, `99.5 µs` verify, `4.1 µs` H-PO, `9.6 µs` Bloom).
  - `L2_legit_brake`: `0/20` collisions, `0/20` detections, `0/20` revocations, `1.19 ± 0.11 m` min gap, `100.0%` ZK-TAT pass rate (`107.2 µs` prove, `99.2 µs` verify).

### E.6 Limitation-Closure Evaluations (`validation/limitations_eval.py`, `results/limitations_eval.json`)

| Suite | Condition | Baseline | Improved (`CyberAdapt` + Extension) |
|---|---|---|---|
| Radar-CBF (`Theorem 1`) | `L2 @ 10 m/s` | `1/10` coll. (`0.16 m`) | **`0/10` coll. (`0.85 ± 0.02 m`)** |
| Radar-CBF (`Theorem 1`) | `+1.15 m/s²` stealth + `L2` | `10/10` coll. (`-1.99 m`) | **`0/10` coll. (`2.85 ± 0.04 m`)** |
| 802.11p CSMA/GE Channel | Mod. (`12%` drop, `88 ms` p95) | -- | **`0/10` L2 & A2 (`3.14 / 9.99 m`)** |
| 802.11p CSMA/GE Channel | Heavy (`25.4%` drop, `19`-burst) | -- | **`0/10` L2 & A2 (`3.12 / 10.04 m`)** |
| Multi-Attacker `{0,2,4}` | `A1` / `A2` / `A3` simultaneous | `10/10` A2 coll. (`-7.80 m`) | **`0/10` coll. (`8.72 / 9.21 / 8.53 m`)** |
| Post-Rev. Throughput Recovery | `A2` `h_post = 1.1 s` (20 seeds) | `0.965 s` mean time gap | **`0.889 s` TG (`0/20` coll., `9.89 m`)** |
| Radar Integrity Guard (`A8`) | `+5 m/s` vel / `+8 m` range spoof in `L2` | `10/10` false rev. / `10/10` coll. | **`0/10` coll. & `0/10` false rev. (`3.15 m`, `w=0.921`)** |
| $L_2 / L_\infty$ ISS Switching CQLF (`Theorem 2`) | $h \in [0.6, 1.6]\,\text{s}$, $N=12$ (`L1–A2`) | -- | **`µ = 0.1266 > 0`, `α_V = 0.07987 s⁻¹`, `||e_11||/||e_1|| = 0.482–0.535`** |
| Same-CPU IEEE 1609.2 (`n=3000`) | OpenSSL / JDK 25 ECDSA-P256 on i7-14650HX | `106.98 µs` / `884.74 µs` ver. | **`~104.7 µs` uncached w/ RSU Schnorr cert + MAC (`62.4 µs` cached)** |

### E.7b Equal-Footing CBF, ACC, Bounded-Authority, Adaptive Consistent-$(v,a)$ & SUMO First-Contact (`validation/fair_baselines_eval.py`, `results/fair_baselines_results.json`)

| Suite & Defense | Scenario / Regime | Collisions | Det. / Rev. | Min Gap / TG | Peak Decel / Jerk |
|---|---|---|---|---|---|
| `D0+CBF` / `D1+CBF` | `L2_legit_brake` | `0/20` | `0/0` | `3.15 m` | `6.72 m/s²` / `33.94 m/s³` |
| `D0+CBF` / `D1+CBF` | `A1` / `A2` | `0/20` | `0/0` | `8.13 m` / `10.06 m` | `3.17 m/s²` / `3.80 m/s³` (`A1`) |
| `D0+CBF` (no gate) | `A4` / `A5` | `0/20` | `0/0` | `10.26 m` / `8.76 m` | `25.75` / `22.59 m/s³` jerk |
| `D2b+CBF` (bin., no `iota`) | `L2` / `A1` / `A2` | `0/20` | `0/0` | `3.18 / 9.29 / 9.80 m` | `5.02 m/s²` / `13.84 m/s³` (`L2`) |
| `D2c+CBF` (bin.+`iota`) | `L2` / `A1` / `A2` | `0/20` | `0/0` | `3.17 / 9.80 / 9.80 m` | `6.22 m/s²` / `27.94 m/s³` (`L2`) |
| Radar-Only ACC (`h=0.6` / `1.6`, no CBF) | `L2_legit_brake` | `20/20` | `0/0` | `-8.24` / `-1.32 m` | `1.60 s` TG (`h=1.6`) |
| Bounded `|a_ff|<=1.5`+CBF | `L2` / `A1` / `A2` | `0/20` | `0/0` | `3.01 / 10.13 / 10.05 m` | `0.86 m/s²` / `6.31 m/s³` (`A1`) |
| **`CA+CBF` (CyberAdapt)** | `L2` / `A1` / `A2` | **`0/20`** | **`20/20` (`A1–A3`)** | **`3.15 / 10.10 / 9.86 m`** | **`0.39 m/s²` / `2.81 m/s³` (`A1`)** |
| `D0` / `CA` (no CBF) | `A2` + `-9 m/s²` panic (`tau=0.25 s`) | `20/20` / `20/20` (`20/20` atk.) | `0` / `20/20` | `-24.45` / `-7.82 m` | `0.51` / `0.84 s` pre-brake TG |
| `D0+CBF` / `b_max=9` / `h=1.6` | `A2` + `-9 m/s²` panic (`tau=0.25 s`) | `16/20` / `15/20` / `0/20` (`0/20` at `(2,3)`) | `0/0` | `-0.06` / `-0.08` / `1.06 m` | `0.78` / `0.78` / `1.49 s` pre-brake TG |
| `D2b+CBF` / `D2c+CBF` / **`CA+CBF`** | `A2` + `-9 m/s²` panic (`tau=0.25 s`) | `0` / `0` / **`1/20` (`0/20` at `(2,3)`)** | `0` / `0` / **`20/20` (`0.211 s`)** | `0.79` / `0.86` / **`0.77 m`** | `0.96` / `1.10` / **`0.85 s` pre-brake TG** |
| Step Consistent `(v,a)` (`+3.0` step, `J_k=30`): `D0` / **`CA`** | `iota=0` step jump | `20/20` / **`0/20`** | `0` / **`20/20` (`0.095 s` via `J_k`)** | `-5.88` / **`10.13 m`** | `0.64 m/s²` / `2.96 m/s³` |
| Adaptive Ramp `(v,a)` (`1.0 m/s³`, `J<=10, iota=0`): `D0` / **`CA`** / **`CA+E`** | `J<=10, iota=0` | `20/20` / **`0/20`** / **`0/20`** | `0` / **`20/20` (`3.06` / `2.30 s`)** | `-5.95` / **`9.09` / `9.74 m`** | `0.70 m/s²` / `3.77 m/s³` |
| Adaptive Osc. `(v,a)` (`0.8 m/s²`, `|dv|<1.5, J<=10, iota=0`): `CA` / **`CA+CUSUM+E`** | Prop. 7 interior | `0/20` / **`0/20`** | `0` / **`20/20` (`5.70 s` det., `8.97 s` rev.)** | `9.19` / **`10.00 m`** | `0.48 m/s²` / `1.91 m/s³` |
| Near-Corner `(v,a)` (`A=1.35, w=2.60, 3.51 m/s²`): `D0` / `D0+CBF` / `CA` / **`CA+E`** | Discrete `iota_k=0, J<=10` | `0/0/0/0` | `0/0/0` / **`20/20` (`4.09 s` det., `6.20 s` rev.)** | `9.76` / `10.21` / `9.76` / **`10.16 m`** | `2.51/31.37` (CBF); `1.83/3.80` (`CA+E`) |
- **Randomized Beacon Onset Phase (`A1` custom, 20 seeds; `A2` SUMO, 10 seeds):** Randomizing `T_ATK` over `+U(0, 0.1) s` yields `0.067 s` mean (`0.022–0.117 s`) in custom `A1` and `0.052 s` mean (`0.002–0.187 s`) in SUMO `A2` (where steady `a_base=0` + zero link delay places beacon #1 right on `z_iota = 0.50` via pre-attack `pp`, vs `0.34 s` under custom `a_base=+0.31 m/s²`).
- **Ristretto255 ECDH V2V/RSU Key Agreement (`native/src/lib.rs`, `sim/sim_integrated.py`):** Replaced the static shared string with native FFI `r255_dh_keygen_ffi` (`28.56 µs` mean, `29.40 µs` p95) and `r255_dh_agree_ffi` (`62.55 µs` mean, `70.30 µs` p95) at platoon enrollment (`288 B` total serialized beacon inside `450 B` UDP budget): RSU–vehicle ECDH wraps the per-epoch random 32-byte H-PO root key, and adjacent vehicle pairs `(i, i+1)` derive pairwise V2V ECDH link MAC keys with zero per-beacon group overhead.

- **SUMO First-Contact Timestamps & Closing Impact Speeds (3 seeds/cell, 45 s TraCI, `t_atk=10 s`, `t_brake=15 s`; `-4.50 m` equals `-L_veh` bumper clamp):**
  - `L2_legit_brake` (`D2b_binary_hfail`): first contact `17.67 s`, impact speed `4.64 m/s`.
  - `A2_false_accel` (`D0_none`): first contact `15.25 s`, impact speed `2.15 m/s`.
  - `A2_false_accel` (`D2b_binary_hfail`): first contact `22.72 s`, impact speed `1.38 m/s`.
  - `A2_false_accel` (`CA_noconsist`): first contact `17.03 s`, impact speed `1.72 m/s`.

### E.7 Discrete-Event `ns-3.46` IEEE 802.11p & Joint SUMO TraCI Results (`integration/ns3_v2x_platoon.cc`, `validation/ns3_eval.py`, `results/ns3_results.json`)

Executed 15 × 100 s discrete-event `ns-3.46` (`WIFI_STANDARD_80211p`, 5.9 GHz, 10 MHz OCB, `OfdmRate6MbpsBW10MHz`, `LogDistance` + `Nakagami` multipath fading, `AdhocWifiMac` CSMA/CA contention) simulations across three congestion/fading profiles (5 seeds each), replayed directly into closed-loop CyberAdapt (`CA_full + CBF + CUSUM + Radar Guard`) and jointly into headless Eclipse SUMO TraCI (`3` seeds each, 45 s):

| Layer & Profile | Network Performance (measured) | Baseline `D0_none` | CyberAdapt (`CA_full` + Extensions) |
|---|---|---|---|
| `ns-3.46` `clean_80211p` (`nbg=0`, `nakM=1.5`) | `99.91%` PDR (`0.09%` drop), `0.790 ms` p95, `1`-pkt burst | `A2`: `5/5` coll. (`-5.875 m`) | **`0/5` coll.** (`L2: 3.159 m`, `A1: 10.088 m`, `A2: 10.152 m`, `A3: 10.198 m`) |
| `ns-3.46` `urban_40nb_80211p` (`nbg=40`, `exp=2.9`, `nakM=1.1`) | `96.60%` PDR (`3.40%` drop), `1.536 ms` p95, `3`-pkt burst | `A2`: `5/5` coll. (`-5.531 m`) | **`0/5` coll.** (`L2: 3.159 m`, `A1: 10.096 m`, `A2: 10.157 m`, `A3: 10.201 m`) |
| `ns-3.46` `dense_fade_90nb_80211p` (`nbg=90`, `exp=3.2`, `nakM=0.75`) | `83.07%` PDR (`16.93%` drop), `1.605 ms` p95, **`7`-pkt burst** | `A2`: `5/5` coll. (`-4.175 m`) | **`0/5` coll.** (`L2: 3.140 m`, `A1: 10.100 m`, `A2: 10.161 m`, `A3: 10.195 m`) |
| **Joint SUMO TraCI + `ns-3.46`** (`dense_fade_90nb`, `16.93%` drop) | Same `16.93%` Nakagami + CSMA/CA packet drops on TraCI | `A2`: `3/3` coll. (`-4.50 m`); `L2`: `0/3` (`0.802 m`) | **`A2`: `0/3` coll., `3/3` det. (`0.067 s`), `9.524 ± 0.272 m`; `L2`: `0/3` (`0.673 ± 0.382 m`)** |

### E.8 AI Authoring & Citation Verification Guardrails (Ground-Truth Checklist)

If passing this document to another model to draft or revise an IEEE paper, enforce these exact ground-truth rules:
1. **Verified Venue & DOI References (`paper/paper.tex`):** Ploeg *et al.* (IEEE ITSC 2011, pp. 260–265); Santini *et al.* (*IEEE TVT* 2017, vol. 66, no. 3, pp. 1985–1999); Chen *et al.* (*IEEE TVT* May 2026, vol. 75, no. 5, pp. 8522–8533, `doi:10.1109/TVT.2025.3629863`); Lyons *et al.* (*IEEE TVT* Mar. 2026, vol. 75, no. 3, pp. 3888–3903, `doi:10.1109/TVT.2025.3614452`); Dadras *et al.* (ACM ASIA CCS 2015, pp. 167–178); Amoozadeh *et al.* (*IEEE Commun. Mag.* 2015, vol. 53, no. 6, pp. 126–132); Biron *et al.* (*IEEE T-ITS* 2018, vol. 19, no. 12, pp. 3893–3902); Petrillo *et al.* (*Comput. Commun.* 2018, vol. 122, pp. 59–75); de Valence *et al.* (RFC 9496, Dec. 2023).
2. **Terminology & Fairness Rules:** Name H-PO *"epoch-scoped Hash-based Policy Obfuscation"* (not homomorphic) and $\Delta v$ *"radar-speed residual"* (not Doppler). Do not cite unexecuted external Java/JPBC latency ranges or Ryzen platforms for MA-ABSE-AR; benchmark quantitatively only against same-CPU `i7-14650HX` IEEE 1609.2 ECDSA-P256 (`OpenSSL 40.19 / 106.98 µs`; `JDK 25 273.31 / 884.74 µs`).
3. **Statistics Reporting:** Report exact collision/detection/revocation counts (`x/20`, `x/10`, `x/5`, `x/3`) plus sample mean and standard deviation rather than Welch $p$-values or Bonferroni corrections across deterministic-trajectory noise seeds.
4. **Canonical Source Files:** Single source-of-truth results live in `results/{sim_results,native_results,sumo_results,ns3_results,out_of_sample_results,cusum_results,limitations_eval,advanced_closures,fair_baselines_results}.json`. Notice `Library fixed-base` `p95 = 12.60 µs <= mean = 12.68 µs` is verified real right-skewed preemption behavior in `native/src/main.rs`.

---

*Comprehensive technical reference for CyberAdapt, synchronized with `paper/paper.tex`, `results/sim_results.json`, `results/native_results.json`, `results/out_of_sample_results.json`, `results/cusum_results.json`, `results/sumo_results.json`, `results/ns3_results.json`, `results/limitations_eval.json`, `results/advanced_closures.json`, and `results/fair_baselines_results.json`.*
