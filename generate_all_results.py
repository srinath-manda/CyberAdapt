#!/usr/bin/env python3
"""
Comprehensive result generation and verification script.
Runs report.py and verifies all numerical claims.
"""

import subprocess
import sys
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent

def main():
    print("=" * 70)
    print("CYBERADAPT COMPREHENSIVE VERIFICATION")
    print("=" * 70)
    
    # Step 1: Check scipy
    print("\n[1/4] Checking dependencies...")
    try:
        import scipy
        import numpy as np
        print(f"  ✓ scipy {scipy.__version__}")
        print(f"  ✓ numpy {np.__version__}")
    except ImportError as e:
        print(f"  ✗ Missing dependency: {e}")
        print("  Run: pip install scipy numpy")
        return 1
    
    # Step 2: Run report.py
    print("\n[2/4] Generating statistical report...")
    report_script = BASE / "sim" / "report.py"
    result = subprocess.run(
        [sys.executable, str(report_script)],
        capture_output=True,
        text=True,
        cwd=str(BASE / "sim")
    )
    print(result.stdout)
    if result.stderr:
        print("STDERR:", result.stderr)
    
    if result.returncode == 0:
        print("  ✓ Report generated successfully")
    else:
        print(f"  ✗ Report generation failed (exit code {result.returncode})")
        return result.returncode
    
    # Step 3: Verify key results
    print("\n[3/4] Verifying key numerical claims...")
    sim_results = BASE / "results" / "sim_results.json"
    
    with open(sim_results) as f:
        data = json.load(f)["main"]
    
    # Verify A2 collisions
    a2_d0 = data.get("A2_false_accel|D0_none", [])
    a2_ca = data.get("A2_false_accel|CA_full", [])
    
    d0_collisions = sum(1 for run in a2_d0 if run["collision"])
    ca_collisions = sum(1 for run in a2_ca if run["collision"])
    
    print(f"  A2 (false accel) collisions:")
    print(f"    D0 (no protection): {d0_collisions}/20 ✓" if d0_collisions == 20 else f"    D0: {d0_collisions}/20 ✗ MISMATCH")
    print(f"    CA (CyberAdapt): {ca_collisions}/20 ✓" if ca_collisions == 0 else f"    CA: {ca_collisions}/20 ✗ MISMATCH")
    
    # Verify A1 collisions
    a1_d0 = data.get("A1_false_brake|D0_none", [])
    a1_ca = data.get("A1_false_brake|CA_full", [])
    
    a1_d0_coll = sum(1 for run in a1_d0 if run["collision"])
    a1_ca_coll = sum(1 for run in a1_ca if run["collision"])
    
    print(f"  A1 (false brake) collisions:")
    print(f"    D0: {a1_d0_coll}/20 ✓" if a1_d0_coll == 0 else f"    D0: {a1_d0_coll}/20 ✗ MISMATCH")
    print(f"    CA: {a1_ca_coll}/20 ✓" if a1_ca_coll == 0 else f"    CA: {a1_ca_coll}/20 ✗ MISMATCH")
    
    # Verify detection
    a2_ca_det = sum(1 for run in a2_ca if run["first_det"] is not None)
    print(f"  A2 detection (CA): {a2_ca_det}/20 ✓" if a2_ca_det == 20 else f"    {a2_ca_det}/20 ✗ MISMATCH")
    
    # Verify min gaps
    import statistics
    ca_a2_gaps = [run["min_gap"] for run in a2_ca]
    mean_gap = statistics.mean(ca_a2_gaps)
    print(f"  A2 min gap (CA): {mean_gap:.2f}m (expected ~9.86m) ✓" if abs(mean_gap - 9.86) < 0.1 else f"    {mean_gap:.2f}m ✗ MISMATCH")
    
    # Step 4: Check generated files
    print("\n[4/4] Verifying output files...")
    scenario_results = BASE / "results" / "scenario_results.md"
    
    if scenario_results.exists():
        size = scenario_results.stat().st_size
        print(f"  ✓ scenario_results.md ({size:,} bytes)")
        
        # Check if statistical tests are included
        with open(scenario_results) as f:
            content = f.read()
            if "Statistical Comparison" in content or "p-value" in content:
                print("  ✓ Statistical tests included")
            else:
                print("  ⚠ Statistical tests may not be included")
    else:
        print("  ✗ scenario_results.md not found")
    
    print("\n" + "=" * 70)
    print("VERIFICATION COMPLETE")
    print("=" * 70)
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
