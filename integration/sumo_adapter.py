"""
SUMO Adapter
Connects CyberAdapt to SUMO (Simulation of Urban MObility) traffic simulator.
Part of Phase 3: Integration Framework
"""

import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Union
import xml.etree.ElementTree as ET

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


def _detect_sumo_home() -> Optional[str]:
    """Find SUMO installation directory from env or standard install locations."""
    candidates = [
        os.environ.get("SUMO_HOME"),
        r"C:\Program Files (x86)\SUMO",
        r"C:\Program Files\SUMO",
        r"C:\SUMO",
        "/usr/share/sumo",
        "/opt/sumo",
    ]
    for cand in candidates:
        if cand and Path(cand).exists() and (Path(cand) / "tools").exists():
            return str(Path(cand))
    return None


SUMO_HOME: Optional[str] = _detect_sumo_home()

try:
    if SUMO_HOME:
        os.environ["SUMO_HOME"] = SUMO_HOME
        tools_dir = str(Path(SUMO_HOME) / "tools")
        bin_dir = str(Path(SUMO_HOME) / "bin")
        if tools_dir not in sys.path:
            sys.path.insert(0, tools_dir)
        if Path(bin_dir).exists() and bin_dir not in os.environ.get("PATH", ""):
            os.environ["PATH"] = bin_dir + os.pathsep + os.environ.get("PATH", "")
    import traci
    import sumolib
    SUMO_AVAILABLE = True
except ImportError:
    SUMO_AVAILABLE = False
    traci = None
    sumolib = None


class SUMOAdapter(SimulatorAdapter):
    """Adapter for SUMO traffic simulator via TraCI."""

    def __init__(self, timestep: float = 0.1):
        super().__init__(timestep)
        if not SUMO_AVAILABLE:
            raise RuntimeError(
                "SUMO not available. Install SUMO and set SUMO_HOME environment variable."
            )
        self.sumo_config: Optional[Path] = None
        self.vehicle_ids: List[str] = []
        self.attack_params: Dict[str, Dict] = {}
        self._label: str = f"cyberadapt_{id(self)}"

    def initialize(self, config: Union[Dict, SimulationConfig]) -> bool:
        """Initialize SUMO simulation with dict or SimulationConfig."""
        try:
            if isinstance(config, SimulationConfig):
                self.timestep = max(0.01, float(config.dt))
                scenario_dir = Path(__file__).resolve().parent / "scenarios"
                sumo_config_path = config.extra.get("sumo_config") if config.extra else None
                spacing = float(config.extra.get("spacing", 15.4)) if config.extra else 15.4
                speed = float(config.extra.get("speed", 14.0)) if config.extra else 14.0
                if not sumo_config_path:
                    sumo_config_path = self.create_platoon_scenario(
                        output_dir=scenario_dir,
                        num_vehicles=config.num_vehicles,
                        spacing=spacing,
                        speed=speed,
                    )
                use_gui = bool(config.extra.get("gui", False)) if config.extra else False
            else:
                sumo_config_path = config.get("sumo_config")
                if not sumo_config_path:
                    scenario_dir = Path(__file__).resolve().parent / "scenarios"
                    sumo_config_path = self.create_platoon_scenario(
                        output_dir=scenario_dir,
                        num_vehicles=int(config.get("num_vehicles", 8)),
                        spacing=float(config.get("spacing", 15.4)),
                        speed=float(config.get("speed", 14.0)),
                    )
                if "dt" in config:
                    self.timestep = float(config["dt"])
                use_gui = bool(config.get("gui", False))

            self.sumo_config = Path(sumo_config_path)
            if not self.sumo_config.exists():
                raise FileNotFoundError(f"SUMO config not found: {self.sumo_config}")

            try:
                traci.getConnection(self._label).close()
            except Exception:
                pass

            sumo_binary = sumolib.checkBinary("sumo-gui" if use_gui else "sumo")
            sumo_cmd = [
                sumo_binary,
                "-c", str(self.sumo_config),
                "--step-length", str(self.timestep),
                "--no-warnings", "true",
                "--no-step-log", "true",
                "--duration-log.disable", "true",
                "--collision.action", "warn",
            ]
            traci.start(sumo_cmd, label=self._label)
            self._conn = traci.getConnection(self._label)
            # Advance step 0 -> vehicles inserted
            self._conn.simulationStep()
            self.current_time = float(self._conn.simulation.getTime())
            self.vehicle_ids = list(self._conn.vehicle.getIDList())
            self.attack_params = {}
            self.is_running = True
            return True
        except Exception as e:
            print(f"SUMO initialization error: {e}")
            return False

    def start(self) -> bool:
        try:
            conn = getattr(self, "_conn", None)
            if conn is not None:
                self.is_running = True
                return True
            if traci.isLoaded():
                self._conn = traci
                self.is_running = True
                return True
            return False
        except Exception:
            return False

    def step(self) -> bool:
        """Execute one SUMO timestep."""
        if not self.is_running:
            return False
        try:
            conn = self._conn
            for vehicle_id, attack in self.attack_params.items():
                if vehicle_id in conn.vehicle.getIDList():
                    self._apply_attack_to_vehicle(vehicle_id, attack)

            conn.simulationStep()
            self.current_time = float(conn.simulation.getTime())
            self.vehicle_ids = list(conn.vehicle.getIDList())
            return len(self.vehicle_ids) > 0
        except Exception as e:
            print(f"SUMO step error: {e}")
            return False

    def stop(self):
        """Stop SUMO simulation."""
        try:
            conn = getattr(self, "_conn", None)
            if conn is not None:
                conn.close()
                self._conn = None
        except Exception:
            pass
        self.is_running = False
        self.vehicle_ids = []
        self.attack_params = {}

    def get_state(self) -> PlatoonState:
        """Get current state of all vehicles."""
        if not self.is_running:
            return PlatoonState(vehicles=[], timestamp=self.current_time)

        conn = self._conn
        vehicles: List[VehicleState] = []
        for idx, vehicle_id in enumerate(conn.vehicle.getIDList()):
            try:
                position = float(conn.vehicle.getPosition(vehicle_id)[0])
                velocity = float(conn.vehicle.getSpeed(vehicle_id))
                acceleration = float(conn.vehicle.getAcceleration(vehicle_id))
                lane_index = int(conn.vehicle.getLaneIndex(vehicle_id))
                vehicles.append(
                    VehicleState(
                        id=vehicle_id,
                        vehicle_id=vehicle_id,
                        position=position,
                        velocity=velocity,
                        acceleration=acceleration,
                        lane=lane_index,
                        timestamp=self.current_time,
                    )
                )
            except Exception as e:
                print(f"Error getting state for vehicle {vehicle_id}: {e}")

        return PlatoonState(
            vehicles=vehicles,
            timestamp=self.current_time,
            time=self.current_time,
        )

    def apply_control(self, command: ControlCommand) -> bool:
        """Apply desired acceleration command to vehicle."""
        if not self.is_running:
            return False
        try:
            conn = self._conn
            vehicle_id = command.vehicle_id
            if vehicle_id not in conn.vehicle.getIDList():
                return False
            current_speed = float(conn.vehicle.getSpeed(vehicle_id))
            new_speed = max(0.0, current_speed + float(command.acceleration) * self.timestep)
            conn.vehicle.setSpeedMode(vehicle_id, 0)
            conn.vehicle.setSpeed(vehicle_id, new_speed)
            return True
        except Exception as e:
            print(f"Control application error: {e}")
            return False

    def inject_attack(self, vehicle_id: str, attack_params: Dict) -> bool:
        """Register cyber attack parameters on target vehicle."""
        self.attack_params[vehicle_id] = attack_params
        return True

    def _apply_attack_to_vehicle(self, vehicle_id: str, attack_params: Dict):
        try:
            conn = self._conn
            attack_type = attack_params.get("type")
            magnitude = float(attack_params.get("magnitude", 0.0))
            if attack_type == "gap_spoof":
                current_speed = float(conn.vehicle.getSpeed(vehicle_id))
                conn.vehicle.setSpeed(vehicle_id, max(0.0, current_speed + magnitude))
            elif attack_type == "speed_limit":
                conn.vehicle.setMaxSpeed(vehicle_id, max(0.0, magnitude))
            elif attack_type == "emergency_brake":
                conn.vehicle.setSpeed(vehicle_id, 0.0)
        except Exception as e:
            print(f"Attack application error: {e}")

    def run_simulation(self, config: SimulationConfig) -> SimulationResults:
        """
        Execute a closed-loop platoon simulation inside SUMO (via TraCI) with
        CyberAdapt consistency-based trust scoring and dynamic headway adaptation.
        """
        import math
        import random

        dt = max(0.01, float(config.dt))
        extra = dict(config.extra or {})
        v0 = float(extra.get("speed", 14.0))
        d0, h_nom, h_fail = 2.5, 0.6, 1.6
        spacing = float(extra.get("spacing", d0 + h_nom * v0 + 4.5))
        extra.setdefault("speed", v0)
        extra.setdefault("spacing", spacing)

        sim_cfg = SimulationConfig(
            scenario_name=config.scenario_name,
            defense_config=config.defense_config,
            num_vehicles=config.num_vehicles,
            total_time=config.total_time,
            dt=dt,
            seed=config.seed,
            extra=extra,
        )
        if not self.initialize(sim_cfg):
            raise RuntimeError("Failed to initialize SUMO simulation")

        cfg_name = config.defense_config
        is_ca = cfg_name.startswith("CA")
        is_binary = cfg_name in ("D2_binary_hnom", "D2b_binary_hfail")
        use_hfail = cfg_name in ("D2b_binary_hfail", "CA_full", "CA_norevoke", "CA_noconsist")
        use_consist = cfg_name != "CA_noconsist"
        use_revoke = cfg_name in ("CA_full", "CA_fixedh", "CA_noconsist")

        kp, kd, kff = 0.2, 0.7, 1.0
        a_min, a_max, jerk_lim = -8.0, 3.0, 3.8
        j_lim, dv_lim, ic_lim, kappa, rho = 10.0, 1.5, 1.2, 4.0, 0.98
        alpha_s, beta_s, w_min = 8.0, 0.45, 0.05
        slew, tau_act = 0.25, 0.1
        t_stale = 0.5
        t_atk = float(extra.get("t_atk", min(10.0, config.total_time * 0.25)))
        t_brake = float(extra.get("t_brake", min(15.0, config.total_time * 0.4)))
        ns3_channel = extra.get("ns3_channel")
        vl = 4.5

        rnd = random.Random(config.seed)
        num_steps = max(1, int(round(config.total_time / dt)))

        min_gap = float("inf")
        collision = False
        first_det: Optional[float] = None
        min_trust = 1.0
        headways: List[float] = []
        trajectory: List[PlatoonState] = []

        n = len(self.vehicle_ids)
        S = [0.0] * n
        w = [1.0] * n
        h_state = [h_nom] * n
        u_prev = [0.0] * n
        a_cmd_filt = [0.0] * n
        low_t = [0.0] * n
        viol_t = [-99.0] * n
        revoked: set = set()
        rev_pending: Dict[str, float] = {}
        last_pkt: List[Optional[Dict]] = [None] * n
        prev_pkt: List[Optional[Dict]] = [None] * n
        radar_hist: List[List] = [[] for _ in range(n)]
        arep: List[List] = [[] for _ in range(n)]
        radar_speed = [v0] * n
        radar_gap = [spacing - vl] * n
        next_beacon = 0.0
        beacon_period = 0.1
        atk_idx = 2 if n > 3 else 0
        rx_idx = atk_idx + 1

        def w_of_S(s_val: float) -> float:
            return max(w_min, min(1.0, (1.0 + math.exp(-alpha_s * beta_s)) / (1.0 + math.exp(alpha_s * (s_val - beta_s)))))

        def leader_accel(t_now: float) -> float:
            a_base = 0.314 * math.cos(2.0 * math.pi * 0.05 * t_now)
            if config.scenario_name == "L2_legit_brake" and t_now >= t_brake:
                tt = t_now - t_brake
                if tt < 0.4:
                    return -15.0 * tt
                if tt < 1.8:
                    return -6.0
                if tt < 2.2:
                    return -6.0 + 15.0 * (tt - 1.8)
                if tt < 8.0:
                    return 0.0
                return 1.0 if tt < 15.0 else a_base
            if config.scenario_name == "L3_moderate_brake" and t_now >= t_brake:
                tt = t_now - t_brake
                if tt < 0.4375:
                    return -8.0 * tt
                if tt < 2.0:
                    return -3.5
                if tt < 2.4375:
                    return -3.5 + 8.0 * (tt - 2.0)
                if tt < 8.0:
                    return 0.0
                return 1.0 if tt < 15.0 else a_base
            return a_base

        try:
            conn = self._conn
            for vid in self.vehicle_ids:
                conn.vehicle.setSpeedMode(vid, 0)
            state = self.get_state()
            vehicles_sorted = sorted(state.vehicles, key=lambda v: v.position, reverse=True)
            for idx in range(1, len(vehicles_sorted)):
                wp = {"ts": 0.0, "v": v0, "a": 0.0, "cred": True, "src": vehicles_sorted[idx - 1].id, "rx": 0.0}
                last_pkt[idx] = wp
                prev_pkt[idx] = wp

            for step_idx in range(num_steps):
                state = self.get_state()
                t = self.current_time
                vehicles_sorted = sorted(state.vehicles, key=lambda v: v.position, reverse=True)
                if len(vehicles_sorted) < 2:
                    break

                # Radar update at ~20 Hz (or every step when dt >= 0.05)
                if step_idx % max(1, int(round(0.05 / dt))) == 0:
                    for idx in range(1, len(vehicles_sorted)):
                        pred = vehicles_sorted[idx - 1]
                        ego = vehicles_sorted[idx]
                        g_meas = (pred.position - ego.position - vl) + rnd.gauss(0.0, 0.05)
                        v_meas = pred.velocity + rnd.gauss(0.0, 0.05)
                        radar_gap[idx] = g_meas
                        radar_speed[idx] = v_meas
                        radar_hist[idx].append((t, v_meas))
                        radar_hist[idx] = [z for z in radar_hist[idx] if z[0] > t - 1.0]

                # V2X 10 Hz beacons + attack injection on atk_idx -> rx_idx
                if t >= next_beacon - 1e-9:
                    next_beacon += beacon_period
                    for idx in range(len(vehicles_sorted) - 1):
                        rx = idx + 1
                        snd = vehicles_sorted[idx]
                        pkt_v = snd.velocity + rnd.gauss(0.0, 0.02)
                        pkt_a = a_cmd_filt[idx] + rnd.gauss(0.0, 0.05)
                        cred = True
                        if idx == atk_idx and t >= t_atk:
                            if config.scenario_name == "A1_false_brake":
                                pkt_a = -6.0
                            elif config.scenario_name == "A2_false_accel":
                                pkt_a = 3.0
                            elif config.scenario_name == "A3_stealth_ramp":
                                pkt_a = -min(3.0, 1.5 * (t - t_atk))
                            elif config.scenario_name == "A5_forged":
                                pkt_a = -6.0
                                cred = False

                        if ns3_channel is not None:
                            delivered_ch, _delay_ch = ns3_channel.sample_tx(rx)
                            if not delivered_ch:
                                continue

                        if cfg_name != "D0_none" and ((not cred) or (snd.id in revoked)):
                            continue

                        pkt = {"ts": t, "v": pkt_v, "a": pkt_a, "cred": cred, "src": snd.id, "rx": t}
                        last_pkt[rx] = pkt

                        if is_ca or is_binary:
                            vr = radar_speed[rx]
                            vrep = pkt["v"] + pkt["a"] * (t - pkt["ts"])
                            dv = abs(vrep - vr)
                            zv = min(1.0, max(0.0, (dv / dv_lim - 1.0) / (kappa - 1.0)))
                            zj = zc = 0.0
                            pp = prev_pkt[rx]
                            if pp is not None and 0.05 < (pkt["ts"] - pp["ts"]) < 0.35:
                                dts = pkt["ts"] - pp["ts"]
                                J = abs(pkt["a"] - pp["a"]) / dts
                                zj = min(1.0, max(0.0, (J / j_lim - 1.0) / (kappa - 1.0)))
                                if is_ca:
                                    arep[rx].append((pkt["ts"], pkt["a"]))
                                    arep[rx] = [z for z in arep[rx] if z[0] > pkt["ts"] - 0.5]
                                    old_r = [z for z in radar_hist[rx] if z[0] <= t - 0.5]
                                    if old_r and arep[rx]:
                                        a_rad = (vr - old_r[-1][1]) / (t - old_r[-1][0])
                                        am = sum(z[1] for z in arep[rx]) / len(arep[rx])
                                        if abs(am - a_rad) < 0.7:
                                            zj = 0.0
                                    if use_consist:
                                        a_from_v = (pkt["v"] - pp["v"]) / dts
                                        inc = abs(pkt["a"] - a_from_v)
                                        zc = min(1.0, max(0.0, (inc / ic_lim - 1.0) / (kappa - 1.0)))
                            z = max(zj, zv, zc)
                            prev_pkt[rx] = pkt
                            if is_binary and z >= 0.1:
                                viol_t[rx] = t
                                min_trust = 0.0
                            elif is_ca:
                                S[rx] = max(z, rho * S[rx])
                                w[rx] = w_of_S(S[rx])
                                if rx == rx_idx or config.scenario_name.startswith("L"):
                                    min_trust = min(min_trust, w[rx])
                                if rx == rx_idx and t >= t_atk and first_det is None and S[rx] > 0.5:
                                    first_det = t - t_atk
                                if use_revoke:
                                    if w[rx] <= 0.2:
                                        if low_t[rx] == 0.0:
                                            low_t[rx] = t
                                        if t - low_t[rx] >= 1.0 and pkt["src"] not in rev_pending:
                                            rev_pending[pkt["src"]] = t + 1.0
                                    else:
                                        low_t[rx] = 0.0

                    for src_id, t_rev in list(rev_pending.items()):
                        if t >= t_rev:
                            revoked.add(src_id)

                # Leader control
                leader = vehicles_sorted[0]
                a_lead_cmd = leader_accel(t)
                a_cmd_filt[0] = a_lead_cmd
                self.apply_control(ControlCommand(leader.id, a_lead_cmd, t))

                # Followers control + safety tracking (ignore initial warm-up t < 2.0)
                for idx in range(1, len(vehicles_sorted)):
                    pred = vehicles_sorted[idx - 1]
                    ego = vehicles_sorted[idx]
                    true_gap = pred.position - ego.position - vl
                    if t >= 2.0:
                        min_gap = min(min_gap, true_gap)
                        if true_gap <= 0.0:
                            collision = True
                        if t >= t_atk and ego.velocity > 1.0:
                            headways.append(true_gap / ego.velocity)

                    gap = radar_gap[idx]
                    vr = radar_speed[idx]
                    lp = last_pkt[idx]
                    stale = (lp is None) or (t - lp["rx"] > t_stale)

                    if cfg_name in ("D0_none", "D1_crypto"):
                        wi = 1.0
                        h = h_nom
                    elif is_binary:
                        latched = (t - viol_t[idx]) < 5.0
                        wi = 0.0 if (latched or stale) else 1.0
                        h = (h_fail if use_hfail else h_nom) if wi == 0.0 else h_nom
                        if stale:
                            h = h_fail
                    else:
                        wi = 0.0 if stale else w[idx]
                        h_t = (h_nom + (1.0 - wi) * (h_fail - h_nom)) if use_hfail else h_nom
                        if stale:
                            h_t = h_fail if use_hfail else h_nom
                        h_state[idx] += max(-slew * dt, min(slew * dt, h_t - h_state[idx]))
                        h = h_state[idx]

                    ego.trust_score = wi
                    d_t = d0 + h * ego.velocity
                    e = gap - d_t
                    ed = vr - ego.velocity - h * a_cmd_filt[idx]
                    a_ff = kff * lp["a"] if (lp is not None and wi > 0.0) else 0.0
                    cmd = kp * e + kd * ed + wi * a_ff

                    ttc = gap / max(1e-3, ego.velocity - vr) if ego.velocity > vr else 1e9
                    if not (ttc < 2.0 or gap < 4.0):
                        cmd = max(u_prev[idx] - jerk_lim * dt, min(u_prev[idx] + jerk_lim * dt, cmd))
                    cmd = max(a_min, min(a_max, cmd))
                    u_prev[idx] = cmd
                    a_cmd_filt[idx] += dt * (cmd - a_cmd_filt[idx]) / tau_act
                    self.apply_control(ControlCommand(ego.id, a_cmd_filt[idx], t))

                trajectory.append(state)
                if not self.step():
                    break
        finally:
            self.stop()

        if min_gap == float("inf"):
            min_gap = 0.0

        return SimulationResults(
            scenario_name=config.scenario_name,
            defense_config=config.defense_config,
            seed=config.seed,
            min_gap=float(min_gap),
            mean_headway=float(sum(headways) / len(headways)) if headways else 0.0,
            collision=bool(collision),
            detected=first_det is not None,
            first_det=first_det,
            min_trust=float(min_trust),
            trajectory=trajectory,
            safety_metrics={"min_gap": float(min_gap), "collision": bool(collision)},
        )

    @staticmethod
    def create_platoon_scenario(
        output_dir: Union[str, Path],
        num_vehicles: int = 8,
        spacing: float = 15.4,
        speed: float = 14.0,
    ) -> Path:
        """Create valid SUMO scenario files using netconvert."""
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        nod_file = output_dir / "platoon.nod.xml"
        nod_root = ET.Element("nodes")
        ET.SubElement(nod_root, "node", id="n0", x="0.0", y="0.0", type="priority")
        ET.SubElement(nod_root, "node", id="n1", x="10000.0", y="0.0", type="priority")
        ET.ElementTree(nod_root).write(nod_file, encoding="utf-8", xml_declaration=True)

        edg_file = output_dir / "platoon.edg.xml"
        edg_root = ET.Element("edges")
        ET.SubElement(
            edg_root,
            "edge",
            id="road",
            **{"from": "n0", "to": "n1"},
            numLanes="1",
            speed=str(speed + 15.0),
        )
        ET.ElementTree(edg_root).write(edg_file, encoding="utf-8", xml_declaration=True)

        net_file = output_dir / "platoon.net.xml"
        netconvert_bin = sumolib.checkBinary("netconvert")
        proc = subprocess.run(
            [
                netconvert_bin,
                "--node-files", str(nod_file),
                "--edge-files", str(edg_file),
                "--output-file", str(net_file),
                "--no-warnings", "true",
            ],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0 or not net_file.exists():
            raise RuntimeError(f"netconvert failed: {proc.stderr or proc.stdout}")

        rou_file = output_dir / "platoon.rou.xml"
        rou_root = ET.Element("routes")
        ET.SubElement(
            rou_root,
            "vType",
            id="car",
            accel="3.0",
            decel="8.0",
            sigma="0.0",
            length="4.5",
            minGap="0.0",
            tau="0.1",
            maxSpeed=str(speed + 15.0),
        )
        ET.SubElement(rou_root, "route", id="route0", edges="road")
        # Insert leader (veh0) farthest downstream down to tail (veh{N-1}) so SUMO inserts all at t=0
        for veh_idx in range(num_vehicles):
            depart_pos = 10.0 + (num_vehicles - 1 - veh_idx) * spacing
            ET.SubElement(
                rou_root,
                "vehicle",
                id=f"veh{veh_idx}",
                type="car",
                route="route0",
                depart="0",
                departPos=f"{depart_pos:.2f}",
                departSpeed=f"{speed:.2f}",
            )
        ET.ElementTree(rou_root).write(rou_file, encoding="utf-8", xml_declaration=True)

        cfg_file = output_dir / "platoon.sumocfg"
        cfg_root = ET.Element("configuration")
        input_elem = ET.SubElement(cfg_root, "input")
        ET.SubElement(input_elem, "net-file", value="platoon.net.xml")
        ET.SubElement(input_elem, "route-files", value="platoon.rou.xml")
        time_elem = ET.SubElement(cfg_root, "time")
        ET.SubElement(time_elem, "begin", value="0")
        ET.SubElement(time_elem, "end", value="120")
        ET.ElementTree(cfg_root).write(cfg_file, encoding="utf-8", xml_declaration=True)

        return cfg_file


if SUMO_AVAILABLE:
    SimulatorFactory.register("sumo", SUMOAdapter)
