"""Private line-delimited JSON worker for Supertonic's separate Python venv.

Never accepts network addresses or executable commands. Loads CPU ONNX once.
Stdout is reserved exclusively for JSON protocol replies.
"""
from __future__ import annotations

import argparse
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
import time


def _working_set_bytes() -> int | None:
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class MemoryCounters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                (field, ctypes.c_size_t) for field in (
                    "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                    "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                    "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage"
                )
            ]

        get_current = ctypes.WinDLL("kernel32").GetCurrentProcess
        get_current.argtypes = []
        get_current.restype = wintypes.HANDLE
        get_memory = ctypes.WinDLL("psapi").GetProcessMemoryInfo
        get_memory.argtypes = [wintypes.HANDLE, ctypes.POINTER(MemoryCounters), wintypes.DWORD]
        get_memory.restype = wintypes.BOOL
        counters = MemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        if get_memory(get_current(), ctypes.byref(counters), counters.cb):
            return int(counters.WorkingSetSize)
    except (OSError, AttributeError):
        pass
    return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--assets", required=True)
    parser.add_argument("--voice", choices=("F1", "F2", "F3", "F4", "F5"), required=True)
    args = parser.parse_args()
    source = Path(args.source).expanduser().resolve()
    assets = Path(args.assets).expanduser().resolve()
    sys.path.insert(0, str(source / "py"))
    try:
        import soundfile as sf
        from helper import load_text_to_speech, load_voice_style
        with redirect_stdout(io.StringIO()):
            model = load_text_to_speech(str(assets / "onnx"), use_gpu=False)
            style = load_voice_style([str(assets / "voice_styles" / (args.voice + ".json"))])
        print(json.dumps({"ready": True}), flush=True)
    except Exception as exc:
        print(json.dumps({"ready": False, "error": type(exc).__name__}), flush=True)
        return 1

    for line in sys.stdin:
        try:
            request = json.loads(line)
            if request == {"action": "shutdown"}:
                print(json.dumps({"stopping": True, "pid": os.getpid(),
                                  "working_set_bytes": _working_set_bytes()}), flush=True)
                return 0
            if not isinstance(request, dict) or request.get("action") != "synthesize":
                raise ValueError("Unknown worker action")
            text = request.get("text")
            language = request.get("lang")
            steps = request.get("steps")
            speed = request.get("speed")
            output = Path(request["output"]).resolve()
            if not isinstance(text, str) or not 1 <= len(text) <= 500:
                raise ValueError("Text length out of range")
            if language not in {"id", "en", "na"}:
                raise ValueError("Unsupported language")
            if not isinstance(steps, int) or not 2 <= steps <= 16:
                raise ValueError("Invalid steps")
            if not isinstance(speed, (int, float)) or not 0.7 <= speed <= 1.5:
                raise ValueError("Invalid speed")
            started = time.perf_counter()
            wav, durations = model(text, language, style, steps, float(speed))
            length = max(1, int(model.sample_rate * durations[0].item()))
            output.parent.mkdir(parents=True, exist_ok=True)
            sf.write(str(output), wav[0, :length], model.sample_rate)
            print(json.dumps({"ok": True, "elapsed": round(time.perf_counter() - started, 3)}), flush=True)
        except Exception as exc:
            print(json.dumps({"ok": False, "error": type(exc).__name__}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
