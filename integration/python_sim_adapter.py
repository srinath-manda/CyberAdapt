"""
Python Simulator Adapter
Connects CyberAdapt validation framework to the Python-based simulator (sim.py / sim_integrated.py).
Part of Phase 3: Integration Framework
"""

import sys
from pathlib import Path
from typing import Dict, List, Optional, Union
import numpy as np

_SIM_DIR = Path(__file__).resolve().parent.parent / "sim"
if str(_SIM_DIR) not in sys.path:
    sys.path.insert(0, str(_SIM_DIR))

from simulator_adapter import (
    ControlCommand,
    PlatoonState,
    SimulationConfig,
    SimulationResults,
    SimulatorAdapter,
    SimulatorFactory,
    VehicleState,
)

try:
    import sim
    import sim_integrated
    PYTHON_SIM_AVAILABLE = True
except ImportError:
    sim = None
    sim_integrated = None
    PYTHON_SIM_AVAILABLE = False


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
    "D1": "D1_ma_abse_ar",
    "D2": "D2_binary_hnom",
    "D2b": "D2b_binary_hfail",
    "CA": "CA_full",
    "CA-NR": "CA_norevoke",
    "CA-FH": "CA_fixedh",
    "CA-NC": "CA_noconsist",
}


class PythonSimAdapter(SimulatorAdapter):
    """Adapter for the Python-based CyberAdapt platoon simulator."""

    def __init__(self, timestep: float = 0.01):
        super().__init__(timestep)
        self.config_name: str = "CA_full"
        self.scenario_name: str = "L1_normal"
        self.seed: int = 1
        self.num_vehicles: int = 8
        self.total_time: float = 20.0
        self.ego_id: str = "ego"
        self.lead_id: str = "lead"
        self.attack_offset: float = 0.0
        self.attack_injector = None
        self.last_result: Optional[Dict] = None
        self._trace_rows: List = []
        self._trace_idx: int = 0

    @staticmethod
    def _resolve_scenario(name: str) -> str:
        return SCENARIO_ALIASES.get(name, name)

    @staticmethod
    def _resolve_config(name: str, use_integrated: bool = False) -> str:
        mapped = CONFIG_ALIASES.get(name, name)
        if not use_integrated and mapped == "D1_ma_abse_ar":
            return "D1_crypto"
        return mapped

    def initialize(self, config: Union[Dict, SimulationConfig]) -> bool:
        """Initialize simulator with dict or SimulationConfig."""
        if not PYTHON_SIM_AVAILABLE:
            return False
        try:
            if isinstance(config, SimulationConfig):
                self.config_name = self._resolve_config(config.defense_config)
                self.scenario_name = self._resolve_scenario(config.scenario_name)
                self.seed = config.seed
                self.num_vehicles = config.num_vehicles
                self.total_time = config.total_time
                self.timestep = config.dt
            else:
                raw_cfg = config.get("defense_config", config.get("config", "D0_none"))
                raw_scen = config.get("scenario_name", config.get("scenario", "A1_false_brake"))
                self.config_name = self._resolve_config(raw_cfg)
                self.scenario_name = self._resolve_scenario(raw_scen)
                self.seed = int(config.get("seed", 42))
                self.num_vehicles = int(config.get("num_vehicles", 8))
                self.total_time = float(config.get("total_time", 20.0))
                if "dt" in config:
                    self.timestep = float(config["dt"])

            self.current_time = 0.0
            self.attack_offset = 0.0
            self.attack_injector = None
            self.last_result = None
            self._trace_rows = []
            self._trace_idx = 0
            return True
        except Exception as e:
            print(f"Initialization error: {e}")
            return False

    def start(self) -> bool:
        if not PYTHON_SIM_AVAILABLE:
            return False
        self.is_running = True
        return True

    def step(self) -> bool:
        """Execute one simulation timestep (lazily runs simulator on first step)."""
        if not self.is_running or not PYTHON_SIM_AVAILABLE:
            return False
        try:
            if self.last_result is None:
                cfg_sim = "D1_crypto" if self.config_name == "D1_ma_abse_ar" else self.config_name
                res = sim.run(cfg_sim, self.scenario_name, self.seed, trace=True)
                self.last_result = res
                self._trace_rows = res.get("trace", [])
                self._trace_idx = 0
            else:
                self._trace_idx += 1

            self.current_time += self.timestep
            return True
        except Exception as e:
            print(f"Step error: {e}")
            return False

    def stop(self):
        self.is_running = False

    def get_state(self) -> PlatoonState:
        """Return current platoon state snapshot."""
        if self.last_result is None:
            return PlatoonState(vehicles=[], timestamp=self.current_time)

        gap_m = float(self.last_result["min_gap"])
        minw = float(self.last_result.get("minw", 1.0))
        v_ego = 20.0
        v_lead = 20.0

        if self._trace_rows:
            idx = min(self._trace_idx, len(self._trace_rows) - 1)
            row = self._trace_rows[idx]
            # trace tuple: (t, gap_2_3, v3, w3, gap_0_1, v0, h3, w1, v1)
            t_cur, gap_m, v_ego, minw, _, v_lead = row[:6]
        else:
            t_cur = self.current_time

        lead_pos = 100.0
        ego_pos = lead_pos - float(gap_m) - 5.0
        lead = VehicleState(
            id=self.lead_id,
            vehicle_id=0,
            position=lead_pos,
            velocity=float(v_lead),
            acceleration=0.0,
            lane=0,
            timestamp=float(t_cur),
            trust_score=1.0,
        )
        ego = VehicleState(
            id=self.ego_id,
            vehicle_id=1,
            position=ego_pos,
            velocity=float(v_ego),
            acceleration=0.0,
            lane=0,
            timestamp=float(t_cur),
            trust_score=float(minw),
        )
        return PlatoonState(
            vehicles=[ego, lead],
            timestamp=float(t_cur),
            time=float(t_cur),
            timestep=self._trace_idx,
            min_gap=float(gap_m),
        )

    def apply_control(self, command: ControlCommand) -> bool:
        return True

    def inject_attack(self, vehicle_id: str, attack_params: Dict) -> bool:
        """Configure attack offset/injector function."""
        try:
            attack_type = attack_params.get("type", "constant_offset")
            magnitude = float(attack_params.get("magnitude", 0.0))
            start_time = float(attack_params.get("start_time", 25.0))
            if attack_type == "gap_reduction":
                self.attack_offset = -abs(magnitude)
            elif attack_type == "gap_increase":
                self.attack_offset = abs(magnitude)
            else:
                self.attack_offset = magnitude
            off = self.attack_offset
            self.attack_injector = lambda t: off if t >= start_time else 0.0
            return True
        except Exception as e:
            print(f"Attack injection error: {e}")
            return False

    def run_simulation(
        self,
        config: Union[Dict, SimulationConfig],
        use_integrated: bool = True,
        collect_safety_metrics: bool = True,
    ) -> SimulationResults:
        """Execute a full end-to-end simulation and return SimulationResults."""
        if not PYTHON_SIM_AVAILABLE:
            raise RuntimeError("Python simulator modules (sim / sim_integrated) not available")

        self.initialize(config)
        if isinstance(config, SimulationConfig):
            scen = self._resolve_scenario(config.scenario_name)
            defense = self._resolve_config(config.defense_config, use_integrated=use_integrated)
            seed = config.seed
        else:
            scen = self._resolve_scenario(config.get("scenario_name", config.get("scenario", "L1_normal")))
            defense = self._resolve_config(
                config.get("defense_config", config.get("config", "CA_full")),
                use_integrated=use_integrated,
            )
            seed = int(config.get("seed", 1))

        if use_integrated and sim_integrated is not None:
            res = sim_integrated.run(
                defense,
                scen,
                seed=seed,
                trace=True,
                collect_safety_metrics=collect_safety_metrics,
                attack_injector=self.attack_injector,
            )
        else:
            res = sim.run(
                defense,
                scen,
                seed=seed,
                trace=True,
                attack_injector=self.attack_injector,
            )

        self.last_result = res
        return SimulationResults(
            scenario_name=scen,
            defense_config=defense,
            seed=seed,
            min_gap=float(res["min_gap"]),
            mean_headway=float(res.get("mean_headway", 0.0)),
            collision=bool(res["collision"]),
            detected=res.get("first_det") is not None,
            first_det=res.get("first_det"),
            min_trust=float(res.get("minw", 1.0)),
            safety_metrics=res.get("safety_metrics", {}),
            extra={k: v for k, v in res.items() if k not in ("trace", "safety_metrics")},
        )

    def run_comparative_scenario(
        self,
        scenario_config: Dict,
        duration: float = 100.0,
        attack_config: Optional[Dict] = None,
    ) -> Dict:
        """Compare baseline (D0_none) against CyberAdapt (CA_full) on a scenario."""
        base_cfg = dict(scenario_config)
        base_cfg["config"] = "D0_none"
        ca_cfg = dict(scenario_config)
        ca_cfg["config"] = "CA_full"

        if attack_config:
            self.inject_attack("ego", attack_config)

        base_res = self.run_simulation(base_cfg, use_integrated=False, collect_safety_metrics=True)
        ca_res = self.run_simulation(ca_cfg, use_integrated=False, collect_safety_metrics=True)
        return {
            "scenario": self._resolve_scenario(scenario_config.get("scenario", "A1_false_brake")),
            "duration": duration,
            "baseline": base_res.to_dict(),
            "cyberadapt": ca_res.to_dict(),
        }


if PYTHON_SIM_AVAILABLE:
    SimulatorFactory.register("python", PythonSimAdapter)
