#!/usr/bin/env python3
"""
Sub-Threshold Attack Generator
Generates attacks that stay below detection thresholds to test defense robustness.
"""

import math
from enum import Enum
from typing import Callable, Dict, Any
from dataclasses import dataclass


class AttackType(Enum):
    """Types of sub-threshold attacks."""
    CONSTANT = "constant"           # Constant bias
    RAMP = "ramp"                   # Linear ramp
    SINE = "sine"                   # Sinusoidal variation
    STEP = "step"                   # Step function
    SAWTOOTH = "sawtooth"          # Sawtooth wave


@dataclass
class AttackConfig:
    """Configuration for a sub-threshold attack."""
    attack_type: AttackType
    magnitude: float              # Base magnitude (m/s² for accel attacks)
    frequency: float = 0.1        # For periodic attacks (Hz)
    start_time: float = 5.0       # When attack starts (s)
    duration: float = 20.0        # Attack duration (s)
    ramp_rate: float = 0.1        # For ramp attacks (m/s² per second)


class SubThresholdAttackGenerator:
    """
    Generates sub-threshold attacks that operate near detection boundaries.
    
    Design goal: Create attacks that stay below detection thresholds
    (jerk < 10 m/s³, accel change < 1.5 m/s) to test if defender can
    still detect and respond.
    """
    
    def __init__(self, config: AttackConfig):
        self.config = config
        self.attack_started = False
        
    def get_attack_signal(self, time: float) -> float:
        """
        Get attack signal at given time.
        Returns acceleration bias to inject (m/s²).
        """
        # Before attack starts
        if time < self.config.start_time:
            return 0.0
        
        # After attack ends
        if time > self.config.start_time + self.config.duration:
            return 0.0
        
        # During attack
        t_local = time - self.config.start_time  # Time since attack start
        
        if self.config.attack_type == AttackType.CONSTANT:
            return self._constant_attack(t_local)
        elif self.config.attack_type == AttackType.RAMP:
            return self._ramp_attack(t_local)
        elif self.config.attack_type == AttackType.SINE:
            return self._sine_attack(t_local)
        elif self.config.attack_type == AttackType.STEP:
            return self._step_attack(t_local)
        elif self.config.attack_type == AttackType.SAWTOOTH:
            return self._sawtooth_attack(t_local)
        else:
            return 0.0
    
    def _constant_attack(self, t: float) -> float:
        """Constant bias attack."""
        return self.config.magnitude
    
    def _ramp_attack(self, t: float) -> float:
        """Linear ramp attack."""
        # Ramps from 0 to magnitude over duration
        ramp_value = t * self.config.ramp_rate
        return min(ramp_value, self.config.magnitude)
    
    def _sine_attack(self, t: float) -> float:
        """Sinusoidal attack."""
        # Oscillates between 0 and magnitude
        omega = 2 * math.pi * self.config.frequency
        return self.config.magnitude * (1 + math.sin(omega * t)) / 2
    
    def _step_attack(self, t: float) -> float:
        """Step function attack."""
        # Steps up at half duration
        half_duration = self.config.duration / 2
        if t < half_duration:
            return self.config.magnitude / 2
        else:
            return self.config.magnitude
    
    def _sawtooth_attack(self, t: float) -> float:
        """Sawtooth wave attack."""
        period = 1.0 / self.config.frequency
        phase = (t % period) / period
        return self.config.magnitude * phase
    
    def should_detect(self, time: float, detection_threshold: float = 0.15) -> bool:
        """
        Check if attack should be detectable at given time.
        Used for validation - attacks above threshold should be detected.
        """
        signal = self.get_attack_signal(time)
        return abs(signal) > detection_threshold
    
    def get_severity_category(self) -> str:
        """
        Categorize attack severity.
        Returns: 'low', 'medium', 'high'
        """
        if self.config.magnitude < 0.5:
            return 'low'
        elif self.config.magnitude < 1.0:
            return 'medium'
        else:
            return 'high'


def generate_attack_suite(severities: list = None) -> list:
    """
    Generate a comprehensive suite of sub-threshold attacks.
    
    Args:
        severities: List of magnitude values to test (default: 10 levels)
    
    Returns:
        List of AttackConfig objects
    """
    if severities is None:
        # Default: 10 severity levels from 0.1 to 1.0 m/s²
        severities = [0.1 * i for i in range(1, 11)]
    
    attack_suite = []
    
    for severity in severities:
        # For each severity, test all attack types
        for attack_type in AttackType:
            config = AttackConfig(
                attack_type=attack_type,
                magnitude=severity,
                frequency=0.1,  # 0.1 Hz (10 second period)
                start_time=5.0,
                duration=20.0,
                ramp_rate=severity / 20.0  # Ramp to magnitude over 20s
            )
            attack_suite.append(config)
    
    return attack_suite


class SubthresholdGenerator:
    """Compatibility wrapper exposing generate_attack_suite() and create_injector()."""

    def generate_attack_suite(
        self,
        severities: list = None,
        attack_types: list = None,
    ) -> list:
        if severities is None:
            severities = [0.0, 0.25, 0.5, 0.75, 1.0]
        if attack_types is None:
            attack_types = list(AttackType)
        suite = []
        for sev in severities:
            for atype in attack_types:
                suite.append(
                    AttackConfig(
                        attack_type=atype,
                        magnitude=float(sev),
                        frequency=0.1,
                        start_time=20.0,
                        duration=30.0,
                        ramp_rate=float(sev) / 20.0,
                    )
                )
        return suite


def create_attacker_function(config: AttackConfig) -> Callable[[float], float]:
    """
    Create an attacker function for use with simulation.
    
    Returns a function that takes time and returns acceleration bias.
    """
    generator = SubThresholdAttackGenerator(config)
    return generator.get_attack_signal


# Pre-defined attack configurations for common scenarios
PREDEFINED_ATTACKS = {
    'low_constant': AttackConfig(
        attack_type=AttackType.CONSTANT,
        magnitude=0.3,
        start_time=5.0,
        duration=20.0
    ),
    'medium_ramp': AttackConfig(
        attack_type=AttackType.RAMP,
        magnitude=0.8,
        start_time=5.0,
        duration=20.0,
        ramp_rate=0.04  # 0.8 m/s² over 20s
    ),
    'high_sine': AttackConfig(
        attack_type=AttackType.SINE,
        magnitude=1.2,
        frequency=0.1,
        start_time=5.0,
        duration=20.0
    ),
    'stealth_sawtooth': AttackConfig(
        attack_type=AttackType.SAWTOOTH,
        magnitude=0.5,
        frequency=0.05,  # 20 second period
        start_time=5.0,
        duration=30.0
    )
}


def get_predefined_attack(name: str) -> AttackConfig:
    """Get a predefined attack configuration by name."""
    if name not in PREDEFINED_ATTACKS:
        raise ValueError(f"Unknown attack: {name}. Available: {list(PREDEFINED_ATTACKS.keys())}")
    return PREDEFINED_ATTACKS[name]


if __name__ == "__main__":
    # Test attack generation
    print("Testing Sub-Threshold Attack Generator")
    print("=" * 60)
    
    # Test constant attack
    config = AttackConfig(
        attack_type=AttackType.CONSTANT,
        magnitude=0.5,
        start_time=5.0,
        duration=10.0
    )
    
    generator = SubThresholdAttackGenerator(config)
    
    print(f"\nAttack Type: {config.attack_type.value}")
    print(f"Magnitude: {config.magnitude} m/s²")
    print(f"Start: {config.start_time}s, Duration: {config.duration}s")
    print(f"Severity: {generator.get_severity_category()}")
    print("\nTime (s) | Signal (m/s²)")
    print("-" * 30)
    
    for t in [0, 3, 5, 7, 10, 12, 15, 17]:
        signal = generator.get_attack_signal(t)
        detectable = "⚠" if generator.should_detect(t) else "✓"
        print(f"{t:7.1f}  | {signal:12.3f} {detectable}")
    
    # Test attack suite generation
    print("\n" + "=" * 60)
    print("Generating attack suite...")
    suite = generate_attack_suite(severities=[0.2, 0.5, 1.0])
    print(f"Generated {len(suite)} attack configurations")
    print(f"Types: {len(AttackType)} attack types")
    print(f"Severities: 3 levels")
    print(f"Total: {len(suite)} = 5 types × 3 severities")
