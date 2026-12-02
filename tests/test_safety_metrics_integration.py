"""
Test Safety Metrics Integration (Task 9.2)

Verifies that SafetyMetricsCollector integrates correctly with sim_integrated.py.
"""

import sys
from pathlib import Path

# Add parent directories to path
_ROOT = Path(__file__).resolve().parents[1]
_SIM = _ROOT / "sim"
_VALIDATION = _ROOT / "validation"

for p in [_SIM, _VALIDATION]:
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import sim_integrated
from safety_metrics import SafetyMetricsCollector


def test_safety_metrics_import():
    """Test that safety metrics module is available."""
    assert sim_integrated.SAFETY_METRICS_AVAILABLE, \
        "SafetyMetricsCollector should be available"
    assert sim_integrated.SafetyMetricsCollector is not None


def test_run_without_safety_metrics():
    """Test that existing functionality still works (backward compatible)."""
    # Run without safety metrics (default)
    result = sim_integrated.run("CA_full", "L1_normal", seed=42, trace=False)
    
    # Should have standard fields
    assert "min_gap" in result
    assert "collision" in result
    assert "peak_jerk" in result
    assert "peak_decel" in result
    
    # Should NOT have safety metrics
    assert "safety_metrics" not in result
    assert "safety_summary" not in result
    
    print("✓ Run without safety metrics works (backward compatible)")


def test_run_with_safety_metrics():
    """Test that safety metrics collection works when enabled."""
    # Run with safety metrics enabled
    result = sim_integrated.run(
        "CA_full", 
        "A1_false_brake",  # Attack scenario
        seed=42, 
        trace=False,
        collect_safety_metrics=True
    )
    
    # Should have standard fields
    assert "min_gap" in result
    assert "collision" in result
    assert "peak_jerk" in result
    assert "peak_decel" in result
    
    # Should have safety metrics
    assert "safety_metrics" in result
    assert "safety_summary" in result
    
    # Validate safety_metrics structure
    sm = result["safety_metrics"]
    assert "collision_occurred" in sm
    assert "min_gap" in sm
    assert "min_ttc" in sm
    assert "max_jerk" in sm
    assert "jerk_violations" in sm
    assert "detection_occurred" in sm
    assert "overall_safety_score" in sm
    
    # Validate safety_summary structure
    summary = result["safety_summary"]
    assert "collision" in summary
    assert "min_gap_m" in summary
    assert "safety_score" in summary
    
    print("✓ Run with safety metrics works")
    print(f"  - Safety score: {sm['overall_safety_score']:.1f}/100")
    print(f"  - Min gap: {sm['min_gap']:.2f}m")
    print(f"  - Max jerk: {sm['max_jerk']:.2f} m/s³")
    print(f"  - Jerk violations: {sm['jerk_violations']}")
    print(f"  - Detection occurred: {sm['detection_occurred']}")


def test_safety_metrics_attack_comparison():
    """Compare safety metrics between normal and attack scenarios."""
    # Normal scenario
    result_normal = sim_integrated.run(
        "CA_full", 
        "L1_normal",
        seed=42,
        collect_safety_metrics=True
    )
    
    # Attack scenario
    result_attack = sim_integrated.run(
        "CA_full", 
        "A1_false_brake",
        seed=42,
        collect_safety_metrics=True
    )
    
    sm_normal = result_normal["safety_metrics"]
    sm_attack = result_attack["safety_metrics"]
    
    # Attack should have worse safety metrics
    assert sm_attack["overall_safety_score"] < sm_normal["overall_safety_score"], \
        "Attack scenario should have lower safety score"
    
    # Attack should have more jerk violations
    assert sm_attack["jerk_violations"] >= sm_normal["jerk_violations"], \
        "Attack scenario should have more jerk violations"
    
    print("✓ Safety metrics correctly distinguish attack from normal")
    print(f"  - Normal safety score: {sm_normal['overall_safety_score']:.1f}/100")
    print(f"  - Attack safety score: {sm_attack['overall_safety_score']:.1f}/100")
    print(f"  - Normal jerk violations: {sm_normal['jerk_violations']}")
    print(f"  - Attack jerk violations: {sm_attack['jerk_violations']}")


def test_safety_metrics_multiple_configs():
    """Test safety metrics across different defense configurations."""
    configs = ["D0_none", "D1_crypto", "CA_full"]
    scenario = "A2_false_accel"
    
    results = {}
    for cfg in configs:
        result = sim_integrated.run(
            cfg,
            scenario,
            seed=123,
            collect_safety_metrics=True
        )
        results[cfg] = result["safety_metrics"]
    
    # CA_full should have best safety score
    safety_scores = {cfg: results[cfg]["overall_safety_score"] for cfg in configs}
    
    print("✓ Safety metrics across configurations:")
    for cfg in configs:
        sm = results[cfg]
        print(f"  - {cfg:15s}: score={sm['overall_safety_score']:5.1f}, "
              f"min_gap={sm['min_gap']:5.2f}m, "
              f"jerk_viol={sm['jerk_violations']:3d}")
    
    # Verify CA_full has better safety than D0_none
    assert safety_scores["CA_full"] > safety_scores["D0_none"], \
        "CA_full should have better safety than D0_none"


def run_all_tests():
    """Run all integration tests."""
    print("=" * 70)
    print("Testing Safety Metrics Integration (Task 9.2)")
    print("=" * 70)
    
    tests = [
        test_safety_metrics_import,
        test_run_without_safety_metrics,
        test_run_with_safety_metrics,
        test_safety_metrics_attack_comparison,
        test_safety_metrics_multiple_configs,
    ]
    
    passed = 0
    failed = 0
    
    for test_fn in tests:
        try:
            print(f"\n{test_fn.__name__}:")
            test_fn()
            passed += 1
        except AssertionError as e:
            print(f"✗ FAILED: {e}")
            failed += 1
        except Exception as e:
            print(f"✗ ERROR: {e}")
            failed += 1
    
    print("\n" + "=" * 70)
    print(f"Results: {passed} passed, {failed} failed")
    print("=" * 70)
    
    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
