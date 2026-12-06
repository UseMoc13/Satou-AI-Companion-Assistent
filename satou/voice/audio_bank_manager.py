"""Human-operated local action WAV review. Never accept a filesystem path."""
from __future__ import annotations

import re
import stat
import wave
from pathlib import Path

from satou.voice.audio_cache_store import valid_wav

PAGE_SIZE = 12
ENTRY_ID = re.compile(r"(ace|ciae):([a-f0-9]{64})")
ACTIONS = frozenset(("bank-list", "bank-play", "bank-delete", "bank-regenerate"))


def valid_payload(p):
    if type(p) is not dict or p.get("character") != "capri":
        return False
    action = p.get("action")
    if type(action) is not str or action not in ACTIONS:
        return False
    if action == "bank-list":
        return (set(p) == {"action", "character", "offset"}
                and type(p["offset"]) is int and 0 <= p["offset"] <= 100000)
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


def list_entries(settings, offset, root=None):
    known = current_entries(settings, root)
    entries = []
    for bank, folder in roots(root).items():
        if not safe_path(folder) or not folder.is_dir():
            continue
        try:
            candidates = tuple(folder.iterdir())
        except OSError:
            continue
        for p in candidates:
            entry = bank + ":" + p.stem
            if p.suffix != ".wav" or ENTRY_ID.fullmatch(entry) is None:
                continue
            if not safe_path(p) or not p.is_file():
                continue
            try:
                modified_ns = p.stat().st_mtime_ns
            except OSError:
                continue
            entries.append((modified_ns, entry))
    # Most recently generated/replayed cache is shown first. The ID is a
    # deterministic tie-breaker, so paging never jumps between refreshes.
    entries.sort(key=lambda item: (item[0], item[1]), reverse=True)
    rows = []
    for modified_ns, entry in entries[offset:offset + PAGE_SIZE]:
        try:
            p = locate(entry, root)
            info = p.stat()
            duration = wav_duration(p)
        except (ValueError, OSError):
            continue
        cue, phrase = known.get(entry, ("", ""))
        rows.append({"id": entry, "cue": cue, "text": phrase, "bytes": info.st_size,
                     "duration_ms": duration, "current": entry in known,
                     "modified_ms": info.st_mtime_ns // 1_000_000})
    return {"entries": rows, "offset": offset, "total": len(entries),
            "sort": "recent"}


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
