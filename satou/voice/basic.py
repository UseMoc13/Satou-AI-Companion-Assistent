"""Opt-in voice demo: fixed-duration mic capture; not wake-word or real-time barge-in."""
import asyncio
import tempfile
import wave
from pathlib import Path

def listen(settings, seconds: int = 5) -> str:
    try:
        import sounddevice as sd
        import numpy as np
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError('Install: pip install -r requirements-voice.txt') from exc
    sample_rate = 16000
    print(f'[Mic] Merekam {seconds} detik...')
    audio = sd.rec(int(sample_rate * seconds), samplerate=sample_rate, channels=1, dtype='int16')
    sd.wait()
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / 'input.wav'
        with wave.open(str(path),'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(audio.tobytes())
        model = WhisperModel(settings.stt_model, device=settings.stt_device,
                             compute_type=settings.stt_compute)
        segments, _ = model.transcribe(str(path), language='id', vad_filter=True)
        return ' '.join(s.text.strip() for s in segments).strip()

async def _speak_async(text: str, voice: str):
    import edge_tts
    import pygame
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / 'voice.mp3'
        await edge_tts.Communicate(text, voice).save(str(path))
        pygame.mixer.init()
        try:
            pygame.mixer.music.load(str(path))
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                await asyncio.sleep(0.1)
        finally:
            pygame.mixer.music.stop()
            pygame.mixer.quit()

def speak(text: str, settings):
    try:
        import edge_tts
        import pygame
    except ImportError as exc:
        raise RuntimeError('Install: pip install -r requirements-voice.txt') from exc
    asyncio.run(_speak_async(text, settings.tts_voice))
