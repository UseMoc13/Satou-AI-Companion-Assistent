"""Ollama JSON-line streaming using only the Python standard library.

Each message is yielded as soon as Ollama emits it. The completion event must
arrive before the stream is considered successful; interrupted replies are not
committed to long-term history by the assistant layer.
"""
import json
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

# Lazy-imported by Ollama.chat_stream, so this shared error parent is safe.
# E5b failure monitoring must handle exactly the same provider errors
# for streaming and nonstreaming calls.
from satou.providers.ollama import ProviderError


class StreamProviderError(ProviderError):
    pass


def stream_chat(client, model, messages, *, num_ctx=4096, max_tokens=128,
                keep_alive="30m", cancel=None):
    payload = {
        "model": model, "messages": messages, "stream": True, "think": False,
        "options": {"num_ctx": num_ctx, "num_predict": max_tokens},
        "keep_alive": keep_alive,
    }
    request = Request(
        client.base_url + "/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    start = time.perf_counter()
    # Never leave previous successful response statistics after a stream error.
    client.last_stats = {}
    client.last_done_reason = None
    completed = False
    try:
        with urlopen(request, timeout=client.timeout) as response:
            for raw in response:
                if cancel is not None and cancel.is_set():
                    return
                if not raw.strip():
                    continue
                event = json.loads(raw)
                if event.get("error"):
                    raise StreamProviderError(f"Ollama: {event['error']}")
                token = (event.get("message") or {}).get("content") or ""
                if token:
                    yield token
                if event.get("done") is True:
                    reason = event.get("done_reason")
                    client.last_done_reason = reason if isinstance(reason, str) else None
                    if reason == "length":
                        raise StreamProviderError(
                            "Jawaban mencapai batas token dan belum selesai. "
                            "Tingkatkan SATOU_VOICE_MAX_TOKENS atau minta jawaban lebih singkat."
                        )
                    client.last_stats = {
                        key: event.get(key, 0)
                        for key in ("total_duration", "load_duration",
                                    "prompt_eval_duration", "eval_duration",
                                    "prompt_eval_count", "eval_count")
                    }
                    completed = True
                    break
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as exc:
        if cancel is not None and cancel.is_set():
            return
        raise StreamProviderError(f"Streaming Ollama gagal: {exc}") from exc
    if not completed and not (cancel is not None and cancel.is_set()):
        raise StreamProviderError("Aliran Ollama berakhir tanpa event done.")
