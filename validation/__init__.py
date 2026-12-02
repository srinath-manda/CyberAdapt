"""
CyberAdapt Validation Framework (Phase 2)
Sub-threshold attack evaluation and statistical analysis

Note: Some classes in this module are adapted to work with the existing
function-based sim.py interface. Full integration pending.
"""

# Core classes that are ready to use
try:
    from .safety_metrics import SafetyMetrics
    __all__ = ['SafetyMetrics']
except ImportError:
    __all__ = []

# Additional modules available but may need integration work
# from .subthreshold_generator import SubthresholdGenerator
# from .subthreshold_runner import SubthresholdRunner  
# from .statistical_analysis import StatisticalAnalysis

__version__ = '1.0.0'
