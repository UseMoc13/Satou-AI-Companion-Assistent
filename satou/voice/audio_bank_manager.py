"""Human-operated local action WAV review. Never accept a filesystem path."""
from __future__ import annotations

import re
import stat
import wave
from pathlib import Path

from satou.voice.audio_cache_store import valid_wav

PAGE_SIZE = 12
ENTRY_ID = re.compile(r"(ace|ciae):([a-f0-9]{64})")
ACTIONS = frozenset(("bank-list", "bank-play", "bank-delete", "bank-regenerate", "bank-generate"))


def valid_payload(p):
    if type(p) is not dict or p.get("character") != "capri":
        return False
    action = p.get("action")
    if type(action) is not str or action not in ACTIONS:
        return False
    if action == "bank-list":
        keys = set(p)
        return ({"action", "character", "offset"} <= keys
                and keys <= {"action", "character", "offset", "query", "kind"}
                and type(p["offset"]) is int and 0 <= p["offset"] <= 100000
                and type(p.get("query", "")) is str and len(p.get("query", "")) <= 120
                and not any(ord(ch) < 32 for ch in p.get("query", ""))
                and p.get("kind", "all") in ("all", "ace", "ciae"))
    if action == "bank-generate":
        from satou.voice.ace_action_audio import PHRASES
        return (set(p) == {"action", "character", "cue"}
                and type(p["cue"]) is str and p["cue"] in PHRASES)
    return (set(p) == {"action", "character", "entry"}
            and type(p["entry"]) is str and ENTRY_ID.fullmatch(p["entry"]) is not None)


def roots(root=None):
    if root is None:
        from satou.settings import ROOT
        root = ROOT / "workspace" / "audio_cache" / "action" / "capri"
    root = Path(root)
    return {"ace": root / "ace-v1", "ciae": root}


def safe_path(path):
    """Reject symlinks and Windows junctions/reparse points in the whole path."""
    try:
        for item in (path, *path.parents):
            try:
                s = item.lstat()
            except FileNotFoundError:
                continue
            if stat.S_ISLNK(s.st_mode) or getattr(s, "st_file_attributes", 0) & 0x400:
                return False
        return True
    except OSError:
        return False


def locate(entry, root=None):
    m = ENTRY_ID.fullmatch(entry) if type(entry) is str else None
    if not m:
        raise ValueError("invalid audio ID")
    bank, digest = m.groups()
    path = roots(root)[bank] / (digest + ".wav")
    if not safe_path(path) or not path.is_file():
        raise ValueError("audio absent or unsafe")
    return path


def current_entries(settings, root=None):
    from satou.voice.ace_action_audio import PHRASES, cache_path, phrase_for as ace_phrase
    from satou.voice.ciae_action_audio import action_cache_path, phrase_for as ciae_phrase
    from satou.voice.dialogue_bank import snapshot
    bank = snapshot()
    from satou.tools.ciae_action_feedback import ACTION_TOOLS, CACHEABLE
    result = {}
    folders = roots(root)
    for cue in PHRASES:
        phrase = ace_phrase(cue, bank=bank)
        p = cache_path(cue, settings, root=folders["ace"], spoken=phrase)
        if p is not None:
            result["ace:" + p.stem] = (cue, phrase)
    tool = sorted(ACTION_TOOLS)[0]
    for original in sorted(CACHEABLE):
        phrase = ciae_phrase(original, bank=bank)
        p = action_cache_path(tool, original, settings, root=folders["ciae"], spoken=phrase)
        if p is not None:
            result["ciae:" + p.stem] = ("action", phrase)
    return result


def wav_duration(path):
    if not safe_path(path) or not valid_wav(path):
        return None
    try:
        with wave.open(str(path), "rb") as audio:
            frames = audio.getnframes()
            if len(audio.readframes(frames)) != frames * audio.getsampwidth() * audio.getnchannels():
                return None
            return round(frames * 1000 / audio.getframerate())
    except (OSError, EOFError, ValueError, wave.Error):
        return None


def list_entries(settings, offset, root=None, query="", kind="all"):
    known = current_entries(settings, root)
    entries = []
    for bank, folder in roots(root).items():
        if not safe_path(folder) or not folder.is_dir():
            continue
        for p in folder.iterdir():
            entry = bank + ":" + p.stem
            if p.suffix == ".wav" and ENTRY_ID.fullmatch(entry) and safe_path(p) and p.is_file():
                entries.append(entry)
    entries.sort()
    needle = query.casefold().strip()
    filtered = []
    for entry in entries:
        bank_name = entry.split(":", 1)[0]
        if kind != "all" and bank_name != kind:
            continue
        cue, phrase = known.get(entry, ("", ""))
        haystack = " ".join((entry, cue, phrase, bank_name)).casefold()
        if needle and needle not in haystack:
            continue
        filtered.append(entry)
    rows = []
    for entry in filtered[offset:offset + PAGE_SIZE]:
        try:
            p = locate(entry, root)
            size = p.stat().st_size
            duration = wav_duration(p)
        except (ValueError, OSError):
            continue
        cue, phrase = known.get(entry, ("", ""))
        rows.append({"id": entry, "cue": cue, "text": phrase, "bytes": size,
                     "duration_ms": duration, "current": entry in known})
    return {"entries": rows, "offset": offset, "total": len(filtered), "query": query[:120], "kind": kind}


def delete_entry(entry, root=None):
    locate(entry, root).unlink()


def play_entry(entry, cancel, on_speaking, root=None):
    from satou.voice.tts import _play_file
    path = locate(entry, root)
    if cancel.is_set() or wav_duration(path) is None:
        return False
    _play_file(path, cancel, on_speaking)
    return not cancel.is_set()


def regenerate_entry(entry, settings, cancel, on_speaking, root=None):
    """Rebuild only a known current-fingerprint phrase, through existing TTS."""
    from satou.voice.tts import speak
    known = current_entries(settings, root)
    if entry not in known or cancel.is_set():
        return False
    path = locate(entry, root)
    path.unlink()
    if cancel.is_set():
        return False
    speak(known[entry][1], settings, cancel, on_speaking=on_speaking, cache_path=path)
    return not cancel.is_set() and wav_duration(path) is not None


def generate_cue(cue, settings, cancel, on_speaking, root=None):
    """Synthesize and play the current owner-edited phrase for one finite ACE cue."""
    from satou.voice.ace_action_audio import PHRASES, cache_path, phrase_for
    from satou.voice.tts import speak
    if type(cue) is not str or cue not in PHRASES or cancel.is_set():
        return False
    spoken = phrase_for(cue)
    folders = roots(root)
    path = cache_path(cue, settings, root=folders["ace"], spoken=spoken)
    if path is None or not safe_path(path):
        return False
    if path.exists():
        path.unlink()
    if cancel.is_set():
        return False
    speak(spoken, settings, cancel, on_speaking=on_speaking, cache_path=path)
    return not cancel.is_set() and wav_duration(path) is not None
