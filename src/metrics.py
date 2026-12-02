"""
Safety Metrics - Simple calculations for gap, headway, and collisions.
"""

import numpy as np
from typing import Dict, List


def calculate_gap(distance: float, vehicle_length: float) -> float:
    """Calculate following gap (front-to-front distance minus vehicle length)."""
    return distance - vehicle_length


def calculate_headway(gap: float, velocity: float) -> float:
    """Calculate time headway (gap / velocity) in seconds."""
    if velocity <= 0:
        return 0.0
    return gap / velocity


def check_collision(gap: float) -> bool:
    """Check if collision occurred (gap <= 0)."""
    return gap <= 0


def check_unsafe(gap: float, safe_distance: float) -> bool:
    """Check if gap is below safe threshold."""
    return gap < safe_distance


def compute_metrics(results: List[Dict]) -> Dict:
    """Compute summary statistics from normalized simulation run dicts."""
    gaps = [float(r.get("gap_m", r.get("min_gap", 0.0))) for r in results]
    headways = [float(r.get("hw_s", r.get("mean_headway", 0.0))) for r in results]

    return {
        "gap": {
            "mean": float(np.mean(gaps)) if gaps else 0.0,
            "std": float(np.std(gaps)) if gaps else 0.0,
            "min": float(np.min(gaps)) if gaps else 0.0,
            "max": float(np.max(gaps)) if gaps else 0.0,
        },
        "headway": {
            "mean": float(np.mean(headways)) if headways else 0.0,
            "std": float(np.std(headways)) if headways else 0.0,
            "min": float(np.min(headways)) if headways else 0.0,
            "max": float(np.max(headways)) if headways else 0.0,
        },
        "collisions": sum(1 for r in results if r.get("collision", r.get("gap_m", r.get("min_gap", 1.0)) <= 0)),
        "total_runs": len(results),
    }


def compute_detection_rate(results: List[Dict]) -> float:
    """Calculate detection rate from results."""
    if not results:
        return 0.0
    detected = sum(
        1 for r in results
        if (r.get("first_det") is not None if "first_det" in r else bool(r.get("detected", False)))
    )
    return detected / len(results)
