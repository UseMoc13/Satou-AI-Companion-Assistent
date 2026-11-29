"""H36-C6A trusted-terminal-only opt-in synthetic Groq planner QA.

No chat/voice/GUI/agent events reference this handler. It never invokes a
SafeToolRegistry.execute, an Agent Desktop command, a PC action, or an LLM
with actual screen/user data. Tool suggestions are diagnostics only.
"""
from __future__ import annotations

from satou.tools.capri_groq_planner_shadow_h36c6a import (
    FIXTURES, _FUNCTION, parse_shadow_response, permitted_suggestions,
    synthetic_expected, synthetic_messages,
)
from satou.providers.groq_preview_h39 import GroqPreviewError

_PREFIX = "/capri-plan"
CONFIRM_PHRASE = "KIRIM SINTETIS"


def _permission_check(settings):
    if getattr(settings, "character_id", "") != "capri":
        return "capri_only"
    if getattr(settings, "assistant_enabled", False) is not True:
        return "assistant_off"
    if getattr(settings, "capri_groq_planner_shadow_enabled", False) is not True:
        return "shadow_off"
    return "ready"


def _catalog(settings):
    from satou.tools.registry import SafeToolRegistry
    from satou.tools.agent_desktop_readonly_h36 import (
        capri_agent_desktop_enabled,
    )
    agent = capri_agent_desktop_enabled(settings)
    registry = SafeToolRegistry(
        settings.workspace, enable_agent_desktop=agent)
    return permitted_suggestions(
        {spec.name for spec in registry.list_tools() if spec.read_only},
        agent_opt_in=agent,
    )


def synthetic_qa_lines(permitted: tuple[str, ...]) -> list[str]:
    """Fully offline fixed fixtures; no AI, environment key or network."""
    lines = []
    for fixture in FIXTURES:
        expected = synthetic_expected(fixture)
        mock_response = {
            "choices": [{
                "finish_reason": "tool_calls",
                "message": {"tool_calls": [{
                    "type": "function",
                    "function": {
                        "name": _FUNCTION,
                        "arguments": '{"tool_id":"' + expected + '"}',
                    },
                }]},
            }],
        }
        parsed = parse_shadow_response(
            mock_response, fixture=fixture, permitted=permitted)
        lines.append(parsed.report())
    return lines


def handle_shadow_command(command: str, ai, *,
                          approve=None, emit=None, transport=None,
                          key=None) -> bool:
    if type(command) is not str or (
            command != _PREFIX and not command.startswith(_PREFIX + " ")):
        return False
    if emit is None:
        emit = print
    if approve is None:
        approve = input
    if command != command.strip() or len(command) > 85:
        emit("[H36-C6A] Perintah tidak valid.")
        return True
    parts = command.split(" ")
    settings = ai.settings
    state = _permission_check(settings)
    if len(parts) == 2 and parts[1] == "status":
        emit("[H36-C6A] mode=synthetic_shadow; enabled=" +
             ("true" if state == "ready" else "false") +
             "; reason=" + state +
             "; executes=false; cloud_chat_upload=false")
        return True
    if len(parts) == 2 and parts[1] == "fixtures":
        emit("[H36-C6A] Contoh publik/sintetis: " + ", ".join(FIXTURES) +
             ". Tidak membaca desktop atau percakapan.")
        return True
    if state != "ready":
        emit("[H36-C6A] Planner tidak aktif (" + state + "). "
             "Aktifkan setting eksplisit pada Capri, lalu restart.")
        return True
    try:
        permitted = _catalog(settings)
    except (ValueError, TypeError, OSError, RuntimeError):
        emit("[H36-C6A] Katalog lokal tidak tersedia; tidak ada permintaan Groq.")
        return True
    if len(parts) == 2 and parts[1] == "qa":
        emit("[H36-C6A] OFFLINE QA: model sintetis ditiru, tidak ada request Groq.")
        for line in synthetic_qa_lines(permitted):
            emit(line)
        return True
    if (len(parts) != 3 or parts[1] != "live-synthetic" or
            parts[2] not in FIXTURES):
        emit("[H36-C6A] Format: /capri-plan status|fixtures|qa|"
             "live-synthetic system|agent|notepad|pc_settings")
        return True
    fixture = parts[2]
    if synthetic_expected(fixture) not in permitted:
        emit("[H36-C6A] Fixture tidak tersedia di izin lokal; "
             "tidak mengirim permintaan Groq.")
        return True
    # IMPORTANT: the fixed message is composed from source code and contains
    # no current user text, local UI strings, filenames, memory or transcript.
    messages = synthetic_messages(fixture)
    if not messages or messages[-1]["content"] != FIXTURES[fixture]:
        emit("[H36-C6A] Fixture invalid; tidak ada permintaan.")
        return True
    emit("[H36-C6A] Akan mengirim SATU contoh SINTETIS bertipe '" + fixture +
         "' melalui Groq Function Calling. Tidak membaca komputer, "
         "tidak mengirim riwayat chat, tidak mengeksekusi tool. "
         "ZDR tidak menghilangkan transfer selama inferensi.")
    if approve("Ketik KIRIM SINTETIS untuk izin satu kali: ") != CONFIRM_PHRASE:
        emit("[H36-C6A] Dibatalkan; tidak ada permintaan Groq.")
        return True
    # Distinct from the normal Groq chat consent and from permission to run
    # any PC action. The provider has its own fail-closed opt-in guard.
    from satou.providers.groq_tool_shadow_h36c6a import request_synthetic_shadow
    try:
        raw = request_synthetic_shadow(
            fixture, permitted, live_opt_in=True,
            key=key, transport=transport,
        )
        result = parse_shadow_response(raw, fixture=fixture, permitted=permitted)
        emit(result.report())
    except GroqPreviewError as exc:
        # Category enum comes from a trusted adapter; never echo HTTP body.
        known = {
            "missing_api_key", "authentication_failed",
            "model_or_account_forbidden", "rate_limited",
            "service_unavailable", "request_failed", "unexpected_status",
            "response_too_large", "network_unavailable", "invalid_response",
        }
        category = exc.category if exc.category in known else "provider_error"
        emit("[H36-C6A] Groq gagal: " + category +
             "; executed=false; desktop_read=false")
    except (ValueError, TypeError, OSError):
        emit("[H36-C6A] Permintaan sintetis ditolak secara lokal; "
             "executed=false.")
    return True
