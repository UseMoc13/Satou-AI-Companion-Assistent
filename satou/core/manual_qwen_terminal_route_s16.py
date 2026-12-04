"""S16-A8 manual typed-CLI-only Qwen route; independent of production history.

No changes to Assistant.reply, model settings, memory, tool permissions,
voice engine, desktop windows, or Groq. A8 intercepts typed CLI text before
natural tool-intent discovery. No auto switching and no implicit consent.
"""
from __future__ import annotations
from dataclasses import dataclass, field

from satou.core.local_qwen_chat_sandbox_s16 import (
    SandboxSession, enable, disable, reply,
)
from satou.core.qwen_persona_quality_s16 import QualityTally, review_turn, report


@dataclass
class ManualQwenRoute:
    session: SandboxSession = field(default_factory=SandboxSession)
    quality: QualityTally = field(default_factory=QualityTally)


def route_state(ai) -> ManualQwenRoute:
    current = getattr(ai, "_s16_manual_qwen_route", None)
    if not isinstance(current, ManualQwenRoute):
        current = ManualQwenRoute()
        ai._s16_manual_qwen_route = current
    return current


def _conflict(ai) -> bool:
    groq = getattr(ai, "_groq_chat_h39", None)
    return (
        getattr(getattr(ai, "settings", None), "character_id", "") != "satou"
        or getattr(groq, "active", False) is True
        or getattr(groq, "local_only", False) is True
        or getattr(ai, "_dual_model_session_active", False) is True
    )


def handle_route_command(command: str, ai, *, emit=print, fetch_tags=None) -> bool:
    """Exact, trusted user-typed slash command; no model output dispatch."""
    prefix = "/s16-chat"
    if command != prefix and not command.startswith(prefix + " "):
        return False
    route = route_state(ai)
    option = command[len(prefix):].strip()
    if option == "on":
        if _conflict(ai):
            emit("[S16-A8] Ditolak: pilih Satou dan matikan routing Groq/dual-local dahulu.")
        else:
            result = enable(route.session, ai.settings.ollama_url,
                            fetch_tags=fetch_tags)
            if result == "active":
                route.quality.reset()
            emit("[S16-A8] Manual Qwen CLI: " + result +
                 ". Matikan dengan /s16-chat off.")
    elif option == "off":
        disable(route.session)
        route.quality.reset()
        emit("[S16-A8] Jalur manual mati; RAM sesi A8/A9 dikosongkan. Chat lama tidak berubah.")
    elif option == "qa":
        for line in report(route.quality):
            emit(line)
    elif option in ("", "status"):
        state = "aktif" if route.session.active else "nonaktif"
        emit("[S16-A8] Qwen main terminal " + state +
             "; tidak mencatat ke memori/riwayat produksi, tidak ada tools/cloud.")
    else:
        emit("[S16-A9] Format: /s16-chat [on|off|status|qa]")
    return True


def guard_active_slash(command: str, ai, *, emit=print) -> bool:
    """Block unrelated slash commands while A8 is active.

    /exit and /quit still work. Turning the mode off explicitly restores
    regular CLI slash routes, with their existing authorization rules.
    """
    route = getattr(ai, "_s16_manual_qwen_route", None)
    if not isinstance(route, ManualQwenRoute) or not route.session.active:
        return False
    if command in {"/s16-chat off", "/s16-chat status", "/s16-chat qa", "/exit", "/quit"}:
        return False
    emit("[S16-A8] Mode Qwen manual aktif. Gunakan /s16-chat off sebelum "
         "mengakses perintah atau provider lain.")
    return True


def intercept_typed_chat(text: str, ai, *, emit=print, chat=None) -> bool:
    """If manual mode is active, handle *all* non-slash typed chat locally.

    This must be called before legacy natural tool/screen/cloud inference
    paths, and only from the trusted typed CLI loop. Unsupported requests
    fail locally; they are NEVER passed to other providers or tools.
    """
    route = getattr(ai, "_s16_manual_qwen_route", None)
    if not isinstance(route, ManualQwenRoute) or not route.session.active:
        return False
    if _conflict(ai):
        disable(route.session)
        route.quality.reset()
        emit("[S16-A8] Jalur Qwen dihentikan: konflik mode/karakter.")
        return True
    if text.startswith(("!", "/")):
        emit("[S16-A8] Override tidak tersedia saat mode manual. Gunakan /s16-chat off.")
        return True
    result, answer = reply(route.session, text, chat=chat)
    if result == "ok":
        route.quality.add(review_turn(text, answer))
        emit("Satou [qwen-local-manual] > " + answer)
    else:
        emit("[S16-A8] Qwen lokal: " + result)
    return True
