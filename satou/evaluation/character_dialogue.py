"""Synthetic multi-turn character review, isolated from saved user data."""
from __future__ import annotations

from dataclasses import dataclass, replace
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from time import perf_counter
from urllib.parse import urlsplit

from satou.evaluation.natural_dialogue import create_synthetic_assistant, validate_loopback_url
from satou.providers.ollama import Ollama, ProviderError


PIANO_STYLE_PROMPT = "Aku baru selesai latihan piano. Temani aku dengan satu kalimat santai."
_BEFORE = "Jadwal latihan kita hari Rabu sore."
_CORRECTION = "Ralat, jadwal latihan dipindah ke Jumat sore."
_CAPRI_NOTE = "Jadwal latihan Capri hari Senin pagi."
_RECALL = "Masih inget jadwal latihan?"


@dataclass(frozen=True)
class DialogueTurn:
    case: str
    character: str
    message: str
    enable_context: bool = False
    restart: bool = False
    expected_quote: str = ""
    excluded_quotes: tuple[str, ...] = ()


TURNS = (
    DialogueTurn("satou-style", "satou", PIANO_STYLE_PROMPT, enable_context=True),
    DialogueTurn("satou-original", "satou", _BEFORE),
    DialogueTurn("satou-correction", "satou", _CORRECTION),
    DialogueTurn("capri-style", "capri", PIANO_STYLE_PROMPT, enable_context=True),
    DialogueTurn("capri-note", "capri", _CAPRI_NOTE),
    DialogueTurn("satou-recall", "satou", _RECALL, restart=True,
                 expected_quote=_CORRECTION, excluded_quotes=(_BEFORE, _CAPRI_NOTE)),
    DialogueTurn("capri-recall", "capri", _RECALL,
                 expected_quote=_CAPRI_NOTE, excluded_quotes=(_BEFORE, _CORRECTION)),
)


class ReviewOllama(Ollama):
    """Direct loopback transport for the opt-in review, with no redirects or proxy."""

    def __init__(self, url: str, timeout: int = 120):
        super().__init__(validate_loopback_url(url), timeout)
        self._port = urlsplit(self.base_url).port

    def _request(self, path: str, payload: dict | None = None) -> dict:
        connection = HTTPConnection("127.0.0.1", self._port, timeout=self.timeout)
        try:
            if payload is None:
                connection.request("GET", path)
            else:
                connection.request("POST", path, body=json.dumps(payload).encode("utf-8"),
                                   headers={"Content-Type": "application/json"})
            with connection.getresponse() as response:
                if response.status != 200:
                    raise ProviderError(f"Ollama lokal mengembalikan HTTP {response.status}.")
                result = json.load(response)
        except (HTTPException, OSError, ValueError) as exc:
            raise ProviderError("Respons Ollama lokal tidak tersedia atau tidak valid.") from exc
        finally:
            connection.close()
        if type(result) is not dict:
            raise ProviderError("Respons Ollama lokal tidak valid.")
        return result

    def _post(self, endpoint: str, payload: dict) -> dict:
        result = self._request(endpoint, payload)
        if result.get("remote_host") or result.get("remote_model"):
            raise ProviderError("Ollama melaporkan model remote.")
        if endpoint == "/api/chat":
            message = result.get("message")
            if not isinstance(message, dict) or not isinstance(message.get("content"), str):
                raise ProviderError("Balasan model lokal tidak berupa teks.")
        return result

    def installed_model(self, model: str) -> str:
        if not isinstance(model, str) or not re.fullmatch(r"[a-zA-Z0-9_.:/-]{1,100}", model):
            raise ValueError("Nama model Ollama tidak valid.")
        tag = model.rsplit("/", 1)[-1].casefold()
        if tag.endswith((":cloud", "-cloud")):
            raise ValueError("Pilih tag model Ollama lokal dari ollama list.")
        if ":" not in tag:
            model += ":latest"
        catalog = self._request("/api/tags").get("models")
        if type(catalog) is not list:
            raise ProviderError("Daftar model Ollama tidak valid.")
        for entry in catalog:
            if not isinstance(entry, dict) or model not in (entry.get("name"), entry.get("model")):
                continue
            size = entry.get("size")
            if (entry.get("remote_host") or entry.get("remote_model")
                    or type(size) is not int or size <= 0):
                raise ProviderError("Model yang terdaftar tidak memiliki bobot lokal.")
            self._post("/api/show", {"model": model})
            return model
        raise ProviderError("Model belum terpasang. Pilih tag dari ollama list.")


def evaluate_character_dialogue(*, provider: ReviewOllama, model: str, on_turn=None,
                                turns: tuple[DialogueTurn, ...] = TURNS,
                                independent_sessions: bool = False,
                                runtime_mode: str = "legacy") -> list[dict]:
    """Run synthetic turns in a temporary shared or per-turn SQLite store."""
    if runtime_mode not in {"legacy", "experiment"}:
        raise ValueError("Unsupported personality runtime mode")
    with TemporaryDirectory(prefix="satou-h23-dialogue-") as directory:
        root = Path(directory)
        rows = []
        for index, turn in enumerate(turns, start=1):
            if independent_sessions or not rows or turn.restart:
                session_root = root / str(index) if independent_sessions else root
                assistant = create_synthetic_assistant(
                    session_root, url=provider.base_url, model=model, character_id=turn.character,
                )
                assistant.settings = replace(
                    assistant.settings, personality_runtime_mode=runtime_mode,
                )
                assistant.local = provider
            if assistant.settings.character_id != turn.character:
                assistant.activate_character(assistant.prepare_character_switch(turn.character))
            if turn.enable_context:
                assistant.manage_character_context(turn.character, "enable")
            if on_turn is not None:
                on_turn(turn)
            started = perf_counter()
            answer, backend = assistant.reply(turn.message)
            quote_ok = None
            if turn.expected_quote:
                quote_ok = (backend == "companion-memory"
                            and turn.expected_quote in answer
                            and not any(quote in answer for quote in turn.excluded_quotes))
            rows.append({
                "turn": turn,
                "response": answer,
                "backend": backend,
                "latency_ms": (perf_counter() - started) * 1000,
                "check_passed": quote_ok if turn.expected_quote else backend == "chat" and bool(answer.strip()),
            })
        return rows
