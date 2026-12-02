#!/usr/bin/env python3
"""
Verify ablation studies are complete and paper numbers match simulation data.
"""

import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]

def main():
    print("=" * 80)
    print("ABLATION STUDIES VERIFICATION")
    print("=" * 80)
    print()
    
    # Load simulation results
    sim_results = BASE / "results" / "sim_results.json"
    with open(sim_results) as f:
        data = json.load(f)["main"]
    
    # Paper claims from Table~\ref{tab:abl}
    paper_claims = {
        "D0_none": {
            "A1_min_gap": 8.17,
            "A2_min_gap": -5.87,
            "A3_min_gap": 9.73,
        },
        "CA_full": {
            "A1_min_gap": 10.13,
            "A2_min_gap": 9.86,
            "A3_min_gap": 10.09,
        },
        "CA_norevoke": {  # CA-NR
            "A1_min_gap": 10.06,
            "A2_min_gap": 10.20,
            "A3_min_gap": 10.09,
        },
        "CA_fixedh": {  # CA-FH
            "A1_min_gap": 9.31,
            "A2_min_gap": 6.48,
            "A3_min_gap": 9.29,
        },
        # CA-NC (no consistency check) - needs special handling
    }
    
    print("[1/4] Checking ablation configurations in data...")
    
    ca_configs = set()
    for key in data.keys():
        if "|" in key:
            defense = key.split("|", 1)[1]
            if defense.startswith(("CA_", "D0_")):
                ca_configs.add(defense)
    
    print(f"  Found configurations: {sorted(ca_configs)}")
    print()
    
    # Check if we have the required ablations
    print("[2/4] Verifying required ablation configurations...")
    required = ["D0_none", "CA_full", "CA_norevoke", "CA_fixedh"]
    missing = []
    
    for config in required:
        if config in ca_configs:
            print(f"  ✅ {config}")
        else:
            print(f"  ❌ MISSING: {config}")
            missing.append(config)
    
    # Check for CA_NC (no consistency check)
    if "CA_noconsist" in ca_configs or "CA_NC" in ca_configs:
        print(f"  ✅ CA_NC (no consistency check)")
    else:
        print(f"  ⚠️  CA_NC (no consistency check) - NOT FOUND")
        print(f"      Note: Paper claims CA-NC causes 20/20 A2 collisions")
        print(f"      This may need to be run separately")
    
    print()
    
    # Verify paper numbers match simulation data
    print("[3/4] Verifying paper numbers against simulation data...")
    
    all_match = True
    for config, claims in paper_claims.items():
        print(f"\n  {config}:")
        
        for metric, paper_value in claims.items():
            scenario = metric.replace("_min_gap", "_false_brake").replace("A1", "A1").replace("A2", "A2_false_accel").replace("A3", "A3_stealth_ramp").replace("A1_false_brake", "A1_false_brake")
            if "A1" in metric:
                scenario = "A1_false_brake"
            elif "A2" in metric:
                scenario = "A2_false_accel"
            elif "A3" in metric:
                scenario = "A3_stealth_ramp"
            
            key = f"{scenario}|{config}"
            
            if key not in data:
                print(f"    ❌ {metric}: Data not found for {key}")
                all_match = False
                continue
            
            # Calculate actual value
            runs = data[key]
            actual_gaps = [run["min_gap"] for run in runs]
            actual_mean = sum(actual_gaps) / len(actual_gaps)
            
            # Check if close (within 0.5m tolerance)
            diff = abs(actual_mean - paper_value)
            if diff < 0.5:
                print(f"    ✅ {metric}: Paper={paper_value:.2f}m, Actual={actual_mean:.2f}m (diff={diff:.2f}m)")
            else:
                print(f"    ⚠️  {metric}: Paper={paper_value:.2f}m, Actual={actual_mean:.2f}m (diff={diff:.2f}m)")
                all_match = False
    
    print()
    
    # Check detection rates
    print("[4/4] Verifying detection rates...")
    
    # Paper claims: A1, A2, A3 all detected 20/20 with CA_full
    detection_scenarios = ["A1_false_brake", "A2_false_accel", "A3_stealth_ramp"]
    
    for scenario in detection_scenarios:
        key = f"{scenario}|CA_full"
        if key in data:
            runs = data[key]
            detected = sum(1 for run in runs if run.get("first_det") is not None)
            if detected == 20:
                print(f"  ✅ {scenario}: 20/20 detected")
            else:
                print(f"  ⚠️  {scenario}: {detected}/20 detected (paper claims 20/20)")
                all_match = False
        else:
            print(f"  ❌ {scenario}: Data not found")
            all_match = False
    
    print()
    
    # Summary
    print("=" * 80)
    if all_match and not missing:
        print("✅ ABLATION STUDIES COMPLETE")
        print()
        print("Summary:")
        print("  • All required configurations present")
        print("  • Paper numbers match simulation data")
        print("  • Detection rates verified")
        print()
        print("Status: PAPER ABLATION SECTION VERIFIED ✅")
    elif missing:
        print("⚠️  ABLATION STUDIES INCOMPLETE")
        print()
        print(f"Missing configurations: {', '.join(missing)}")
        print()
        if "CA_NC" not in ca_configs and "CA_noconsist" not in ca_configs:
            print("Note: CA_NC (no consistency check) needs to be run.")
            print("This ablation is mentioned in paper but not in current results.")
            print()
            print("To run CA_NC ablation:")
            print("  1. Check sim/sim.py for CA_noconsist configuration")
            print("  2. Run: cd sim && python sim_integrated.py")
            print("  3. Verify CA_NC results show 20/20 A2 collisions")
    else:
        print("⚠️  ABLATION DATA INCONSISTENCY")
        print()
        print("Some paper numbers don't match simulation data.")
        print("Review warnings above and verify calculations.")
    print("=" * 80)
    
    return 0 if (all_match and not missing) else 1

if __name__ == "__main__":
    sys.exit(main())
