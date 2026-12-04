"""H39 Natural Memory roadmap QA runner: one command, zero cloud calls.

QUICK: targeted 7H/7I/7J/7K/7L synthetic and privacy tests (one pass).
FINAL: entire Python suite + offline Groq baseline + Windows .NET build.
Real user confirmation, cloud/privacy review and desktop interaction are
separate MANUAL acceptance gates; this script cannot certify them.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = "apps/satou-desktop/Satou.Desktop.csproj"


def commands(mode: str, python: str = sys.executable) -> list[tuple[str, list[str]]]:
    """Do not introduce a Groq live flag or read .env in either QA mode."""
    if mode == "quick":
        return [(
            "H39 memory focused regression",
            [python, "-m", "unittest", "discover", "-s", "tests",
             "-p", "test_h39ne1e7*.py", "-q"],
        )]
    if mode == "final":
        return [
            (
                "Complete Python regression suite",
                [python, "-m", "unittest", "discover", "-s", "tests", "-q"],
            ),
            (
                "Offline synthetic Groq baseline (no cloud)",
                [python, "-m",
                 "scripts.evaluate_groq_memory_shadow_h39ne1e7i",
                 "--diagnostics", "--review-shadow"],
            ),
            (
                "Desktop .NET build",
                ["dotnet", "build", DESKTOP, "--nologo"],
            ),
        ]
    raise ValueError("unsupported_qa_mode")


def main(argv=None, *, runner=None, emit=print, python=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("quick", "final"), default="quick")
    parser.add_argument("--dry-run", action="store_true",
                        help="show all QA commands without executing them")
    args = parser.parse_args(argv)
    if runner is None:
        runner = subprocess.run
    steps = commands(args.mode, python or sys.executable)
    # No secret file loading, Groq opt-in, model calls or memory writes.
    env = os.environ.copy()
    env.pop("GROQ_API_KEY", None)
    failures = 0
    for title, command in steps:
        emit("QA_STEP: " + title)
        if args.dry_run:
            emit("DRY_RUN: " + " ".join(command))
            continue
        try:
            result = runner(command, cwd=ROOT, env=env, check=False)
            status = int(result.returncode)
        except (FileNotFoundError, OSError):
            # Fail closed; the final check is not a pass if dotnet is missing.
            status = 127
        emit(("PASS" if status == 0 else "FAIL") + ": " + title)
        if status != 0:
            failures += 1
    emit("QA_REPORT mode=" + args.mode +
         " steps=" + str(len(steps)) +
         " failed=" + str(failures) +
         " cloud_calls=0")
    if args.mode == "final":
        emit("MANUAL_GATES_NOT_EVALUATED: native UI clicks, IPC, actual "
             "Capri consent, privacy outbound verification, user acceptance")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
