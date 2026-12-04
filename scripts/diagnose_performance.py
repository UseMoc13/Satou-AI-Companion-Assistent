"""Read-only local diagnostics for choosing CPU/GPU placement (no model downloads)."""
import json
import os
import platform
import subprocess
from urllib.request import urlopen

from satou.core.character_session import chat_model_for
from satou.settings import Settings


def gib(num):
    return f"{int(num) / (1024 ** 3):.2f} GiB"


def main():
    s = Settings()
    print("=== Satou Performance Doctor ===")
    print("Platform:", platform.platform())
    print("CPU:", platform.processor() or "unknown")
    print("Logical CPU threads:", os.cpu_count())
    try:
        import psutil
        m = psutil.virtual_memory()
        print("RAM total:", gib(m.total), "| available:", gib(m.available))
        print("CPU utilization (sample):", psutil.cpu_percent(interval=0.5), "%")
    except ImportError:
        print("Optional RAM/CPU live stats: pip install psutil")
    print("Configured local LLM:", chat_model_for(s))
    print("STT:", s.stt_model, "device:", s.stt_device, "precision:", s.stt_compute)
    print("TTS:", s.tts_backend, "| Piper model:", s.piper_model or "(not configured)")
    print("Ollama context:", s.num_ctx, "| max response tokens:", s.max_tokens)
    print("\n--- NVIDIA GPU ---")
    try:
        command = [
            "nvidia-smi", "--query-gpu=name,memory.total,memory.used,utilization.gpu",
            "--format=csv,noheader",
        ]
        result = subprocess.run(command, capture_output=True, text=True, timeout=5, check=True)
        print(result.stdout.strip() or "(no output)")
    except (OSError, subprocess.TimeoutExpired, subprocess.CalledProcessError) as exc:
        print("nvidia-smi unavailable:", exc)
    print("\n--- Models loaded by Ollama ---")
    try:
        with urlopen(s.ollama_url + "/api/ps", timeout=5) as response:
            models = json.load(response).get("models", [])
        if not models:
            print("No models currently loaded. Run a chat then retry.")
        for model in models:
            size = model.get("size", 0)
            vram = model.get("size_vram", 0)
            print(model.get("name"), "| size:", gib(size), "| reported VRAM:", gib(vram))
    except Exception as exc:
        print("Ollama unavailable:", exc)
    print("\nTip: run 'ollama ps' to see CPU/GPU offloading (PROCESSOR column).")
    print("With SATOU_PROFILE=true, voice mode prints STT, model-load, prompt,")
    print("generation and TTS timings after each interaction.")


if __name__ == "__main__":
    main()
