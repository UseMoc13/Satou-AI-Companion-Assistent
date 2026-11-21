"""Optional S11 read-only phase feed from terminal VoiceEngine to Satou WinForms.

Opt in with 'python main.py --voice --avatar'. The voice process keeps
keyboard, microphone, tool permissions, and audio. The Windows avatar child
receives only bounded phase JSONL on stdin, with no return channel.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import threading

ALLOWED_PHASES = frozenset({
    "idle", "recording", "processing", "confirming", "speaking",
})


class VisualVoiceFeed:
    """Best-effort one-way phase updates. Failure never stops voice mode."""

    def __init__(self, process: subprocess.Popen):
        self._process = process
        self._messages: queue.Queue[str | None] = queue.Queue(maxsize=16)
        self._closed = False
        self._sequence = 0
        self._worker = threading.Thread(target=self._write_loop, daemon=True)
        self._worker.start()

    @classmethod
    def launch(cls, *, root: Path | None = None) -> "VisualVoiceFeed | None":
        if os.name != "nt":
            print("[Satou] Avatar membutuhkan Windows. Voice terminal tetap tersedia.")
            return None
        root = Path(root) if root is not None else Path(__file__).resolve().parents[2]
        dll = root / "apps" / "satou-desktop" / "bin" / "Debug" / "net10.0-windows" / "Satou.Desktop.dll"
        dotnet = shutil.which("dotnet")
        if not dotnet or not dll.is_file():
            print("[Satou] Avatar belum tersedia. Jalankan 'dotnet build apps/satou-desktop/Satou.Desktop.csproj'.")
            print("[Satou] Voice terminal tetap berjalan tanpa avatar.")
            return None
        env = os.environ.copy()
        env["SATOU_VISUAL_EVENTS_STDIN"] = "1"
        try:
            process = subprocess.Popen(
                [dotnet, str(dll)], cwd=str(root), env=env,
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW,
            )
        except (OSError, ValueError) as exc:
            print(f"[Satou] Avatar tidak dapat dibuka ({type(exc).__name__}); voice tetap berjalan.")
            return None
        if process.stdin is None:
            process.terminate()
            return None
        print("[Satou] Avatar visual mode aktif (status saja, tanpa izin tool).")
        return cls(process)

    def publish(self, phase: object) -> None:
        """Discard outdated status if GUI is slow; never block the audio loop."""
        if self._closed or self._process.poll() is not None:
            return
        value = getattr(phase, "value", phase)
        if type(value) is not str or value not in ALLOWED_PHASES:
            return
        self._sequence += 1
        line = json.dumps({
            "version": 1, "type": "voice.phase",
            "request_id": "voice-" + str(self._sequence),
            "payload": {"phase": value},
        }, separators=(",", ":"))
        try:
            self._messages.put_nowait(line)
        except queue.Full:
            try:
                self._messages.get_nowait()
            except queue.Empty:
                pass
            try:
                self._messages.put_nowait(line)
            except queue.Full:
                pass

    def _write_loop(self) -> None:
        stream = self._process.stdin
        if stream is None:
            return
        while True:
            item = self._messages.get()
            if item is None:
                return
            try:
                stream.write((item + "\n").encode("utf-8"))
                stream.flush()
            except (OSError, ValueError):
                return

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        while True:
            try:
                self._messages.get_nowait()
            except queue.Empty:
                break
        try:
            self._messages.put_nowait(None)
        except queue.Full:
            pass
        self._worker.join(timeout=0.4)
        process = self._process
        if process.poll() is None and self._worker.is_alive():
            process.terminate()
        try:
            if process.stdin:
                process.stdin.close()
        except OSError:
            pass
        try:
            process.wait(timeout=0.75)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=0.75)
