"""Local fixed-sentence dry/style comparison. Run with the desktop app closed."""
import argparse
from pathlib import Path
import tempfile
import threading
import time

from satou.settings import Settings
from satou.core.character_session import configure_character
from satou.voice.supertonic_backend import WORKER, _boost_wav
from satou.voice.runtime_style import preset_for, voice_settings, render_style
from satou.voice.tts import _play_file
from satou.voice.supertonic_audio import add_wav_edge_padding


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--character", choices=("satou", "capri"), default="capri")
    parser.add_argument("--variant", choices=("original", "comma", "formal"), default="comma")
    args = parser.parse_args()
    settings = configure_character(Settings(), args.character)
    preset = preset_for(settings, "supertonic")
    settings = voice_settings(settings, preset)
    name = args.character.title()
    text = {"original": f"Namaku {name}.", "comma": f"Namaku, {name}.",
            "formal": f"Nama saya {name}."}[args.variant]
    cancel = threading.Event()
    try:
        with tempfile.TemporaryDirectory(prefix="satou-identity-check-") as folder:
            root = Path(folder)
            raw = root / "raw.wav"
            started = time.perf_counter()
            if not WORKER.synthesize(text, "id", raw, settings, cancel):
                raise RuntimeError("No audio")
            _boost_wav(raw, settings.supertonic_volume_gain)
            print(f"Synthesis (includes initial worker load): {time.perf_counter()-started:.2f}s")
            # Render once from the exact same generated waveform. Do not trim.
            styled = raw
            if preset is not None:
                started = time.perf_counter()
                styled = render_style(raw, root, preset,
                    ffmpeg=getattr(settings, "voice_studio_ffmpeg", "") or None)
                print(f"DSP: {time.perf_counter()-started:.2f}s")
            import shutil
            for label, source in (("DRY", raw), ("STYLED", styled)):
                path = root / (label.lower() + "-play.wav")
                shutil.copyfile(source, path)
                add_wav_edge_padding(path, tail_ms=100)
                print(f"{label}: {text}", flush=True)
                _play_file(path, cancel)
    except KeyboardInterrupt:
        cancel.set()
    finally:
        WORKER.close()


if __name__ == "__main__":
    main()
