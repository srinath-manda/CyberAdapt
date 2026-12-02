"""
Integration Framework
Adapters for connecting CyberAdapt to external simulators.

Note: Adapters are designed but require additional integration work
to fully connect with the function-based sim.py interface.
"""

# Base adapter always available
try:
    from .simulator_adapter import SimulatorAdapter, VehicleState, PlatoonState, ControlCommand
    __all__ = ['SimulatorAdapter', 'VehicleState', 'PlatoonState', 'ControlCommand']
except ImportError:
    __all__ = []

# Specific adapters (require integration)
# from .python_sim_adapter import PythonSimAdapter
# from .sumo_adapter import SUMOAdapter
