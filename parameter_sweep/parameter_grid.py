"""
Parameter Grid Generator
Generates parameter combinations for systematic exploration.
Part of Phase 4: Parameter Sweep Framework
"""

import numpy as np
from typing import Dict, List, Any, Union, Optional
from dataclasses import dataclass
from itertools import product
import json
from pathlib import Path


@dataclass
class ParameterSpec:
    """Specification for a single parameter"""
    name: str
    type: str  # "range", "list", "logrange", "fixed"
    values: Union[List[Any], tuple]  # List of values or (min, max, num_points) for range
    description: str = ""
    
    def generate_values(self) -> List[Any]:
        """Generate list of values based on specification"""
        if self.type == "fixed":
            return [self.values]
        
        elif self.type == "list":
            return list(self.values)
        
        elif self.type == "range":
            # values = (min, max, num_points)
            return list(np.linspace(self.values[0], self.values[1], self.values[2]))
        
        elif self.type == "logrange":
            # values = (min, max, num_points)
            return list(np.logspace(
                np.log10(self.values[0]),
                np.log10(self.values[1]),
                self.values[2]
            ))
        
        else:
            raise ValueError(f"Unknown parameter type: {self.type}")


class ParameterGrid:
    """
    Generates grid of parameter combinations for systematic exploration.
    """
    
    def __init__(self):
        """Initialize parameter grid"""
        self.parameters: Dict[str, ParameterSpec] = {}
        self.fixed_params: Dict[str, Any] = {}
    
    def add_parameter(
        self,
        name: str,
        param_type: str,
        values: Union[List[Any], tuple],
        description: str = ""
    ):
        """
        Add a parameter to the grid.
        
        Args:
            name: Parameter name
            param_type: Type ("range", "list", "logrange", "fixed")
            values: Values or range specification
            description: Parameter description
        """
        self.parameters[name] = ParameterSpec(
            name=name,
            type=param_type,
            values=values,
            description=description
        )
    
    def add_fixed(self, name: str, value: Any):
        """Add a fixed parameter (not swept)"""
        self.fixed_params[name] = value
    
    def generate_grid(self) -> List[Dict[str, Any]]:
        """
        Generate full grid of parameter combinations.
        
        Returns:
            List of parameter dictionaries
        """
        # Generate values for each parameter
        param_values = {}
        for name, spec in self.parameters.items():
            param_values[name] = spec.generate_values()
        
        # Generate all combinations
        param_names = list(param_values.keys())
        value_lists = [param_values[name] for name in param_names]
        
        grid = []
        for combination in product(*value_lists):
            config = dict(zip(param_names, combination))
            # Add fixed parameters
            config.update(self.fixed_params)
            grid.append(config)
        
        return grid
    
    def generate_lhs(self, num_samples: int, seed: int = 42) -> List[Dict[str, Any]]:
        """
        Generate Latin Hypercube Sample for efficient parameter space exploration.
        
        Args:
            num_samples: Number of samples to generate
            seed: Random seed
        
        Returns:
            List of parameter dictionaries
        """
        rng = np.random.RandomState(seed)
        
        # Get parameter ranges
        param_names = list(self.parameters.keys())
        param_ranges = []
        
        for name in param_names:
            spec = self.parameters[name]
            values = spec.generate_values()
            param_ranges.append((min(values), max(values)))
        
        # Generate LHS samples
        samples = []
        for i in range(len(param_names)):
            # Latin hypercube sampling
            intervals = np.linspace(0, 1, num_samples + 1)
            lower = intervals[:-1]
            upper = intervals[1:]
            points = lower + rng.uniform(0, 1, num_samples) * (upper - lower)
            rng.shuffle(points)
            
            # Scale to parameter range
            min_val, max_val = param_ranges[i]
            scaled = min_val + points * (max_val - min_val)
            samples.append(scaled)
        
        # Convert to list of dicts
        grid = []
        for i in range(num_samples):
            config = {
                name: samples[j][i]
                for j, name in enumerate(param_names)
            }
            # Add fixed parameters
            config.update(self.fixed_params)
            grid.append(config)
        
        return grid
    
    def generate_sensitivity_grid(
        self,
        baseline: Dict[str, Any],
        perturbation_pct: float = 0.1
    ) -> List[Dict[str, Any]]:
        """
        Generate one-at-a-time sensitivity analysis grid.
        
        Args:
            baseline: Baseline parameter configuration
            perturbation_pct: Percentage to perturb each parameter
        
        Returns:
            List of perturbed configurations (one per parameter)
        """
        grid = [baseline.copy()]  # Include baseline
        
        for name, spec in self.parameters.items():
            if name not in baseline:
                continue
            
            baseline_value = baseline[name]
            
            # Perturb up and down
            for direction in [-1, 1]:
                perturbed = baseline.copy()
                
                if isinstance(baseline_value, (int, float)):
                    delta = direction * perturbation_pct * baseline_value
                    perturbed[name] = baseline_value + delta
                else:
                    # For non-numeric, try next value in list
                    values = spec.generate_values()
                    try:
                        idx = values.index(baseline_value)
                        new_idx = max(0, min(len(values)-1, idx + direction))
                        perturbed[name] = values[new_idx]
                    except ValueError:
                        continue
                
                grid.append(perturbed)
        
        return grid
    
    def save_grid(self, grid: List[Dict[str, Any]], output_path: str):
        """Save grid to JSON file"""
        output_path = Path(output_path)
        
        # Convert numpy types to Python types
        serializable_grid = []
        for config in grid:
            serializable = {}
            for key, value in config.items():
                if isinstance(value, (np.integer, np.floating)):
                    serializable[key] = float(value)
                else:
                    serializable[key] = value
            serializable_grid.append(serializable)
        
        with open(output_path, 'w') as f:
            json.dump({
                "num_configs": len(serializable_grid),
                "parameters": {
                    name: {
                        "type": spec.type,
                        "description": spec.description
                    }
                    for name, spec in self.parameters.items()
                },
                "fixed_parameters": self.fixed_params,
                "configurations": serializable_grid
            }, f, indent=2)
        
        print(f"Saved {len(grid)} configurations to {output_path}")
    
    @staticmethod
    def load_grid(input_path: str) -> List[Dict[str, Any]]:
        """Load grid from JSON file"""
        with open(input_path) as f:
            data = json.load(f)
        
        return data["configurations"]
    
    @staticmethod
    def create_cyberadapt_grid() -> 'ParameterGrid':
        """
        Create standard parameter grid for CyberAdapt evaluation.
        
        Returns:
            ParameterGrid configured for CyberAdapt scenarios
        """
        grid = ParameterGrid()
        
        # Scenario parameters
        grid.add_parameter(
            "scenario",
            "list",
            ["A1", "A2", "A3"],
            "Attack scenario"
        )
        
        # Configuration parameters
        grid.add_parameter(
            "config",
            "list",
            ["D0", "CA", "CA-NR", "CA-FH"],
            "Defense configuration"
        )
        
        # Vehicle lengths
        grid.add_parameter(
            "l_ego",
            "range",
            (4.0, 6.0, 3),
            "Ego vehicle length (m)"
        )
        
        grid.add_parameter(
            "l_lead",
            "range",
            (4.0, 6.0, 3),
            "Lead vehicle length (m)"
        )
        
        # Safe distance
        grid.add_parameter(
            "d_safe",
            "range",
            (5.0, 15.0, 5),
            "Safe following distance (m)"
        )
        
        # Velocities
        grid.add_parameter(
            "v_ego",
            "list",
            [15.0, 20.0, 25.0],
            "Ego initial velocity (m/s)"
        )
        
        # Fixed parameters
        grid.add_fixed("dt", 0.1)
        grid.add_fixed("noise_std", 0.001)
        grid.add_fixed("duration", 100.0)
        
        return grid
    
    @staticmethod
    def create_attack_grid() -> 'ParameterGrid':
        """
        Create parameter grid for attack scenario testing.
        
        Returns:
            ParameterGrid configured for attack scenarios
        """
        grid = ParameterGrid()
        
        # Attack types
        grid.add_parameter(
            "attack_type",
            "list",
            ["gap_reduction", "gap_increase", "sensor_noise"],
            "Type of cyber attack"
        )
        
        # Attack magnitudes
        grid.add_parameter(
            "attack_magnitude",
            "range",
            (0.5, 5.0, 10),
            "Attack magnitude (m or m/s depending on type)"
        )
        
        # Attack timing
        grid.add_parameter(
            "attack_start_time",
            "list",
            [10.0, 30.0, 50.0],
            "When attack begins (s)"
        )
        
        grid.add_parameter(
            "attack_duration",
            "list",
            [10.0, 30.0, None],  # None = indefinite
            "Attack duration (s)"
        )
        
        # Scenario context
        grid.add_parameter(
            "scenario",
            "list",
            ["A1", "A2", "A3"],
            "Base scenario"
        )
        
        return grid


def main():
    """Test parameter grid generation"""
    
    # Test 1: Full grid
    print("="*60)
    print("Test 1: CyberAdapt Parameter Grid")
    print("="*60)
    
    grid = ParameterGrid.create_cyberadapt_grid()
    configs = grid.generate_grid()
    
    print(f"Generated {len(configs)} configurations")
    print(f"\nFirst 3 configurations:")
    for i, config in enumerate(configs[:3]):
        print(f"{i+1}. {config}")
    
    # Save grid
    grid.save_grid(configs, "results/parameter_grid_full.json")
    
    # Test 2: Latin Hypercube Sampling
    print("\n" + "="*60)
    print("Test 2: Latin Hypercube Sampling")
    print("="*60)
    
    lhs_configs = grid.generate_lhs(num_samples=50, seed=42)
    print(f"Generated {len(lhs_configs)} LHS samples")
    grid.save_grid(lhs_configs, "results/parameter_grid_lhs.json")
    
    # Test 3: Sensitivity Analysis
    print("\n" + "="*60)
    print("Test 3: Sensitivity Analysis Grid")
    print("="*60)
    
    baseline = {
        "scenario": "A2",
        "config": "CA",
        "l_ego": 5.0,
        "l_lead": 5.0,
        "d_safe": 10.0,
        "v_ego": 20.0,
        "dt": 0.1,
        "noise_std": 0.001,
        "duration": 100.0
    }
    
    sensitivity_configs = grid.generate_sensitivity_grid(baseline, perturbation_pct=0.2)
    print(f"Generated {len(sensitivity_configs)} sensitivity configurations")
    grid.save_grid(sensitivity_configs, "results/parameter_grid_sensitivity.json")
    
    # Test 4: Attack grid
    print("\n" + "="*60)
    print("Test 4: Attack Parameter Grid")
    print("="*60)
    
    attack_grid = ParameterGrid.create_attack_grid()
    attack_configs = attack_grid.generate_grid()
    print(f"Generated {len(attack_configs)} attack configurations")
    attack_grid.save_grid(attack_configs, "results/parameter_grid_attacks.json")


if __name__ == "__main__":
    main()
