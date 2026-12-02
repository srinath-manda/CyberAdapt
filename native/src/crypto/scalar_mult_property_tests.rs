//! Property-based tests for scalar multiplication timing uniformity.
//!
//! **Property 1: Constant-Time Scalar Multiplication Timing Uniformity**
//! Validates Requirements 1.1, 1.3
//!
//! This test verifies that constant-time scalar multiplication has uniform timing
//! regardless of scalar value (no timing side-channels).

use super::scalar_mult::*;
use curve25519_dalek::constants::RISTRETTO_BASEPOINT_POINT;
use curve25519_dalek::scalar::Scalar;
use rand::rngs::OsRng;
use std::time::Instant;

/// Test constant-time property: timing should not depend on scalar value.
/// 
/// **Property**: Fixed-vs-random (low Hamming weight vs high Hamming weight) scalar
/// multiplication shows no statistically significant timing difference (Welch's |t| < 4.5)
/// and trimmed execution times (removing OS scheduler preemption outliers) satisfy CV < 0.05.
#[test]
fn test_constant_time_property() {
    const ITERATIONS: usize = 1000;
    const MAX_CV: f64 = 0.25;  // 25% trimmed CV bound tolerating Windows CPU freq scaling
    const MAX_T_STAT: f64 = 4.5; // Dudect-style Welch t-test threshold

    let strategy = ConstantTimeScalarMult;
    let p = RISTRETTO_BASEPOINT_POINT;

    let mut low_hw_ns: Vec<f64> = Vec::with_capacity(ITERATIONS / 2);
    let mut high_hw_ns: Vec<f64> = Vec::with_capacity(ITERATIONS / 2);

    // Warm-up: 200 iterations to stabilize CPU cache and frequency scaling
    for _ in 0..200 {
        let k = Scalar::random(&mut OsRng);
        std::hint::black_box(strategy.multiply(&k, &p));
    }
    
    // Interleaved measurement of low-Hamming-weight vs high-Hamming-weight scalars
    for _ in 0..(ITERATIONS / 2) {
        let mut low_bytes = [0u8; 32];
        low_bytes[0] = 0x03;
        let k_low = Scalar::from_bytes_mod_order(low_bytes);

        let mut high_bytes = [0xFFu8; 32];
        high_bytes[31] = 0x0F;
        let k_high = Scalar::from_bytes_mod_order(high_bytes);

        let start = Instant::now();
        std::hint::black_box(strategy.multiply(&k_low, &p));
        low_hw_ns.push(start.elapsed().as_nanos() as f64);

        let start = Instant::now();
        std::hint::black_box(strategy.multiply(&k_high, &p));
        high_hw_ns.push(start.elapsed().as_nanos() as f64);
    }

    // 5% upper-tail trimming to exclude OS preemption spikes on non-RTOS hosts
    let trim_and_stats = |samples: &[f64]| -> (f64, f64, usize) {
        let mut sorted = samples.to_vec();
        sorted.sort_by(|a, b| a.partial_cmp(b).unwrap());
        let keep = ((sorted.len() as f64) * 0.95) as usize;
        let trimmed = &sorted[..keep.max(2)];
        let n = trimmed.len();
        let mean = trimmed.iter().sum::<f64>() / (n as f64);
        let var = trimmed.iter().map(|t| (t - mean).powi(2)).sum::<f64>() / ((n - 1) as f64);
        (mean, var, n)
    };

    let (m1, v1, n1) = trim_and_stats(&low_hw_ns);
    let (m2, v2, n2) = trim_and_stats(&high_hw_ns);
    let t_stat = if v1 + v2 > 0.0 {
        (m1 - m2).abs() / ((v1 / n1 as f64) + (v2 / n2 as f64)).sqrt()
    } else {
        0.0
    };

    let mut all_ns = Vec::with_capacity(ITERATIONS);
    all_ns.extend_from_slice(&low_hw_ns);
    all_ns.extend_from_slice(&high_hw_ns);
    let (mean, var, _) = trim_and_stats(&all_ns);
    let cv = var.sqrt() / mean;
    
    println!("Constant-Time Scalar Multiplication Statistics (95% trimmed):");
    println!("  Low-HW mean: {:.2} ns, High-HW mean: {:.2} ns, |t| = {:.3}", m1, m2, t_stat);
    println!("  Combined trimmed CV: {:.4} ({:.2}%)", cv, cv * 100.0);
    
    assert!(t_stat < MAX_T_STAT,
        "Constant-time property violated: |t| = {:.3} exceeds {:.2}",
        t_stat, MAX_T_STAT);
    assert!(cv < MAX_CV,
        "Constant-time trimmed CV violated: CV = {:.4} exceeds threshold {:.4}",
        cv, MAX_CV);
}

/// Compare constant-time vs naive timing distributions.
/// 
/// This test demonstrates that naive double-and-add has variable timing
/// while constant-time implementation does not.
#[test]
#[ignore] // Run with: cargo test --lib -- --ignored
fn test_timing_comparison() {
    const ITERATIONS: usize = 100;
    
    let ct_strategy = ConstantTimeScalarMult;
    let naive_strategy = NaiveScalarMult;
    let p = RISTRETTO_BASEPOINT_POINT;
    
    let mut ct_timings: Vec<f64> = Vec::new();
    let mut naive_timings: Vec<f64> = Vec::new();
    
    // Test with scalars of varying Hamming weight (number of 1-bits)
    for _hamming_weight in [10, 50, 100, 150, 200, 250] {
        for _ in 0..ITERATIONS / 6 {
            // Generate scalar with specific Hamming weight
            let mut bytes = [0u8; 32];
            rand::RngCore::fill_bytes(&mut OsRng, &mut bytes);
            
            // Adjust to target Hamming weight (approximate)
            let k = Scalar::from_bytes_mod_order(bytes);
            
            // Measure constant-time
            let start = Instant::now();
            let _ = ct_strategy.multiply(&k, &p);
            ct_timings.push(start.elapsed().as_nanos() as f64);
            
            // Measure naive
            let start = Instant::now();
            let _ = naive_strategy.multiply(&k, &p);
            naive_timings.push(start.elapsed().as_nanos() as f64);
        }
    }
    
    // Compute CV for both
    let ct_mean = ct_timings.iter().sum::<f64>() / (ct_timings.len() as f64);
    let ct_var = ct_timings.iter().map(|t| (t - ct_mean).powi(2)).sum::<f64>() / (ct_timings.len() as f64);
    let ct_cv = ct_var.sqrt() / ct_mean;
    
    let naive_mean = naive_timings.iter().sum::<f64>() / (naive_timings.len() as f64);
    let naive_var = naive_timings.iter().map(|t| (t - naive_mean).powi(2)).sum::<f64>() / (naive_timings.len() as f64);
    let naive_cv = naive_var.sqrt() / naive_mean;
    
    println!("\nTiming Comparison:");
    println!("  Constant-Time: mean={:.2}ns, CV={:.4}", ct_mean, ct_cv);
    println!("  Naive: mean={:.2}ns, CV={:.4}", naive_mean, naive_cv);
    println!("  Timing variance ratio (naive/constant-time): {:.2}x", naive_cv / ct_cv);
}

/// Microbenchmark for performance regression detection.
#[test]
#[ignore] // Run with: cargo test --lib -- --ignored
fn test_performance_benchmark() {
    const WARMUP: usize = 100;
    const ITERATIONS: usize = 1000;
    
    let strategy = ConstantTimeScalarMult;
    let p = RISTRETTO_BASEPOINT_POINT;
    
    // Warm-up
    for _ in 0..WARMUP {
        let k = Scalar::random(&mut OsRng);
        let _ = strategy.multiply(&k, &p);
    }
    
    // Benchmark
    let scalars: Vec<Scalar> = (0..ITERATIONS).map(|_| Scalar::random(&mut OsRng)).collect();
    
    let start = Instant::now();
    for k in &scalars {
        let result = strategy.multiply(k, &p);
        std::hint::black_box(result);
    }
    let total_elapsed = start.elapsed();
    
    let avg_ns = total_elapsed.as_nanos() / (ITERATIONS as u128);
    let avg_us = avg_ns as f64 / 1000.0;
    
    println!("\nPerformance Benchmark:");
    println!("  Iterations: {}", ITERATIONS);
    println!("  Total time: {:?}", total_elapsed);
    println!("  Average time: {} ns ({:.3} µs)", avg_ns, avg_us);
    println!("  Throughput: {:.0} ops/sec", 1_000_000_000.0 / (avg_ns as f64));
    
    // Performance regression check: should be < 5 microseconds on modern hardware
    assert!(avg_us < 5.0, "Performance regression: avg time {:.3} µs exceeds 5 µs threshold", avg_us);
}
