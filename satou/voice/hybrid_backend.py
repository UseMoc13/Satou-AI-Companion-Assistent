"""Opt-in Capri bilingual speech; deterministic clause routing, no LLM or network."""
from pathlib import Path
import re
import tempfile

from satou.voice.kokoro_backend import split_phrases
from satou.voice.supertonic_languages import _ENGLISH, _INDONESIAN

# Extend the existing conservative vocabulary for common short replies.
_ID = _INDONESIAN | frozenset("selamat pagi siang sore malam apa kabar baik iya ya tidak nggak bukan banget masih belum tolong makasih maaf silakan tentunya tentu bagaimana mengapa kapan dimana mana kenapa apakah pakai menggunakan ngomong jawab bahasa bagus".split())
_EN = _ENGLISH | frozenset("good morning afternoon evening night yes no sure okay welcome sorry ready nice how what why when where doing great happy help enjoy you're i'm it's don't that's".split())
_CLAUSE = re.compile(r"(?<=[.!?;])\s+|(?<=,)\s+(?=(?:then|and|but|after|before|selanjutnya|lalu|kemudian)\b)", re.I)
_WORD = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")


def plan(text, mode="auto", chunk_chars=145):
    """Return ordered (backend, language, phrase) tuples.

    Ambiguous/technical fragments default to ID, not the previous EN clause.
    Manual id/en are deterministic overrides. No claim of perfect detection.
    """
    if mode not in {"auto", "id", "en"}:
        raise ValueError("Hybrid language must be auto, id or en")
    if not isinstance(text, str) or len(text) > 12000:
        raise ValueError("Hybrid text exceeds limit")
    if not text.strip():
        return []
    limit = min(240, max(30, int(chunk_chars)))
    result = []
    clauses = _CLAUSE.split(text.strip()) if mode == "auto" else [text.strip()]
    for clause in clauses:
        if not clause.strip():
            continue
        if mode == "auto":
            words = _WORD.findall(clause.lower().replace("’", "'"))
            en = sum(w in _EN for w in words)
            ind = sum(w in _ID for w in words)
            short_en = len(words) == 1 and words[0] in {"hello", "hi", "thanks", "welcome", "sorry"}
            lang = "en" if ind == 0 and (en >= 2 or short_en) else "id"
        else:
            lang = mode
        for phrase in split_phrases(clause, limit):
            result.append(("kokoro" if lang == "en" else "supertonic", lang, phrase))
    return result


def speak_hybrid(text, settings, cancel, on_speaking=None, player=None, *, preset=None):
    """Apply one Capri preset to both engines; speak each phrase once.

    Only synthesis failures may fall back from Kokoro to Supertonic EN.
    Playback errors propagate. No replay of already spoken phrases.
    """
    from satou.voice.runtime_style import preset_for, styled_player, voice_settings
    from satou.voice.kokoro_backend import WORKER as kokoro
    from satou.voice.supertonic_backend import WORKER as supertonic, _boost_wav
    from satou.voice.tts import _play_file
    if cancel.is_set():
        return
    if preset is None:
        preset = preset_for(settings, "hybrid")
    settings = voice_settings(settings, preset)
    play = styled_player(settings, "hybrid", player or _play_file, preset=preset)
    chunks = plan(text, getattr(settings, "hybrid_language", "auto"),
                  getattr(settings, "tts_chunk_chars", 145))
    first = True
    kokoro_failed = False
    with tempfile.TemporaryDirectory(prefix="satou-hybrid-") as directory:
        root = Path(directory)
        for index, (backend, lang, phrase) in enumerate(chunks):
            if cancel.is_set():
                break
            wav = root / f"chunk-{index}.wav"
            if backend == "kokoro" and not kokoro_failed:
                try:
                    success = kokoro.synthesize(phrase, wav, settings, cancel)
                except (ValueError, OSError, RuntimeError) as exc:
                    if cancel.is_set():
                        break
                    kokoro_failed = True
                    print(f"[Satou] Kokoro unavailable ({type(exc).__name__}); Supertonic EN for this reply.")
                    wav.unlink(missing_ok=True)
                else:
                    if not success or cancel.is_set():
                        break
                    if getattr(settings, "profile", False):
                        print(f"[Profile] Hybrid chunk {index+1}: lang=en backend=kokoro")
                    play(wav, cancel, on_speaking if first else None)
                    first = False
                    continue
            if cancel.is_set():
                break
            if not supertonic.synthesize(phrase, lang, wav, settings, cancel):
                break
            if cancel.is_set():
                break
            _boost_wav(wav, float(getattr(settings, "supertonic_volume_gain", 1.0)))
            if getattr(settings, "profile", False):
                print(f"[Profile] Hybrid chunk {index+1}: lang={lang} backend=supertonic")
            play(wav, cancel, on_speaking if first else None)
            first = False
