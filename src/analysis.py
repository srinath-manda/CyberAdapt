"""
Statistical Analysis - Helpers for loading, normalizing, and comparing simulation results.
"""

import json
import numpy as np
from scipy import stats
from typing import Dict, List, Optional


SCENARIO_ALIASES = {
    "L1": "L1_normal",
    "L2": "L2_legit_brake",
    "L3": "L3_moderate_brake",
    "A1": "A1_false_brake",
    "A2": "A2_false_accel",
    "A3": "A3_stealth_ramp",
    "A4": "A4_replay",
    "A5": "A5_forged",
}
FULL_TO_SHORT_SCENARIO = {v: k for k, v in SCENARIO_ALIASES.items()}

CONFIG_ALIASES = {
    "D0": "D0_none",
    "D1": "D1_crypto",
    "D2": "D2_binary_hnom",
    "D2b": "D2b_binary_hfail",
    "CA": "CA_full",
    "CA-NR": "CA_norevoke",
    "CA-FH": "CA_fixedh",
    "CA-NC": "CA_noconsist",
}
FULL_TO_SHORT_CONFIG = {v: k for k, v in CONFIG_ALIASES.items()}


def normalize_results(raw: Dict) -> Dict:
    """Ensure loaded results expose normalized 'runs' alongside 'main'/'jsweep'."""
    if "runs" in raw and isinstance(raw["runs"], list):
        return raw

    runs: List[Dict] = []
    main_map = raw.get("main", {})
    for key, rows in main_map.items():
        if "|" not in key:
            continue
        scen_full, cfg_full = key.split("|", 1)
        scen_short = FULL_TO_SHORT_SCENARIO.get(scen_full, scen_full)
        cfg_short = FULL_TO_SHORT_CONFIG.get(cfg_full, cfg_full)
        for idx, row in enumerate(rows, start=1):
            norm = dict(row)
            norm["scenario"] = scen_short
            norm["scenario_full"] = scen_full
            norm["config"] = cfg_short
            norm["config_full"] = cfg_full
            norm["seed"] = row.get("seed", idx)
            norm["gap_m"] = float(row.get("min_gap", row.get("gap_m", 0.0)))
            norm["hw_s"] = float(row.get("mean_headway", row.get("hw_s", 0.0)))
            norm["detected"] = row.get("first_det") is not None if "first_det" in row else bool(row.get("detected", False))
            runs.append(norm)

    out = dict(raw)
    out["runs"] = runs
    return out


def load_results(filepath: str = "results/sim_results.json") -> Dict:
    """Load simulation results from JSON file and attach normalized 'runs'."""
    with open(filepath, encoding="utf-8") as f:
        raw = json.load(f)
    return normalize_results(raw)


def filter_runs(results: Dict, scenario: Optional[str] = None, config: Optional[str] = None) -> List[Dict]:
    """Filter simulation runs by short or full scenario/configuration name."""
    norm = normalize_results(results)
    runs = norm["runs"]

    if scenario:
        scen_full = SCENARIO_ALIASES.get(scenario, scenario)
        scen_short = FULL_TO_SHORT_SCENARIO.get(scenario, scenario)
        runs = [
            r for r in runs
            if r.get("scenario") in (scenario, scen_short)
            or r.get("scenario_full") in (scenario, scen_full)
        ]

    if config:
        cfg_full = CONFIG_ALIASES.get(config, config)
        cfg_short = FULL_TO_SHORT_CONFIG.get(config, config)
        runs = [
            r for r in runs
            if r.get("config") in (config, cfg_short)
            or r.get("config_full") in (config, cfg_full)
        ]

    return runs


def compare_configs(results: Dict, scenario: str, config1: str, config2: str,
                    metric: str = "gap_m") -> Dict:
    """Compare two defense configurations on a scenario via paired t-test & Cohen's d."""
    runs1 = filter_runs(results, scenario, config1)
    runs2 = filter_runs(results, scenario, config2)
    if not runs1 or not runs2:
        raise ValueError(f"Missing runs for {scenario}: {config1}={len(runs1)}, {config2}={len(runs2)}")

    data1 = [float(r[metric]) for r in runs1]
    data2 = [float(r[metric]) for r in runs2]

    t_stat, p_value = stats.ttest_rel(data1, data2)
    diff = np.array(data1) - np.array(data2)
    std_diff = float(np.std(diff))
    effect_size = float(np.mean(diff) / std_diff) if std_diff > 1e-12 else 0.0

    return {
        "config1": config1,
        "config2": config2,
        "scenario": scenario,
        "metric": metric,
        "mean1": float(np.mean(data1)),
        "mean2": float(np.mean(data2)),
        "difference": float(np.mean(data1) - np.mean(data2)),
        "t_statistic": float(t_stat) if not np.isnan(t_stat) else 0.0,
        "p_value": float(p_value) if not np.isnan(p_value) else 1.0,
        "significant": bool(p_value < 0.05) if not np.isnan(p_value) else False,
        "effect_size": effect_size,
    }


def summary_by_scenario(results: Dict) -> Dict:
    """Generate summary statistics across scenarios and defense configurations."""
    scenarios = ["L1", "L2", "L3", "A1", "A2", "A3", "A4", "A5"]
    configs = ["D0", "D1", "D2", "D2b", "CA", "CA-NR", "CA-FH", "CA-NC"]

    summary = {}
    for scenario in scenarios:
        scen_dict = {}
        for config in configs:
            runs = filter_runs(results, scenario, config)
            if runs:
                gaps = [r["gap_m"] for r in runs]
                hws = [r["hw_s"] for r in runs]
                detected = sum(1 for r in runs if r["detected"])
                collisions = sum(1 for r in runs if r.get("collision", False))
                scen_dict[config] = {
                    "gap_mean": float(np.mean(gaps)),
                    "gap_std": float(np.std(gaps)),
                    "hw_mean": float(np.mean(hws)),
                    "hw_std": float(np.std(hws)),
                    "detection_rate": detected / len(runs),
                    "collision_rate": collisions / len(runs),
                    "num_runs": len(runs),
                }
        if scen_dict:
            summary[scenario] = scen_dict
    return summary


def print_comparison(comparison: Dict):
    """Print comparison results in readable format."""
    print(f"\nComparison: {comparison['config1']} vs {comparison['config2']}")
    print(f"Scenario: {comparison['scenario']}, Metric: {comparison['metric']}")
    print(f"  {comparison['config1']}: {comparison['mean1']:.2f}")
    print(f"  {comparison['config2']}: {comparison['mean2']:.2f}")
    print(f"  Difference: {comparison['difference']:.2f}")
    print(f"  t-statistic: {comparison['t_statistic']:.3f}")
    print(f"  p-value: {comparison['p_value']:.4f}")
    print(f"  Significant: {'YES' if comparison['significant'] else 'NO'}")
    print(f"  Effect size: {comparison['effect_size']:.3f}")
