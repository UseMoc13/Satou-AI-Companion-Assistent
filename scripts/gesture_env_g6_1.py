"""C16-G6.1: local Python environment preflight for optional webcam preview.

No package installation, model download, camera access, file disclosure,
network request or PC input. --create-venv creates only an isolated directory
after explicit CLI intent, using this interpreter. The user separately elects
whether to run pip in that environment.
"""
from __future__ import annotations

from pathlib import Path
import struct
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
VENV_DIR = REPO_ROOT / "workspace" / ".venv-gesture"
MODEL_FILE = REPO_ROOT / "workspace" / "models" / "hand_landmarker.task"
MIN_MODEL_BYTES = 100_000
MAX_MODEL_BYTES = 50_000_000


def supported_python(*, version=None, bits=None) -> bool:
    version = sys.version_info[:2] if version is None else version
    bits = struct.calcsize("P") * 8 if bits is None else bits
    return (isinstance(version, (tuple, list)) and len(version) == 2
            and all(type(v) is int for v in version)
            and (3, 9) <= tuple(version) <= (3, 14) and bits == 64)


def venv_python() -> Path:
    return VENV_DIR / ("Scripts/python.exe" if sys.platform == "win32"
                       else "bin/python")


def model_present() -> bool:
    try:
        if MODEL_FILE.is_symlink() or not MODEL_FILE.is_file():
            return False
        size = MODEL_FILE.stat().st_size
        return MIN_MODEL_BYTES <= size <= MAX_MODEL_BYTES
    except (OSError, ValueError):
        return False


def _verify_installed(*, runner=subprocess.run) -> bool:
    executable = venv_python()
    if not executable.is_file():
        return False
    # Only verify imports/interfaces; do not initialize model or camera.
    script = (
        "import sys, cv2, mediapipe as mp;"
        "assert sys.maxsize > 2**32;"
        "assert hasattr(cv2, 'VideoCapture') and hasattr(cv2, 'imshow');"
        "assert hasattr(mp, 'tasks') and hasattr(mp.tasks, 'vision');"
        "assert hasattr(mp.tasks, 'BaseOptions');"
        "assert hasattr(mp.tasks.vision, 'HandLandmarker');"
        "assert hasattr(mp.tasks.vision, 'HandLandmarkerOptions');"
        "assert hasattr(mp.tasks.vision, 'RunningMode')"
    )
    try:
        result = runner([str(executable), "-c", script],
                        cwd=str(REPO_ROOT), stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL, timeout=25,
                        check=False, shell=False)
        return result.returncode == 0
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return False


def main(argv: list[str] | None = None, *,
         create_runner=subprocess.run, verify_runner=subprocess.run) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args not in (["--probe"], ["--create-venv"], ["--verify"]):
        print("Usage: python scripts/gesture_env_g6_1.py "
              "[--probe | --create-venv | --verify]")
        return 2
    print("[C16-G6.1] Camera=OFF; mouse=OFF; no download/install by helper.")
    print("[C16-G6.1] Current interpreter: Python "
          f"{sys.version_info.major}.{sys.version_info.minor}, "
          f"{struct.calcsize('P') * 8}-bit.")
    if args == ["--probe"]:
        print("[C16-G6.1] python_compatible="
              f"{str(supported_python()).lower()}; "
              f"venv_exists={str(venv_python().is_file()).lower()}; "
              f"model_present={str(model_present()).lower()}.")
        return 0
    if args == ["--create-venv"]:
        if not supported_python():
            print("[C16-G6.1] Interpreter incompatible. Choose installed "
                  "64-bit Python 3.9-3.14; do not alter main Satou runtime.")
            return 1
        if venv_python().is_file():
            print("[C16-G6.1] Isolated gesture venv already exists; untouched.")
            return 0
        if VENV_DIR.exists():
            print("[C16-G6.1] Partial/existing environment directory found. "
                  "Not overwriting any local files.")
            return 1
        try:
            result = create_runner(
                [sys.executable, "-m", "venv", str(VENV_DIR)],
                cwd=str(REPO_ROOT), stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, timeout=90,
                check=False, shell=False)
            if result.returncode != 0 or not venv_python().is_file():
                print("[C16-G6.1] venv_creation_failed; no dependencies installed.")
                return 1
        except (OSError, ValueError, subprocess.TimeoutExpired):
            print("[C16-G6.1] venv_creation_failed; no dependencies installed.")
            return 1
        print("[C16-G6.1] isolated_venv_created; no packages installed.")
        return 0

    packages = _verify_installed(runner=verify_runner)
    model = model_present()
    print("[C16-G6.1] dependencies_ready="
          f"{str(packages).lower()}; model_present={str(model).lower()}.")
    print("[C16-G6.1] Webcam was not accessed.")
    return 0 if packages and model else 1


if __name__ == "__main__":
    raise SystemExit(main())
