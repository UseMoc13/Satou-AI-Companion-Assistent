"""Local, bounded SFX in the existing voice/task owner; no new tool authority.

The desktop owns visual cues. Here the owner plays only fixed event IDs,
never user text or arbitrary paths. Speech pre-roll runs immediately before
the first real WAV, not in a producer or streaming chunk callback.
"""
from __future__ import annotations

import json
import random
import threading
import time
import wave
from pathlib import Path
from satou.voice.audio_bank_manager import safe_path

SOUNDS=frozenset(("none","random-blip","capri_appear","capri_vanish","capri_blip_1","capri_blip_2",
                 "capri_blip_3","capri_blip_4","ui_hover","capri_hack","capri_bolt","capri_storm"))
EVENT_GROUP={"before-speech":"Voice","startup-speech":"Voice","random-speech":"Voice",
             "confirmation":"Voice","mic-start":"Voice","mic-end":"Voice",
             "task-prepare":"Task","task-execute":"Task","task-step":"Task","task-complete":"Task",
             "task-read":"Task","task-screenshot":"Task","task-ocr":"Task","task-find":"Task","gesture-start":"Task"}
_LOCK=threading.Lock()
_LAST={}
_PREVIOUS=None

def _unique(pairs):
    result={}
    for k,v in pairs:
        if k in result: raise ValueError("duplicate")
        result[k]=v
    return result

def _read(path):
    if not safe_path(path): raise ValueError("unsafe")
    with path.open("rb") as stream:
        raw=stream.read(65537)
    if not 0<len(raw)<=65536: raise ValueError("size")
    return json.loads(raw.decode("utf-8-sig"),object_pairs_hook=_unique)

def _integer(x,low,high):
    return type(x) is int and low<=x<=high

def _valid(p,base):
    return (type(p) is dict and set(p)=={"version","enabled","volume","groups","events"}
            and type(p["version"]) is int and p["version"]==1 and type(p["enabled"]) is bool
            and _integer(p["volume"],0,100)
            and type(p["groups"]) is dict and set(p["groups"])==set(base["groups"])
            and all(type(v) is bool for v in p["groups"].values())
            and type(p["events"]) is dict and set(p["events"])==set(base["events"])
            and all(type(v) is dict and set(v)=={"enabled","sound","volume","cooldown"}
                    and type(v["enabled"]) is bool and type(v["sound"]) is str and v["sound"] in SOUNDS
                    and _integer(v["volume"],0,100) and _integer(v["cooldown"],250,30000)
                    for v in p["events"].values()))

def load_event(settings,event,root=None):
    if (event not in EVENT_GROUP or getattr(settings,"character_id","")!="capri"
            or not getattr(settings,"companion_enabled",False)): return None
    if root is None:
        from satou.settings import ROOT
        root=ROOT
    root=Path(root)
    base=_read(root/"config"/"capri-sfx.defaults.json")
    path=root/"workspace"/"avatar"/"capri-sfx.json"
    if not safe_path(path): return None
    p=_read(path) if path.exists() else base
    if not _valid(p,base) or not p["enabled"] or not p["groups"][EVENT_GROUP[event]]:
        return None
    e=p["events"][event]
    gain=p["volume"]*e["volume"]/10000
    if not e["enabled"] or not gain or e["sound"]=="none": return None
    return root,e["sound"],gain,e["cooldown"]/1000

def play_effect(settings,event,cancelled,*,root=None,existing_mixer=False):
    """Best effort, one private Sound channel; no music.stop or TTS callback.
    No task audio is started while another mixer owner is active. The speech
    wrapper may borrow its own existing persistent mixer, without quitting it.
    """
    global _PREVIOUS
    if cancelled() or not _LOCK.acquire(blocking=False): return False
    own=False
    channel=None
    mixer=None
    try:
        item=load_event(settings,event,root)
        if item is None or cancelled(): return False
        root,cue,gain,cooldown=item
        now=time.monotonic()
        if now-_LAST.get(event,-1e9)<cooldown: return False
        if cue=="random-blip":
            cue=random.choice([f"capri_blip_{i}" for i in range(1,5) if f"capri_blip_{i}"!=_PREVIOUS])
        path=root/"workspace"/"audio"/"capri"/"sfx"/(cue+".wav")
        if not safe_path(path) or not path.is_file() or not 44<path.stat().st_size<=441044: return False
        # Prevent an owner-edited long cue from delaying speech or task execution.
        limit=.35 if EVENT_GROUP[event]=="Voice" else 1.25
        with wave.open(str(path),"rb") as w:
            duration=w.getnframes()/w.getframerate()
            if (w.getnchannels(),w.getsampwidth(),w.getframerate())!=(1,2,44100) or not 0<duration<=limit:
                return False
        import pygame
        mixer=pygame.mixer
        if mixer.get_init():
            if not existing_mixer or mixer.music.get_busy(): return False
        else:
            mixer.init()
            own=True
        if cancelled(): return False
        sound=mixer.Sound(str(path))
        sound.set_volume(gain)
        channel=mixer.find_channel(False)
        if channel is None or cancelled(): return False
        channel.play(sound)
        _LAST[event]=time.monotonic()
        _PREVIOUS=cue
        print("[CAPRI-SFX] event="+event+" cue="+cue+" state=started")
        deadline=time.monotonic()+duration+.15
        while channel.get_busy() and not cancelled() and time.monotonic()<deadline:
            time.sleep(.01)
        print("[CAPRI-SFX] event="+event+" state="+("cancelled" if cancelled() else "ended"))
        return not cancelled()
    except Exception:
        # Missing device/config/asset is never a failed task or failed speech.
        return False
    finally:
        try:
            if channel is not None: channel.stop()
            if own and mixer is not None: mixer.quit()
        except Exception:
            pass
        _LOCK.release()

def speech_player(player,settings,event="before-speech",*,existing_mixer=False):
    """One attempt per logical reply, including cache hits and multichunk TTS."""
    first=True
    def play(path,cancel,on_speaking=None):
        nonlocal first
        if cancel.is_set(): return 0.0
        if first:
            first=False
            if event is not None:
                play_effect(settings,event,cancel.is_set,existing_mixer=existing_mixer)
        if cancel.is_set(): return 0.0
        return player(path,cancel,on_speaking)
    return play

def task_cue(engine,settings,event,cancel,permitted=lambda:True):
    """No audio on a revoked owner or while confirmation speech winds down."""
    def revoked():
        return (cancel.is_set() or getattr(engine,"_cancel",None) is not cancel
                or getattr(engine,"settings",None) is not settings or not permitted())
    worker=getattr(engine,"_confirmation_worker",None)
    if revoked() or (worker is not None and worker.is_alive()): return False
    return play_effect(settings,event,revoked)

def task_result_cues(engine,settings,tool,data,cancel,permitted=lambda:True,*,appearance=None):
    """Bolt is a verified result cue, not a dispatch or artificial timer.

    Mutating operations require the existing verified receipt. Explicitly
    validated read-only successes may also sound; unverified delivery,
    invalid/failed receipts and revoked owners never produce Bolt.
    """
    try:
        from satou.tools.capri_local_tool_consent_h36c7b import safe_result
        from satou.tools.agent_desktop_suite_catalog_h36 import SPECS
        checked=safe_result(tool,data)
        if checked is None:
            return
        reason=checked.get("reason")
        group=SPECS[tool].group if tool in SPECS else ""
        verified=checked.get("ok") is True and reason=="verified"
        read_ok=(tool=="system_status" or
                 (tool=="agent_desktop_status" and checked.get("ready") is True and reason=="read_only_ok") or
                 (tool=="agent_desktop_notepad_summary" and checked.get("ok") is True and reason=="read_only_ok") or
                 (group in {"discovery","observe","capture"} and checked.get("ok") is True and reason=="ok"))
        if not (verified or read_ok):
            return
        if appearance is None or not appearance.played:
            # Explicit opt-in detail events replace the generic success cue
            # rather than adding another consecutive sound.
            detail={"agent_desktop_screenshot":"task-screenshot",
                    "agent_desktop_ocr":"task-ocr",
                    "agent_desktop_find":"task-find",
                    "agent_desktop_read_notepad":"task-read",
                    "agent_desktop_get":"task-read",
                    "agent_desktop_notepad_summary":"task-read"}.get(tool)
            if detail is None or not task_cue(engine,settings,detail,cancel,permitted):
                task_cue(engine,settings,"task-execute",cancel,permitted)
        if verified:
            task_cue(engine,settings,"task-complete",cancel,permitted)
    except Exception:
        # Diagnostics/audio must not change the executor's outcome.
        return

class LaunchAppearanceCue:
    """One observed window cue per launch; fallback remains verified result."""
    def __init__(self,engine,settings,cancel,permitted):
        self.engine,self.settings,self.cancel,self.permitted=engine,settings,cancel,permitted
        self.played=False
    def __call__(self):
        if not self.played:
            self.played=task_cue(self.engine,self.settings,"task-execute",self.cancel,self.permitted)
            if self.played:
                print("[CAPRI-SFX] source=window-visible; final receipt pending")
