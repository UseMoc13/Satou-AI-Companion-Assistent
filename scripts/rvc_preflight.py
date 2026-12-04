"""S8.4-B read-only preflight for an independently installed RVC runtime.

Does not import torch, load speaker weights, download models, or change voice mode.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess

from satou.settings import ROOT

_REQUIRED_FLAGS = ("--model", "--input", "--output", "--pitch", "--f0-method", "--index-rate")


def _resolve(name: str) -> Path:
    candidate = Path(name).expanduser()
    return (candidate if candidate.is_absolute() else ROOT / candidate).resolve()


def inspect_runtime(python: Path, source: Path, *, timeout: float = 12.0) -> dict:
    python, source = Path(python).resolve(), Path(source).resolve()
    cli = source / "infer" / "cli.py"
    missing = []
    if not python.is_file():
        missing.append("RVC Python executable")
    if not cli.is_file():
        missing.append("RVC infer/cli.py")
    if missing:
        return {"ready": False, "missing": missing, "unsupported": []}
    if not 1 <= timeout <= 30:
        raise ValueError("Preflight timeout must be 1..30 seconds")
    try:
        result = subprocess.run(
            [str(python), str(cli), "--help"], cwd=str(source),
            stdin=subprocess.DEVNULL, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ready": False, "missing": [], "unsupported": [],
                "error": type(exc).__name__}
    if result.returncode != 0:
        return {"ready": False, "missing": [], "unsupported": [],
                "error": "CliHelpFailed"}
    help_text = result.stdout
    unsupported = [flag for flag in _REQUIRED_FLAGS if flag not in help_text]
    return {"ready": not unsupported, "missing": [],
            "unsupported": unsupported}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Check installed RVC CLI compatibility; no model loading")
    parser.add_argument("--rvc-python", required=True)
    parser.add_argument("--rvc-source", required=True)
    args = parser.parse_args(argv)
    result = inspect_runtime(_resolve(args.rvc_python), _resolve(args.rvc_source))
    if result["ready"]:
        print("[Satou] RVC CLI preflight OK. Model and conversion remain untested.")
        return 0
    print("[Satou] RVC CLI preflight incomplete.")
    if result["missing"]:
        print("Missing:", ", ".join(result["missing"]))
    if result["unsupported"]:
        print("Missing supported flags:", ", ".join(result["unsupported"]))
    if "error" in result:
        print("Error category:", result["error"])
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
