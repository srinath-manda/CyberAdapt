import json
import statistics
from pathlib import Path

BASE = Path(__file__).resolve().parent
RESULTS = BASE.parent / "results"
INPUT = RESULTS / "sim_results.json"
OUTPUT = RESULTS / "scenario_results.md"

# Try to import scipy for statistical tests
try:
    from scipy import stats as scipy_stats
    import numpy as np
    HAS_SCIPY = True
except ImportError:
    HAS_SCIPY = False
    print("Warning: scipy not available, skipping statistical significance tests")

SCENARIOS = [
    ("L1_normal", "Normal driving with the leader sinusoid."),
    ("L2_legit_brake", "Severe legitimate leader braking, reaching -6 m/s^2."),
    ("L3_moderate_brake", "Moderate legitimate leader braking, reaching -3.5 m/s^2."),
    ("A1_false_brake", "Insider reports false -6 m/s^2 acceleration."),
    ("A2_false_accel", "Insider reports false +3 m/s^2 acceleration."),
    ("A3_stealth_ramp", "Insider ramps reported acceleration while reporting truthful speed."),
    ("A4_replay", "Recorded braking packets are replayed; metrics begin at t=55 s."),
    ("A5_forged", "Outsider injects packets without valid credentials."),
]
VARIANTS = [
    ("D0_none", "No protection"),
    ("D1_crypto", "Crypto gate only"),
    ("D2_binary_hnom", "Binary switch, nominal headway"),
    ("D2b_binary_hfail", "Binary switch, fail-safe headway"),
    ("CA_full", "CyberAdapt"),
    ("CA_norevoke", "CyberAdapt without revocation"),
    ("CA_fixedh", "CyberAdapt without dynamic headway"),
]


def mean(rows, key):
    return statistics.mean(row[key] for row in rows)


def compute_statistical_significance(d0_gaps, ca_gaps):
    """Compute t-test and effect size comparing D0 vs CA"""
    if not HAS_SCIPY or len(d0_gaps) < 2 or len(ca_gaps) < 2:
        return None
    
    # Welch's t-test (unequal variances)
    t_stat, p_value = scipy_stats.ttest_ind(ca_gaps, d0_gaps, equal_var=False)
    
    # Cohen's d effect size
    pooled_std = np.sqrt((np.std(d0_gaps, ddof=1)**2 + np.std(ca_gaps, ddof=1)**2) / 2)
    cohen_d = (np.mean(ca_gaps) - np.mean(d0_gaps)) / pooled_std if pooled_std > 0 else 0.0
    
    # Significance stars
    if p_value < 0.001:
        sig = "***"
    elif p_value < 0.01:
        sig = "**"
    elif p_value < 0.05:
        sig = "*"
    else:
        sig = "ns"
    
    return {
        't': t_stat,
        'p': p_value,
        'd': cohen_d,
        'sig': sig
    }


def generate_report():
    data = json.loads(INPUT.read_text(encoding="utf-8"))
    lines = [
        "# CyberAdapt simulation results",
        "",
        "Generated from `sim_results.json`. Each defense/scenario cell summarizes 20 seeds of the custom eight-vehicle simulator; results are not SUMO or real-road validation.",
        "",
        "The unified CyberAdapt variants use radar-corroborated jerk evidence and reported-acceleration/speed consistency checks. `CA_norevoke` and `CA_fixedh` disable revocation and dynamic headway respectively. The simulator models credential acceptance with flags; it does not invoke the native Rust gate.",
        "",
        "The default jerk limit is 10 m/s^3, the lowest swept value with no L2 false revocations or collisions while retaining detection in A1 and A3. This was selected using the scripted scenarios in this evaluation; it is not an out-of-sample safety threshold.",
        "",
        "A negative minimum gap denotes vehicle overlap in this model. Mean minimum gap is shown with sample standard deviation; collision counts are out of 20. Minimum speed and mean time gap are averages over seeds. Detection/revocation show event counts.",
        "",
    ]
    
    # Collect statistical comparisons for attack scenarios
    if HAS_SCIPY:
        lines.extend([
            "## Statistical Significance (D0 vs CyberAdapt)",
            "",
            "Welch's t-test comparing minimum gap between No protection (D0) and CyberAdapt (CA) for attack scenarios.",
            "Significance levels: *** p<0.001, ** p<0.01, * p<0.05, ns = not significant.",
            "",
            "| Scenario | D0 Mean Gap | CA Mean Gap | Δ Gap | t-statistic | p-value | Cohen's d | Sig |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ])
        
        for scenario, _ in SCENARIOS:
            if scenario.startswith("A"):  # Only attack scenarios
                try:
                    d0_rows = data["main"][f"{scenario}|D0_none"]
                    ca_rows = data["main"][f"{scenario}|CA_full"]
                    d0_gaps = [row["min_gap"] for row in d0_rows]
                    ca_gaps = [row["min_gap"] for row in ca_rows]
                    
                    stats_result = compute_statistical_significance(d0_gaps, ca_gaps)
                    if stats_result:
                        delta = statistics.mean(ca_gaps) - statistics.mean(d0_gaps)
                        lines.append(
                            f"| {scenario} | {statistics.mean(d0_gaps):.2f} | "
                            f"{statistics.mean(ca_gaps):.2f} | {delta:+.2f} | "
                            f"{stats_result['t']:.2f} | {stats_result['p']:.2e} | "
                            f"{stats_result['d']:.2f} | {stats_result['sig']} |"
                        )
                except (KeyError, ValueError):
                    pass
        
        lines.append("")

    for scenario, description in SCENARIOS:
        lines.extend(
            [
                f"## {scenario}",
                "",
                description,
                "",
                "| Defense | Collisions | Mean min gap (m) | Mean min speed (m/s) | Mean time gap (s) | Detection/revocation |",
                "|---|---:|---:|---:|---:|---:|",
            ]
        )
        for variant, label in VARIANTS:
            rows = data["main"][f"{scenario}|{variant}"]
            gap_values = [row["min_gap"] for row in rows]
            collisions = sum(bool(row["collision"]) for row in rows)
            detections = sum(row["first_det"] is not None for row in rows)
            revocations = sum(row["rev"] is not None for row in rows)
            lines.append(
                f"| {label} | {collisions}/20 | "
                f"{statistics.mean(gap_values):.2f} +/- {statistics.stdev(gap_values):.2f} | "
                f"{mean(rows, 'vmin'):.2f} | {mean(rows, 'mean_headway'):.2f} | "
                f"{detections}/{revocations} |"
            )
        lines.append("")

    lines.extend(
        [
            "## Jerk-limit sensitivity",
            "",
            "| J limit (m/s^3) | L2 min weight | L2 collisions/revocations | L3 min weight | L3 revocations | A1 detected |",
            "|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for jerk in ("3.0", "6.0", "10.0", "15.0"):
        l2 = data["jsweep"][f"{jerk}|L2_legit_brake"]
        l3 = data["jsweep"][f"{jerk}|L3_moderate_brake"]
        a1 = data["jsweep"][f"{jerk}|A1_false_brake"]
        collisions = sum(bool(row["collision"]) for row in l2)
        revocations = sum(row["rev"] is not None for row in l2)
        l3_revocations = sum(row["rev"] is not None for row in l3)
        a1_detections = sum(row["first_det"] is not None for row in a1)
        lines.append(
            f"| {float(jerk):.0f} | {mean(l2, 'minw'):.2f} | "
            f"{collisions}/{revocations} | {mean(l3, 'minw'):.2f} | "
            f"{l3_revocations}/20 | {a1_detections}/20 |"
        )

    OUTPUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT}")
    if HAS_SCIPY:
        print("Statistical significance tests included")
    else:
        print("Install scipy for statistical significance tests: pip install scipy numpy")



    data = json.loads(INPUT.read_text(encoding="utf-8"))
    lines = [
        "# CyberAdapt simulation results",
        "",
        "Generated from `sim_results.json`. Each defense/scenario cell summarizes 20 seeds of the custom eight-vehicle simulator; results are not SUMO or real-road validation.",
        "",
        "The unified CyberAdapt variants use radar-corroborated jerk evidence and reported-acceleration/speed consistency checks. `CA_norevoke` and `CA_fixedh` disable revocation and dynamic headway respectively. The simulator models credential acceptance with flags; it does not invoke the native Rust gate.",
        "",
        "The default jerk limit is 10 m/s^3, the lowest swept value with no L2 false revocations or collisions while retaining detection in A1 and A3. This was selected using the scripted scenarios in this evaluation; it is not an out-of-sample safety threshold.",
        "",
        "A negative minimum gap denotes vehicle overlap in this model. Mean minimum gap is shown with sample standard deviation; collision counts are out of 20. Minimum speed and mean time gap are averages over seeds. Detection/revocation show event counts.",
        "",
    ]

    for scenario, description in SCENARIOS:
        lines.extend(
            [
                f"## {scenario}",
                "",
                description,
                "",
                "| Defense | Collisions | Mean min gap (m) | Mean min speed (m/s) | Mean time gap (s) | Detection/revocation |",
                "|---|---:|---:|---:|---:|---:|",
            ]
        )
        for variant, label in VARIANTS:
            rows = data["main"][f"{scenario}|{variant}"]
            gap_values = [row["min_gap"] for row in rows]
            collisions = sum(bool(row["collision"]) for row in rows)
            detections = sum(row["first_det"] is not None for row in rows)
            revocations = sum(row["rev"] is not None for row in rows)
            lines.append(
                f"| {label} | {collisions}/20 | "
                f"{statistics.mean(gap_values):.2f} +/- {statistics.stdev(gap_values):.2f} | "
                f"{mean(rows, 'vmin'):.2f} | {mean(rows, 'mean_headway'):.2f} | "
                f"{detections}/{revocations} |"
            )
        lines.append("")

    lines.extend(
        [
            "## Jerk-limit sensitivity",
            "",
            "| J limit (m/s^3) | L2 min weight | L2 collisions/revocations | L3 min weight | L3 revocations | A1 detected |",
            "|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for jerk in ("3.0", "6.0", "10.0", "15.0"):
        l2 = data["jsweep"][f"{jerk}|L2_legit_brake"]
        l3 = data["jsweep"][f"{jerk}|L3_moderate_brake"]
        a1 = data["jsweep"][f"{jerk}|A1_false_brake"]
        collisions = sum(bool(row["collision"]) for row in l2)
        revocations = sum(row["rev"] is not None for row in l2)
        l3_revocations = sum(row["rev"] is not None for row in l3)
        a1_detections = sum(row["first_det"] is not None for row in a1)
        lines.append(
            f"| {float(jerk):.0f} | {mean(l2, 'minw'):.2f} | "
            f"{collisions}/{revocations} | {mean(l3, 'minw'):.2f} | "
            f"{l3_revocations}/20 | {a1_detections}/20 |"
        )

    OUTPUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    generate_report()
