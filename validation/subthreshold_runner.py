"""
Subthreshold Attack Runner.
Executes generated sub-threshold attack scenarios through the real simulator
and collects safety & detection metrics.
"""

import json
import sys
from pathlib import Path
from typing import Dict, List, Optional
import numpy as np

_ROOT = Path(__file__).resolve().parents[1]
_SIM = _ROOT / "sim"
_VAL = _ROOT / "validation"
for p in (_SIM, _VAL):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import sim_integrated
from subthreshold_generator import (
    AttackConfig,
    AttackType,
    SubThresholdAttackGenerator,
    SubthresholdGenerator,
)


class SubthresholdRunner:
    """Execute sub-threshold attacks and measure detection/safety outcomes."""

    def __init__(self, results_path: Optional[str] = None, output_path: Optional[str] = None):
        self.results_path = Path(results_path) if results_path else (_ROOT / "results" / "sim_results.json")
        self.output_path = Path(output_path) if output_path else (_ROOT / "results" / "subthreshold_demo.json")
        self.generator = SubthresholdGenerator()

    def run_single_attack(
        self,
        attack_config: AttackConfig,
        defense_config: str = "CA_full",
        seed: int = 1,
    ) -> Dict:
        """Run a single sub-threshold attack through sim_integrated.run()."""
        gen = SubThresholdAttackGenerator(attack_config)
        res = sim_integrated.run(
            defense_config,
            "L1_normal",
            seed=seed,
            trace=False,
            collect_safety_metrics=True,
            attack_injector=gen.get_attack_signal,
        )

        # Compute cumulative injected bias over the attack window (dt = 0.01s)
        dt = sim_integrated.DT
        steps = int(sim_integrated.T / dt)
        cum_err = sum(abs(gen.get_attack_signal(k * dt)) * dt for k in range(steps))

        detected = res.get("first_det") is not None
        return {
            "run_id": f"{attack_config.attack_type.value}_{attack_config.magnitude}_seed_{seed}",
            "attack_type": attack_config.attack_type.value,
            "severity": float(attack_config.magnitude),
            "defense": defense_config,
            "seed": seed,
            "min_gap": float(res["min_gap"]),
            "collision": bool(res["collision"]),
            "attack_detected": detected,
            "first_det": res.get("first_det"),
            "minw": float(res["minw"]),
            "cumulative_error": float(cum_err),
            "safety_metrics": res.get("safety_metrics", {}),
        }

    def run_attack_suite(
        self,
        attack_types: Optional[List[AttackType]] = None,
        severities: Optional[List[float]] = None,
        num_seeds: int = 3,
        defense_config: str = "CA_full",
    ) -> Dict:
        """Run a suite of sub-threshold attacks across severities and seeds."""
        if attack_types is None:
            attack_types = [AttackType.CONSTANT, AttackType.RAMP, AttackType.SINE]
        if severities is None:
            severities = [0.0, 0.5, 1.0, 1.5]

        configs = self.generator.generate_attack_suite(
            severities=severities,
            attack_types=attack_types,
        )

        runs = []
        for cfg in configs:
            for seed in range(1, num_seeds + 1):
                runs.append(self.run_single_attack(cfg, defense_config=defense_config, seed=seed))

        return {
            "configuration": {
                "dt": sim_integrated.DT,
                "duration": sim_integrated.T,
                "num_vehicles": sim_integrated.N,
                "defense": defense_config,
                "attack_types": [a.value for a in attack_types],
                "severities": severities,
                "num_seeds": num_seeds,
            },
            "num_runs": len(runs),
            "runs": runs,
            "results": runs,
        }

    def save_results(self, results: Dict):
        """Save results to JSON file."""
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.output_path, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2)
        print(f"Results saved to {self.output_path}")

    def print_summary(self, results: Dict):
        """Print summary statistics by attack type and severity."""
        runs = results.get("runs", [])
        print("\n" + "=" * 60)
        print("SUBTHRESHOLD ATTACK TEST SUMMARY")
        print("=" * 60)
        by_type = {}
        for r in runs:
            by_type.setdefault(r["attack_type"], []).append(r)
        for atype, group in sorted(by_type.items()):
            det_rate = sum(1 for r in group if r["attack_detected"]) / len(group)
            coll_rate = sum(1 for r in group if r["collision"]) / len(group)
            avg_gap = float(np.mean([r["min_gap"] for r in group]))
            print(f"  {atype:10s}: runs={len(group)}, det={det_rate:.1%}, coll={coll_rate:.1%}, mean_min_gap={avg_gap:.2f}m")


def main():
    runner = SubthresholdRunner()
    results = runner.run_attack_suite(
        attack_types=[AttackType.CONSTANT, AttackType.RAMP, AttackType.SINE],
        severities=[0.0, 0.5, 1.0, 1.5],
        num_seeds=2,
    )
    runner.save_results(results)
    runner.print_summary(results)
    return results


if __name__ == "__main__":
    main()
