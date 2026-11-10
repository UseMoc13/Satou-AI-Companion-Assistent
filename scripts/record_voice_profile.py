"""S6e.1 console recorder: preserve interactivity, avoid PowerShell stderr pipeline.

Run: python -m scripts.record_voice_profile --output voice-local-test.log

The file stores full raw terminal output including transcripts and answers.
Keep it private. Use scripts.analyze_voice_profile to share metrics only.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys


def _write_console_line(line: str) -> None:
    """Show output without dropping Unicode from the UTF-8 private log.

    Windows consoles or redirected stdout can use legacy code pages. Only
    the display falls back to escaped Unicode; the log retains exact text.
    """
    try:
        sys.stdout.write(line)
    except UnicodeEncodeError:
        encoding = getattr(sys.stdout, "encoding", None) or "ascii"
        safe = line.encode(encoding, errors="backslashreplace").decode(encoding)
        sys.stdout.write(safe)
    sys.stdout.flush()


def run_recording(output: Path, *, python: str | None = None) -> int:
    """Run Satou as a child with inherited stdin and tee merged output.

    stderr is merged inside Python, so PowerShell does not mislabel a
    Python RequestsDependencyWarning as a native command error.
    """
    if output.exists():
        raise FileExistsError(f"File log sudah ada: {output}. Pilih nama baru.")
    root = Path(__file__).resolve().parents[1]
    command = [python or sys.executable, "-u", str(root / "main.py"), "--voice"]
    child_env = os.environ.copy()
    # Child stdout is a PIPE, not the normal Windows console. Force UTF-8
    # so printing emoji/Thai/Chinese text cannot raise charmap errors.
    child_env["PYTHONIOENCODING"] = "utf-8:backslashreplace"
    # x ensures we never silently overwrite an earlier private recording.
    with output.open("x", encoding="utf-8") as logfile:
        child = subprocess.Popen(
            command, cwd=root, stdin=None, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding="utf-8",
            errors="replace", bufsize=1, env=child_env,
        )
        try:
            assert child.stdout is not None
            for line in child.stdout:
                logfile.write(line)
                logfile.flush()
                _write_console_line(line)
            return child.wait()
        except KeyboardInterrupt:
            # On Windows the child may already have received Ctrl+C from
            # the console. If not, terminate it to avoid orphaned hotkeys.
            if child.poll() is None:
                try:
                    child.terminate()
                except OSError:
                    pass
            try:
                child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
            print("\n[Satou] Perekaman log dihentikan.", flush=True)
            return 130
        finally:
            if child.stdout is not None:
                close_stdout = getattr(child.stdout, "close", None)
                if callable(close_stdout):
                    close_stdout()
            if child.poll() is None:
                child.terminate()
                child.wait()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path,
                        help="Path log RAW lokal (berisi isi percakapan); tidak boleh sudah ada")
    args = parser.parse_args(argv)
    try:
        return run_recording(args.output)
    except FileExistsError as exc:
        parser.error(str(exc))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
