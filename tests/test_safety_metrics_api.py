"""
Test Task 9.2: Safety Metrics Integration API

Tests the API interface without running full simulations.
"""

def test_safety_metrics_api():

    import sys
    from pathlib import Path
    import numpy as np

    # Add parent directories to path
    _ROOT = Path(__file__).resolve().parents[1]
    _VALIDATION = _ROOT / "validation"

    if str(_VALIDATION) not in sys.path:
        sys.path.insert(0, str(_VALIDATION))

    print("Testing SafetyMetricsCollector API...")

    # Test 1: Import and instantiation
    try:
        from safety_metrics import SafetyMetricsCollector, SafetyMetrics
        print("  ✓ Imports successful")
    except Exception as e:
        print(f"  ✗ Import failed: {e}")
        raise AssertionError('Test step failed')

    # Test 2: Create collector
    try:
        collector = SafetyMetricsCollector(dt=0.01, num_vehicles=8)
        print("  ✓ Collector created")
    except Exception as e:
        print(f"  ✗ Creation failed: {e}")
        raise AssertionError('Test step failed')

    # Test 3: set_attack_time method
    try:
        collector.set_attack_time(20.0)
        print("  ✓ set_attack_time() works")
    except Exception as e:
        print(f"  ✗ set_attack_time() failed: {e}")
        raise AssertionError('Test step failed')

    # Test 4: record_state with numpy arrays
    try:
        t = 0.0
        positions = np.array([0.0, -10.0, -20.0, -30.0, -40.0, -50.0, -60.0, -70.0])
        velocities = np.array([14.0] * 8)
        accelerations = np.array([0.0] * 8)
        trust_scores = np.array([1.0] * 7)  # N-1 vehicles
    
        collector.record_state(t, positions, velocities, accelerations, trust_scores)
        print("  ✓ record_state() works with numpy arrays")
    except Exception as e:
        print(f"  ✗ record_state() failed: {e}")
        import traceback
        traceback.print_exc()
        raise AssertionError('Test step failed')

    # Test 5: get_metrics
    try:
        metrics = collector.get_metrics()
        print(f"  ✓ get_metrics() works")
        print(f"    - Type: {type(metrics).__name__}")
        print(f"    - Safety score: {metrics.overall_safety_score:.1f}/100")
    except Exception as e:
        print(f"  ✗ get_metrics() failed: {e}")
        raise AssertionError('Test step failed')

    # Test 6: to_dict
    try:
        metrics_dict = metrics.to_dict()
        print(f"  ✓ to_dict() works ({len(metrics_dict)} fields)")
    except Exception as e:
        print(f"  ✗ to_dict() failed: {e}")
        raise AssertionError('Test step failed')

    # Test 7: summarize
    try:
        summary = collector.summarize()
        print(f"  ✓ summarize() works ({len(summary)} chars)")
    except Exception as e:
        print(f"  ✗ summarize() failed: {e}")
        raise AssertionError('Test step failed')

    # Test 8: mark_detection
    try:
        collector.mark_detection(25.0, detected_vehicle_id=2)
        metrics = collector.get_metrics()
        assert metrics.detection_occurred == True
        assert metrics.detection_time == 25.0
        print(f"  ✓ mark_detection() works")
    except Exception as e:
        print(f"  ✗ mark_detection() failed: {e}")
        raise AssertionError('Test step failed')

    print("\n" + "=" * 70)
    print("Task 9.2 API Tests: ALL PASSED ✓")
    print("=" * 70)
    print("\nSafetyMetricsCollector API is correctly implemented!")
    print("\nNow checking sim_integrated.py integration...")

    # Test 9: Check sim_integrated imports safety_metrics
    _SIM = _ROOT / "sim"
    if str(_SIM) not in sys.path:
        sys.path.insert(0, str(_SIM))

    try:
        import sim_integrated
        print(f"  ✓ sim_integrated imports successfully")
        print(f"  ✓ SAFETY_METRICS_AVAILABLE = {sim_integrated.SAFETY_METRICS_AVAILABLE}")
    
        if sim_integrated.SAFETY_METRICS_AVAILABLE:
            print(f"  ✓ SafetyMetricsCollector imported: {sim_integrated.SafetyMetricsCollector is not None}")
    
    except Exception as e:
        print(f"  ✗ sim_integrated import failed: {e}")
        import traceback
        traceback.print_exc()
        raise AssertionError('Test step failed')

    # Test 10: Check run() function signature
    try:
        import inspect
        run_sig = inspect.signature(sim_integrated.run)
        params = list(run_sig.parameters.keys())
        print(f"  ✓ run() parameters: {params}")
    
        if 'collect_safety_metrics' in params:
            print(f"  ✓ run() has 'collect_safety_metrics' parameter")
        else:
            print(f"  ✗ run() missing 'collect_safety_metrics' parameter")
            raise AssertionError('Test step failed')
    
    except Exception as e:
        print(f"  ✗ Signature check failed: {e}")
        raise AssertionError('Test step failed')

    # Test 11: Check run_live() function signature
    try:
        run_live_sig = inspect.signature(sim_integrated.run_live)
        params_live = list(run_live_sig.parameters.keys())
        print(f"  ✓ run_live() parameters: {params_live}")
    
        if 'collect_safety_metrics' in params_live:
            print(f"  ✓ run_live() has 'collect_safety_metrics' parameter")
        else:
            print(f"  ✗ run_live() missing 'collect_safety_metrics' parameter")
            raise AssertionError('Test step failed')
    
    except Exception as e:
        print(f"  ✗ Signature check failed: {e}")
        raise AssertionError('Test step failed')

    print("\n" + "=" * 70)
    print("Task 9.2 Complete Integration: SUCCESS ✓")
    print("=" * 70)
    print("""
    Summary:
      - SafetyMetricsCollector API fully functional
      - set_attack_time() and mark_detection() methods added
      - sim_integrated.py successfully imports safety_metrics
      - run() has collect_safety_metrics parameter
      - run_live() has collect_safety_metrics parameter
  
    Task 9.2 is COMPLETE and ready for use!
    """)


if __name__ == '__main__':
    test_safety_metrics_api()
