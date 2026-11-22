"""S13-B3 standalone local Voice Studio. No LLM, mic or tool access."""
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
from satou.voice.runtime_style import render_style, voice_settings
from satou.voice.hybrid_backend import speak_hybrid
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
    root.geometry("710x740")
    root.minsize(600, 480)
    footer = ttk.Frame(root, padding=(16, 4, 16, 8))
    footer.pack(side="bottom", fill="x")
    scroll = ttk.Frame(root)
    scroll.pack(fill="both", expand=True)
    canvas = tk.Canvas(scroll, highlightthickness=0)
    scrollbar = ttk.Scrollbar(scroll, orient="vertical", command=canvas.yview)
    scrollbar.pack(side="right", fill="y")
    canvas.pack(side="left", fill="both", expand=True)
    canvas.configure(yscrollcommand=scrollbar.set)
    body = ttk.Frame(canvas, padding=16)
    window = canvas.create_window((0, 0), window=body, anchor="nw")
    canvas.bind("<Configure>", lambda event: canvas.itemconfigure(window, width=event.width))
    body.bind("<Configure>", lambda event: canvas.configure(scrollregion=canvas.bbox("all")))
    character = tk.StringVar(value="capri")
    language = tk.StringVar(value="auto")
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
        for k in ("speed", "delay1", "delay2", "robot", "glitch", "kokoro_speaker"):
            data[k] = round(data[k])
        for k in ("main_pitch", "pitch1", "pitch2"):
            data[k] = round(data[k] * 2) / 2
        for k in ("gain1", "gain2"):
            data[k] = round(data[k], 2)
        return StudioProfile(**data).validate()

    def show(preset):
        for k, v in asdict(preset).items():
            values[k].set(v)

    def change_sample(*_):
        who = character.get()
        if language.get() == "id":
            sample.set(f"Halo, aku {character_profile(who).display_name}. Apa kabar hari ini?")
        elif language.get() == "en":
            sample.set(f"Hello, I'm {character_profile(who).display_name}. How are you today?")
        else:
            sample.set(character_profile(who).sample)

    def change_character(*_):
        change_sample()
        try:
            show(load_profile(path, character.get()))
        except (OSError, ValueError, TypeError):
            show(defaults())
            status.set("Preset unreadable; defaults loaded (not saved).")

    def save():
        try:
            save_profile(path, character.get(), read())
            status.set("Saved for " + character.get() + " (live if enabled)")
        except (ValueError, OSError, TypeError) as exc:
            messagebox.showerror("Preset", str(exc))

    def worker(char, text, lang, preset, dry):
        try:
            selected = character_profile(char)
            key = (char, text, lang, preset.supertonic_voice, preset.kokoro_speaker)
            if key not in cache:
                # Cache only one short dry sample per character/text in
                # this temporary session. Never cache personal conversations.
                for wav in work.glob("dry-*.wav"):
                    wav.unlink(missing_ok=True)
                cache.clear()
                paths = []
                import shutil
                from satou.settings import Settings
                from satou.voice.supertonic_backend import speak_supertonic, WORKER as st_worker
                from satou.voice.kokoro_backend import WORKER as ko_worker
                base = Settings()
                config = voice_settings(base, preset, hybrid_language=lang,
                    supertonic_language=lang, kokoro_python=str(args.kokoro_python),
                    kokoro_model_dir=str(args.model_dir))
                def capture(wav, event, on_speaking=None):
                    dest = work / f"dry-{len(paths)}.wav"
                    shutil.copyfile(wav, dest)
                    paths.append(dest)
                    return 0.
                try:
                    if selected.id == "capri":
                        dry_preset = replace(preset, enabled=False, main_pitch=0,
                                             speed=100, robot=0, glitch=0)
                        speak_hybrid(text, config, cancel, player=capture, preset=dry_preset)
                    else:
                        speak_supertonic(text, config, cancel, player=capture)
                finally:
                    st_worker.close()
                    ko_worker.close()
                if not paths or cancel.is_set():
                    return
                cache[key] = paths
            for i, wav in enumerate(cache[key]):
                if cancel.is_set():
                    return
                styled = wav
                if not dry:
                    with tempfile.TemporaryDirectory(prefix="style-", dir=work) as styled_dir:
                        styled = render_style(wav, Path(styled_dir), preset, ffmpeg=args.ffmpeg)
                        if not cancel.is_set():
                            _play_file(styled, cancel)
                    continue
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
        threading.Thread(target=worker, args=(character.get(), text, language.get(), preset, dry), daemon=True).start()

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
    voices = ttk.Frame(body)
    voices.pack(fill="x", pady=4)
    ttk.Label(voices, text="Language").pack(side="left")
    lang_box = ttk.Combobox(voices, textvariable=language, values=("auto", "id", "en"),
                            width=7, state="readonly")
    lang_box.pack(side="left", padx=4)
    lang_box.bind("<<ComboboxSelected>>", change_sample)
    ttk.Label(voices, text="Supertonic").pack(side="left", padx=(8, 2))
    ttk.Combobox(voices, textvariable=values["supertonic_voice"],
                 values=("inherit", "F1", "F2", "F3", "F4", "F5"), width=8,
                 state="readonly").pack(side="left")
    ttk.Label(voices, text="Kokoro ID").pack(side="left", padx=(8, 2))
    ttk.Combobox(voices, textvariable=values["kokoro_speaker"],
                 values=("-1", "53", "2", "6", "21"), width=6,
                 state="readonly").pack(side="left")
    ttk.Label(body, text="Kokoro: -1=inherit, 53=Her own, 2=Bright, 6=Sly, 21=Sharp.").pack(anchor="w")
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
    fx = ttk.LabelFrame(body, text="Digital effects (optional)", padding=8)
    fx.pack(fill="x", pady=5)
    slider(fx, "Robot (%)", "robot", 0, 100, 0)
    slider(fx, "Glitch (%)", "glitch", 0, 100, 0)
    presets = ttk.Frame(footer)
    presets.pack(fill="x", pady=5)
    ttk.Button(presets, text="Capri defaults", command=lambda: show(replace(defaults(), enabled=values["enabled"].get()))).pack(side="left")
    ttk.Button(presets, text="Soft layers", command=lambda: show(defaults("soft"))).pack(side="left", padx=5)
    ttk.Button(presets, text="Save character", command=save).pack(side="right")
    controls = ttk.Frame(footer)
    controls.pack(fill="x", pady=5)
    dry_button = ttk.Button(controls, text="Dry preview", command=lambda: preview(True))
    dry_button.pack(side="left")
    preview_button = ttk.Button(controls, text="Preview", command=preview)
    preview_button.pack(side="left", padx=5)
    ttk.Button(controls, text="Stop", command=cancel.set).pack(side="left")
    ttk.Label(footer, textvariable=status, wraplength=610).pack(fill="x", pady=5)
    change_character()
    root.protocol("WM_DELETE_WINDOW", close)
    root.after(80, poll)
    root.mainloop()


if __name__ == "__main__":
    main()
