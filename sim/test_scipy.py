#!/usr/bin/env python3
"""Test if scipy is available and run report.py"""

import sys
import subprocess

# Test scipy import
try:
    from scipy import stats as scipy_stats
    import numpy as np
    print(f"✓ scipy {scipy_stats.__version__} available")
    print(f"✓ numpy {np.__version__} available")
except ImportError as e:
    print(f"✗ Import failed: {e}")
    sys.exit(1)

# Run report.py
print("\nRunning report.py...")
result = subprocess.run([sys.executable, "report.py"], capture_output=True, text=True)
print(result.stdout)
if result.stderr:
    print("STDERR:", result.stderr)
print(f"Exit code: {result.returncode}")
