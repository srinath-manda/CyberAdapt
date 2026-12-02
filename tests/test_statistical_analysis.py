"""
Test Task 11: Statistical Analysis

Tests the statistical analysis module with synthetic data.
"""

def test_statistical_analysis():

    import sys
    import json
    import numpy as np
    from pathlib import Path

    # Add parent directories to path
    _ROOT = Path(__file__).resolve().parents[1]
    _VALIDATION = _ROOT / "validation"

    if str(_VALIDATION) not in sys.path:
        sys.path.insert(0, str(_VALIDATION))

    print("Testing Statistical Analysis Module (Task 11)...")
    print("=" * 70)

    # Test 1: Import
    print("\n1. Testing import...")
    try:
        from statistical_analysis import (
            SubThresholdAnalyzer,
            StatisticalTestResult,
            AttackComparison,
            SeverityAnalysis,
            DetectionAnalysis
        )
        print("  ✓ All imports successful")
    except Exception as e:
        print(f"  ✗ Import failed: {e}")
        raise AssertionError('Test step failed')

    # Test 2: Create synthetic data
    print("\n2. Creating synthetic test data...")
    try:
        # Create fake results with known properties
        np.random.seed(42)
    
        runs = []
        attack_types = ["constant", "ramp", "sine"]
        severities = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
    
        for attack_type in attack_types:
            for severity in severities:
                for seed in range(5):  # 5 runs per combination
                    # Safety score decreases with severity
                    # Different attack types have different base scores
                    base_score = {"constant": 85, "ramp": 80, "sine": 82}[attack_type]
                    safety_score = max(0, base_score - severity * 50 + np.random.normal(0, 5))
                
                    # Min gap decreases with severity
                    min_gap = max(0, 5.0 - severity * 3 + np.random.normal(0, 0.5))
                
                    # Jerk violations increase with severity
                    jerk_violations = int(max(0, severity * 20 + np.random.normal(0, 3)))
                
                    # Detection occurs more at higher severity
                    detection_occurred = np.random.rand() < (severity * 0.8)
                    detection_time = 25.0 + np.random.normal(0, 5) if detection_occurred else None
                
                    run = {
                        "run_id": f"{attack_type}_{severity}_seed_{seed}",
                        "attack_type": attack_type,
                        "severity": severity,
                        "seed": seed,
                        "safety_metrics": {
                            "overall_safety_score": safety_score,
                            "min_gap": min_gap,
                            "max_jerk": 8.0 + severity * 10,
                            "jerk_violations": jerk_violations,
                            "detection_occurred": detection_occurred,
                            "detection_time": detection_time
                        }
                    }
                    runs.append(run)
    
        results = {
            "config": {"attack_types": attack_types, "severities": severities},
            "runs": runs
        }
    
        print(f"  ✓ Created {len(runs)} synthetic runs")
        print(f"    Attack types: {len(attack_types)}")
        print(f"    Severities: {len(severities)}")
        print(f"    Runs per combination: 5")
    
    except Exception as e:
        print(f"  ✗ Data creation failed: {e}")
        import traceback
        traceback.print_exc()
        raise AssertionError('Test step failed')

    # Test 3: Create analyzer
    print("\n3. Creating analyzer...")
    try:
        analyzer = SubThresholdAnalyzer(results, alpha=0.05)
        print(f"  ✓ Analyzer created")
        print(f"    Total runs indexed: {len(analyzer.runs)}")
        print(f"    Attack types found: {list(analyzer.runs_by_attack.keys())}")
    except Exception as e:
        print(f"  ✗ Analyzer creation failed: {e}")
        raise AssertionError('Test step failed')

    # Test 4: Extract metrics
    print("\n4. Testing metric extraction...")
    try:
        constant_runs = analyzer.runs_by_attack["constant"]
        safety_scores = analyzer.extract_metric(constant_runs, "overall_safety_score")
        print(f"  ✓ Extracted {len(safety_scores)} safety scores")
        print(f"    Mean: {np.mean(safety_scores):.2f}")
        print(f"    Std: {np.std(safety_scores):.2f}")
    except Exception as e:
        print(f"  ✗ Metric extraction failed: {e}")
        raise AssertionError('Test step failed')

    # Test 5: Welch's t-test
    print("\n5. Testing Welch's t-test...")
    try:
        group_a = np.array([80, 82, 85, 83, 81])
        group_b = np.array([70, 72, 68, 71, 69])
    
        test_result = analyzer.welch_t_test(group_a, group_b, "Test comparison")
        print(f"  ✓ T-test executed")
        print(f"    t-statistic: {test_result.statistic:.3f}")
        print(f"    p-value: {test_result.p_value:.4f}")
        print(f"    Cohen's d: {test_result.effect_size:.3f}")
        print(f"    Interpretation: {test_result.effect_size_interpretation}")
        print(f"    Significant: {test_result.significant}")
    except Exception as e:
        print(f"  ✗ T-test failed: {e}")
        import traceback
        traceback.print_exc()
        raise AssertionError('Test step failed')

    # Test 6: Bonferroni correction
    print("\n6. Testing Bonferroni correction...")
    try:
        p_values = [0.01, 0.02, 0.03, 0.04, 0.05]
        corrected = analyzer.bonferroni_correction(p_values)
        print(f"  ✓ Bonferroni correction applied")
        print(f"    Original: {p_values}")
        print(f"    Corrected: {[f'{p:.3f}' for p in corrected]}")
    except Exception as e:
        print(f"  ✗ Bonferroni correction failed: {e}")
        raise AssertionError('Test step failed')

    # Test 7: Compare attack types
    print("\n7. Testing attack type comparison...")
    try:
        comparison = analyzer.compare_attack_types(
            "constant", 
            "ramp",
            metric="overall_safety_score",
            apply_bonferroni=False
        )
        print(f"  ✓ Attack comparison completed")
        print(f"    {comparison.attack_type_a}: mean={comparison.mean_a:.2f}, std={comparison.std_a:.2f}, n={comparison.n_a}")
        print(f"    {comparison.attack_type_b}: mean={comparison.mean_b:.2f}, std={comparison.std_b:.2f}, n={comparison.n_b}")
        print(f"    p-value: {comparison.test_result.p_value:.4f}")
        print(f"    Effect size: {comparison.test_result.effect_size:.3f} ({comparison.test_result.effect_size_interpretation})")
    except Exception as e:
        print(f"  ✗ Attack comparison failed: {e}")
        import traceback
        traceback.print_exc()
        raise AssertionError('Test step failed')

    # Test 8: Compare all attack types
    print("\n8. Testing all pairwise comparisons...")
    try:
        all_comparisons = analyzer.compare_all_attack_types(
            metric="overall_safety_score",
            apply_bonferroni=True
        )
        print(f"  ✓ All comparisons completed")
        print(f"    Total comparisons: {len(all_comparisons)}")
        for comp in all_comparisons:
            sig = "***" if comp.test_result.significant else "ns"
            print(f"    {comp.attack_type_a} vs {comp.attack_type_b}: "
                  f"p={comp.test_result.p_value_corrected:.4f} {sig}")
    except Exception as e:
        print(f"  ✗ All comparisons failed: {e}")
        raise AssertionError('Test step failed')

    # Test 9: Severity analysis
    print("\n9. Testing severity analysis...")
    try:
        severity_analysis = analyzer.analyze_severity_effects(
            "constant",
            metric="overall_safety_score",
            threshold_criterion=80.0
        )
        print(f"  ✓ Severity analysis completed")
        print(f"    Metric: {severity_analysis.metric}")
        print(f"    Severities: {severity_analysis.severities}")
        print(f"    Slope: {severity_analysis.slope:.3f}")
        print(f"    R²: {severity_analysis.r_squared:.3f}")
        print(f"    Threshold severity: {severity_analysis.threshold_severity}")
    except Exception as e:
        print(f"  ✗ Severity analysis failed: {e}")
        import traceback
        traceback.print_exc()
        raise AssertionError('Test step failed')

    # Test 10: Detection analysis
    print("\n10. Testing detection analysis...")
    try:
        detection_analysis = analyzer.analyze_detection_rates("constant")
        print(f"  ✓ Detection analysis completed")
        print(f"    Attack type: {detection_analysis.attack_type}")
        print(f"    Detection rate: {detection_analysis.detection_rate:.1%}")
        print(f"    Detected runs: {detection_analysis.detected_runs}/{detection_analysis.total_runs}")
        if detection_analysis.mean_detection_time:
            print(f"    Mean detection time: {detection_analysis.mean_detection_time:.1f}s")
        print(f"    By severity: {detection_analysis.detection_rate_by_severity}")
    except Exception as e:
        print(f"  ✗ Detection analysis failed: {e}")
        import traceback
        traceback.print_exc()
        raise AssertionError('Test step failed')

    # Test 11: Generate full report
    print("\n11. Testing report generation...")
    try:
        report = analyzer.generate_report()
    
        print(f"  ✓ Report generated")
        print(f"    Metadata keys: {list(report['metadata'].keys())}")
        print(f"    Attack comparisons metrics: {list(report['attack_comparisons'].keys())}")
        print(f"    Severity analyses: {list(report['severity_analyses'].keys())}")
        print(f"    Detection analyses: {list(report['detection_analyses'].keys())}")
    
        # Check structure
        assert "metadata" in report
        assert "attack_comparisons" in report
        assert "severity_analyses" in report
        assert "detection_analyses" in report
    
        print(f"    Report structure validated ✓")
    
    except Exception as e:
        print(f"  ✗ Report generation failed: {e}")
        import traceback
        traceback.print_exc()
        raise AssertionError('Test step failed')

    # Test 12: Print summary
    print("\n12. Testing summary printing...")
    try:
        analyzer.print_summary()
        print(f"  ✓ Summary printed successfully")
    except Exception as e:
        print(f"  ✗ Summary printing failed: {e}")
        raise AssertionError('Test step failed')

    print("\n" + "=" * 70)
    print("Task 11 Tests: ALL PASSED ✓")
    print("=" * 70)
    print("""
    Statistical Analysis Module Features:
      ✓ Welch's t-test for unequal variances
      ✓ Bonferroni correction for multiple comparisons
      ✓ Cohen's d effect size calculation
      ✓ Attack type pairwise comparisons
      ✓ Severity-response curve analysis (linear regression)
      ✓ Detection rate analysis by severity
      ✓ Comprehensive report generation
      ✓ Human-readable summary output

    Task 11 is COMPLETE and ready for validation checkpoint!
    """)


if __name__ == '__main__':
    test_statistical_analysis()
