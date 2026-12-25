"""Recompute the Group 5 report from the public numeric evidence only."""
import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
TASKS = [
    ("review", "Table I | input handling test and four recorded observations",
     "reproduction/tools/check_review.py"),
    ("motion", "Table II | paired measurements from window distances and motion errors",
     "experiments/evaluate_motion/recompute.py"),
    ("motion", "Table II | bootstrap intervals, timing and zero-motion check",
     "reproduction/tools/verify_results.py"),
    ("render", "Table IV | rendering time and fidelity from logged measurements",
     "reproduction/tools/verify_resolution.py"),
    ("motion", "Tables III, V, VI, VII | timing controls, ablations, costs and avatars",
     "reproduction/tools/verify_supplement.py"),
]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--only", choices=("review", "motion", "render"), help="Run one study")
    args = p.parse_args()
    if args.only in (None, "motion"):
        try:
            import numpy  # noqa: F401
        except ImportError:
            p.error("Install NumPy in this interpreter. See REPRODUCE.md.")
    for study, title, script in TASKS:
        if args.only and args.only != study:
            continue
        print("\n" + title, flush=True)
        result = subprocess.run([sys.executable, "-B", str(ROOT / script)], cwd=ROOT)
        if result.returncode:
            raise SystemExit(f"FAILED: {script} (exit {result.returncode})")
    print("\nPASS: selected offline checks. No video rendering or hosted inference was performed.")


if __name__ == "__main__":
    main()
