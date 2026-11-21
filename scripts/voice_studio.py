"""S13-B1 standalone local Voice Studio. No LLM, mic or tool access."""
import argparse
from dataclasses import asdict, replace
from pathlib import Path
import queue
import tempfile
import threading
import tkinter as tk
from tkinter import ttk, messagebox

from satou.core.characters import character_profile
from satou.voice.studio_profiles import StudioProfile, defaults, load_profile, save_profile
from satou.voice.voice_layers import apply_layers
from satou.voice.voice_dsp import style_wav
from scripts.audition_characters import audition_kokoro
from satou.voice.tts import _play_file

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model-dir", type=Path, default=ROOT / "workspace/voice/capri-voice-1")
    p.add_argument("--kokoro-python", type=Path, default=ROOT / ".venv-kokoro/Scripts/python.exe")
    p.add_argument("--ffmpeg", type=Path)
    args = p.parse_args()
    path = ROOT / "workspace/voice/studio-presets.json"
    root = tk.Tk()
    root.title("Satou & Capri | Voice Studio")
    root.geometry("670x650")
    root.minsize(600, 600)
    body = ttk.Frame(root, padding=16)
    body.pack(fill="both", expand=True)
    character = tk.StringVar(value="capri")
    sample = tk.StringVar(value=character_profile("capri").sample)
    status = tk.StringVar(value="Ready - choose a voice and press Preview")
    profile = defaults()
    values = {k: (tk.BooleanVar(value=v) if type(v) is bool else
                  tk.StringVar(value=v) if isinstance(v, str) else tk.DoubleVar(value=v))
              for k, v in asdict(profile).items()}
    messages = queue.Queue()
    cancel = threading.Event()
    busy = False
    closing = False
    cache = {}
    temp = tempfile.TemporaryDirectory(prefix="satou-voice-studio-")
    work = Path(temp.name)

    def read():
        data = {k: v.get() for k, v in values.items()}
        for k in ("speed", "delay1", "delay2"):
            data[k] = round(data[k])
        for k in ("main_pitch", "pitch1", "pitch2"):
            data[k] = round(data[k] * 2) / 2
        for k in ("gain1", "gain2"):
            data[k] = round(data[k], 2)
        return StudioProfile(**data).validate()

    def show(preset):
        for k, v in asdict(preset).items():
            values[k].set(v)

    def change_character(*_):
        sample.set(character_profile(character.get()).sample)
        try:
            show(load_profile(path, character.get()))
        except (OSError, ValueError, TypeError):
            show(defaults())
            status.set("Preset unreadable; defaults loaded (not saved).")

    def save():
        try:
            save_profile(path, character.get(), read())
            status.set("Saved for " + character.get() + " (Studio only)")
        except (ValueError, OSError, TypeError) as exc:
            messagebox.showerror("Preset", str(exc))

    def worker(char, text, preset, dry):
        try:
            selected = character_profile(char)
            key = (char, text)
            if key not in cache:
                # Cache only one short dry sample per character/text in
                # this temporary session. Never cache personal conversations.
                for wav in work.glob("dry-*.wav"):
                    wav.unlink(missing_ok=True)
                cache.clear()
                paths = []
                if selected.voice_backend == "kokoro":
                    wav = work / "dry-0.wav"
                    audition_kokoro(selected, text, args.model_dir, args.kokoro_python, wav)
                    paths.append(wav)
                else:
                    import shutil
                    from satou.settings import Settings
                    from satou.voice.supertonic_backend import speak_supertonic, WORKER
                    def capture(wav, event, on_speaking=None):
                        dest = work / f"dry-{len(paths)}.wav"
                        shutil.copyfile(wav, dest)
                        paths.append(dest)
                        return 0.
                    try:
                        speak_supertonic(text, Settings(), cancel, player=capture)
                    finally:
                        WORKER.close()
                if not paths or cancel.is_set():
                    return
                cache[key] = paths
            for i, wav in enumerate(cache[key]):
                if cancel.is_set():
                    return
                styled = wav
                if not dry:
                    base = work / f"main-{i}.wav"
                    out = work / f"styled-{i}.wav"
                    base.unlink(missing_ok=True)
                    out.unlink(missing_ok=True)
                    if preset.engine == "native":
                        styled = style_wav(wav, out, preset.layers(),
                                           main_pitch=preset.main_pitch, speed=preset.speed / 100)
                    else:
                        # Main pitch/speed shared native stage, alternative
                        # layer engines remain the original S13-A filters.
                        from satou.voice.voice_layers import VoiceLayers
                        styled = style_wav(wav, base, VoiceLayers(),
                                           main_pitch=preset.main_pitch, speed=preset.speed / 100)
                        styled = apply_layers(styled, out, preset.layers(), ffmpeg=args.ffmpeg)
                if not cancel.is_set():
                    _play_file(styled, cancel)
            messages.put(("status", "Preview complete"))
        except Exception as exc:
            messages.put(("error", str(exc)[:240]))
        finally:
            messages.put(("done", None))

    def preview(dry=False):
        nonlocal busy
        if busy:
            return
        try:
            preset = read()
            text = sample.get().strip()
            if not 1 <= len(text) <= 240:
                raise ValueError("Sample: 1..240 characters")
        except (ValueError, tk.TclError) as exc:
            messagebox.showerror("Voice Studio", str(exc))
            return
        busy = True
        cancel.clear()
        status.set("Preparing preview...")
        for button in (preview_button, dry_button):
            button.state(["disabled"])
        threading.Thread(target=worker, args=(character.get(), text, preset, dry), daemon=True).start()

    def close():
        nonlocal closing
        closing = True
        cancel.set()
        if not busy:
            temp.cleanup()
            root.destroy()
        else:
            status.set("Stopping; waiting for current synthesis to finish...")

    def poll():
        nonlocal busy
        try:
            while True:
                kind, value = messages.get_nowait()
                if kind == "done":
                    busy = False
                    for button in (preview_button, dry_button):
                        button.state(["!disabled"])
                    if cancel.is_set():
                        status.set("Stopped")
                    if closing:
                        temp.cleanup()
                        root.destroy()
                        return
                else:
                    status.set(value)
        except queue.Empty:
            pass
        root.after(80, poll)

    ttk.Label(body, text="Voice Studio", font=("Segoe UI", 18, "bold")).pack(anchor="w")
    top = ttk.Frame(body)
    top.pack(fill="x", pady=(8, 4))
    ttk.Label(top, text="Character").pack(side="left")
    choice = ttk.Combobox(top, textvariable=character, values=("satou", "capri"),
                          state="readonly", width=12)
    choice.pack(side="left", padx=8)
    choice.bind("<<ComboboxSelected>>", change_character)
    ttk.Label(top, text="Layer engine").pack(side="left", padx=(15, 4))
    ttk.Combobox(top, textvariable=values["engine"], values=("native", "rubberband", "builtin"),
                 state="readonly", width=12).pack(side="left")
    ttk.Entry(body, textvariable=sample).pack(fill="x", pady=8)
    ttk.Checkbutton(body, text="Enable voice layers", variable=values["enabled"]).pack(anchor="w")

    def slider(parent, label, key, lo, hi, digits):
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=3)
        ttk.Label(row, text=label, width=18).pack(side="left")
        readout = ttk.Label(row, width=8)
        readout.pack(side="right")
        def display(*_):
            value = values[key].get()
            if key in ("main_pitch", "pitch1", "pitch2"):
                value = round(value * 2) / 2
            readout.configure(text=f"{value:.{digits}f}")
        values[key].trace_add("write", display)
        ttk.Scale(row, from_=lo, to=hi, variable=values[key]).pack(side="left", expand=True, fill="x")
        display()

    main_group = ttk.LabelFrame(body, text="Main voice", padding=8)
    main_group.pack(fill="x", pady=5)
    slider(main_group, "Pitch (semitones)", "main_pitch", -6, 6, 1)
    slider(main_group, "Speed (%)", "speed", 70, 150, 0)
    for i in (1, 2):
        frame = ttk.LabelFrame(body, text=f"Layer {i}", padding=8)
        frame.pack(fill="x", pady=5)
        slider(frame, "Pitch (semitones)", f"pitch{i}", -12, 12, 1)
        slider(frame, "Delay (ms)", f"delay{i}", 0, 250, 0)
        slider(frame, "Gain", f"gain{i}", 0, 1, 2)
    presets = ttk.Frame(body)
    presets.pack(fill="x", pady=5)
    ttk.Button(presets, text="Capri defaults", command=lambda: show(replace(defaults(), enabled=values["enabled"].get()))).pack(side="left")
    ttk.Button(presets, text="Soft layers", command=lambda: show(defaults("soft"))).pack(side="left", padx=5)
    ttk.Button(presets, text="Save character", command=save).pack(side="right")
    controls = ttk.Frame(body)
    controls.pack(fill="x", pady=5)
    dry_button = ttk.Button(controls, text="Dry preview", command=lambda: preview(True))
    dry_button.pack(side="left")
    preview_button = ttk.Button(controls, text="Preview", command=preview)
    preview_button.pack(side="left", padx=5)
    ttk.Button(controls, text="Stop", command=cancel.set).pack(side="left")
    ttk.Label(body, textvariable=status, wraplength=610).pack(fill="x", pady=5)
    change_character()
    root.protocol("WM_DELETE_WINDOW", close)
    root.after(80, poll)
    root.mainloop()


if __name__ == "__main__":
    main()
