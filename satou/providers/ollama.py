"""Thin Ollama HTTP client; no third-party Python dependency."""
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

class ProviderError(RuntimeError):
    pass

class Ollama:
    def __init__(self, base_url: str, timeout: int = 120):
        if not (base_url.startswith("http://127.0.0.1:") or base_url.startswith("http://localhost:")):
            raise ValueError("For this starter, Ollama must run on localhost")
        self.base_url = base_url
        self.timeout = timeout

    def _post(self, endpoint: str, payload: dict) -> dict:
        request = Request(self.base_url + endpoint,
                          data=json.dumps(payload).encode("utf-8"),
                          headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urlopen(request, timeout=self.timeout) as response:
                return json.load(response)
        except (HTTPError, URLError, TimeoutError, ValueError) as exc:
            raise ProviderError(f"Ollama tidak bisa diakses: {exc}") from exc

    def preload(self, model: str, keep_alive: str = "30m", num_ctx: int = 4096) -> dict:
        """Load a model without generating tokens; returns Ollama load stats."""
        return self._post("/api/generate", {
            "model": model, "stream": False, "keep_alive": keep_alive,
            "options": {"num_ctx": num_ctx},
        })

    def chat(self, model: str, messages: list[dict], num_ctx: int = 4096,
             max_tokens: int = 128, keep_alive: str = "30m",
             *, format_schema: dict | None = None) -> str:
        """Local chat; optional Ollama JSON Schema structured-output format.

        Existing callers retain their previous payload when omitted.
        """
        payload = {
            "model": model, "messages": messages,
            "stream": False, "think": False,
            "options": {"num_ctx": num_ctx, "num_predict": max_tokens},
            "keep_alive": keep_alive,
        }
        if format_schema is not None:
            if (not isinstance(format_schema, dict)
                    or format_schema.get("type") != "object"
                    or len(json.dumps(format_schema)) > 4000):
                raise ValueError("Schema respons Ollama tidak valid")
            payload["format"] = format_schema
        # Stale success statistics must never survive a failed request.
        self.last_stats = {}
        self.last_done_reason = None
        result = self._post("/api/chat", payload)
        if not isinstance(result, dict):
            raise ProviderError("Format respons Ollama tidak valid.")
        self.last_stats = {key: result.get(key, 0) for key in (
            "total_duration", "load_duration", "prompt_eval_duration",
            "eval_duration", "prompt_eval_count", "eval_count",
        )}
        reason = result.get("done_reason")
        self.last_done_reason = reason if isinstance(reason, str) else None
        # The server can return a nonempty partial answer when num_predict
        # is exhausted. Never present or persist it as a completed answer.
        if reason == "length":
            raise ProviderError(
                "Jawaban mencapai batas token dan belum selesai. "
                "Minta jawaban lebih singkat atau tingkatkan SATOU_MAX_TOKENS."
            )
        if reason not in (None, "stop") or result.get("done") is False:
            raise ProviderError("Ollama tidak mengonfirmasi penyelesaian jawaban.")
        message = result.get("message")
        if not isinstance(message, dict):
            raise ProviderError("Konten respons Ollama tidak valid.")
        answer = message.get("content")
        if not isinstance(answer, str) or not answer.strip():
            raise ProviderError("Ollama mengembalikan respons kosong. Cek model dan log Ollama.")
        # Older provider mocks do not include done_reason. Preserve those
        # call contracts, but flag their completion as unconfirmed.
        return answer

    def chat_stream(self, model: str, messages: list[dict], num_ctx: int = 4096,
                    max_tokens: int = 128, keep_alive: str = "30m", cancel=None):
        from satou.providers.ollama_stream import stream_chat
        yield from stream_chat(self, model, messages, num_ctx=num_ctx,
                               max_tokens=max_tokens, keep_alive=keep_alive,
                               cancel=cancel)

    def embed(self, model: str, text: str, *, keep_alive: str = "30s") -> list[float]:
        """Existing local embedding call, optional explicit bounded TTL."""
        if type(keep_alive) is not str or keep_alive not in (
            "0", "15s", "30s", "60s", "120s", "300s"
        ):
            raise ValueError("Keep-alive embedding tidak valid.")
        result = self._post("/api/embed", {
            "model": model, "input": text, "keep_alive": keep_alive
        })
        vectors = result.get("embeddings", [])
        if not vectors:
            raise ProviderError("Model embedding tidak mengembalikan vector")
        return vectors[0]

    def embed_many(self, model: str, texts: list[str], *,
                   keep_alive: str = "30s") -> list[list[float]]:
        """One local Ollama /api/embed batch; no external provider calls."""
        if type(keep_alive) is not str or keep_alive not in (
            "0", "15s", "30s", "60s", "120s", "300s"
        ):
            raise ValueError("Keep-alive embedding tidak valid.")
        if (not isinstance(texts, list) or not 1 <= len(texts) <= 12
                or any(not isinstance(t, str) or not t or len(t) > 700
                       for t in texts)):
            raise ValueError("Embedding batch harus berisi 1-12 teks pendek")
        result = self._post("/api/embed", {
            "model": model, "input": texts, "keep_alive": keep_alive
        })
        vectors = result.get("embeddings")
        if (not isinstance(vectors, list) or len(vectors) != len(texts)):
            raise ProviderError("Jumlah vector dari Ollama tidak sesuai batch")
        return vectors

    def models(self) -> list[str]:
        try:
            with urlopen(self.base_url + "/api/tags", timeout=5) as response:
                return [x["name"] for x in json.load(response).get("models", [])]
        except (URLError, TimeoutError, ValueError) as exc:
            raise ProviderError(f"Ollama tidak aktif: {exc}") from exc
