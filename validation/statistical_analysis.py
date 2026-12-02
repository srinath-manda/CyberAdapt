"""
Statistical Analysis Module
Performs hypothesis testing, confidence intervals, and significance analysis on
both main simulation results (sim_results.json) and sub-threshold attack suites.
"""

import json
import numpy as np
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass, field
import scipy.stats as stats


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

METRIC_ALIASES = {
    "gap_m": "min_gap",
    "hw_ns": "mean_headway",
    "hw_s": "mean_headway",
}


@dataclass
class StatisticalTest:
    """Results of a statistical hypothesis test."""
    test_name: str
    statistic: float
    p_value: float
    significant: bool
    alpha: float
    effect_size: Optional[float] = None
    confidence_interval: Optional[Tuple[float, float]] = None
    interpretation: str = ""


@dataclass
class StatisticalTestResult:
    """Detailed result for sub-threshold Welch's t-test and Bonferroni correction."""
    comparison_name: str
    statistic: float
    p_value: float
    p_value_corrected: float
    significant: bool
    alpha: float
    effect_size: float
    effect_size_interpretation: str
    degrees_of_freedom: float = 0.0


@dataclass
class AttackComparison:
    """Pairwise comparison between two sub-threshold attack types."""
    attack_type_a: str
    attack_type_b: str
    metric: str
    mean_a: float
    std_a: float
    n_a: int
    mean_b: float
    std_b: float
    n_b: int
    test_result: StatisticalTestResult


@dataclass
class SeverityAnalysis:
    """Linear regression of a safety metric against attack severity."""
    attack_type: str
    metric: str
    severities: List[float]
    means: List[float]
    stds: List[float]
    slope: float
    intercept: float
    r_squared: float
    p_value: float
    threshold_severity: Optional[float] = None


@dataclass
class DetectionAnalysis:
    """Detection rate and latency breakdown by severity for one attack type."""
    attack_type: str
    total_runs: int
    detected_runs: int
    detection_rate: float
    mean_detection_time: Optional[float] = None
    detection_rate_by_severity: Dict[float, float] = field(default_factory=dict)


def _interpret_cohens_d(d: float) -> str:
    ad = abs(d)
    if ad < 0.2:
        return "negligible"
    if ad < 0.5:
        return "small"
    if ad < 0.8:
        return "medium"
    return "large"


class SubThresholdAnalyzer:
    """Statistical analyzer for sub-threshold Monte Carlo results (Task 11)."""

    def __init__(self, results: Dict[str, Any], alpha: float = 0.05):
        self.results = results
        self.alpha = float(alpha)
        self.runs: List[Dict[str, Any]] = results.get("runs", results.get("results", []))
        self.runs_by_attack: Dict[str, List[Dict[str, Any]]] = {}
        for r in self.runs:
            atype = r.get("attack_type", "unknown")
            self.runs_by_attack.setdefault(atype, []).append(r)

    def extract_metric(self, runs: List[Dict[str, Any]], metric: str) -> np.ndarray:
        vals = []
        for r in runs:
            sm = r.get("safety_metrics", {})
            if metric in sm and sm[metric] is not None:
                vals.append(float(sm[metric]))
            elif metric in r and r[metric] is not None:
                vals.append(float(r[metric]))
        return np.asarray(vals, dtype=float)

    def welch_t_test(
        self,
        group_a: np.ndarray,
        group_b: np.ndarray,
        comparison_name: str = "",
        p_value_corrected: Optional[float] = None,
    ) -> StatisticalTestResult:
        a = np.asarray(group_a, dtype=float)
        b = np.asarray(group_b, dtype=float)
        if len(a) < 2 or len(b) < 2 or (np.std(a, ddof=1) == 0 and np.std(b, ddof=1) == 0):
            stat, p_val = 0.0, 1.0
            df = float(max(1, len(a) + len(b) - 2))
        else:
            stat, p_val = stats.ttest_ind(a, b, equal_var=False)
            va = np.var(a, ddof=1) / len(a)
            vb = np.var(b, ddof=1) / len(b)
            denom = (va ** 2) / (len(a) - 1) + (vb ** 2) / (len(b) - 1)
            df = float(((va + vb) ** 2) / denom) if denom > 0 else float(len(a) + len(b) - 2)

        pooled = np.sqrt((np.var(a, ddof=1) + np.var(b, ddof=1)) / 2.0) if (len(a) > 1 and len(b) > 1) else 0.0
        d = float((np.mean(a) - np.mean(b)) / pooled) if pooled > 0 else 0.0
        p_corr = float(p_val if p_value_corrected is None else p_value_corrected)

        return StatisticalTestResult(
            comparison_name=comparison_name,
            statistic=float(stat),
            p_value=float(p_val),
            p_value_corrected=p_corr,
            significant=bool(p_corr < self.alpha),
            alpha=self.alpha,
            effect_size=d,
            effect_size_interpretation=_interpret_cohens_d(d),
            degrees_of_freedom=df,
        )

    def bonferroni_correction(self, p_values: List[float]) -> List[float]:
        m = max(1, len(p_values))
        return [min(1.0, float(p) * m) for p in p_values]

    def compare_attack_types(
        self,
        attack_type_a: str,
        attack_type_b: str,
        metric: str = "overall_safety_score",
        apply_bonferroni: bool = False,
        num_comparisons: int = 1,
    ) -> AttackComparison:
        runs_a = self.runs_by_attack.get(attack_type_a, [])
        runs_b = self.runs_by_attack.get(attack_type_b, [])
        vals_a = self.extract_metric(runs_a, metric)
        vals_b = self.extract_metric(runs_b, metric)
        res = self.welch_t_test(vals_a, vals_b, f"{attack_type_a} vs {attack_type_b}")
        if apply_bonferroni:
            res.p_value_corrected = min(1.0, res.p_value * max(1, num_comparisons))
            res.significant = bool(res.p_value_corrected < self.alpha)
        return AttackComparison(
            attack_type_a=attack_type_a,
            attack_type_b=attack_type_b,
            metric=metric,
            mean_a=float(np.mean(vals_a)) if len(vals_a) else 0.0,
            std_a=float(np.std(vals_a, ddof=1)) if len(vals_a) > 1 else 0.0,
            n_a=len(vals_a),
            mean_b=float(np.mean(vals_b)) if len(vals_b) else 0.0,
            std_b=float(np.std(vals_b, ddof=1)) if len(vals_b) > 1 else 0.0,
            n_b=len(vals_b),
            test_result=res,
        )

    def compare_all_attack_types(
        self,
        metric: str = "overall_safety_score",
        apply_bonferroni: bool = True,
    ) -> List[AttackComparison]:
        types = sorted(self.runs_by_attack.keys())
        pairs = [(types[i], types[j]) for i in range(len(types)) for j in range(i + 1, len(types))]
        m = max(1, len(pairs))
        return [
            self.compare_attack_types(a, b, metric=metric, apply_bonferroni=apply_bonferroni, num_comparisons=m)
            for a, b in pairs
        ]

    def analyze_severity_effects(
        self,
        attack_type: str,
        metric: str = "overall_safety_score",
        threshold_criterion: float = 80.0,
    ) -> SeverityAnalysis:
        runs = self.runs_by_attack.get(attack_type, [])
        by_sev: Dict[float, List[float]] = {}
        for r in runs:
            sev = float(r.get("severity", 0.0))
            vals = self.extract_metric([r], metric)
            if len(vals):
                by_sev.setdefault(sev, []).append(float(vals[0]))
        sevs = sorted(by_sev.keys())
        means = [float(np.mean(by_sev[s])) for s in sevs]
        stds = [float(np.std(by_sev[s], ddof=1)) if len(by_sev[s]) > 1 else 0.0 for s in sevs]

        x = np.asarray([float(r.get("severity", 0.0)) for r in runs], dtype=float)
        y = self.extract_metric(runs, metric)
        if len(x) >= 2 and np.std(x) > 0:
            slope, intercept, r_val, p_val, _ = stats.linregress(x, y)
            r_sq = float(r_val ** 2)
        else:
            slope, intercept, r_sq, p_val = 0.0, float(np.mean(y)) if len(y) else 0.0, 0.0, 1.0

        thresh_sev = None
        for s, m in zip(sevs, means):
            if m < threshold_criterion:
                thresh_sev = s
                break

        return SeverityAnalysis(
            attack_type=attack_type,
            metric=metric,
            severities=sevs,
            means=means,
            stds=stds,
            slope=float(slope),
            intercept=float(intercept),
            r_squared=r_sq,
            p_value=float(p_val),
            threshold_severity=thresh_sev,
        )

    def analyze_detection_rates(self, attack_type: str) -> DetectionAnalysis:
        runs = self.runs_by_attack.get(attack_type, [])
        total = len(runs)
        det_flags = []
        det_times = []
        by_sev: Dict[float, List[bool]] = {}
        for r in runs:
            sm = r.get("safety_metrics", {})
            det = bool(sm.get("detection_occurred", r.get("attack_detected", False)))
            det_flags.append(det)
            dt_val = sm.get("detection_time", r.get("first_det"))
            if det and dt_val is not None:
                det_times.append(float(dt_val))
            sev = float(r.get("severity", 0.0))
            by_sev.setdefault(sev, []).append(det)

        detected_count = sum(1 for d in det_flags if d)
        by_sev_rate = {s: sum(1 for v in vs if v) / len(vs) for s, vs in sorted(by_sev.items())}
        return DetectionAnalysis(
            attack_type=attack_type,
            total_runs=total,
            detected_runs=detected_count,
            detection_rate=(detected_count / total) if total else 0.0,
            mean_detection_time=float(np.mean(det_times)) if det_times else None,
            detection_rate_by_severity=by_sev_rate,
        )

    def generate_report(self) -> Dict[str, Any]:
        types = sorted(self.runs_by_attack.keys())
        metrics = ["overall_safety_score", "min_gap", "max_jerk"]
        comparisons = {
            m: [vars(c) | {"test_result": vars(c.test_result)} for c in self.compare_all_attack_types(metric=m)]
            for m in metrics
        }
        severities = {
            atype: vars(self.analyze_severity_effects(atype))
            for atype in types
        }
        detections = {
            atype: vars(self.analyze_detection_rates(atype))
            for atype in types
        }
        return {
            "metadata": {
                "alpha": self.alpha,
                "total_runs": len(self.runs),
                "attack_types": types,
            },
            "attack_comparisons": comparisons,
            "severity_analyses": severities,
            "detection_analyses": detections,
        }

    def print_summary(self):
        rep = self.generate_report()
        print("Sub-Threshold Statistical Summary:")
        print(f"  Total runs: {rep['metadata']['total_runs']}")
        for atype, d in rep["detection_analyses"].items():
            print(f"  {atype}: detection={d['detection_rate']:.1%} ({d['detected_runs']}/{d['total_runs']})")


class StatisticalAnalysis:
    """Comprehensive statistical analysis of main simulation results (sim_results.json)."""

    def __init__(self, results_path: str = "results/sim_results.json", alpha: float = 0.05):
        self.results_path = Path(results_path)
        self.alpha = alpha
        with open(self.results_path, encoding="utf-8") as f:
            self.results = json.load(f)

    def filter_runs(
        self,
        scenario: Optional[str] = None,
        config: Optional[str] = None,
        metric: Optional[str] = None,
    ) -> List[Any]:
        scen_key = SCENARIO_ALIASES.get(scenario, scenario) if scenario else None
        cfg_key = CONFIG_ALIASES.get(config, config) if config else None

        if "main" in self.results:
            filtered = []
            for key, rows in self.results["main"].items():
                sc, cf = key.split("|", 1)
                if scen_key and sc != scen_key:
                    continue
                if cfg_key and cf != cfg_key:
                    continue
                for r in rows:
                    row = dict(r)
                    row.setdefault("scenario", sc)
                    row.setdefault("config", cf)
                    row.setdefault("detected", r.get("first_det") is not None)
                    filtered.append(row)
        else:
            filtered = list(self.results.get("runs", []))
            if scen_key:
                filtered = [r for r in filtered if r.get("scenario") in (scenario, scen_key)]
            if cfg_key:
                filtered = [r for r in filtered if r.get("config") in (config, cfg_key)]

        if metric:
            mkey = METRIC_ALIASES.get(metric, metric)
            return [r[mkey] for r in filtered]
        return filtered

    def compute_descriptive_stats(self, data: List[float]) -> Dict:
        arr = np.asarray(data, dtype=float)
        return {
            "n": len(arr),
            "mean": float(np.mean(arr)),
            "std": float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0,
            "sem": float(stats.sem(arr)) if len(arr) > 1 else 0.0,
            "median": float(np.median(arr)),
            "min": float(np.min(arr)),
            "max": float(np.max(arr)),
            "q25": float(np.percentile(arr, 25)),
            "q75": float(np.percentile(arr, 75)),
            "iqr": float(np.percentile(arr, 75) - np.percentile(arr, 25)),
        }

    def confidence_interval(self, data: List[float], confidence: float = 0.95) -> Tuple[float, float]:
        arr = np.asarray(data, dtype=float)
        n = len(arr)
        mean = float(np.mean(arr))
        sem = float(stats.sem(arr)) if n > 1 else 0.0
        if sem == 0.0:
            return (mean, mean)
        ci = stats.t.interval(confidence, df=n - 1, loc=mean, scale=sem)
        return (float(ci[0]), float(ci[1]))

    def paired_t_test(self, data1: List[float], data2: List[float], alternative: str = "two-sided") -> StatisticalTest:
        d1 = np.asarray(data1, dtype=float)
        d2 = np.asarray(data2, dtype=float)
        diff = d1 - d2
        if np.std(diff, ddof=1) == 0:
            statistic, p_value, effect_size = 0.0, 1.0, 0.0
        else:
            statistic, p_value = stats.ttest_rel(d1, d2, alternative=alternative)
            effect_size = float(np.mean(diff) / np.std(diff, ddof=1))
        ci = self.confidence_interval(diff.tolist())
        significant = bool(p_value < self.alpha)
        interp = f"Samples differ significantly (p={p_value:.4e})" if significant else f"No significant difference (p={p_value:.4f})"
        return StatisticalTest(
            test_name="Paired t-test",
            statistic=float(statistic),
            p_value=float(p_value),
            significant=significant,
            alpha=self.alpha,
            effect_size=effect_size,
            confidence_interval=ci,
            interpretation=interp,
        )

    def independent_t_test(
        self,
        data1: List[float],
        data2: List[float],
        alternative: str = "two-sided",
        equal_var: bool = False,
    ) -> StatisticalTest:
        d1 = np.asarray(data1, dtype=float)
        d2 = np.asarray(data2, dtype=float)
        statistic, p_value = stats.ttest_ind(d1, d2, alternative=alternative, equal_var=equal_var)
        pooled_std = np.sqrt(
            ((len(d1) - 1) * np.var(d1, ddof=1) + (len(d2) - 1) * np.var(d2, ddof=1))
            / max(1, len(d1) + len(d2) - 2)
        )
        effect_size = float((np.mean(d1) - np.mean(d2)) / pooled_std) if pooled_std > 0 else 0.0
        significant = bool(p_value < self.alpha)
        interp = f"Groups differ significantly (p={p_value:.4e})" if significant else f"No significant difference (p={p_value:.4f})"
        return StatisticalTest(
            test_name="Welch t-test" if not equal_var else "Independent t-test",
            statistic=float(statistic),
            p_value=float(p_value),
            significant=significant,
            alpha=self.alpha,
            effect_size=effect_size,
            interpretation=interp,
        )

    def anova_one_way(self, groups: List[List[float]], group_names: Optional[List[str]] = None) -> StatisticalTest:
        statistic, p_value = stats.f_oneway(*groups)
        all_data = np.concatenate(groups)
        grand_mean = np.mean(all_data)
        ss_total = np.sum((all_data - grand_mean) ** 2)
        ss_between = sum(len(g) * (np.mean(g) - grand_mean) ** 2 for g in groups)
        eta_squared = float(ss_between / ss_total) if ss_total > 0 else 0.0
        significant = bool(p_value < self.alpha)
        interp = f"Groups differ significantly (p={p_value:.4e}, eta^2={eta_squared:.3f})" if significant else f"No significant difference (p={p_value:.4f})"
        return StatisticalTest(
            test_name="One-way ANOVA",
            statistic=float(statistic),
            p_value=float(p_value),
            significant=significant,
            alpha=self.alpha,
            effect_size=eta_squared,
            interpretation=interp,
        )

    def compare_configs_by_scenario(
        self, scenario: str, config1: str, config2: str, metric: str = "min_gap"
    ) -> StatisticalTest:
        data1 = self.filter_runs(scenario=scenario, config=config1, metric=metric)
        data2 = self.filter_runs(scenario=scenario, config=config2, metric=metric)
        return self.independent_t_test(data1, data2, equal_var=False)

    def analyze_scenario_robustness(self, scenario: str) -> Dict:
        configs = ["D0_none", "CA_full", "CA_norevoke", "CA_fixedh"]
        results = {"scenario": scenario, "gap_analysis": {}, "hw_analysis": {}, "detection_analysis": {}}
        gap_groups = [self.filter_runs(scenario=scenario, config=c, metric="min_gap") for c in configs]
        results["gap_analysis"]["anova"] = self.anova_one_way(gap_groups, configs)
        results["gap_analysis"]["descriptive"] = {c: self.compute_descriptive_stats(g) for c, g in zip(configs, gap_groups)}
        results["gap_analysis"]["pairwise"] = {
            f"D0_vs_{c}": self.compare_configs_by_scenario(scenario, "D0_none", c, "min_gap")
            for c in ["CA_full", "CA_norevoke", "CA_fixedh"]
        }
        hw_groups = [self.filter_runs(scenario=scenario, config=c, metric="mean_headway") for c in configs]
        results["hw_analysis"]["anova"] = self.anova_one_way(hw_groups, configs)
        results["hw_analysis"]["descriptive"] = {c: self.compute_descriptive_stats(g) for c, g in zip(configs, hw_groups)}
        for c in configs:
            runs = self.filter_runs(scenario=scenario, config=c)
            detected = sum(1 for r in runs if r["detected"])
            total = len(runs)
            results["detection_analysis"][c] = {"detected": detected, "total": total, "rate": detected / total if total else 0.0}
        return results

    def full_statistical_report(self) -> Dict:
        scenarios = ["A1_false_brake", "A2_false_accel", "A3_stealth_ramp"]
        report = {
            "metadata": {"alpha": self.alpha, "scenarios": scenarios},
            "scenario_analyses": {sc: self.analyze_scenario_robustness(sc) for sc in scenarios},
        }
        return report

    def save_report(self, report: Dict, output_path: str = "results/statistical_analysis.json"):
        out = Path(output_path)

        def convert_test(obj):
            if isinstance(obj, StatisticalTest):
                return vars(obj)
            if isinstance(obj, dict):
                return {k: convert_test(v) for k, v in obj.items()}
            if isinstance(obj, list):
                return [convert_test(i) for i in obj]
            return obj

        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            json.dump(convert_test(report), f, indent=2)
        print(f"Statistical analysis saved to {out}")


def main():
    analyzer = StatisticalAnalysis()
    report = analyzer.full_statistical_report()
    analyzer.save_report(report)
    return report


if __name__ == "__main__":
    main()
