"""Opt-in per-reply local Voice Studio snapshot, before audio playback."""
from pathlib import Path
import tempfile
import subprocess
import wave


def preset_for(settings, backend):
    if backend not in {"supertonic", "kokoro", "hybrid"} or not getattr(settings, "voice_studio_enabled", False):
        return None
    from satou.settings import ROOT
    from satou.voice.studio_profiles import load_profile
    character = getattr(settings, "voice_studio_character", "auto")
    if backend == "hybrid":
        character = "capri"
    elif character == "auto":
        character = "capri" if backend == "kokoro" else "satou"
    # Same path as the standalone Studio, even with a custom workspace.
    try:
        return load_profile(ROOT / "workspace/voice/studio-presets.json", character)
    except (ValueError, TypeError, OSError) as exc:
        print(f"[Satou] Voice Studio preset invalid ({type(exc).__name__}); using dry voice.")
        return None


class _VoiceSettings:
    """Read-only overlay; preserve every unrelated setting and permission."""
    def __init__(self, base, **overrides):
        self._base = base
        self._overrides = overrides

    def __getattr__(self, key):
        if key in self._overrides:
            return self._overrides[key]
        return getattr(self._base, key)


def voice_settings(settings, preset, **overrides):
    if preset is not None:
        if preset.supertonic_voice != "inherit":
            overrides["supertonic_voice"] = preset.supertonic_voice
        if preset.kokoro_speaker != -1:
            overrides["kokoro_speaker"] = preset.kokoro_speaker
    return _VoiceSettings(settings, **overrides) if overrides else settings


def render_style(source, folder, preset, ffmpeg=None):
    from satou.voice.voice_dsp import style_wav
    from satou.voice.voice_layers import VoiceLayers, apply_layers
    if preset.engine == "native":
        styled = style_wav(source, folder / "styled.wav", preset.layers(),
                           main_pitch=preset.main_pitch, speed=preset.speed / 100)
    else:
        main = style_wav(source, folder / "main.wav", VoiceLayers(),
                         main_pitch=preset.main_pitch, speed=preset.speed / 100)
        styled = apply_layers(main, folder / "styled.wav", preset.layers(), ffmpeg=ffmpeg)
    if preset.warmth_db or preset.brightness_db or preset.output_db:
        from satou.voice.voice_tone import tone_wav
        styled = tone_wav(styled, folder / "tone.wav", preset.warmth_db,
                          preset.brightness_db, preset.output_db)
    if preset.robot or preset.glitch:
        from satou.voice.voice_effects import effect_wav
        styled = effect_wav(styled, folder / "effects.wav", preset.robot, preset.glitch)
    return styled


_UNSET = object()


def style_renderer(settings, preset):
    """Per-reply renderer; caller owns a dedicated folder for each chunk."""
    failed = False

    def prepare(source, folder, cancel):
        nonlocal failed
        if cancel.is_set():
            return source
        if failed or preset is None or (not preset.enabled and preset.main_pitch == 0
                and preset.speed == 100 and not preset.robot and not preset.glitch
                and not preset.warmth_db and not preset.brightness_db and not preset.output_db):
            return source
        try:
            return render_style(source, Path(folder), preset,
                ffmpeg=getattr(settings, "voice_studio_ffmpeg", "") or None)
        except (ValueError, OSError, RuntimeError, TypeError, ImportError,
                subprocess.SubprocessError, wave.Error) as exc:
            failed = True
            print(f"[Satou] Voice Studio effect unavailable ({type(exc).__name__}); using dry voice.")
            return source
    return prepare


def styled_player(settings, backend, player, *, preset=_UNSET):
    """Return original player when disabled; capture immutable preset once.

    Effect failure plays dry audio once (never replay after playback failure).
    Cancel is checked before and after processing. Native DSP/FFmpeg finish
    their current bounded WAV operation before cancellation is observed.
    """
    if preset is _UNSET:
        preset = preset_for(settings, backend)
    if preset is None or (not preset.enabled and preset.main_pitch == 0 and preset.speed == 100
                          and not preset.robot and not preset.glitch
                          and not preset.warmth_db and not preset.brightness_db and not preset.output_db):
        return player
    prepare = style_renderer(settings, preset)

    def play(source, cancel, on_speaking=None):
        if cancel.is_set():
            return 0.
        with tempfile.TemporaryDirectory(prefix="satou-styled-") as temp:
            audio = prepare(source, Path(temp), cancel)
            if cancel.is_set():
                return 0.
            return player(audio, cancel, on_speaking)
    return play
