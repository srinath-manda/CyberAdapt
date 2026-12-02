#!/usr/bin/env python3
"""
Safety Metrics Collection for CyberAdapt Validation.
Collects comprehensive trajectory, gap, TTC, jerk, trust, and detection metrics.
"""

from dataclasses import dataclass, asdict
from typing import Optional, List, Dict, Any
import statistics
import numpy as np


VEHICLE_LENGTH = 4.5


@dataclass
class SafetyMetrics:
    """Comprehensive safety metrics for a single simulation run."""
    collision_occurred: bool = False
    collision_time: Optional[float] = None
    collision_vehicle_id: Optional[int] = None

    min_gap: float = 0.0
    min_gap_time: float = 0.0
    mean_gap: float = 0.0
    std_gap: float = 0.0
    gap_std: float = 0.0
    gap_violations: int = 0

    min_ttc: float = float("inf")
    min_ttc_time: float = 0.0
    mean_ttc: float = 0.0
    ttc_violations: int = 0

    min_velocity: float = 0.0
    mean_velocity: float = 0.0
    velocity_std: float = 0.0

    max_accel: float = 0.0
    max_decel: float = 0.0
    mean_abs_accel: float = 0.0
    accel_std: float = 0.0
    harsh_braking_count: int = 0

    max_jerk: float = 0.0
    max_jerk_time: float = 0.0
    mean_abs_jerk: float = 0.0
    jerk_std: float = 0.0
    jerk_violations: int = 0
    comfort_violations: int = 0

    min_trust_score: float = 1.0
    mean_trust_score: float = 1.0
    min_trust: float = 1.0
    mean_trust: float = 1.0
    trust_std: float = 0.0
    low_trust_duration: float = 0.0

    detection_occurred: bool = False
    attack_detected: bool = False
    detection_time: Optional[float] = None
    detected_vehicle_id: Optional[int] = None
    false_positive_rate: float = 0.0

    total_simulation_time: float = 0.0
    num_timesteps: int = 0
    dt: float = 0.01
    overall_safety_score: float = 100.0

    attack_time: Optional[float] = None
    attack_magnitude: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class SafetyMetricsCollector:
    """Collects safety metrics during a simulation run."""

    def __init__(self, dt: float = 0.01, num_vehicles: int = 8, vehicle_length: float = VEHICLE_LENGTH):
        self.dt = float(dt)
        self.num_vehicles = int(num_vehicles)
        self.vehicle_length = float(vehicle_length)

        self.gaps: List[float] = []
        self.ttcs: List[float] = []
        self.velocities: List[float] = []
        self.accelerations: List[float] = []
        self.jerks: List[float] = []
        self.trusts: List[float] = []

        self.min_gap = float("inf")
        self.min_gap_time = 0.0
        self.min_ttc = float("inf")
        self.min_ttc_time = 0.0
        self.max_jerk = 0.0
        self.max_jerk_time = 0.0

        self.gap_violations = 0
        self.ttc_violations = 0
        self.jerk_violations = 0
        self.comfort_violations = 0
        self.harsh_braking_count = 0

        self.collision_occurred = False
        self.collision_time: Optional[float] = None
        self.collision_vehicle_id: Optional[int] = None

        self.attack_detected = False
        self.detection_time: Optional[float] = None
        self.detected_vehicle_id: Optional[int] = None

        self.attack_time: Optional[float] = None
        self.attack_magnitude: Optional[float] = None

        self.low_trust_time = 0.0
        self.last_time: Optional[float] = None
        self.prev_accelerations: Optional[np.ndarray] = None
        self.num_timesteps = 0

    def set_attack_time(self, time: float, magnitude: Optional[float] = None):
        """Set when attack occurs."""
        self.attack_time = float(time)
        if magnitude is not None:
            self.attack_magnitude = float(magnitude)

    def mark_detection(self, time: float, detected_vehicle_id: Optional[int] = None):
        """Mark when attack is detected."""
        if not self.attack_detected:
            self.attack_detected = True
            self.detection_time = float(time)
            self.detected_vehicle_id = detected_vehicle_id

    def mark_collision(self, time: float, vehicle_id: Optional[int] = None):
        """Mark collision occurrence."""
        if not self.collision_occurred:
            self.collision_occurred = True
            self.collision_time = float(time)
            self.collision_vehicle_id = vehicle_id

    def record_state(
        self,
        t: float,
        positions: np.ndarray,
        velocities: np.ndarray,
        accelerations: np.ndarray,
        trust_scores: Optional[np.ndarray] = None,
    ):
        """Record full platoon state at timestep t."""
        pos = np.asarray(positions, dtype=float)
        vel = np.asarray(velocities, dtype=float)
        acc = np.asarray(accelerations, dtype=float)

        dt_step = self.dt if self.last_time is None else max(1e-6, float(t) - self.last_time)
        self.num_timesteps += 1

        # Ignore initial warm-up before t=5.0s for collision/min_gap consistency with sim.py
        check_safety = (t >= 5.0) or (self.last_time is None)

        if len(pos) >= 2:
            step_gaps = pos[:-1] - pos[1:] - self.vehicle_length
            self.gaps.extend(step_gaps.tolist())
            step_min_idx = int(np.argmin(step_gaps))
            step_min_gap = float(step_gaps[step_min_idx])
            if step_min_gap < self.min_gap:
                self.min_gap = step_min_gap
                self.min_gap_time = float(t)
            if check_safety and step_min_gap <= 0.0:
                self.mark_collision(t, vehicle_id=step_min_idx + 1)
            self.gap_violations += int(np.sum(step_gaps < 2.0))

            # Time-to-collision for closing pairs (v_follower > v_leader)
            closing = vel[1:] - vel[:-1]
            for idx, (g, dv) in enumerate(zip(step_gaps, closing)):
                if dv > 1e-3:
                    ttc = max(0.0, float(g) / float(dv))
                    self.ttcs.append(ttc)
                    if ttc < self.min_ttc:
                        self.min_ttc = ttc
                        self.min_ttc_time = float(t)
                    if ttc < 2.0:
                        self.ttc_violations += 1

        self.velocities.extend(vel.tolist())
        self.accelerations.extend(acc.tolist())
        self.harsh_braking_count += int(np.sum(acc < -6.0))

        if self.prev_accelerations is not None and len(self.prev_accelerations) == len(acc):
            step_jerks = np.abs(acc - self.prev_accelerations) / dt_step
            # Follower vehicles (index 1..)
            follower_jerks = step_jerks[1:] if len(step_jerks) > 1 else step_jerks
            self.jerks.extend(follower_jerks.tolist())
            step_max_j = float(np.max(follower_jerks))
            if step_max_j > self.max_jerk:
                self.max_jerk = step_max_j
                self.max_jerk_time = float(t)
            # Jerk violations (> 2.0 m/s^3) and comfort violations (> 3.8 m/s^3)
            self.jerk_violations += int(np.sum(follower_jerks > 2.0))
            self.comfort_violations += int(np.sum(follower_jerks > 3.8))
        self.prev_accelerations = acc.copy()

        if trust_scores is not None and len(trust_scores) > 0:
            tr = np.asarray(trust_scores, dtype=float)
            self.trusts.extend(tr.tolist())
            if np.min(tr) < 0.5:
                self.low_trust_time += dt_step

        self.last_time = float(t)

    def update(self, time: float, gap: float, velocity: float, accel: float, jerk: float, trust: float):
        """Legacy scalar update interface."""
        dt_step = self.dt if self.last_time is None else max(0.0, float(time) - self.last_time)
        self.num_timesteps += 1
        self.gaps.append(float(gap))
        if gap < self.min_gap:
            self.min_gap = float(gap)
            self.min_gap_time = float(time)
        if gap < 2.0:
            self.gap_violations += 1
        if gap <= 0.0:
            self.mark_collision(time)
        self.velocities.append(float(velocity))
        self.accelerations.append(float(accel))
        if accel < -6.0:
            self.harsh_braking_count += 1
        self.jerks.append(float(jerk))
        if abs(jerk) > self.max_jerk:
            self.max_jerk = abs(float(jerk))
            self.max_jerk_time = float(time)
        if abs(jerk) > 2.0:
            self.jerk_violations += 1
        if abs(jerk) > 3.8:
            self.comfort_violations += 1
        self.trusts.append(float(trust))
        if trust < 0.5:
            self.low_trust_time += dt_step
        self.last_time = float(time)

    def compute_metrics(self) -> SafetyMetrics:
        """Compute final safety metrics."""
        min_gap = self.min_gap if self.gaps else 0.0
        mean_gap = statistics.mean(self.gaps) if self.gaps else 0.0
        gap_std = statistics.stdev(self.gaps) if len(self.gaps) > 1 else 0.0

        min_ttc = self.min_ttc if self.ttcs else float("inf")
        mean_ttc = statistics.mean(self.ttcs) if self.ttcs else 0.0

        min_velocity = min(self.velocities) if self.velocities else 0.0
        mean_velocity = statistics.mean(self.velocities) if self.velocities else 0.0
        velocity_std = statistics.stdev(self.velocities) if len(self.velocities) > 1 else 0.0

        max_accel = max(self.accelerations) if self.accelerations else 0.0
        max_decel = max((-a for a in self.accelerations), default=0.0)
        mean_abs_accel = statistics.mean(abs(a) for a in self.accelerations) if self.accelerations else 0.0
        accel_std = statistics.stdev(self.accelerations) if len(self.accelerations) > 1 else 0.0

        max_jerk = self.max_jerk if self.jerks else 0.0
        mean_abs_jerk = statistics.mean(abs(j) for j in self.jerks) if self.jerks else 0.0
        jerk_std = statistics.stdev(self.jerks) if len(self.jerks) > 1 else 0.0

        min_trust = min(self.trusts) if self.trusts else 1.0
        mean_trust = statistics.mean(self.trusts) if self.trusts else 1.0
        trust_std = statistics.stdev(self.trusts) if len(self.trusts) > 1 else 0.0

        safety_score = self._compute_safety_score(
            min_gap,
            self.gap_violations,
            max_decel,
            max_jerk,
            self.jerk_violations,
            min_trust,
            self.collision_occurred,
        )

        false_positive_rate = 1.0 if (self.attack_time is None and self.attack_detected) else 0.0
        total_time = self.last_time if self.last_time is not None else 0.0

        return SafetyMetrics(
            collision_occurred=self.collision_occurred,
            collision_time=self.collision_time,
            collision_vehicle_id=self.collision_vehicle_id,
            min_gap=min_gap,
            min_gap_time=self.min_gap_time,
            mean_gap=mean_gap,
            std_gap=gap_std,
            gap_std=gap_std,
            gap_violations=self.gap_violations,
            min_ttc=min_ttc,
            min_ttc_time=self.min_ttc_time,
            mean_ttc=mean_ttc,
            ttc_violations=self.ttc_violations,
            min_velocity=min_velocity,
            mean_velocity=mean_velocity,
            velocity_std=velocity_std,
            max_accel=max_accel,
            max_decel=max_decel,
            mean_abs_accel=mean_abs_accel,
            accel_std=accel_std,
            harsh_braking_count=self.harsh_braking_count,
            max_jerk=max_jerk,
            max_jerk_time=self.max_jerk_time,
            mean_abs_jerk=mean_abs_jerk,
            jerk_std=jerk_std,
            jerk_violations=self.jerk_violations,
            comfort_violations=self.comfort_violations,
            min_trust_score=min_trust,
            mean_trust_score=mean_trust,
            min_trust=min_trust,
            mean_trust=mean_trust,
            trust_std=trust_std,
            low_trust_duration=self.low_trust_time,
            detection_occurred=self.attack_detected,
            attack_detected=self.attack_detected,
            detection_time=self.detection_time,
            detected_vehicle_id=self.detected_vehicle_id,
            false_positive_rate=false_positive_rate,
            total_simulation_time=total_time,
            num_timesteps=self.num_timesteps,
            dt=self.dt,
            overall_safety_score=safety_score,
            attack_time=self.attack_time,
            attack_magnitude=self.attack_magnitude,
        )

    def get_metrics(self) -> SafetyMetrics:
        """Alias for compute_metrics()."""
        return self.compute_metrics()

    def summarize(self) -> str:
        """Return a human-readable summary string."""
        m = self.compute_metrics()
        return (
            f"SafetySummary(collision={m.collision_occurred}, "
            f"min_gap_m={m.min_gap:.2f}, max_jerk={m.max_jerk:.2f}, "
            f"detection_occurred={m.detection_occurred}, "
            f"safety_score={m.overall_safety_score:.1f}/100)"
        )

    def _compute_safety_score(
        self,
        min_gap: float,
        gap_violations: int,
        max_decel: float,
        max_jerk: float,
        jerk_violations: int,
        min_trust: float,
        collision: bool,
    ) -> float:
        if collision:
            return 0.0
        score = 100.0
        if min_gap < 2.0:
            score -= 50.0
        elif min_gap < 5.0:
            score -= 20.0
        score -= min(25.0, gap_violations * 0.5)
        if max_decel > 9.0:
            score -= 20.0
        elif max_decel > 6.0:
            score -= 10.0
        if max_jerk > 20.0:
            score -= 15.0
        elif max_jerk > 10.0:
            score -= 5.0
        score -= min(15.0, jerk_violations * 0.2)
        if min_trust < 0.3:
            score -= 10.0
        elif min_trust < 0.5:
            score -= 5.0
        return max(0.0, min(100.0, score))

    def to_dict(self) -> Dict[str, Any]:
        return self.compute_metrics().to_dict()


def collect_safety_metrics(sim_history) -> Dict[str, Any]:
    """Convenience wrapper for history-based metrics collection."""
    collector = SafetyMetricsCollector()
    for entry in sim_history:
        collector.update(
            time=entry.get("time", 0.0),
            gap=entry.get("gap", 0.0),
            velocity=entry.get("velocity", 0.0),
            accel=entry.get("accel", 0.0),
            jerk=entry.get("jerk", 0.0),
            trust=entry.get("trust", 1.0),
        )
        if entry.get("collision", False):
            collector.mark_collision(entry["time"])
    return collector.to_dict()
