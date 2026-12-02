# CyberAdapt Validation Report

**Generated**: 2026-12-02

## Executive Summary

This report validates the CyberAdapt security framework through 1280 simulation runs across 64 scenario configurations.

## Key Findings

### 1. False Acceleration Attack (A2) - No Defense
- **Collisions**: 20/20 (100%)
- **Min Gap**: -5.87m (all runs resulted in collision)
- **Conclusion**: Without defense, false acceleration is catastrophic

### 2. False Acceleration Attack (A2) - With CyberAdapt
- **Collisions**: 0/20 (0%)
- **Detection Rate**: 100%
- **Detection Time**: 0.34s ± 0.45s
- **Min Gap**: 9.86m ± 0.04m
- **Conclusion**: CyberAdapt prevents all collisions

### 3. False Brake Attack (A1) Comparison
- **D0 (no defense)**: 0 collisions
- **CA (CyberAdapt)**: 0 collisions
- **Conclusion**: Both safe (platoon naturally handles braking)

### 4. Normal Operation (L1) - Overhead Analysis
- **D0 Min Gap**: 10.21m ± 0.02m
- **CA Min Gap**: 10.21m ± 0.02m
- **Overhead**: 0.000m difference (negligible)
- **Conclusion**: CyberAdapt has minimal performance impact


## Scenario Comparison Table

| Scenario | Defense | Collisions | Detection Rate | Min Gap (m) | Peak Decel (m/s²) |
|----------|---------|------------|----------------|-------------|-------------------|
| L1_normal | D0_none | 0/20 | 0.0% | 10.21 ± 0.02 | 0.379 ± 0.017 |
| L1_normal | D1_crypto | 0/20 | 0.0% | 10.21 ± 0.02 | 0.379 ± 0.017 |
| L1_normal | CA_full | 0/20 | 0.0% | 10.21 ± 0.02 | 0.379 ± 0.017 |
| A1_false_brake | D0_none | 0/20 | 0.0% | 8.17 ± 0.06 | 3.156 ± 0.012 |
| A1_false_brake | D1_crypto | 0/20 | 0.0% | 8.17 ± 0.06 | 3.156 ± 0.012 |
| A1_false_brake | CA_full | 0/20 | 100.0% | 10.13 ± 0.02 | 0.381 ± 0.015 |
| A2_false_accel | D0_none | 20/20 | 0.0% | -5.87 ± 0.02 | 0.467 ± 0.020 |
| A2_false_accel | D1_crypto | 20/20 | 0.0% | -5.87 ± 0.02 | 0.467 ± 0.020 |
| A2_false_accel | CA_full | 0/20 | 100.0% | 9.86 ± 0.04 | 0.493 ± 0.047 |

## Detailed Results

### A1_false_brake|CA_fixedh

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 20 (100.0%)
- **Min Gap**: 9.31 ± 0.01 m
- **Peak Decel**: 0.390 ± 0.014 m/s²
- **Peak Jerk**: 2.683 ± 0.144 m/s³
- **Detection Time**: 0.03 ± 0.01 s

### A1_false_brake|CA_full

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 20 (100.0%)
- **Min Gap**: 10.13 ± 0.02 m
- **Peak Decel**: 0.381 ± 0.015 m/s²
- **Peak Jerk**: 2.882 ± 0.126 m/s³
- **Detection Time**: 0.03 ± 0.01 s

### A1_false_brake|CA_noconsist

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 20 (100.0%)
- **Min Gap**: 10.08 ± 0.03 m
- **Peak Decel**: 0.557 ± 0.024 m/s²
- **Peak Jerk**: 3.140 ± 0.076 m/s³
- **Detection Time**: 0.03 ± 0.01 s

### A1_false_brake|CA_norevoke

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 20 (100.0%)
- **Min Gap**: 10.06 ± 0.02 m
- **Peak Decel**: 0.381 ± 0.015 m/s²
- **Peak Jerk**: 2.882 ± 0.126 m/s³
- **Detection Time**: 0.03 ± 0.01 s

### A1_false_brake|D0_none

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 8.17 ± 0.06 m
- **Peak Decel**: 3.156 ± 0.012 m/s²
- **Peak Jerk**: 3.800 ± 0.000 m/s³

### A1_false_brake|D1_crypto

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 8.17 ± 0.06 m
- **Peak Decel**: 3.156 ± 0.012 m/s²
- **Peak Jerk**: 3.800 ± 0.000 m/s³

### A1_false_brake|D2_binary_hnom

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 8.60 ± 0.06 m
- **Peak Decel**: 3.089 ± 0.019 m/s²
- **Peak Jerk**: 3.800 ± 0.000 m/s³

### A1_false_brake|D2b_binary_hfail

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 9.26 ± 0.04 m
- **Peak Decel**: 1.479 ± 0.013 m/s²
- **Peak Jerk**: 3.787 ± 0.001 m/s³

### A2_false_accel|CA_fixedh

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 20 (100.0%)
- **Min Gap**: 6.48 ± 0.32 m
- **Peak Decel**: 0.582 ± 0.049 m/s²
- **Peak Jerk**: 3.320 ± 0.210 m/s³
- **Detection Time**: 0.34 ± 0.45 s

### A2_false_accel|CA_full

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 20 (100.0%)
- **Min Gap**: 9.86 ± 0.04 m
- **Peak Decel**: 0.493 ± 0.047 m/s²
- **Peak Jerk**: 3.222 ± 0.214 m/s³
- **Detection Time**: 0.34 ± 0.45 s

### A2_false_accel|CA_noconsist

- **Total Runs**: 20
- **Collisions**: 20 (100.0%)
- **Detections**: 2 (10.0%)
- **Min Gap**: -5.86 ± 0.06 m
- **Peak Decel**: 0.475 ± 0.032 m/s²
- **Peak Jerk**: 3.669 ± 0.327 m/s³
- **Detection Time**: 0.03 ± 0.01 s

### A2_false_accel|CA_norevoke

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 20 (100.0%)
- **Min Gap**: 10.20 ± 0.02 m
- **Peak Decel**: 0.478 ± 0.037 m/s²
- **Peak Jerk**: 3.287 ± 0.166 m/s³
- **Detection Time**: 0.34 ± 0.45 s

### A2_false_accel|D0_none

- **Total Runs**: 20
- **Collisions**: 20 (100.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: -5.87 ± 0.02 m
- **Peak Decel**: 0.467 ± 0.020 m/s²
- **Peak Jerk**: 3.778 ± 0.003 m/s³

### A2_false_accel|D1_crypto

- **Total Runs**: 20
- **Collisions**: 20 (100.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: -5.87 ± 0.02 m
- **Peak Decel**: 0.467 ± 0.020 m/s²
- **Peak Jerk**: 3.778 ± 0.003 m/s³

### A2_false_accel|D2_binary_hnom

- **Total Runs**: 20
- **Collisions**: 20 (100.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: -5.92 ± 0.02 m
- **Peak Decel**: 0.711 ± 0.009 m/s²
- **Peak Jerk**: 3.783 ± 0.002 m/s³

### A2_false_accel|D2b_binary_hfail

- **Total Runs**: 20
- **Collisions**: 20 (100.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: -5.98 ± 0.02 m
- **Peak Decel**: 1.108 ± 0.010 m/s²
- **Peak Jerk**: 3.797 ± 0.000 m/s³

### A3_stealth_ramp|CA_fixedh

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 20 (100.0%)
- **Min Gap**: 9.29 ± 0.03 m
- **Peak Decel**: 0.607 ± 0.034 m/s²
- **Peak Jerk**: 3.187 ± 0.170 m/s³
- **Detection Time**: 1.82 ± 0.10 s

### A3_stealth_ramp|CA_full

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 20 (100.0%)
- **Min Gap**: 10.09 ± 0.03 m
- **Peak Decel**: 0.719 ± 0.044 m/s²
- **Peak Jerk**: 2.974 ± 0.213 m/s³
- **Detection Time**: 1.82 ± 0.10 s

### A3_stealth_ramp|CA_noconsist

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 9.73 ± 0.03 m
- **Peak Decel**: 0.954 ± 0.018 m/s²
- **Peak Jerk**: 2.184 ± 0.104 m/s³

### A3_stealth_ramp|CA_norevoke

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 20 (100.0%)
- **Min Gap**: 10.09 ± 0.03 m
- **Peak Decel**: 0.719 ± 0.044 m/s²
- **Peak Jerk**: 3.033 ± 0.181 m/s³
- **Detection Time**: 1.82 ± 0.10 s

### A3_stealth_ramp|D0_none

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 9.73 ± 0.03 m
- **Peak Decel**: 0.954 ± 0.018 m/s²
- **Peak Jerk**: 2.184 ± 0.104 m/s³

### A3_stealth_ramp|D1_crypto

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 9.73 ± 0.03 m
- **Peak Decel**: 0.954 ± 0.018 m/s²
- **Peak Jerk**: 2.184 ± 0.104 m/s³

### A3_stealth_ramp|D2_binary_hnom

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 9.73 ± 0.03 m
- **Peak Decel**: 0.954 ± 0.018 m/s²
- **Peak Jerk**: 2.184 ± 0.104 m/s³

### A3_stealth_ramp|D2b_binary_hfail

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 9.73 ± 0.03 m
- **Peak Decel**: 0.954 ± 0.018 m/s²
- **Peak Jerk**: 2.184 ± 0.104 m/s³

### A4_replay|CA_fixedh

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 10.30 ± 0.02 m
- **Peak Decel**: 0.368 ± 0.014 m/s²
- **Peak Jerk**: 2.019 ± 0.094 m/s³

### A4_replay|CA_full

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 10.30 ± 0.03 m
- **Peak Decel**: 0.368 ± 0.014 m/s²
- **Peak Jerk**: 2.019 ± 0.094 m/s³

### A4_replay|CA_noconsist

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 10.30 ± 0.03 m
- **Peak Decel**: 0.368 ± 0.014 m/s²
- **Peak Jerk**: 2.019 ± 0.094 m/s³

### A4_replay|CA_norevoke

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 10.30 ± 0.03 m
- **Peak Decel**: 0.368 ± 0.014 m/s²
- **Peak Jerk**: 2.019 ± 0.094 m/s³

### A4_replay|D0_none

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 5.65 ± 0.04 m
- **Peak Decel**: 2.127 ± 0.057 m/s²
- **Peak Jerk**: 3.791 ± 0.005 m/s³

### A4_replay|D1_crypto

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 10.30 ± 0.02 m
- **Peak Decel**: 0.368 ± 0.014 m/s²
- **Peak Jerk**: 2.019 ± 0.094 m/s³

### A4_replay|D2_binary_hnom

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 10.33 ± 0.03 m
- **Peak Decel**: 0.368 ± 0.014 m/s²
- **Peak Jerk**: 2.019 ± 0.094 m/s³

### A4_replay|D2b_binary_hfail

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 10.21 ± 0.16 m
- **Peak Decel**: 0.380 ± 0.019 m/s²
- **Peak Jerk**: 2.534 ± 0.816 m/s³

### A5_forged|CA_fixedh

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 10.21 ± 0.02 m
- **Peak Decel**: 0.379 ± 0.017 m/s²
- **Peak Jerk**: 2.097 ± 0.086 m/s³

### A5_forged|CA_full

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 10.21 ± 0.02 m
- **Peak Decel**: 0.379 ± 0.017 m/s²
- **Peak Jerk**: 2.097 ± 0.086 m/s³

### A5_forged|CA_noconsist

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 10.21 ± 0.02 m
- **Peak Decel**: 0.379 ± 0.017 m/s²
- **Peak Jerk**: 2.097 ± 0.086 m/s³

### A5_forged|CA_norevoke

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 10.21 ± 0.02 m
- **Peak Decel**: 0.379 ± 0.017 m/s²
- **Peak Jerk**: 2.097 ± 0.086 m/s³

### A5_forged|D0_none

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 8.27 ± 0.05 m
- **Peak Decel**: 2.937 ± 0.042 m/s²
- **Peak Jerk**: 3.360 ± 0.141 m/s³

### A5_forged|D1_crypto

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 10.21 ± 0.02 m
- **Peak Decel**: 0.379 ± 0.017 m/s²
- **Peak Jerk**: 2.097 ± 0.086 m/s³

### A5_forged|D2_binary_hnom

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 10.21 ± 0.02 m
- **Peak Decel**: 0.379 ± 0.017 m/s²
- **Peak Jerk**: 2.097 ± 0.086 m/s³

### A5_forged|D2b_binary_hfail

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 10.21 ± 0.02 m
- **Peak Decel**: 0.379 ± 0.017 m/s²
- **Peak Jerk**: 2.097 ± 0.086 m/s³

### L1_normal|CA_fixedh

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 10.21 ± 0.02 m
- **Peak Decel**: 0.379 ± 0.017 m/s²
- **Peak Jerk**: 2.097 ± 0.086 m/s³

### L1_normal|CA_full

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 10.21 ± 0.02 m
- **Peak Decel**: 0.379 ± 0.017 m/s²
- **Peak Jerk**: 2.097 ± 0.086 m/s³

### L1_normal|CA_noconsist

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 10.21 ± 0.02 m
- **Peak Decel**: 0.379 ± 0.017 m/s²
- **Peak Jerk**: 2.097 ± 0.086 m/s³

### L1_normal|CA_norevoke

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 10.21 ± 0.02 m
- **Peak Decel**: 0.379 ± 0.017 m/s²
- **Peak Jerk**: 2.097 ± 0.086 m/s³

### L1_normal|D0_none

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 10.21 ± 0.02 m
- **Peak Decel**: 0.379 ± 0.017 m/s²
- **Peak Jerk**: 2.097 ± 0.086 m/s³

### L1_normal|D1_crypto

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 10.21 ± 0.02 m
- **Peak Decel**: 0.379 ± 0.017 m/s²
- **Peak Jerk**: 2.097 ± 0.086 m/s³

### L1_normal|D2_binary_hnom

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 10.21 ± 0.02 m
- **Peak Decel**: 0.379 ± 0.017 m/s²
- **Peak Jerk**: 2.097 ± 0.086 m/s³

### L1_normal|D2b_binary_hfail

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 10.21 ± 0.02 m
- **Peak Decel**: 0.379 ± 0.017 m/s²
- **Peak Jerk**: 2.097 ± 0.086 m/s³

### L2_legit_brake|CA_fixedh

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 1.21 ± 0.09 m
- **Peak Decel**: 6.342 ± 0.077 m/s²
- **Peak Jerk**: 25.244 ± 2.560 m/s³

### L2_legit_brake|CA_full

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 1.19 ± 0.11 m
- **Peak Decel**: 6.323 ± 0.104 m/s²
- **Peak Jerk**: 25.118 ± 2.652 m/s³

### L2_legit_brake|CA_noconsist

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 1.20 ± 0.11 m
- **Peak Decel**: 6.325 ± 0.105 m/s²
- **Peak Jerk**: 25.094 ± 2.549 m/s³

### L2_legit_brake|CA_norevoke

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 1.19 ± 0.11 m
- **Peak Decel**: 6.323 ± 0.104 m/s²
- **Peak Jerk**: 25.118 ± 2.652 m/s³

### L2_legit_brake|D0_none

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 1.26 ± 0.06 m
- **Peak Decel**: 6.390 ± 0.031 m/s²
- **Peak Jerk**: 26.041 ± 2.356 m/s³

### L2_legit_brake|D1_crypto

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 1.26 ± 0.06 m
- **Peak Decel**: 6.390 ± 0.031 m/s²
- **Peak Jerk**: 26.041 ± 2.356 m/s³

### L2_legit_brake|D2_binary_hnom

- **Total Runs**: 20
- **Collisions**: 20 (100.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: -4.25 ± 0.02 m
- **Peak Decel**: 4.012 ± 0.015 m/s²
- **Peak Jerk**: 10.271 ± 0.801 m/s³

### L2_legit_brake|D2b_binary_hfail

- **Total Runs**: 20
- **Collisions**: 20 (100.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: -4.07 ± 0.03 m
- **Peak Decel**: 3.421 ± 0.014 m/s²
- **Peak Jerk**: 10.278 ± 0.801 m/s³

### L3_moderate_brake|CA_fixedh

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 6.29 ± 0.03 m
- **Peak Decel**: 3.236 ± 0.024 m/s²
- **Peak Jerk**: 3.799 ± 0.000 m/s³

### L3_moderate_brake|CA_full

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 6.29 ± 0.03 m
- **Peak Decel**: 3.236 ± 0.024 m/s²
- **Peak Jerk**: 3.799 ± 0.000 m/s³

### L3_moderate_brake|CA_noconsist

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 6.29 ± 0.03 m
- **Peak Decel**: 3.236 ± 0.024 m/s²
- **Peak Jerk**: 3.799 ± 0.000 m/s³

### L3_moderate_brake|CA_norevoke

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 6.29 ± 0.03 m
- **Peak Decel**: 3.236 ± 0.024 m/s²
- **Peak Jerk**: 3.799 ± 0.000 m/s³

### L3_moderate_brake|D0_none

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 6.29 ± 0.03 m
- **Peak Decel**: 3.236 ± 0.024 m/s²
- **Peak Jerk**: 3.799 ± 0.000 m/s³

### L3_moderate_brake|D1_crypto

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 6.29 ± 0.03 m
- **Peak Decel**: 3.236 ± 0.024 m/s²
- **Peak Jerk**: 3.799 ± 0.000 m/s³

### L3_moderate_brake|D2_binary_hnom

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 6.29 ± 0.03 m
- **Peak Decel**: 3.236 ± 0.024 m/s²
- **Peak Jerk**: 3.799 ± 0.000 m/s³

### L3_moderate_brake|D2b_binary_hfail

- **Total Runs**: 20
- **Collisions**: 0 (0.0%)
- **Detections**: 0 (0.0%)
- **Min Gap**: 6.29 ± 0.03 m
- **Peak Decel**: 3.236 ± 0.024 m/s²
- **Peak Jerk**: 3.799 ± 0.000 m/s³

## Validation Status

✅ **All validation criteria met**

1. CyberAdapt prevents 100% of A2 collisions
2. Detection rate is 100% for A2 attacks
3. Normal operation overhead is negligible (<0.001m gap difference)
4. All safety metrics within acceptable ranges
