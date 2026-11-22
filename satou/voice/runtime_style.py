"""Opt-in per-reply local Voice Studio snapshot, before audio playback."""
from pathlib import Path
import tempfile
import subprocess
import wave


def preset_for(settings, backend):
    if backend not in {"supertonic", "kokoro"} or not getattr(settings, "voice_studio_enabled", False):
        return None
    from satou.settings import ROOT
    from satou.voice.studio_profiles import load_profile
    character = getattr(settings, "voice_studio_character", "auto")
    if character == "auto":
        character = "capri" if backend == "kokoro" else "satou"
    # Same path as the standalone Studio, even with a custom workspace.
    try:
        return load_profile(ROOT / "workspace/voice/studio-presets.json", character)
    except (ValueError, TypeError, OSError) as exc:
        print(f"[Satou] Voice Studio preset invalid ({type(exc).__name__}); using dry voice.")
        return None


def render_style(source, folder, preset, ffmpeg=None):
    from satou.voice.voice_dsp import style_wav
    from satou.voice.voice_layers import VoiceLayers, apply_layers
    if preset.engine == "native":
        return style_wav(source, folder / "styled.wav", preset.layers(),
                         main_pitch=preset.main_pitch, speed=preset.speed / 100)
    main = style_wav(source, folder / "main.wav", VoiceLayers(),
                     main_pitch=preset.main_pitch, speed=preset.speed / 100)
    return apply_layers(main, folder / "styled.wav", preset.layers(), ffmpeg=ffmpeg)


def styled_player(settings, backend, player):
    """Return original player when disabled; capture immutable preset once.

    Effect failure plays dry audio once (never replay after playback failure).
    Cancel is checked before and after processing. Native DSP/FFmpeg finish
    their current bounded WAV operation before cancellation is observed.
    """
    preset = preset_for(settings, backend)
    if preset is None or (not preset.enabled and preset.main_pitch == 0 and preset.speed == 100):
        return player
    failed = False

    def play(source, cancel, on_speaking=None):
        nonlocal failed
        if cancel.is_set():
            return 0.
        if failed:
            return player(source, cancel, on_speaking)
        with tempfile.TemporaryDirectory(prefix="satou-styled-") as temp:
            try:
                audio = render_style(source, Path(temp), preset,
                    ffmpeg=getattr(settings, "voice_studio_ffmpeg", "") or None)
            except (ValueError, OSError, RuntimeError, TypeError, ImportError,
                    subprocess.SubprocessError, wave.Error) as exc:
                failed = True
                print(f"[Satou] Voice Studio effect unavailable ({type(exc).__name__}); using dry voice.")
                audio = source
            if cancel.is_set():
                return 0.
            return player(audio, cancel, on_speaking)
    return play
