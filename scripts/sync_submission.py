#!/usr/bin/env python3
"""
Sync Submission Package (Single Source of Truth Workflow).
Regenerates canonical paper tables/figures & statistical reports, recompiles
paper/paper.tex via pdflatex if available, and mirrors synchronized artifacts
into SUBMISSION/.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def find_pdflatex():
    cand = shutil.which("pdflatex")
    if cand:
        return cand
    local = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "MiKTeX" / "miktex" / "bin" / "x64" / "pdflatex.exe"
    if local.exists():
        return str(local)
    for p in (
        Path(r"C:\Program Files\MiKTeX\miktex\bin\x64\pdflatex.exe"),
        Path(r"C:\Program Files (x86)\MiKTeX\miktex\bin\x64\pdflatex.exe"),
    ):
        if p.exists():
            return str(p)
    return None


def main():
    print("=" * 70)
    print("CYBERADAPT SUBMISSION SYNC")
    print("=" * 70)

    for label, cmd, cwd in [
        ("sim/gen.py (LaTeX tables & figures)", [sys.executable, str(ROOT / "sim" / "gen.py")], ROOT / "sim"),
        ("sim/report.py (scenario report)", [sys.executable, str(ROOT / "sim" / "report.py")], ROOT / "sim"),
        ("scripts/generate_validation_report.py", [sys.executable, str(ROOT / "scripts" / "generate_validation_report.py")], ROOT),
    ]:
        print(f"\n>>> Running {label}...")
        proc = subprocess.run(cmd, cwd=str(cwd))
        if proc.returncode != 0:
            print(f"FAILED: {label}")
            return proc.returncode

    pdflatex = find_pdflatex()
    paper_dir = ROOT / "paper"
    if pdflatex:
        print(f"\n>>> Compiling paper/paper.tex via {pdflatex}...")
        for pass_num in range(1, 4):
            proc = subprocess.run(
                [pdflatex, "-interaction=nonstopmode", "paper.tex"],
                cwd=str(paper_dir),
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0:
                print(f"pdflatex pass {pass_num} failed:\n{proc.stdout[-1000:]}")
                return proc.returncode
        for ext in ("aux", "log", "out", "toc"):
            tmp = paper_dir / f"paper.{ext}"
            if tmp.exists():
                tmp.unlink()
        print("  ✓ Compiled paper/paper.pdf cleanly (aux files cleaned)")
    else:
        print("\n⚠ pdflatex not found; skipping PDF compilation")

    sub = ROOT / "SUBMISSION"
    sub.mkdir(exist_ok=True)
    copies = [
        (paper_dir / "paper.tex", sub / "08_RESEARCH_PAPER.tex"),
        (paper_dir / "paper.pdf", sub / "08_RESEARCH_PAPER.pdf"),
        (ROOT / "results" / "sim_results.json", sub / "02_SIMULATION_RESULTS.json"),
        (ROOT / "results" / "scenario_results.md", sub / "03_SCENARIO_RESULTS.md"),
        (ROOT / "docs" / "VALIDATION_REPORT.md", sub / "01_VALIDATION_REPORT.md"),
    ]
    print("\n>>> Syncing canonical files to SUBMISSION/...")
    for src, dst in copies:
        if src.exists():
            shutil.copy2(src, dst)
            print(f"  ✓ {src.relative_to(ROOT)} -> {dst.relative_to(ROOT)}")

    print("\nSUBMISSION SYNC COMPLETE ✓")
    return 0


if __name__ == "__main__":
    sys.exit(main())
