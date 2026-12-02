#!/usr/bin/env python3
"""
Unified Verification & Test Runner for CyberAdapt.
Runs Rust crate tests, pytest test suite, verify_fast.py, and verification scripts.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_step(name: str, cmd, cwd: Path):
    print(f"\n{'=' * 70}\n>>> {name}\n{'=' * 70}")
    proc = subprocess.run(cmd, cwd=str(cwd))
    if proc.returncode != 0:
        print(f"\n✗ FAILED: {name} (exit code {proc.returncode})")
        sys.exit(proc.returncode)
    print(f"✓ PASSED: {name}")


def main():
    run_step("Rust Crate & Dudect Constant-Time Tests", ["cargo", "test", "--release"], ROOT / "native")
    run_step("Pytest Suite (tests/)", [sys.executable, "-m", "pytest", "tests/", "-v"], ROOT)
    run_step("Fast Standalone Integration Smoke Checks", [sys.executable, str(ROOT / "tests" / "verify_fast.py")], ROOT)
    run_step("Ablation Studies Verification", [sys.executable, str(ROOT / "scripts" / "verify_ablation.py")], ROOT)
    run_step("Data Integrity Verification", [sys.executable, str(ROOT / "scripts" / "verify_integrity.py")], ROOT)
    print("\nALL CYBERADAPT VERIFICATION CHECKS PASSED ✓")
    return 0


if __name__ == "__main__":
    sys.exit(main())
