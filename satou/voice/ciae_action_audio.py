"""Persistent WAVs for finite CIAE acknowledgement bank only."""
from __future__ import annotations
from pathlib import Path
import time

from satou.tools.ciae_action_feedback import ACTION_TOOLS,CACHEABLE


def phrase_for(message, *, bank=None):
    from satou.voice.dialogue_bank import original_phrase
    return original_phrase("ciae", message, bank=bank)


def action_cache_path(tool,message,settings,*,root=None,spoken=None):
    if tool not in ACTION_TOOLS or type(message) is not str or message not in CACHEABLE:
        return None
    from satou.voice.confirmation_cache import cache_path_for
    from satou.voice.runtime_style import preset_for
    if root is None:
        from satou.settings import ROOT
        root=ROOT/"workspace"/"audio_cache"/"action"/"capri"
    return cache_path_for(phrase_for(message) if spoken is None else spoken,
                          settings,preset_for(settings,"supertonic"),root=Path(root))


def speak_action(tool,message,settings,cancel,on_speaking=None):
    """Return True if this utterance was handled; no arbitrary text caching."""
    if cancel.is_set():
        return True
    if tool not in ACTION_TOOLS or type(message) is not str or message not in CACHEABLE:
        return False
    spoken=phrase_for(message)
    path=action_cache_path(tool,message,settings,spoken=spoken)
    if path is None:
        return False
    from satou.voice.audio_cache_store import valid_wav
    from satou.voice.tts import speak
    profile=getattr(settings,"profile",False)
    started=time.perf_counter()
    if profile:
        print("[CIAE-AUDIO] action cache="+("HIT" if valid_wav(path) else "MISS"))
    def ready():
        if profile:
            print(f"[CIAE-AUDIO] first playback_ms={(time.perf_counter()-started)*1000:.0f}")
        if on_speaking is not None:
            on_speaking()
    speak(spoken,settings,cancel,on_speaking=ready,cache_path=path)
    return True
