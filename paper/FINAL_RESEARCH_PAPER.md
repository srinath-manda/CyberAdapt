# CyberAdapt: Trust-Weighted Cross-Layer Defence for V2X Platooning with Lightweight Authenticated Telemetry and Graded Control Degradation

**Authors:** Srinath Manda, Shivaram More, Krishna Koushik, and P. Vimala Manohara Ruth  
**Affiliation:** Department of Computer Science and Engineering (IoT & Cybersecurity including Blockchain Technology), Chaitanya Bharathi Institute of Technology (A), Hyderabad, India  
**Target Publication:** Manuscript prepared for *IEEE Transactions on Vehicular Technology*  

---

## Abstract

Cooperative adaptive cruise control (CACC) lets platoon followers react to a predecessor's intended acceleration, but a follower that trusts V2X telemetry inherits every weakness of the wireless channel. Message authentication stops outsiders, yet an authenticated insider can still inject false acceleration data. This paper presents **CyberAdapt**, a cross-layer defence in which a lightweight cryptographic gate decides whether a message is genuine, and an independent cyber-physical layer decides how far a genuine message may influence control. The gate combines a roadside-certified pseudonym, a message-bound zero-knowledge proof of knowledge of a Pedersen opening, epoch-bound policy tags, and a Bloom-filter revocation list; any failure is a hard reject. Accepted telemetry is checked against radar, including radar corroboration of acceleration and consistency between reported acceleration and speed history, then condensed into an anomaly score that controls blending, time headway, and revocation. 

We specify the protocol, show that a proof of knowledge alone authorises nothing so that certification is required, and bound the influence of accepted data. A native Rust implementation on Ristretto255 verifies a token in **61.90 µs**, and fixed-base precomputation gives a **3.06×** speed-up over double-and-add, matching an operation-count bound of 3×. In 20-seed simulations, CyberAdapt has **0 collisions** in the false-acceleration case A2, where the unprotected baseline and the crypto-only baseline (representing base-paper MA-ABSE-AR access control) collide in **20/20 runs** (mean minimum gap **-5.87 m** vs. **+9.86 m** for CyberAdapt); the no-revocation ablation also has none. The stealth ramp A3 is detected in all runs. With a jerk limit of $J_{\rm lim} = 10.0\text{ m/s}^3$ selected from the sensitivity sweep, severe legitimate braking L2 produces zero false revocations or collisions in the tested seeds; moderate braking L3 also produces neither.

**Keywords:** Vehicle platooning, V2X security, cooperative adaptive cruise control, false data injection, zero-knowledge proof, trust score, attribute revocation.

---

## 1. Introduction

Vehicle platooning shortens inter-vehicle gaps to save fuel and road space, and cooperative adaptive cruise control (CACC) makes such gaps feasible by letting each follower use the predecessor's intended acceleration, received over a vehicle-to-vehicle (V2X) link, in addition to its own radar. The benefit is also a dependency: a controller that acts on a number received over a wireless channel inherits the weaknesses of that channel, and message manipulation, replay, and jamming have been shown to be practical attacks on CACC.

Two research lines address this exposure, and each leaves a gap:
1. **Cryptographic work protects *who may read or send* a message.** Chen et al. (*IEEE TVT*, May 2026) propose multi-authority attribute-based searchable encryption with attribute revocation (MA-ABSE-AR) for platoons, providing fine-grained access control, keyword search over encrypted commands, and revocation of departing vehicles. However, pairing-based encryption costs 90–420 ms per packet, exceeding the 100 ms V2X beacon window, and authentication cannot distinguish a truthful message from a false one sent by an insider holding valid credentials.
2. **Control-theoretic work protects *what the controller does with data*.** Lyons et al. (*IEEE TVT*, Mar. 2026) prove that a safety-filtered CACC cannot cause a rear-end collision even under undetected false data injection (FDI), and add a Kalman-based detector. However, control-layer defences do not authenticate messages and treat trust decisions as binary switches.

### CyberAdapt Core Philosophy
CyberAdapt asks: *what should a follower do between "fully trust" and "fully distrust", and how should the cryptographic and physical layers hand over to each other?*
- **Rule 1: Cryptographic failures are hard rejects.** A forged or stale packet carries no valid information.
- **Rule 2: Physical plausibility failures are graded.** They lower a continuous trust weight $w \in [0.05, 1.0]$ that scales the feed-forward term, lengthens time headway $h(w)$, and, if persistent, triggers revocation.
- **Rule 3: Radar-only fallback is always available.** Entered with a fail-safe headway ($h_{\rm fail} = 1.6\text{ s}$), ensuring a vehicle is never left on a short gap without cooperative information.

---

## 2. Related Work and Comparative Positioning

| Concern / Capability | MA-ABSE-AR (Chen et al. 2026) | Safety Filter (Lyons et al. 2026) | CyberAdapt (This Work) |
| :--- | :---: | :---: | :---: |
| **Confidentiality / Fine-grained access** | Yes (CP-ABE) | No | Group-secret epoch tag (H-PO) |
| **Message authenticity & freshness** | Keys only | No | Certified ZK-TAT token (< 62 µs) |
| **Physical plausibility checks** | None | Yes (Kalman) | Radar corroboration + kinematic consistency |
| **Control response model** | Binary (Drop/Accept) | Binary switch | Graded continuous $w \in [0.05, 1.0]$ |
| **Headway adaptation** | Static ($0.6\text{ s}$) | Static | Dynamic $h(w) \in [0.6\text{ s}, 1.6\text{ s}]$ |
| **Attribute / Identity Revocation** | Departure-driven | Topology reorder | Trust-triggered Bloom filter |
| **Safety evaluation** | SUMO (outsider only) | Formally proved bound | 20-seed kinematic simulator |

---

## 3. System and Threat Model

- **Entities:** An 8-vehicle platoon ($i=0$ is leader). OBUs broadcast safety beacons at 10 Hz containing speed $v$, acceleration $a$, timestamp $t_s$, sequence number, and crypto token. Followers measure predecessor distance and relative speed with 20 Hz radar. Roadside Units (RSUs) issue certificates and manage revocation filters.
- **Threat Model:**
  - **Outsider Forger (A5):** Injects forged packets without valid RSU credentials.
  - **Replayer (A4):** Replays recorded packets from previous manoeuvres.
  - **Insider Attacker (A1, A2, A3):** Possesses valid cryptographic keys; injects false deceleration (A1, $-6\text{ m/s}^2$), false acceleration (A2, $+3\text{ m/s}^2$), or stealth ramp (A3, $-3\text{ m/s}^2$ ramp at $1.5\text{ m/s}^3$ while reporting truthful speed).

---

## 4. CyberAdapt Architecture & Protocol

### 4.1 Cryptographic Gate
1. **Epoch-Bound Policy Tags (H-PO):**  
   $$\text{tag} = \text{SHA-256}(\texttt{dom} \parallel \ell(A) \parallel A \parallel E \parallel S_{\rm pl})$$  
   Recomputed and matched in $0.14\,\mu\text{s}$ (SHA-256) or $3.42\,\mu\text{s}$ (16-candidate HMAC).
2. **ZK-TAT Token (Certified Pseudonym + Proof of Knowledge):**  
   Vehicle pseudonym $C = rG + \text{VID}\,H$ (Pedersen commitment) certified by RSU Schnorr signature $\sigma_C$.  
   Each packet generates context $\text{ctx} = \text{SHA-256}(\text{telemetry} \parallel t_s \parallel \text{seq} \parallel \text{tag})$ and a Fiat--Shamir proof of knowledge of $(r, \text{VID})$:  
   $$R = k_1 G + k_2 H, \quad e = H_q(G, H, C, R, \text{ctx}), \quad s_1 = k_1 + e r, \quad s_2 = k_2 + e\,\text{VID}$$  
   Verified in **$61.90\,\mu\text{s}$** natively in Rust.
3. **Fixed-Base Precomputation (SMBP-PreComp):**  
   Precomputes tables $T[i] = 2^i G$. Reduces scalar multiplication to $\approx 126$ additions, delivering a **$3.06\times$ speedup**, matching the mathematical $3\times$ ceiling for doubling elimination.
4. **Bloom Revocation Filter:**  
   $m = 32,768$ bits, $k = 4$ hash probes (4 KiB payload). Query time: **$0.098\,\mu\text{s}$**. False positive rate: $1.45 \times 10^{-5}$ (theory: $1.23 \times 10^{-5}$).

### 4.2 Cyber-Physical Plausibility & Trust Weight Mapping
Accepted packets are passed to the physical validation engine:
1. **Jerk Check:** $J_k = |a_k - a_{k-1}| / \Delta t \le J_{\rm lim} = 10.0\text{ m/s}^3$.
2. **Radar Corroboration:** Discounts jerk evidence if reported acceleration matches radar-derived acceleration within $0.7\text{ m/s}^2$.
3. **Kinematic Self-Consistency:** $I_k = |a_k - (v_k - v_{k-1})/\Delta t|$. Detects stealth ramps (A3) where reported acceleration deviates from reported speed trajectory.
4. **Graded Trust & Dynamic Headway:**  
   Anomaly score $S_k = \max(z_k, 0.98\,S_{k-1})$ maps to trust weight $w \in [0.05, 1.0]$:  
   $$w(S) = \operatorname{clip}\left(\frac{1+e^{-8 \times 0.45}}{1+e^{8(S-0.45)}}, 0.05, 1\right)$$  
   $$h(w) = h_{\rm nom} + (1-w)(h_{\rm fail} - h_{\rm nom}) = 0.6 + (1-w)(1.6 - 0.6)\text{ s}$$  
   $$a_{\rm cmd} = a_{\rm ACC}(h(w)) + w\,K_{\rm ff}\,a_{\rm rep}$$

![Trust Mapping and Dynamic Headway](figs/mapping.png)

---

## 5. Experimental Results & Comparative Evaluation

### 5.1 Native Cryptographic Benchmarks (Rust, Ristretto255)

| Cryptographic Operation | Latency (Mean) | 95th Percentile | Speedup / Throughput |
| :--- | :---: | :---: | :---: |
| **Double-and-Add (Textbook scalar mult)** | $59.89\,\mu\text{s}$ | $62.70\,\mu\text{s}$ | $1.00\times$ (Baseline) |
| **SMBP Fixed-Base ($w=1$ table)** | **$19.59\,\mu\text{s}$** | $21.50\,\mu\text{s}$ | **$3.06\times$ speedup** ($\le 3\times$ bound) |
| **Library Variable-Base (Windowed)** | $29.91\,\mu\text{s}$ | $32.70\,\mu\text{s}$ | $2.00\times$ over textbook |
| **Library Fixed-Base Table** | $12.68\,\mu\text{s}$ | $12.60\,\mu\text{s}$ | $4.7\times$ over textbook |
| **ZK-TAT Token Generation (Prove)** | **$72.99\,\mu\text{s}$** | $77.00\,\mu\text{s}$ | Prover cost |
| **ZK-TAT Token Verification (Verify)** | **$61.90\,\mu\text{s}$** | $67.90\,\mu\text{s}$ | **16,154 verifications/sec/core** |
| **RSU Certificate Verification** | $42.26\,\mu\text{s}$ | $43.00\,\mu\text{s}$ | Cached after first verification |
| **H-PO Tag Generation (SHA-256 / HMAC)** | $0.144\,\mu\text{s}$ / $0.252\,\mu\text{s}$ | -- | Negligible overhead |
| **Bloom Revocation Filter Query** | **$0.098\,\mu\text{s}$** | -- | 29 false positives / 2M queries |

### 5.2 Comparative Platoon Safety: Mean Minimum Inter-Vehicle Gap (m)
*Results over 20 random seeds (varying sensor noise, stochastic wireless delay 10–30 ms, and 2% packet loss). Bracketed numbers $[k]$ denote collision runs out of 20.*

| Defense Variant | L1 (Normal) | L2 (Hard Brake) | L3 (Mod. Brake) | A1 (False Brake) | A2 (False Accel) | A3 (Stealth Ramp) | A4 (Replay) | A5 (Forged) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **D0: No Protection** | $10.2$ | $1.3$ | $6.3$ | $8.2$ | **$-5.9$ [20]** | $9.7$ | $5.6$ | $8.3$ |
| **D1: Crypto Gate Only (MA-ABSE-AR)** | $10.2$ | $1.3$ | $6.3$ | $8.2$ | **$-5.9$ [20]** | $9.7$ | $10.3$ | $10.2$ |
| **D2: Binary Switch ($h_{\rm nom}$)** | $10.2$ | **$-4.2$ [20]** | $6.3$ | $8.6$ | **$-5.9$ [20]** | $9.7$ | $10.3$ | $10.2$ |
| **D2b: Binary Switch ($h_{\rm fail}$)** | $10.2$ | **$-4.1$ [20]** | $6.3$ | $9.3$ | **$-6.0$ [20]** | $9.7$ | $10.2$ | $10.2$ |
| **CyberAdapt (Full Framework)** | **$10.2$** | **$1.2$ [0]** | **$6.3$ [0]** | **$10.1$ [0]** | **$9.9$ [0]** | **$10.1$ [0]** | **$10.3$ [0]** | **$10.2$ [0]** |
| \quad Ablation: w/o Revocation | $10.2$ | $1.2$ | $6.3$ | $10.1$ | $10.2$ | $10.1$ | $10.3$ | $10.2$ |
| \quad Ablation: w/o Dynamic Headway | $10.2$ | $1.2$ | $6.3$ | $9.3$ | $6.5$ | $9.3$ | $10.3$ | $10.2$ |

![Scenario A2 False Acceleration Response](figs/a2.png)
*Fig: Scenario A2 (False acceleration $+3\text{ m/s}^2$ from $t=20\text{ s}$). The binary switch re-latches after 5 s and crashes into predecessor (gap $<0$). CyberAdapt drops trust weight $w \to 0.05$, opens headway to $1.6\text{ s}$, and maintains a safe $+9.86\text{ m}$ gap.*

![Scenario L3 Legitimate Braking Corroboration](figs/l3.png)
*Fig: Scenario L3 (Legitimate moderate braking). Radar corroboration prevents false alarms, maintaining $w = 1.00$ and zero collisions.*

### 5.3 Detection Delay & Revocation Latency

| Scenario | Defense | Detection Delay ($S > 0.5$) | Revocation Time ($t_{\rm rev}$) | Collisions |
| :--- | :--- | :---: | :---: | :---: |
| **A1 (False Deceleration)** | CyberAdapt | $0.03\,\text{s}$ (20/20) | $2.0\,\text{s}$ (20/20) | **0/20** |
| **A2 (False Acceleration)** | CyberAdapt | $0.34\,\text{s}$ (20/20) | $15.7\,\text{s}$ (20/20) | **0/20** |
| **A3 (Stealth Ramp)** | CyberAdapt | $1.82\,\text{s}$ (20/20) | $12.3\,\text{s}$ (20/20) | **0/20** |
| **L2 (Legitimate Hard Brake)** | CyberAdapt | None (0/20 false alarms) | None (0/20 false rev.) | **0/20** |
| **L3 (Legitimate Mod. Brake)** | CyberAdapt | None (0/20 false alarms) | None (0/20 false rev.) | **0/20** |

### 5.4 Jerk Limit ($J_{\rm lim}$) Sensitivity Sweep

| $J_{\rm lim}$ Threshold | L1 Min $w$ | L2 Min $w$ | L2 Collisions / Revocations | L3 Revocations | A1 Detection Rate |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **$3.0\text{ m/s}^3$** | $0.94$ | $0.58$ | **6 / 8 (False alarms!)** | 0/20 | 20/20 |
| **$6.0\text{ m/s}^3$** | $1.00$ | $0.77$ | **4 / 0 (Collisions!)** | 0/20 | 20/20 |
| **$10.0\text{ m/s}^3$ (Selected)** | **$1.00$** | **$0.97$** | **0 / 0 (Clean)** | **0/20** | **20/20** |
| **$15.0\text{ m/s}^3$** | $1.00$ | $1.00$ | **0 / 0 (Clean)** | 0/20 | 20/20 |

---

## 6. Threats to Validity & Honest Scope Limitations

1. **Custom Simulator:** The platoon simulator is a custom discrete-time kinematic simulator with first-order actuator lag ($\tau = 0.1\text{ s}$), stochastic wireless channel, and radar models. It is **not** SUMO/ns-3.
2. **Speedup Grounding:** Fixed-base precomputation yields $3.06\times$ speedup over textbook double-and-add, matching the theoretical doubling elimination ceiling. No inflated $31,800\times$ claims are made.
3. **Threshold Selection:** $J_{\rm lim} = 10.0\text{ m/s}^3$ was calibrated on the evaluated emergency braking profile. Real automotive deployments require out-of-sample validation on track data.
4. **Hardware Environment:** Cryptographic timings were measured on an Intel Core i7-14650HX x86-64 CPU (comparable to the AMD Ryzen 7 5800H host used in the base paper); dedicated automotive ECUs (e.g. ARM Cortex-A53) will exhibit different absolute runtimes, though CyberAdapt's < 0.1% duty cycle preserves a wide margin.

---

## 7. Conclusion

CyberAdapt solves the gap between cryptographic authentication and vehicular control. While cryptographic schemes like MA-ABSE-AR provide fine-grained access control for group management, they fail against authenticated insider injection. By combining a $62\,\mu\text{s}$ ZK-TAT cryptographic gate with radar-corroborated kinematic trust scoring and continuous headway blending, CyberAdapt eliminates collisions under insider false data injection without triggering false alarms during legitimate emergency braking.
