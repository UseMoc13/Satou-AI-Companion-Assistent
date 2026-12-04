"""S16-A7 isolated opt-in typed local-Qwen chat sandbox.

This is deliberately separate from Assistant.reply(), its memories/tools,
the persistent character dialogue store, Capri voice and all cloud routes.
Session history exists only in this ephemeral object and is cleared on off.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Callable

from satou.core.character_session import identity_reply

from satou.core.dual_mode_readiness_s16 import SATOU_TARGET
from satou.core.local_qwen_health_s16 import (
    validate_local_endpoint, probe_local_qwen,
)
from satou.providers.ollama import Ollama

_MAX_USER = 450
_MAX_REPLY = 1200
_MAX_PAIRS = 3
_SYSTEM = (
    "Kamu berbicara sebagai Satou, karakter asisten desktop. Nama panggilanmu "
    "adalah Satou, bukan Qwen, Alibaba atau nama penyedia model. Qwen adalah "
    "mesin AI lokal di belakang karakter, bukan identitas percakapan. "
    "Jika pengguna meminta asal teknologi secara eksplisit, jelaskan secara "
    "jujur bahwa model lokal Qwen digunakan untuk menjalankan karakter Satou. "
    "Jawab natural, hangat, kalem, dan ringkas dalam bahasa Indonesia. "
    "Fokus pada permintaan terakhir. Jangan menyebut Qwen, Ollama atau asal "
    "model tanpa pertanyaan tentang teknologi. Hindari menawarkan bantuan "
    "atau menutup jawaban dengan pertanyaan otomatis; ajukan pertanyaan hanya "
    "jika benar-benar diperlukan atau pengguna mengajak berdiskusi. "
    "Tidak ada akses tool, internet, screen, file, atau memori pribadi. "
    "Jangan mengaku sudah melakukan tindakan pada PC."
)


def _fixed_satou_identity(text: str) -> str | None:
    """Handle only direct self-identity asks through existing Satou policy.

    Leading common greetings are ignored for intent matching, not used for
    generic rewriting of creative or technical questions. No arbitrary
    model-output classification or tool action is involved.
    """
    normalized = " ".join(text.casefold().strip().split())
    normalized = re.sub(r"^(?:(?:halo|hai|hi|hello|hei)[!,.:? ]+)", "",
                        normalized, count=1).strip()
    return identity_reply(normalized, "satou", companion_enabled=True)


def _remember_pair(session: "SandboxSession", user: str, answer: str) -> None:
    session.turns.extend(({"role": "user", "content": user},
                          {"role": "assistant", "content": answer}))
    del session.turns[:-2 * _MAX_PAIRS]


@dataclass
class SandboxSession:
    active: bool = False
    # Ephemeral in-memory only; never saved or copied into Assistant.history.
    turns: list[dict[str, str]] = field(default_factory=list)
    endpoint: str = ""

    def clear(self) -> None:
        self.turns.clear()
        self.active = False
        self.endpoint = ""


def enable(session: SandboxSession, url: str, *, fetch_tags=None) -> str:
    """Explicit CLI activation; verify local model without generating."""
    if not isinstance(session, SandboxSession):
        raise TypeError("SandboxSession required")
    if session.active:
        return "already_active"
    try:
        endpoint = validate_local_endpoint(url)
    except (ValueError, TypeError):
        return "invalid_endpoint"
    health = probe_local_qwen(endpoint, fetch=fetch_tags)
    if health.status != "ready":
        return health.status
    session.endpoint = endpoint
    session.turns.clear()
    session.active = True
    return "active"


def disable(session: SandboxSession) -> str:
    if not isinstance(session, SandboxSession):
        raise TypeError("SandboxSession required")
    session.clear()
    return "off"


def _valid_reply(value: object) -> bool:
    return (type(value) is str and 0 < len(value.strip()) <= _MAX_REPLY
            and not any(ord(c) < 32 and c not in "\n\t" for c in value))


def reply(session: SandboxSession, text: str,
          *, chat: Callable[..., str] | None = None) -> tuple[str, str]:
    """One local request; no provider fallback, no tools or cloud gateway.

    Failed requests do not change history. User text is sent solely to local
    Qwen. Keep a bounded rolling 3-pair in-memory context for follow-ups.
    """
    if not isinstance(session, SandboxSession):
        raise TypeError("SandboxSession required")
    if not session.active or not session.endpoint:
        return "inactive", ""
    if (type(text) is not str or not 1 <= len(text.strip()) <= _MAX_USER
            or text != text.strip() or text.startswith(("/", "!"))
            or any(ord(c) < 32 for c in text)):
        return "invalid_input", ""
    # Live A7 feedback: Qwen answered "Halo, siapa kamu?" as Alibaba's
    # base model rather than the active Satou character. For explicit
    # self-identification, reuse the project's deterministic identity reply
    # before model invocation. Retain it as a bounded sandbox turn so a
    # later follow-up sees the consistent name.
    fixed = _fixed_satou_identity(text)
    if fixed is not None:
        _remember_pair(session, text, fixed)
        return "ok", fixed
    if chat is None:
        client = Ollama(session.endpoint, timeout=55)
        chat = client.chat
    messages = ([{"role": "system", "content": _SYSTEM}]
                + [dict(turn) for turn in session.turns]
                + [{"role": "user", "content": text}])
    try:
        response = chat(SATOU_TARGET, messages, num_ctx=2048,
                        max_tokens=128, keep_alive="30m")
    except Exception:
        # Never expose raw provider exceptions (may contain local data).
        return "local_error", ""
    if not _valid_reply(response):
        return "invalid_response", ""
    answer = response.strip()
    _remember_pair(session, text, answer)
    return "ok", answer


def status(session: SandboxSession) -> str:
    if not isinstance(session, SandboxSession):
        raise TypeError("SandboxSession required")
    return ("aktif" if session.active else "nonaktif") + (
        f"; riwayat sementara={len(session.turns)//2}/{_MAX_PAIRS} pasang"
        if session.active else "; riwayat kosong"
    )


def handle_sandbox_command(command: str, ai, *, emit=print,
                           fetch_tags=None, chat=None) -> bool:
    """Trusted slash-CLI only: /s16-qwen on|off|status|say TEKS.

    Never invoked for ordinary prose or model-generated output. No files,
    provider keys or production settings are changed.
    """
    prefix = "/s16-qwen"
    if command != prefix and not command.startswith(prefix + " "):
        return False
    session = getattr(ai, "_s16_qwen_sandbox", None)
    if not isinstance(session, SandboxSession):
        session = SandboxSession()
        ai._s16_qwen_sandbox = session
    remainder = command[len(prefix):].strip()
    if remainder == "on":
        result = enable(session, ai.settings.ollama_url, fetch_tags=fetch_tags)
        emit("[S16-A7] Qwen sandbox: " + result +
             ". Hanya perintah /s16-qwen say yang memakai model.")
    elif remainder == "off":
        disable(session)
        emit("[S16-A7] Sandbox mati; riwayat RAM dikosongkan.")
    elif remainder in ("", "status"):
        emit("[S16-A7] Qwen sandbox " + status(session) +
             "; terpisah dari chat utama/memori/tools/Groq.")
    elif remainder.startswith("say "):
        code, answer = reply(session, remainder[4:], chat=chat)
        if code == "ok":
            emit("[Qwen Sandbox] " + answer)
        else:
            emit("[S16-A7] Chat sandbox: " + code)
    else:
        emit("[S16-A7] Format: /s16-qwen [on|off|status|say TEKS]")
    return True
