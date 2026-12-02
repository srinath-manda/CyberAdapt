"""
Base Simulator Adapter
Abstract interface for integrating CyberAdapt with different simulators.
Part of Phase 3: Integration Framework
"""

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional, Type, Union
import json
import csv
from pathlib import Path
import numpy as np


@dataclass
class SimulationConfig:
    """Configuration for a simulator run."""
    scenario_name: str = "L1_normal"
    defense_config: str = "CA_full"
    num_vehicles: int = 8
    total_time: float = 20.0
    dt: float = 0.01
    seed: int = 1
    extra: Dict = field(default_factory=dict)


@dataclass
class SimulationResults:
    """Standardized results returned by a SimulatorAdapter."""
    scenario_name: str
    defense_config: str
    seed: int = 1
    min_gap: float = 0.0
    mean_headway: float = 0.0
    collision: bool = False
    detected: bool = False
    first_det: Optional[float] = None
    min_trust: float = 1.0
    trajectory: List["PlatoonState"] = field(default_factory=list)
    safety_metrics: Dict = field(default_factory=dict)
    extra: Dict = field(default_factory=dict)

    def to_dict(self) -> Dict:
        return {
            "scenario_name": self.scenario_name,
            "defense_config": self.defense_config,
            "seed": self.seed,
            "min_gap": float(self.min_gap),
            "mean_headway": float(self.mean_headway),
            "collision": bool(self.collision),
            "detected": bool(self.detected),
            "first_det": self.first_det,
            "min_trust": float(self.min_trust),
            "safety_metrics": self.safety_metrics,
            "extra": self.extra,
        }


@dataclass
class VehicleState:
    """State of a single vehicle (supports both id and vehicle_id conventions)."""
    id: str = ""
    position: float = 0.0        # 1D position along road (m)
    velocity: float = 0.0        # Speed (m/s)
    acceleration: float = 0.0    # Acceleration (m/s^2)
    lane: int = 0
    timestamp: float = 0.0
    vehicle_id: Optional[Union[int, str]] = None
    trust_score: float = 1.0

    def __post_init__(self):
        if self.vehicle_id is None and self.id:
            self.vehicle_id = self.id
        elif not self.id and self.vehicle_id is not None:
            self.id = str(self.vehicle_id) if not isinstance(self.vehicle_id, int) else f"veh{self.vehicle_id}"

    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "vehicle_id": self.vehicle_id,
            "position": float(self.position),
            "velocity": float(self.velocity),
            "acceleration": float(self.acceleration),
            "lane": int(self.lane),
            "timestamp": float(self.timestamp),
            "trust_score": float(self.trust_score),
        }


@dataclass
class PlatoonState:
    """State of a vehicle platoon."""
    vehicles: List[VehicleState] = field(default_factory=list)
    timestamp: float = 0.0
    time: Optional[float] = None
    timestep: Optional[int] = None
    min_gap: Optional[float] = None

    def __post_init__(self):
        if self.time is None:
            self.time = self.timestamp
        else:
            self.timestamp = self.time
        if self.min_gap is None:
            gaps = self.get_gaps()
            self.min_gap = float(min(gaps)) if gaps else 0.0

    def get_vehicle(self, vehicle_id: Union[str, int]) -> Optional[VehicleState]:
        """Get vehicle by ID."""
        target = str(vehicle_id)
        for v in self.vehicles:
            if v.id == target or str(v.vehicle_id) == target:
                return v
        return None

    def get_gaps(self) -> List[float]:
        """Compute inter-vehicle gaps (front-to-front distance minus 5m vehicle length)."""
        if len(self.vehicles) < 2:
            return []
        sorted_vehicles = sorted(self.vehicles, key=lambda v: v.position)
        gaps = []
        for i in range(len(sorted_vehicles) - 1):
            gap = sorted_vehicles[i + 1].position - sorted_vehicles[i].position - 5.0
            gaps.append(gap)
        return gaps

    def to_dict(self) -> Dict:
        return {
            "time": float(self.time if self.time is not None else self.timestamp),
            "timestamp": float(self.timestamp),
            "timestep": self.timestep,
            "min_gap": float(self.min_gap) if self.min_gap is not None else 0.0,
            "vehicles": [v.to_dict() for v in self.vehicles],
        }


@dataclass
class ControlCommand:
    """Control command for a vehicle."""
    vehicle_id: str
    acceleration: float  # Desired acceleration (m/s^2)
    timestamp: float = 0.0


class SimulatorAdapter(ABC):
    """
    Abstract base class for simulator adapters.
    Defines interface for integrating CyberAdapt with different simulators.
    """

    def __init__(self, timestep: float = 0.1):
        self.timestep = timestep
        self.current_time = 0.0
        self.is_running = False

    @abstractmethod
    def initialize(self, config: Union[Dict, SimulationConfig]) -> bool:
        pass

    @abstractmethod
    def start(self) -> bool:
        pass

    @abstractmethod
    def step(self) -> bool:
        pass

    @abstractmethod
    def stop(self):
        pass

    @abstractmethod
    def get_state(self) -> PlatoonState:
        pass

    @abstractmethod
    def apply_control(self, command: ControlCommand) -> bool:
        pass

    @abstractmethod
    def inject_attack(self, vehicle_id: str, attack_params: Dict) -> bool:
        pass

    def run_scenario(
        self,
        duration: float,
        controller_fn,
        attack_scenario: Optional[Dict] = None,
    ) -> List[PlatoonState]:
        """Run a complete scenario with optional attack."""
        if not self.is_running:
            self.start()

        trajectory = []
        num_steps = int(duration / self.timestep)

        if attack_scenario:
            self.inject_attack(
                attack_scenario["vehicle_id"],
                attack_scenario["params"],
            )

        for _ in range(num_steps):
            state = self.get_state()
            trajectory.append(state)

            controls = controller_fn(state)
            for vehicle_id, accel in controls.items():
                command = ControlCommand(
                    vehicle_id=vehicle_id,
                    acceleration=accel,
                    timestamp=self.current_time,
                )
                self.apply_control(command)

            if not self.step():
                break

        return trajectory

    def compute_safety_metrics(self, trajectory: List[PlatoonState]) -> Dict:
        """Compute safety metrics from trajectory."""
        all_gaps = []
        min_gap = float("inf")
        collision_count = 0

        for state in trajectory:
            gaps = state.get_gaps()
            if gaps:
                all_gaps.extend(gaps)
                min_gap = min(min_gap, min(gaps))
                if min(gaps) < 0:
                    collision_count += 1

        if min_gap == float("inf"):
            min_gap = 0.0

        return {
            "min_gap": float(min_gap),
            "mean_gap": float(np.mean(all_gaps)) if all_gaps else 0.0,
            "std_gap": float(np.std(all_gaps)) if all_gaps else 0.0,
            "collision_steps": collision_count,
            "collision_rate": collision_count / len(trajectory) if trajectory else 0.0,
            "total_steps": len(trajectory),
        }

    def export_trajectory(
        self,
        trajectory: List[PlatoonState],
        output_path: str,
        format: str = "json",
    ):
        """Export trajectory to JSON or CSV file."""
        out = Path(output_path)
        if format == "json":
            data = [s.to_dict() for s in trajectory]
            with open(out, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        elif format == "csv":
            with open(out, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["timestamp", "vehicle_id", "position", "velocity", "acceleration", "lane"])
                for state in trajectory:
                    for v in state.vehicles:
                        writer.writerow([state.timestamp, v.id, v.position, v.velocity, v.acceleration, v.lane])

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()


class SimulatorFactory:
    """Registry factory for SimulatorAdapter implementations."""

    _registry: Dict[str, Type[SimulatorAdapter]] = {}

    @classmethod
    def register(cls, name: str, adapter_cls: Type[SimulatorAdapter]):
        cls._registry[name.lower()] = adapter_cls

    @classmethod
    def create(cls, name: str, **kwargs) -> SimulatorAdapter:
        key = name.lower()
        if key not in cls._registry:
            raise KeyError(f"Unknown simulator '{name}'. Registered: {sorted(cls._registry.keys())}")
        return cls._registry[key](**kwargs)

    @classmethod
    def list_simulators(cls) -> List[str]:
        return sorted(cls._registry.keys())
