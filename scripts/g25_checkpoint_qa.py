#!/usr/bin/env python3
"""G25 deterministic, local-only Capri checkpoint evidence collector.

This script is read-only with respect to tracked source files. It never
opens camera/microphone, injects OS input, starts Capri, calls cloud APIs,
changes git refs, or marks the release accepted. It writes unique local
QA evidence under benchmarks/g25-checkpoints/.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import uuid

BRANCH = "feature/c16-g25-final-qa-stable-checkpoint"
BASE_COMMIT = "23dcfad8b9ad8956145abb324d3cf11ffc9ccf7f"
EXPECTED_G9 = 1587
EXPECTED_SMOKE = 989

# Fixed allowlist. Never interpolate filenames, paths or commands from
# the mapping profile, an LLM response, the UI, or an uploaded document.
FOCUSED = (
    "test_c16_g246c_hold_first_cursor_motion.py",
    "test_c16_g246b_left_auto_drag.py",
    "test_c16_g246_same_pose_auto_rearm.py",
    "test_c16_g245c_hold_prepress_stability.py",
    "test_c16_g245b_gesture_state_feedback.py",
    "test_c16_g245a_preview_hover_controls.py",
    "test_c16_g243_preview_window.py",
    "test_c16_g244_preview_themes.py",
    "test_c16_g242_keyboard_slots.py",
    "test_c16_g233k_live_hold_to_talk.py",
)


def checkpoints():
    stages = [
        ("python_syntax", [sys.executable, "-m", "compileall", "-q",
                           "satou/control", "satou/desktop_bridge",
                           "satou/voice"], None),
    ]
    stages.append(("g25_contract",
                   [sys.executable, "-m", "unittest", "discover",
                    "-s", "tests", "-p",
                    "test_c16_g25_checkpoint_contract.py", "-v"], None))
    for index, name in enumerate(FOCUSED, 1):
        stages.append((
            f"focused_{index:02d}",
            [sys.executable, "-m", "unittest", "discover", "-s", "tests",
             "-p", name, "-v"],
            None,
        ))
    stages.extend([
        ("g9_offline", [sys.executable, "-m",
                        "satou.control.gesture_qa_bundle_g9", "--offline"],
         rf"\[C16-G9\] PASS: total={EXPECTED_G9}/{EXPECTED_G9}; "
         r"camera=OFF; cursor_moves=0; cloud=OFF\."),
        ("dotnet_build", ["dotnet", "build", "--no-restore",
                          "apps/satou-desktop/Satou.Desktop.csproj"], None),
        ("desktop_smoke", ["dotnet", "run", "--no-restore", "--project",
                           "apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj"],
         rf"PASS: \[AVATAR SMOKE\] checks={EXPECTED_SMOKE} \| failures=0"),
    ])
    return stages


def git(root: Path, *argv: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *argv], cwd=root, capture_output=True,
                          text=True, encoding="utf-8", errors="replace",
                          check=False, timeout=20)


def read_provenance(root: Path) -> dict[str, str]:
    head = git(root, "rev-parse", "HEAD")
    branch = git(root, "branch", "--show-current")
    rooted = git(root, "rev-parse", "--show-toplevel")
    if any(r.returncode != 0 for r in (head, branch, rooted)):
        raise RuntimeError("cannot_read_local_git_checkout")
    # Only the expected relative checkout: never run tests from a
    # differently selected Git repository or a detached branch.
    if Path(rooted.stdout.strip()).resolve() != root.resolve():
        raise RuntimeError("not_repository_root")
    if branch.stdout.strip() != BRANCH:
        raise RuntimeError("wrong_branch_g25_required")
    ancestry = git(root, "merge-base", "--is-ancestor", BASE_COMMIT, "HEAD")
    if ancestry.returncode != 0:
        raise RuntimeError("expected_g246c_base_not_ancestor")
    # Untracked files and private backup files MUST be left alone.
    # A tracked diff makes a checkpoint nonreproducible: report and
    # stop, without reverting or touching any of the changes.
    tracked = git(root, "status", "--porcelain", "--untracked-files=no")
    if tracked.returncode != 0:
        raise RuntimeError("cannot_read_tracked_git_status")
    if tracked.stdout.strip():
        raise RuntimeError("tracked_changes_detected_no_reset_performed")
    return {"branch": BRANCH, "commit": head.stdout.strip(),
            "baseline_commit": BASE_COMMIT}


def create_unique_dir(root: Path) -> Path:
    parent = root / "benchmarks" / "g25-checkpoints"
    parent.mkdir(parents=True, exist_ok=True)
    time = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder = parent / f"{time}-{uuid.uuid4().hex[:10]}"
    folder.mkdir(exist_ok=False)
    return folder


def run_stage(root: Path, folder: Path, name: str,
              argv: list[str], required: str | None) -> dict:
    log = folder / f"{name}.log"
    try:
        with log.open("x", encoding="utf-8") as output:
            completed = subprocess.run(argv, cwd=root, stdout=output,
                                       stderr=subprocess.STDOUT,
                                       stdin=subprocess.DEVNULL,
                                       shell=False, timeout=1200,
                                       check=False)
        code = completed.returncode
        status = "PASS" if code == 0 else "FAIL"
    except subprocess.TimeoutExpired:
        code, status = None, "TIMEOUT"
    except (OSError, ValueError):
        code, status = None, "ERROR"
    evidence = True
    if required is not None and status == "PASS":
        # Only local test output. Never copy raw tracebacks to summary.
        try:
            evidence = re.search(required, log.read_text(
                encoding="utf-8", errors="replace")) is not None
        except OSError:
            evidence = False
        if not evidence:
            status = "MISSING_PASS_MARKER"
    return {"stage": name, "status": status,
            "exit_code": code, "log": log.name,
            "required_marker_found": evidence}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true",
                        help="Print fixed non-injecting QA plan only.")
    args = parser.parse_args(argv)
    stages = checkpoints()
    if args.dry_run:
        print("[G25] DRY RUN ONLY; no tests or files executed.")
        for name, command, _ in stages:
            print(f"[G25] {name}: {json.dumps(command)}")
        return 0
    if platform.system() != "Windows":
        print("[G25] BLOCKED: native Windows verification required.")
        return 2
    root = Path(__file__).resolve().parent.parent
    try:
        provenance = read_provenance(root)
    except RuntimeError as exc:
        print(f"[G25] BLOCKED: {exc}")
        print("[G25] No source files, local assets or git refs changed.")
        return 2
    folder = create_unique_dir(root)
    summary = {
        "schema": "g25-offline-checkpoint-v1",
        "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        **provenance,
        "expected_g9": EXPECTED_G9,
        "expected_smoke": EXPECTED_SMOKE,
        "native_camera_and_input_tested": False,
        "owner_manual_acceptance": "PENDING",
        "stable_release_approved": False,
        "automated_status": "FAILED_OR_INCOMPLETE",
        "stages": [],
    }
    try:
        for name, command, marker in stages:
            print(f"[G25] RUN: {name}", flush=True)
            result = run_stage(root, folder, name, command, marker)
            summary["stages"].append(result)
            print(f"[G25] {name}: {result['status']}", flush=True)
            if result["status"] != "PASS":
                break
        if len(summary["stages"]) == len(stages) and all(
            stage["status"] == "PASS" for stage in summary["stages"]
        ):
            summary["automated_status"] = "PASS_PENDING_MANUAL"
    finally:
        # Sanitized metadata only. Test logs are strictly local and may
        # contain user environment paths; NEVER auto-upload them.
        (folder / "summary.json").write_text(
            json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
        (folder / "README.txt").write_text(
            "G25 CHECKPOINT EVIDENCE (LOCAL ONLY)\n"
            "Share summary.json first; review stage logs before sharing.\n"
            "This does not attest real camera, F12, mouse or Mic acceptance.\n"
            "Do not publish .env, config, tracebacks, backups or private paths.\n",
            encoding="utf-8")
        print("[G25] Local evidence: " + str(folder.relative_to(root)))
        print("[G25] Automated: " + summary["automated_status"])
        print("[G25] Manual native acceptance: PENDING")
        print("[G25] No merge/tag/release or camera/OS input occurred.")
    return 0 if summary["automated_status"] == "PASS_PENDING_MANUAL" else 1


if __name__ == "__main__":
    raise SystemExit(main())
