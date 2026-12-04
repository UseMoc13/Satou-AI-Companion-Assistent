"""Read a *local* .env update before a human-approved managed Capri switch.

No credentials cross desktop IPC and no string containing a credential is
returned to the desktop. This does NOT authorize cloud calls or model actions.
Only the Groq gateway, existing privacy policy, and the owner UI may do so.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import os
import re

from satou.settings import ROOT, Settings

_KEY = re.compile(r"^[A-Za-z0-9_.:+-]{16,512}$")


def refresh_groq_owner_settings(settings, assistant, *, root: Path = ROOT):
    """Reload only three trusted cloud settings from a bounded .env; never echo values.

    For synthetic fixtures (not a real Settings instance), retain the supplied
    state without consulting the owner's real .env.
    """
    if not isinstance(settings, Settings):
        return settings
    path = Path(root) / ".env"
    if path.is_symlink():
        raise ValueError("unsafe_env")
    if not path.exists():
        return settings
    if not path.is_file() or path.stat().st_size > 256 * 1024:
        raise ValueError("unsafe_env")
    try:
        content = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        raise ValueError("unsafe_env") from None
    values = {}
    for line in content.splitlines():
        if line.strip().startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name = name.strip()
        if name not in {"GROQ_API_KEY", "SATOU_GROQ_CHAT_ENABLED", "SATOU_CAPRI_GROQ_VOICE_TRANSCRIPT_ENABLED"}:
            continue
        # Never accept interpolated strings, comments, escapes or multiline
        # secrets on the desktop credential path.
        raw = value.strip()
        if len(raw) > 514:
            raise ValueError("invalid_env")
        raw = raw.strip('"').strip("'")
        if name in {"SATOU_GROQ_CHAT_ENABLED", "SATOU_CAPRI_GROQ_VOICE_TRANSCRIPT_ENABLED"}:
            if raw not in {"true", "false"}:
                raise ValueError("invalid_env")
        elif raw and _KEY.fullmatch(raw) is None:
            raise ValueError("invalid_env")
        values[name] = raw
    key = values.get("GROQ_API_KEY")
    if key is not None:
        if key:
            os.environ["GROQ_API_KEY"] = key
        else:
            os.environ.pop("GROQ_API_KEY", None)
    enabled = values.get("SATOU_GROQ_CHAT_ENABLED")
    if enabled is None:
        return settings
    prepared = replace(settings, groq_chat_enabled=enabled == "true",
                       groq_voice_transcript_enabled=values.get("SATOU_CAPRI_GROQ_VOICE_TRANSCRIPT_ENABLED") == "true")
    assistant.settings = prepared
    return prepared
