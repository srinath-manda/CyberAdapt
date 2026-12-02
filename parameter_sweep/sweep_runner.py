"""
Parameter Sweep Runner
Executes parameter sweeps and collects results.
Part of Phase 4: Parameter Sweep Framework
"""

import json
import time
import numpy as np
from pathlib import Path
from typing import Dict, List, Callable, Optional, Any
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass, asdict
import sys

sys.path.append(str(Path(__file__).parent.parent / "sim"))
sys.path.append(str(Path(__file__).parent.parent / "validation"))

import sim
from parameter_grid import ParameterGrid
from safety_metrics import SafetyMetrics


@dataclass
class SweepResult:
    """Result from a single parameter configuration"""
    config_id: int
    parameters: Dict[str, Any]
    metrics: Dict[str, float]
    success: bool
    error: Optional[str] = None
    runtime: float = 0.0


class SweepRunner:
    """
    Executes parameter sweeps and collects results.
    """
    
    def __init__(self, output_dir: str = "results/parameter_sweep"):
        """
        Initialize sweep runner.
        
        Args:
            output_dir: Directory to save sweep results
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.safety_metrics = SafetyMetrics()
    
    def run_single_config(
        self,
        config_id: int,
        parameters: Dict[str, Any],
        num_runs: int = 1
    ) -> SweepResult:
        """
        Run simulation with a single parameter configuration.
        
        Args:
            config_id: Unique configuration identifier
            parameters: Parameter dictionary
            num_runs: Number of replications per config
        
        Returns:
            SweepResult with aggregated metrics
        """
        start_time = time.time()
        
        try:
            # Extract simulation parameters
            scen_map = {
                "L1": "L1_normal", "L2": "L2_legit_brake", "L3": "L3_moderate_brake",
                "A1": "A1_false_brake", "A2": "A2_false_accel", "A3": "A3_stealth_ramp",
                "A4": "A4_replay", "A5": "A5_forged",
            }
            cfg_map = {
                "D0": "D0_none", "D1": "D1_crypto", "D2": "D2_binary_hnom",
                "D2b": "D2b_binary_hfail", "CA": "CA_full", "CA-NR": "CA_norevoke",
                "CA-FH": "CA_fixedh", "CA-NC": "CA_noconsist",
            }
            raw_scen = parameters.get("scenario", "A1")
            raw_cfg = parameters.get("config", "D0")
            scenario = scen_map.get(raw_scen, raw_scen)
            config_type = cfg_map.get(raw_cfg, raw_cfg)
            d_safe = parameters.get("d_safe", 2.0)

            # Run multiple replications
            all_metrics = []

            for run in range(num_runs):
                seed = config_id * 1000 + run + 1

                # Run simulation using sim.run() (returns Dict)
                res = sim.run(config_type, scenario, seed, trace=False)
                gap_m = float(res["min_gap"])
                hw_s = float(res.get("mean_headway", 0.0))

                # Compute metrics
                run_metrics = {
                    "gap_mean": gap_m,
                    "gap_std": 0.0,
                    "gap_min": gap_m,
                    "hw_mean": hw_s,
                    "hw_std": 0.0,
                    "collision": int(bool(res["collision"])),
                    "detected": int(res.get("first_det") is not None),
                    "unsafe_count": int(gap_m < d_safe),
                }

                all_metrics.append(run_metrics)
            
            # Aggregate across runs
            aggregated = {}
            for key in all_metrics[0].keys():
                values = [m[key] for m in all_metrics]
                aggregated[key] = float(np.mean(values))
                if num_runs > 1:
                    aggregated[f"{key}_std"] = float(np.std(values))
            
            runtime = time.time() - start_time
            
            return SweepResult(
                config_id=config_id,
                parameters=parameters,
                metrics=aggregated,
                success=True,
                runtime=runtime
            )
        
        except Exception as e:
            runtime = time.time() - start_time
            return SweepResult(
                config_id=config_id,
                parameters=parameters,
                metrics={},
                success=False,
                error=str(e),
                runtime=runtime
            )
    
    def run_sweep(
        self,
        configurations: List[Dict[str, Any]],
        num_runs_per_config: int = 1,
        parallel: bool = True,
        max_workers: Optional[int] = None,
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> List[SweepResult]:
        """
        Run parameter sweep across all configurations.
        
        Args:
            configurations: List of parameter dictionaries
            num_runs_per_config: Number of replications per configuration
            parallel: Whether to run in parallel
            max_workers: Maximum parallel workers (None = CPU count)
            progress_callback: Optional callback(completed, total)
        
        Returns:
            List of SweepResult objects
        """
        total_configs = len(configurations)
        results = []
        
        print(f"Running sweep: {total_configs} configurations, "
              f"{num_runs_per_config} runs each")
        print(f"Total simulations: {total_configs * num_runs_per_config}")
        
        if parallel:
            # Parallel execution
            with ProcessPoolExecutor(max_workers=max_workers) as executor:
                futures = {
                    executor.submit(
                        self.run_single_config,
                        config_id,
                        config,
                        num_runs_per_config
                    ): config_id
                    for config_id, config in enumerate(configurations)
                }
                
                completed = 0
                for future in as_completed(futures):
                    result = future.result()
                    results.append(result)
                    
                    completed += 1
                    if progress_callback:
                        progress_callback(completed, total_configs)
                    
                    if completed % 10 == 0:
                        print(f"Progress: {completed}/{total_configs} "
                              f"({100*completed/total_configs:.1f}%)")
        
        else:
            # Sequential execution
            for config_id, config in enumerate(configurations):
                result = self.run_single_config(config_id, config, num_runs_per_config)
                results.append(result)
                
                if progress_callback:
                    progress_callback(config_id + 1, total_configs)
                
                if (config_id + 1) % 10 == 0:
                    print(f"Progress: {config_id+1}/{total_configs} "
                          f"({100*(config_id+1)/total_configs:.1f}%)")
        
        return results
    
    def save_results(
        self,
        results: List[SweepResult],
        filename: str = "sweep_results.json"
    ):
        """Save sweep results to JSON"""
        output_path = self.output_dir / filename
        
        # Convert to serializable format
        serializable = {
            "metadata": {
                "num_configs": len(results),
                "num_successful": sum(1 for r in results if r.success),
                "num_failed": sum(1 for r in results if not r.success),
                "total_runtime": sum(r.runtime for r in results)
            },
            "results": [asdict(r) for r in results]
        }
        
        with open(output_path, 'w') as f:
            json.dump(serializable, f, indent=2)
        
        print(f"\nResults saved to {output_path}")
    
    def analyze_sweep(self, results: List[SweepResult]) -> Dict:
        """
        Analyze sweep results to identify trends and optimal configurations.
        
        Args:
            results: List of sweep results
        
        Returns:
            Analysis dictionary
        """
        successful = [r for r in results if r.success]
        
        if not successful:
            return {"error": "No successful runs"}
        
        # Find best configurations by different metrics (largest minimum gap = safest)
        best_gap = max(successful, key=lambda r: r.metrics.get("gap_mean", float("-inf")))
        best_hw = max(successful, key=lambda r: r.metrics.get("hw_mean", 0.0))
        safest = min(successful, key=lambda r: r.metrics.get("unsafe_count", float("inf")))
        
        # Analyze by scenario
        scenario_stats = {}
        for scenario in ["A1", "A2", "A3"]:
            scenario_results = [
                r for r in successful
                if r.parameters.get("scenario") == scenario
            ]
            
            if scenario_results:
                scenario_stats[scenario] = {
                    "num_configs": len(scenario_results),
                    "avg_gap": float(np.mean([r.metrics["gap_mean"] for r in scenario_results])),
                    "avg_hw": float(np.mean([r.metrics["hw_mean"] for r in scenario_results])),
                    "collision_rate": sum(r.metrics.get("collision", 0) for r in scenario_results) / len(scenario_results)
                }
        
        # Analyze by configuration type
        config_stats = {}
        for config_type in ["D0", "CA", "CA-NR", "CA-FH"]:
            config_results = [
                r for r in successful
                if r.parameters.get("config") == config_type
            ]
            
            if config_results:
                config_stats[config_type] = {
                    "num_configs": len(config_results),
                    "avg_gap": float(np.mean([r.metrics["gap_mean"] for r in config_results])),
                    "avg_hw": float(np.mean([r.metrics["hw_mean"] for r in config_results])),
                    "collision_rate": sum(r.metrics.get("collision", 0) for r in config_results) / len(config_results)
                }
        
        return {
            "summary": {
                "total_configs": len(results),
                "successful": len(successful),
                "failed": len(results) - len(successful)
            },
            "best_configurations": {
                "best_gap": {
                    "config_id": best_gap.config_id,
                    "parameters": best_gap.parameters,
                    "gap_mean": best_gap.metrics["gap_mean"]
                },
                "best_hw": {
                    "config_id": best_hw.config_id,
                    "parameters": best_hw.parameters,
                    "hw_mean": best_hw.metrics["hw_mean"]
                },
                "safest": {
                    "config_id": safest.config_id,
                    "parameters": safest.parameters,
                    "unsafe_count": safest.metrics["unsafe_count"]
                }
            },
            "scenario_analysis": scenario_stats,
            "config_analysis": config_stats
        }
    
    def save_analysis(self, analysis: Dict, filename: str = "sweep_analysis.json"):
        """Save analysis results"""
        output_path = self.output_dir / filename
        
        with open(output_path, 'w') as f:
            json.dump(analysis, f, indent=2)
        
        print(f"Analysis saved to {output_path}")


def main():
    """Test parameter sweep runner"""
    
    # Create small test grid
    grid = ParameterGrid()
    grid.add_parameter("scenario", "list", ["A1", "A2"])
    grid.add_parameter("config", "list", ["D0", "CA"])
    grid.add_parameter("l_ego", "list", [5.0])
    grid.add_parameter("l_lead", "list", [5.0])
    grid.add_parameter("d_safe", "list", [10.0])
    grid.add_parameter("v_ego", "list", [20.0])
    grid.add_fixed("dt", 0.1)
    grid.add_fixed("noise_std", 0.001)
    grid.add_fixed("duration", 50.0)  # Shorter for testing
    
    configurations = grid.generate_grid()
    print(f"Generated {len(configurations)} test configurations")
    
    # Run sweep
    runner = SweepRunner(output_dir="results/parameter_sweep_test")
    results = runner.run_sweep(
        configurations,
        num_runs_per_config=2,
        parallel=False  # Sequential for testing
    )
    
    # Save results
    runner.save_results(results, "test_sweep_results.json")
    
    # Analyze
    analysis = runner.analyze_sweep(results)
    runner.save_analysis(analysis, "test_sweep_analysis.json")
    
    # Print summary
    print("\n" + "="*60)
    print("SWEEP SUMMARY")
    print("="*60)
    print(f"Total configurations: {analysis['summary']['total_configs']}")
    print(f"Successful: {analysis['summary']['successful']}")
    print(f"Failed: {analysis['summary']['failed']}")
    
    print("\nBest gap configuration:")
    best_gap = analysis['best_configurations']['best_gap']
    print(f"  Config ID: {best_gap['config_id']}")
    print(f"  Gap mean: {best_gap['gap_mean']:.2f}m")
    print(f"  Parameters: {best_gap['parameters']}")


if __name__ == "__main__":
    main()
