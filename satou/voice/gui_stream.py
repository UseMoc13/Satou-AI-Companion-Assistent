"""Managed GUI: overlap local reply generation and existing Supertonic TTS.

Text remains authoritative: audio failure must not cancel the text provider.
One GUI turn owns both workers until completion or user cancellation.
"""
import queue
import threading
import time


_END = object()


class AudioCancel:
    """An audio-only stop linked to, but not mutating, the user turn stop."""
    def __init__(self, parent):
        self.parent = parent
        self.local = threading.Event()

    def is_set(self):
        return self.parent.is_set() or self.local.is_set()

    def set(self):
        self.local.set()


def run_gui_stream(assistant, text, settings, cancel, publish_result,
                   on_speaking, on_chunk, warn, *, stream=None):
    from satou.voice.supertonic_live import speak_supertonic_stream
    stream = stream or speak_supertonic_stream
    audio_cancel = AudioCancel(cancel)
    pending = queue.Queue(maxsize=64)
    finished = threading.Event()
    errors = []
    started = time.perf_counter()
    played = False

    def tokens():
        while not audio_cancel.is_set():
            try:
                item = pending.get(timeout=.05)
            except queue.Empty:
                continue
            if item is _END:
                break
            yield item

    def offer(item):
        while not finished.is_set() and not audio_cancel.is_set():
            try:
                pending.put(item, timeout=.05)
                return
            except queue.Full:
                pass

    def speaking():
        nonlocal played
        if not played:
            played = True
            if getattr(settings, "profile", False):
                print(f"[Profile] GUI request-to-playback callback: {time.perf_counter()-started:.2f}s")
            on_speaking()

    def audio():
        try:
            stream(tokens(), settings, audio_cancel, on_speaking=speaking,
                   on_chunk=on_chunk)
        except Exception as exc:
            errors.append(type(exc).__name__)
        finally:
            finished.set()

    thread = threading.Thread(target=audio, name="satou-gui-audio", daemon=True)
    parts = []
    thread.start()
    try:
        # The model iterator has exactly one owner. It continues even if
        # the TTS consumer fails, preserving the complete successful text.
        iterator = assistant.reply_stream(text, cancel=cancel)
        try:
            for token in iterator:
                if cancel.is_set():
                    break
                parts.append(token)
                offer(token)
        finally:
            close = getattr(iterator, "close", None)
            if close is not None:
                close()
        answer = "".join(parts)
        if cancel.is_set():
            publish_result("Pertanyaan teks dibatalkan.", error=True)
        elif answer.strip():
            publish_result(answer)
        else:
            publish_result("Respons model kosong.", error=True)
        offer(_END)
    except BaseException:
        audio_cancel.set()
        raise
    finally:
        thread.join()
        if errors and not cancel.is_set():
            warn("TTS chat teks gagal: " + errors[0])
