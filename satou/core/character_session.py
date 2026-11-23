"""Explicit startup identity. One runtime, one selected character per session."""
from dataclasses import replace

from satou.core.characters import CHARACTERS, character_profile


def configure_character(settings, character_id):
    """Do not change model, permissions, paths, language, or tool configuration."""
    if not character_id:
        return settings
    profile = character_profile(character_id)
    return replace(settings, character_id=profile.id, name=profile.display_name,
                   tts_backend=profile.voice_backend, voice_studio_enabled=True,
                   voice_studio_character=profile.id)


def chat_model_for(settings) -> str:
    """Resolve the active preset without overwriting the shared Ollama model."""
    character = getattr(settings, "character_id", "")
    if isinstance(character, str) and character in CHARACTERS:
        override = getattr(settings, f"{character}_chat_model", "")
        if isinstance(override, str) and override.strip():
            return override.strip()
    return settings.chat_model


def choose_character(initial="satou"):
    """Local startup GUI. Closing the dialog cancels startup."""
    import tkinter as tk
    from tkinter import ttk

    if initial not in {"satou", "capri"}:
        initial = "satou"
    root = tk.Tk()
    root.title("Satou & Capri | Character")
    root.geometry("460x320")
    root.resizable(False, False)
    selected = tk.StringVar(value=initial)
    result = None
    panel = ttk.Frame(root, padding=20)
    panel.pack(fill="both", expand=True)
    ttk.Label(panel, text="Pilih karakter", font=("Segoe UI", 17, "bold")).pack(anchor="w")
    ttk.Label(panel, text="Satu AI core. Dua karakter. Supertonic ID / EN.").pack(anchor="w", pady=(2, 12))
    for ident in ("satou", "capri"):
        profile = character_profile(ident)
        ttk.Radiobutton(panel, text=profile.display_name, variable=selected,
                        value=ident).pack(anchor="w")
        ttk.Label(panel, text=profile.personality, wraplength=375).pack(anchor="w", padx=22, pady=(0, 6))

    def start():
        nonlocal result
        result = selected.get()
        root.destroy()

    ttk.Button(panel, text="Start companion", command=start).pack(anchor="e", pady=8)
    root.protocol("WM_DELETE_WINDOW", root.destroy)
    root.mainloop()
    return result


def identity_reply(text, character_id, *, companion_enabled=True):
    """Exact self-identity questions bypass model and mutable legacy names."""
    import re
    if not character_id:
        return None
    profile = character_profile(character_id)
    query = re.sub(r"[?!.]+$", "", " ".join(text.casefold().split())).strip()
    if query in {"siapa nama kamu", "siapa namamu", "nama kamu siapa",
                 "namamu siapa", "what is your name", "what's your name"}:
        return f"Namaku {profile.display_name}." if not query.startswith("what") else f"My name is {profile.display_name}."
    if query in {"siapa nama satou", "siapa nama capri"}:
        other = query.rsplit(" ", 1)[1]
        if other != character_id:
            return f"{character_profile(other).display_name} adalah karakter lain. Aku {profile.display_name}."
        return f"Namaku {profile.display_name}."
    if query in {"perkenalkan dirimu", "perkenalkan diri kamu", "siapa kamu"}:
        if not companion_enabled:
            return f"Aku {profile.display_name}, asisten AI desktop."
        return f"Aku {profile.display_name}, asisten AI dan companion desktop. Aku siap menemani dan membantumu."
    if query in {"who are you", "introduce yourself"}:
        if not companion_enabled:
            return f"I'm {profile.display_name}, your desktop AI assistant."
        return f"I'm {profile.display_name}, your desktop AI assistant and companion."
    return None
