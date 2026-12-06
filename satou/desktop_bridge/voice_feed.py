"""S11: bounded desktop visual events + optional local text Q&A channel.

Opt in with 'python main.py --voice --avatar'. The terminal VoiceEngine
retains control of mic, audio, memory, and tool permissions. Python->GUI
carries phase and answer display text. GUI->Python stdout uses strictly
validated request types (including chat text, confirmed tool/UI actions, and
Capri's local voice.control toggle); no direct file/screen/env/mic access is
granted by the transport itself.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import queue
import secrets
import shutil
import subprocess
import threading

ALLOWED_PHASES = frozenset({
    "idle", "recording", "processing", "confirming", "speaking",
})
CHAT_LIMIT = 500
MAX_CHAT_WIRE_BYTES = 2048
# Personality prompt may use escaped Unicode; chat still has its own smaller cap.
MAX_GUI_WIRE_BYTES = 4096
MAX_GUI_RESULT_CHARS = 12000
_REQUEST_ID = re.compile(r"^chat-[A-Za-z0-9_-]{1,40}$")
_SWITCH_ID = re.compile(r"^switch-[A-Za-z0-9_-]{1,40}$")
_MIC_ID = re.compile(r"^mic-[A-Za-z0-9_-]{1,40}$")
_GROQ_ID = re.compile(r"^groq-[a-f0-9]{32}$")
_CONFIRM_ID = re.compile(r"^confirm-[a-f0-9]{32}$")
_CHARACTERS = frozenset({"satou", "capri"})


def validate_character_request(line):
    if type(line) is not str or len(line.encode("utf-8")) > 512:
        return None
    try:
        body = json.loads(line)
    except (ValueError, TypeError):
        return None
    if type(body) is not dict or set(body) != {"version", "type", "request_id", "payload"}:
        return None
    if type(body["version"]) is not int or body["version"] != 1 or body["type"] != "character.switch":
        return None
    ident, payload = body["request_id"], body["payload"]
    if type(ident) is not str or not _SWITCH_ID.fullmatch(ident):
        return None
    if type(payload) is not dict or set(payload) != {"from_character", "target"}:
        return None
    current, target = payload["from_character"], payload["target"]
    if type(current) is not str or type(target) is not str or current not in _CHARACTERS or target not in _CHARACTERS:
        return None
    return ident, current, target


class _CharacterAck(str):
    """A state-changing acknowledgement cannot be evicted by status traffic."""


class _VoiceControlAck(str):
    """Ready/mic acknowledgments cannot be evicted by visual stream traffic."""


class _VoiceConfirmationPrompt(str):
    """Do not evict a pending human-review invitation under visual traffic."""


class _GroqControlAck(str):
    """Cloud consent acknowledgement cannot be evicted by display traffic."""


class _GuidedChoiceOptions(str):
    """An active local choice stage must not be evicted by subtitle chunks."""


class _VoiceToolChoice(str):
    """Trusted voice tool selection is a local UI hint, never an approval."""


class _PlannerUiAck(str):
    """Retain consent review and typed suggestions over subtitle traffic."""


class _CommandApprovalPrompt(str):
    """Never evict a pending local command-approval prompt under visual traffic."""


class _VisualQueue(queue.Queue):
    def put_latest(self, item):
        # Queue's mutex also protects the consumer's get(). Preserve FIFO
        # for retained messages and keep memory bounded.
        with self.not_full:
            if self._qsize() >= self.maxsize:
                index = next((i for i, old in enumerate(self.queue)
                              if old is not None and
                                 not isinstance(old, (_CharacterAck, _VoiceControlAck,
                                                      _VoiceConfirmationPrompt, _GroqControlAck,
                                                      _GuidedChoiceOptions, _VoiceToolChoice,
                                                      _PlannerUiAck, _CommandApprovalPrompt))), None)
                if index is None:
                    return False
                del self.queue[index]
                self.unfinished_tasks -= 1
            self._put(item)
            self.unfinished_tasks += 1
            self.not_empty.notify()
            return True


GUI_CATALOG_COMMANDS = ("/tools", "/tools --json")


def validate_gui_catalog(line: str) -> tuple[str, str] | None:
    return _validate_gui_question(line, packet_type="tools.catalog")


def validate_gui_chat(line: str) -> tuple[str, str] | None:
    """Only allow a short user text question; no slash commands or cloud overrides."""
    return _validate_gui_question(line, packet_type="chat.submit")


def validate_gui_voice_control(line: str) -> tuple[str, str] | None:
    """Only an explicit mic-button toggle for the managed Capri session.

    This runs on the stdout reader thread; it cannot open a microphone here.
    The VoiceEngine main event loop makes the authoritative phase decision.
    """
    if type(line) is not str or len(line.encode("utf-8")) > 512:
        return None
    try:
        body = json.loads(line)
    except (ValueError, TypeError):
        return None
    if (type(body) is not dict or
            set(body) != {"version", "type", "request_id", "payload"} or
            type(body["version"]) is not int or body["version"] != 1 or
            body["type"] != "voice.control" or
            type(body["request_id"]) is not str or
            _MIC_ID.fullmatch(body["request_id"]) is None or
            type(body["payload"]) is not dict or
            set(body["payload"]) != {"action", "character"} or
            body["payload"]["action"] != "toggle" or
            body["payload"]["character"] != "capri"):
        return None
    return body["request_id"], "toggle"


def validate_gui_groq_control(line: str) -> tuple[str, str, bool] | None:
    """Strict owner-desktop toggle format; not a tool or chat command."""
    if type(line) is not str or len(line.encode("utf-8")) > 512:
        return None
    try:
        body = json.loads(line)
    except (ValueError, TypeError):
        return None
    if (type(body) is not dict
            or set(body) != {"version", "type", "request_id", "payload"}
            or type(body["version"]) is not int or body["version"] != 1
            or body["type"] != "groq.control"
            or type(body["request_id"]) is not str
            or _GROQ_ID.fullmatch(body["request_id"]) is None
            or type(body["payload"]) is not dict
            or set(body["payload"]) != {"action", "character", "confirmed"}
            or body["payload"]["action"] not in ("on", "off", "status")
            or body["payload"]["character"] != "capri"
            or type(body["payload"]["confirmed"]) is not bool
            or (body["payload"]["action"] == "on"
                and body["payload"]["confirmed"] is not True)):
        return None
    return body["request_id"], body["payload"]["action"], body["payload"]["confirmed"]


def validate_gui_voice_confirmation(line: str):
    """One bounded local UI gesture, never a tool approval or trusted speech.

    The pending nonce and phase are checked again by VoiceEngine on its owner
    loop. A typed correction needs separate explicit 'Benar' confirmation.
    """
    if type(line) is not str or len(line.encode("utf-8")) > MAX_GUI_WIRE_BYTES:
        return None
    try:
        body = json.loads(line)
    except (ValueError, TypeError):
        return None
    if (type(body) is not dict or
            set(body) != {"version", "type", "request_id", "payload"} or
            type(body["version"]) is not int or body["version"] != 1 or
            body["type"] != "voice.confirm.action" or
            type(body["request_id"]) is not str or
            _CONFIRM_ID.fullmatch(body["request_id"]) is None or
            type(body["payload"]) is not dict or
            set(body["payload"]) != {"action", "text", "character"} or
            body["payload"]["character"] != "capri" or
            body["payload"]["action"] not in ("retry", "edit", "accept", "cancel", "pause") or
            type(body["payload"]["text"]) is not str):
        return None
    action = body["payload"]["action"]
    text = body["payload"]["text"]
    if ((action != "edit" and text) or len(text) > 500 or
            any(ord(c) < 32 and c not in "\t\n" for c in text)):
        return None
    return body["request_id"], action, text


def validate_gui_research(line: str) -> tuple[str, str, str] | None:
    """Research is a separate, explicitly confirmed GUI action."""
    return _validate_gui_question(line, packet_type="web.research")


def _gui_envelope(line: str, packet_type: str, fields: set[str]):
    if type(line) is not str or len(line.encode("utf-8")) > MAX_CHAT_WIRE_BYTES:
        return None
    try:
        body = json.loads(line)
    except (ValueError, TypeError):
        return None
    if type(body) is not dict or set(body) != {"version", "type", "request_id", "payload"}:
        return None
    if type(body["version"]) is not int or body["version"] != 1 or body["type"] != packet_type:
        return None
    request_id = body["request_id"]
    payload = body["payload"]
    if (type(request_id) is not str or not _REQUEST_ID.fullmatch(request_id)
            or type(payload) is not dict or set(payload) != fields):
        return None
    return request_id, payload


def validate_gui_tool_prepare(line: str) -> tuple[str, str, dict] | None:
    envelope = _gui_envelope(line, "tools.prepare", {"tool", "arguments"})
    if envelope is None:
        return None
    request_id, payload = envelope
    tool, arguments = payload["tool"], payload["arguments"]
    if type(tool) is not str or type(arguments) is not dict:
        return None
    return request_id, tool, arguments


def validate_gui_tool_decision(line: str) -> tuple[str, str, bool] | None:
    envelope = _gui_envelope(line, "tools.decision", {"token", "accepted"})
    if envelope is None:
        return None
    request_id, payload = envelope
    token, accepted = payload["token"], payload["accepted"]
    if type(token) is not str or not re.fullmatch(r"[a-f0-9]{32}", token) or type(accepted) is not bool:
        return None
    return request_id, token, accepted


def _validate_gui_question(line: str, *, packet_type: str):
    research = packet_type == "web.research"
    fields = {"text", "provider"} if research else {"text"}
    envelope = _gui_envelope(line, packet_type, fields)
    if envelope is None:
        return None
    request_id, payload = envelope
    question = payload["text"]
    if packet_type == "tools.catalog":
        return (request_id, question) if question in GUI_CATALOG_COMMANDS else None
    if (type(question) is not str or not 1 <= len(question.strip()) <= CHAT_LIMIT
            or any(ord(ch) < 32 for ch in question)
            or question.lstrip().startswith(("/", "!"))):
        return None
    if not research:
        return request_id, question.strip()
    from satou.tools.web_manager import PROVIDERS
    from satou.tools.web_search import validate_query
    provider = payload["provider"]
    if type(provider) is not str or provider not in PROVIDERS:
        return None
    try:
        if validate_query(question) != question:
            return None
    except ValueError:
        return None
    return request_id, question, provider


def _avatar_tool_catalog(root: Path, *, character_id: str,
                         assistant_enabled: bool,
                         capri_agent_desktop_tools_enabled: bool) -> str:
    """Build the child startup palette with the same scoped tools as Python.

    The WinForms catalog is DISPLAY ONLY. The owner-side permission gateway
    must still validate and approve every tool invocation.
    """
    if assistant_enabled is not True:
        return ""
    from satou.tools.catalog import format_tool_catalog
    from satou.tools.registry import SafeToolRegistry

    allow_desktop = (character_id == "capri"
                     and capri_agent_desktop_tools_enabled is True)
    return format_tool_catalog(
        SafeToolRegistry(root, enable_agent_desktop=allow_desktop), as_json=True)


class VisualVoiceFeed:
    """Best-effort phase + validated local UI requests. Voice stays authoritative."""

    def __init__(self, process: subprocess.Popen, *, pc_session_nonce: str | None = None,
                 command_approval_nonce: str | None = None,
                 project_root: Path | None = None):
        self._process = process
        # Only the managed child receives these per-launch nonces over its
        # private environment. Never log, persist or put them in cloud prompts.
        self._pc_session_nonce = pc_session_nonce
        self._command_approval_nonce = command_approval_nonce
        self.project_root = Path(project_root) if project_root is not None else None
        self._messages: queue.Queue[str | None] = _VisualQueue(maxsize=16)
        self._closed = False
        self._sequence = 0
        self._worker = threading.Thread(target=self._write_loop, daemon=True)
        self._on_chat = None
        self._on_planner = None
        self._on_avatar_scene = None
        self._on_headpat_voice = None
        self._on_ace_action_voice = None
        self._last_headpat_wire = -1e9
        self._on_voice_control = None
        self._on_groq_control = None
        self._on_gesture_session = None
        self._on_pc_session = None
        self._on_pc_action = None
        self._on_command_approval_decision = None
        self._on_gesture_mic_signal = None
        self._on_voice_confirmation = None
        self._on_character = None
        self._on_studio = None
        self._on_personality = None
        self._on_memory = None
        self._on_library = None
        self._on_correction = None
        self._on_capri_memory = None
        self._on_suggestions = None
        self._on_perception = None
        self._on_facts = None
        self._on_productivity = None
        self._on_workspace = None
        self._reader = threading.Thread(target=self._read_gui_loop, daemon=True)
        self._worker.start()
        self._reader.start()

    @classmethod
    def launch(cls, *, root: Path | None = None, character_id: str = "",
               companion_enabled: bool = True, assistant_enabled: bool = True,
               research_provider: str = "", suggestion_buttons_enabled: bool = False,
               capri_speech_mode: str = "full",
               capri_agent_desktop_tools_enabled: bool = False) -> "VisualVoiceFeed | None":
        if os.name != "nt":
            print("[Satou] Avatar membutuhkan Windows. Voice terminal tetap tersedia.")
            return None
        root = Path(root) if root is not None else Path(__file__).resolve().parents[2]
        dll = root / "apps" / "satou-desktop" / "bin" / "Debug" / "net10.0-windows" / "Satou.Desktop.dll"
        dotnet = shutil.which("dotnet")
        if not dotnet or not dll.is_file():
            print("[Satou] Avatar belum tersedia. Jalankan 'dotnet build apps/satou-desktop/Satou.Desktop.csproj'.")
            print("[Satou] Voice terminal tetap berjalan tanpa avatar.")
            return None
        env = os.environ.copy()
        # Secrets stay in the Python owner, never the desktop child.
        for key in ("GROQ_API_KEY", "TAVILY_API_KEY", "SERPAPI_KEY",
                    "GEMINI_API_KEY", "GOOGLE_SEARCH_API_KEY", "BRAVE_SEARCH_API_KEY"):
            env.pop(key, None)
        env["SATOU_VISUAL_EVENTS_STDIN"] = "1"
        env["SATOU_COMPANION_ENABLED"] = "true" if companion_enabled else "false"
        env["SATOU_ASSISTANT_ENABLED"] = "true" if assistant_enabled else "false"
        env["SATOU_DESKTOP_RESEARCH_PROVIDER"] = research_provider if assistant_enabled else ""
        # Display-only choice flags. Python owner remains sole authority for
        # audio sessions/tools, and the child receives no cloud secrets.
        env["SATOU_CAPRI_SUGGESTION_BUTTONS"] = (
            "true" if suggestion_buttons_enabled is True else "false")
        env["SATOU_CAPRI_CHAT_SPEECH_MODE"] = (
            capri_speech_mode if capri_speech_mode in {
                "full", "smart_summary", "chat_only", "guided"} else "full")

        # Visual capability hint only. This is NOT a desktop tool grant:
        # Python's registry and one-shot approval remain authoritative.
        env["SATOU_DESKTOP_AGENT_TOOLS_AVAILABLE"] = (
            "1" if (character_id == "capri"
                    and assistant_enabled is True
                    and capri_agent_desktop_tools_enabled is True) else "0"
        )
        env["SATOU_DESKTOP_TOOL_MENU"] = _avatar_tool_catalog(
            root,
            character_id=character_id,
            assistant_enabled=assistant_enabled,
            capri_agent_desktop_tools_enabled=capri_agent_desktop_tools_enabled,
        )
        # Independent one-launch challenge for the CTR-02C3 local approval UI.
        # It authenticates only this private child pipe; the owner still matches
        # every decision to an exact pending command before minting a ledger handle.
        env.pop("SATOU_CAPRI_COMMAND_APPROVAL_NONCE", None)
        command_approval_nonce = None
        if character_id == "capri" and assistant_enabled is True:
            command_approval_nonce = secrets.token_hex(32)
            env["SATOU_CAPRI_COMMAND_APPROVAL_NONCE"] = command_approval_nonce
        # Fresh per-managed-child PC lifecycle challenge. This is not an
        # Agent Desktop action grant; it authenticates only local UI packets.
        env.pop("SATOU_PC_SESSION_PIPE_NONCE", None)
        pc_session_nonce = None
        if (character_id == "capri" and assistant_enabled is True and
                capri_agent_desktop_tools_enabled is True):
            pc_session_nonce = secrets.token_hex(32)
            env["SATOU_PC_SESSION_PIPE_NONCE"] = pc_session_nonce
        # Never trust a stale inherited visual identity override.
        env.pop("SATOU_MANAGED_CHARACTER", None)
        if character_id:
            from satou.core.characters import character_profile
            env["SATOU_MANAGED_CHARACTER"] = character_profile(character_id).id
        try:
            process = subprocess.Popen(
                [dotnet, str(dll)], cwd=str(root), env=env,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW,
            )
        except (OSError, ValueError) as exc:
            print(f"[Satou] Avatar tidak dapat dibuka ({type(exc).__name__}); voice tetap berjalan.")
            return None
        if process.stdin is None:
            process.terminate()
            return None
        print("[Satou] Avatar aktif (status + chat lokal; tanpa izin tool).")
        return cls(process, pc_session_nonce=pc_session_nonce,
                   command_approval_nonce=command_approval_nonce,
                   project_root=root)

    def bind_capri_screen_callback(self, callback) -> None:
        self._on_capri_screen = callback

    def bind_living_voice_callback(self, callback) -> None:
        self._on_living_voice = callback

    def bind_ace_action_voice_callback(self, callback) -> None:
        self._on_ace_action_voice = callback

    def bind_headpat_voice_callback(self, callback) -> None:
        self._on_headpat_voice = callback

    def bind_avatar_scene_callback(self, callback) -> None:
        """UI-only fixed pose/surface, never a model/tool authorization."""
        self._on_avatar_scene = callback

    def bind_chat_callback(self, callback) -> None:
        """Callback only enqueues text in VoiceEngine's authoritative event loop."""
        self._on_chat = callback

    def bind_planner_callback(self, callback) -> None:
        """C6C: bounded intent/decision only; the owner loop grants no PC rights."""
        self._on_planner = callback

    def bind_groq_control_callback(self, callback) -> None:
        """The managed reader queues; only VoiceEngine may decide."""
        self._on_groq_control = callback

    def bind_capri_exit_callback(self, callback) -> None:
        self._on_capri_exit = callback
        if (os.environ.get("SATOU_CAPRI_WINDOWED_LAUNCH") == "1"
                and (getattr(self, "_launcher_pipe_ended", False)
                     or self._process.poll() is not None)):
            callback()

    def bind_voice_control_callback(self, callback) -> None:
        """Queue an authorized GUI mic toggle; never touch sounddevice here."""
        self._on_voice_control = callback

    def bind_gesture_mic_signal_callback(self, callback) -> None:
        """Queue bounded hold hints; never open a microphone on reader."""
        self._on_gesture_mic_signal = callback

    def bind_gesture_session_callback(self, callback) -> None:
        """Bounded local lifecycle only. Never authorize a mic here."""
        self._on_gesture_session = callback

    def bind_pc_session_callback(self, callback) -> None:
        """H36-C2: managed child lifetime hints, not PC action authorization."""
        self._on_pc_session = callback

    def bind_pc_action_callback(self, callback) -> None:
        """C3B reader only queues trusted, nonce-checked local PC action packets."""
        self._on_pc_action = callback

    def bind_command_approval_decision_callback(self, callback) -> None:
        """Queue nonce-authenticated local command decisions to the owner loop."""
        self._on_command_approval_decision = callback

    def bind_voice_confirmation_callback(self, callback) -> None:
        """Reader only queues; the owner VoiceEngine validates every action."""
        self._on_voice_confirmation = callback

    def bind_research_callback(self, callback) -> None:
        self._on_research = callback

    def bind_catalog_callback(self, callback) -> None:
        self._on_catalog = callback

    def bind_tool_callback(self, callback) -> None:
        self._on_tool = callback

    def bind_tool_decision_callback(self, callback) -> None:
        self._on_tool_decision = callback

    def bind_character_callback(self, callback) -> None:
        self._on_character = callback

    def bind_productivity_callback(self, callback):
        """Read-only typed request callback; handled on the VoiceEngine event loop."""
        self._on_productivity = callback

    def publish_productivity_result(self, ident, ok, message, data=None):
        from satou.productivity.desktop_read import REQUEST_ID
        if (self._closed or self._process.poll() is not None
                or type(ident) is not str or not REQUEST_ID.fullmatch(ident)
                or type(ok) is not bool or type(message) is not str
                or (data is not None and type(data) is not dict)):
            return False
        packet = json.dumps({
            "version": 1, "type": "productivity.result",
            "request_id": ident,
            "payload": {"ok": ok, "message": message[:160],
                        "data": data if ok else None},
        }, ensure_ascii=False, separators=(",", ":"))
        if len(packet.encode("utf-8")) > 10000:
            return False
        return self._messages.put_latest(_CharacterAck(packet))

    def bind_workspace_callback(self, callback):
        self._on_workspace = callback

    def bind_facts_callback(self, callback):
        self._on_facts = callback

    def publish_facts_result(self, ident, character, owner, ok, message, profile=None):
        from satou.memory.legacy_facts_admin import REQUEST_ID, OWNERS
        if (self._closed or self._process.poll() is not None
                or type(ident) is not str or not REQUEST_ID.fullmatch(ident)
                or character not in _CHARACTERS or owner not in OWNERS
                or type(ok) is not bool or type(message) is not str):
            return False
        payload = {"character": character, "owner": owner,
                   "ok": ok, "message": message[:160]}
        if profile is not None:
            payload["profile"] = profile
        data = json.dumps({
            "version": 1, "type": "facts.result", "request_id": ident,
            "payload": payload,
        }, ensure_ascii=False, separators=(",", ":"))
        if len(data.encode("utf-8")) > 48000:
            return False
        return self._messages.put_latest(_CharacterAck(data))

    def bind_suggestions_callback(self, callback):
        self._on_suggestions = callback

    def publish_suggestions_result(self, ident, character, ok, message, profile=None):
        from satou.memory.suggestions_gui import REQUEST_ID, CHARACTERS
        if (self._closed or self._process.poll() is not None
                or type(ident) is not str or not REQUEST_ID.fullmatch(ident)
                or character not in CHARACTERS or type(ok) is not bool
                or type(message) is not str):
            return False
        payload = {"character": character, "ok": ok, "message": message[:200]}
        if profile is not None:
            payload["profile"] = profile
        data = json.dumps({
            "version": 1, "type": "suggestions.result",
            "request_id": ident, "payload": payload,
        }, ensure_ascii=False, separators=(",", ":"))
        if len(data.encode("utf-8")) > 48000:
            return False
        return self._messages.put_latest(_CharacterAck(data))

    def bind_perception_callback(self, callback):
        self._on_perception = callback

    def publish_perception_result(self, ident, character, ok, message, profile=None):
        from satou.memory.perception_gui import REQUEST_ID, CHARACTERS
        if (self._closed or self._process.poll() is not None
                or type(ident) is not str or REQUEST_ID.fullmatch(ident) is None
                or character not in CHARACTERS or type(ok) is not bool
                or type(message) is not str):
            return False
        payload = {"character": character, "ok": ok, "message": message[:200]}
        if profile is not None:
            payload["profile"] = profile
        packet = json.dumps({
            "version": 1, "type": "perception.result",
            "request_id": ident, "payload": payload,
        }, ensure_ascii=False, separators=(",", ":"))
        if len(packet.encode("utf-8")) > 12000:
            return False
        return self._messages.put_latest(_CharacterAck(packet))

    def bind_capri_memory_callback(self, callback):
        # Only a managed GUI pipe enqueue; the VoiceEngine is authoritative.
        self._on_capri_memory = callback

    def publish_capri_memory_result(self, ident, ok, message, profile=None):
        from satou.memory.capri_manual_consent_h39ne1e7k import _REQUEST_ID
        if (self._closed or self._process.poll() is not None
                or type(ident) is not str or _REQUEST_ID.fullmatch(ident) is None
                or type(ok) is not bool or type(message) is not str):
            return False
        packet = json.dumps({
            "version": 1, "type": "caprimem.result", "request_id": ident,
            "payload": {"character": "capri", "ok": ok, "message": message[:160],
                        "profile": profile if ok else None},
        }, ensure_ascii=False, separators=(",", ":"))
        if len(packet.encode("utf-8")) > 12000:
            return False
        return self._messages.put_latest(_CharacterAck(packet))

    def bind_correction_callback(self, callback):
        # Managed child only ENQUEUES; VoiceEngine owns all policy and writes.
        self._on_correction = callback

    def publish_correction_result(self, ident, character, ok, message, profile=None):
        from satou.memory.desktop_correction_h39ne1e6b import _REQUEST, _CHARACTERS
        if (self._closed or self._process.poll() is not None
                or type(ident) is not str or _REQUEST.fullmatch(ident) is None
                or character not in _CHARACTERS or type(ok) is not bool
                or type(message) is not str):
            return False
        payload = {"character": character, "ok": ok, "message": message[:160]}
        if profile is not None:
            payload["profile"] = profile
        packet = json.dumps({
            "version": 1, "type": "correction.result", "request_id": ident,
            "payload": payload,
        }, ensure_ascii=False, separators=(",", ":"))
        if len(packet.encode("utf-8")) > 48000:
            return False
        return self._messages.put_latest(_CharacterAck(packet))

    def bind_library_callback(self, callback):
        self._on_library = callback

    def publish_library_result(self, ident, character, scope, ok, message, profile=None):
        from satou.memory.structured_memory import REQUEST_ID, SCOPES
        if (self._closed or self._process.poll() is not None
                or type(ident) is not str or not REQUEST_ID.fullmatch(ident)
                or character not in _CHARACTERS or scope not in SCOPES
                or type(ok) is not bool or type(message) is not str):
            return False
        payload = {"character": character, "scope": scope,
                   "ok": ok, "message": message[:160]}
        if profile is not None:
            payload["profile"] = profile
        data = json.dumps({
            "version": 1, "type": "library.result",
            "request_id": ident, "payload": payload,
        }, ensure_ascii=False, separators=(",", ":"))
        if len(data.encode("utf-8")) > 48000:
            return False
        return self._messages.put_latest(_CharacterAck(data))

    def bind_memory_callback(self, callback):
        self._on_memory = callback

    def publish_memory_result(self, ident, character, ok, message, profile=None):
        from satou.memory.character_context import REQUEST_ID
        if (self._closed or self._process.poll() is not None
                or type(ident) is not str or not REQUEST_ID.fullmatch(ident)
                or character not in _CHARACTERS or type(ok) is not bool
                or type(message) is not str):
            return False
        payload = {"character": character, "ok": ok, "message": message[:200]}
        if profile is not None:
            payload["profile"] = profile
        packet = _CharacterAck(json.dumps({
            "version": 1, "type": "memory.result", "request_id": ident, "payload": payload,
        }, ensure_ascii=False, separators=(",", ":")))
        return self._messages.put_latest(packet)

    def bind_personality_callback(self, callback):
        self._on_personality = callback

    def publish_personality_result(self, ident, character, ok, message, profile=None):
        from dataclasses import asdict
        from satou.core.personality_profiles import REQUEST_ID
        if (self._closed or self._process.poll() is not None
                or type(ident) is not str or not REQUEST_ID.fullmatch(ident)
                or character not in _CHARACTERS or type(ok) is not bool
                or type(message) is not str):
            return False
        payload = {"character": character, "ok": ok, "message": message[:200]}
        if profile is not None:
            payload["profile"] = asdict(profile.validate())
        packet = _CharacterAck(json.dumps({
            "version": 1, "type": "persona.result", "request_id": ident,
            "payload": payload,
        }, ensure_ascii=False, separators=(",", ":")))
        return self._messages.put_latest(packet)

    def bind_studio_callback(self, callback):
        self._on_studio = callback

    def publish_studio_result(self, ident, character, ok, message, profile=None, *, bank=None):
        from satou.voice.studio_control import REQUEST_ID, public_profile
        if (self._closed or self._process.poll() is not None
                or type(ident) is not str or not REQUEST_ID.fullmatch(ident)
                or character not in _CHARACTERS or type(ok) is not bool
                or type(message) is not str):
            return False
        payload = {"character": character, "ok": ok, "message": message[:200]}
        if profile is not None:
            payload["preset"] = public_profile(profile)
        if bank is not None:
            payload["bank"] = bank
        packet = _CharacterAck(json.dumps({
            "version": 1, "type": "studio.result", "request_id": ident,
            "payload": payload,
        }, ensure_ascii=False, separators=(",", ":")))
        return self._messages.put_latest(packet)

    def publish_character_result(self, ident, current, ok, message):
        if (self._closed or self._process.poll() is not None
                or type(ident) is not str or not _SWITCH_ID.fullmatch(ident)
                or type(current) is not str or current not in _CHARACTERS
                or type(ok) is not bool or type(message) is not str):
            return False
        packet = _CharacterAck(json.dumps({
            "version": 1, "type": "character.result", "request_id": ident,
            "payload": {"character": current, "ok": ok, "message": message[:200]},
        }, ensure_ascii=False, separators=(",", ":")))
        return self._messages.put_latest(packet)

    def _read_gui_loop(self) -> None:
        stream = self._process.stdout
        if stream is None:
            return
        try:
            while not self._closed:
                raw = stream.readline(MAX_GUI_WIRE_BYTES + 1)
                if not raw:
                    break
                if len(raw) > MAX_GUI_WIRE_BYTES:
                    # Drain this oversized line without keeping its contents.
                    while raw and not raw.endswith(b"\n"):
                        raw = stream.readline(MAX_GUI_WIRE_BYTES + 1)
                    continue
                try:
                    line = raw.decode("utf-8", errors="strict")
                    incoming = validate_gui_chat(line)
                except UnicodeError:
                    continue
                # Exact, fixed lifecycle packet from the managed child pipe.
                # Chat text and EOF never request process shutdown.
                if line.rstrip("\r\n") == '{"version":1,"type":"capri.exit"}':
                    exit_callback = getattr(self, "_on_capri_exit", None)
                    if exit_callback is not None:
                        exit_callback()
                    continue
                screen_callback = getattr(self, "_on_capri_screen", None)
                if screen_callback is not None:
                    from satou.desktop_bridge.capri_screen_cui import validate_request
                    screen_request = validate_request(line)
                    if screen_request is not None:
                        try:
                            screen_callback(screen_request)
                        except Exception:
                            pass
                        continue
                living_callback = getattr(self, "_on_living_voice", None)
                if living_callback is not None:
                    from satou.voice.capri_living_conversation import validate_packet as validate_living
                    import time
                    living = validate_living(line)
                    if living is not None:
                        try:
                            living_callback(*living, time.monotonic())
                        except Exception:
                            pass
                        continue
                ace_callback = getattr(self, "_on_ace_action_voice", None)
                if ace_callback is not None:
                    from satou.voice.ace_action_audio import validate_packet as validate_ace_audio
                    import time
                    ace_cue = validate_ace_audio(line)
                    if ace_cue is not None:
                        try:
                            ace_callback(*ace_cue, time.monotonic())
                        except Exception:
                            pass
                        continue
                headpat_callback = getattr(self, "_on_headpat_voice", None)
                if headpat_callback is not None:
                    from satou.voice.aie_headpat_audio import validate_packet
                    import time
                    cue = validate_packet(line)
                    if cue is not None:
                        now = time.monotonic()
                        if now - getattr(self, "_last_headpat_wire", -1e9) >= 2.0:
                            self._last_headpat_wire = now
                            try:
                                headpat_callback(*cue, now)
                            except Exception:
                                pass
                        continue
                scene_callback = getattr(self, "_on_avatar_scene", None)
                if scene_callback is not None:
                    from satou.core.capri_avatar_presence_h39ne1f2 import (
                        validate_avatar_scene_packet,
                    )
                    scene = validate_avatar_scene_packet(line)
                    if scene is not None:
                        try:
                            scene_callback(*scene)
                        except Exception:
                            pass
                        continue
                mic_signal_callback = getattr(self, "_on_gesture_mic_signal", None)
                if mic_signal_callback is not None:
                    from satou.desktop_bridge.gesture_session_g233i import (
                        validate_managed_gesture_mic_signal,
                    )
                    mic_signal = validate_managed_gesture_mic_signal(line)
                    if mic_signal is not None:
                        try:
                            mic_signal_callback(mic_signal)
                        except Exception:
                            pass
                        continue
                pc_callback = getattr(self, "_on_pc_session", None)
                if pc_callback is not None:
                    from satou.desktop_bridge.pc_session_h36c2 import (
                        validate_pc_session_packet,
                    )
                    event = validate_pc_session_packet(
                        line, expected_nonce=self._pc_session_nonce)
                    if event is not None:
                        try:
                            pc_callback(event)
                        except Exception:
                            pass
                        continue
                pc_action_callback = getattr(self, "_on_pc_action", None)
                if pc_action_callback is not None:
                    from satou.desktop_bridge.pc_action_wire_h36c3b import (
                        validate_pc_action_packet,
                    )
                    event = validate_pc_action_packet(
                        line, expected_nonce=self._pc_session_nonce)
                    if event is not None:
                        try:
                            pc_action_callback(event)
                        except Exception:
                            pass
                        continue
                approval_callback = getattr(self, "_on_command_approval_decision", None)
                if approval_callback is not None:
                    from satou.desktop_bridge.capri_command_approval_wire_ctr02 import (
                        validate_decision_packet,
                    )
                    decision = validate_decision_packet(
                        line, expected_nonce=self._command_approval_nonce)
                    if decision is not None:
                        try:
                            approval_callback(decision)
                        except Exception:
                            pass
                        continue
                gesture_callback = getattr(self, "_on_gesture_session", None)
                if gesture_callback is not None:
                    from satou.desktop_bridge.gesture_session_g233i import (
                        validate_managed_gesture_lifecycle,
                    )
                    event = validate_managed_gesture_lifecycle(line)
                    if event is not None:
                        try:
                            gesture_callback(event)
                        except Exception:
                            pass
                        continue
                groq_callback = getattr(self, "_on_groq_control", None)
                if groq_callback is not None:
                    requested = validate_gui_groq_control(line)
                    if requested is not None:
                        try:
                            groq_callback(*requested)
                        except Exception:
                            pass
                        continue
                voice_callback = getattr(self, "_on_voice_control", None)
                if voice_callback is not None:
                    request = validate_gui_voice_control(line)
                    if request is not None:
                        try:
                            voice_callback(*request)
                        except Exception:
                            pass
                        continue
                confirmation_callback = getattr(self, "_on_voice_confirmation", None)
                if confirmation_callback is not None:
                    confirmation = validate_gui_voice_confirmation(line)
                    if confirmation is not None:
                        try:
                            confirmation_callback(*confirmation)
                        except Exception:
                            pass
                        continue
                switch = validate_character_request(line)
                callback = getattr(self, "_on_character", None)
                if switch and callback is not None:
                    try:
                        callback(*switch)
                    except Exception:
                        pass
                    continue
                facts_callback = getattr(self, "_on_facts", None)
                if facts_callback is not None:
                    from satou.memory.legacy_facts_admin import validate_facts_request
                    facts = validate_facts_request(line)
                    if facts:
                        try:
                            facts_callback(*facts)
                        except Exception:
                            pass
                        continue
                suggestions_callback = getattr(self, "_on_suggestions", None)
                if suggestions_callback is not None:
                    from satou.memory.suggestions_gui import validate_suggestions_request
                    suggestion = validate_suggestions_request(line)
                    if suggestion:
                        try:
                            suggestions_callback(*suggestion)
                        except Exception:
                            pass
                        continue
                perception_callback = getattr(self, "_on_perception", None)
                if perception_callback is not None:
                    from satou.memory.perception_gui import validate_perception_request
                    perception = validate_perception_request(line)
                    if perception:
                        try:
                            perception_callback(*perception)
                        except Exception:
                            pass
                        continue
                capri_memory_callback = getattr(self, "_on_capri_memory", None)
                if capri_memory_callback is not None:
                    from satou.memory.capri_manual_consent_h39ne1e7k import (
                        validate_capri_memory_request,
                    )
                    capri_memory = validate_capri_memory_request(line)
                    if capri_memory is not None:
                        try:
                            capri_memory_callback(*capri_memory)
                        except Exception:
                            pass
                        continue
                correction_callback = getattr(self, "_on_correction", None)
                if correction_callback is not None:
                    from satou.memory.desktop_correction_h39ne1e6b import validate_correction_request
                    correction = validate_correction_request(line)
                    if correction is not None:
                        try:
                            correction_callback(*correction)
                        except Exception:
                            pass
                        continue
                library_callback = getattr(self, "_on_library", None)
                if library_callback is not None:
                    from satou.memory.structured_memory import validate_library_request
                    library = validate_library_request(line)
                    if library:
                        try:
                            library_callback(*library)
                        except Exception:
                            pass
                        continue
                memory_callback = getattr(self, "_on_memory", None)
                if memory_callback is not None:
                    from satou.memory.character_context import validate_memory_request
                    memory = validate_memory_request(line)
                    if memory:
                        try:
                            memory_callback(*memory)
                        except Exception:
                            pass
                        continue
                personality_callback = getattr(self, "_on_personality", None)
                if personality_callback is not None:
                    from satou.core.personality_profiles import validate_personality_request
                    personality = validate_personality_request(line)
                    if personality:
                        try:
                            personality_callback(*personality)
                        except Exception:
                            pass
                        continue
                studio_callback = getattr(self, "_on_studio", None)
                if studio_callback is not None:
                    from satou.voice.studio_control import validate_studio_request
                    studio = validate_studio_request(line)
                    if studio:
                        try:
                            studio_callback(*studio)
                        except Exception:
                            pass
                        continue
                productivity_callback = getattr(self, "_on_productivity", None)
                if productivity_callback is not None:
                    from satou.productivity.desktop_read import validate_productivity_request
                    request = validate_productivity_request(line)
                    if request is not None:
                        try:
                            productivity_callback(*request)
                        except Exception:
                            pass
                        continue
                workspace_callback = getattr(self, "_on_workspace", None)
                if workspace_callback is not None:
                    from satou.productivity.workspace import validate_workspace_request
                    workspace = validate_workspace_request(line)
                    if workspace is not None:
                        try:
                            workspace_callback(*workspace)
                        except Exception:
                            pass
                        continue
                planner_callback = getattr(self, "_on_planner", None)
                if planner_callback is not None:
                    from satou.desktop_bridge.planner_gui_h36c6c import (
                        validate_planner_gui_request,
                    )
                    planner = validate_planner_gui_request(line)
                    if planner is not None:
                        try:
                            planner_callback(planner)
                        except Exception:
                            pass
                        continue
                if incoming and self._on_chat is not None:
                    try:
                        self._on_chat(*incoming)
                    except Exception:
                        pass
                    continue
                catalog_callback = getattr(self, "_on_catalog", None)
                if catalog_callback is not None and (catalog := validate_gui_catalog(line)):
                    try:
                        catalog_callback(*catalog)
                    except Exception:
                        pass
                    continue
                tool_callback = getattr(self, "_on_tool", None)
                if tool_callback is not None and (tool_run := validate_gui_tool_prepare(line)):
                    try:
                        tool_callback(*tool_run)
                    except Exception:
                        pass
                    continue
                decision_callback = getattr(self, "_on_tool_decision", None)
                if decision_callback is not None and (decision := validate_gui_tool_decision(line)):
                    try:
                        decision_callback(*decision)
                    except Exception:
                        pass
                    continue
                research_callback = getattr(self, "_on_research", None)
                if research_callback is not None:
                    research = validate_gui_research(line)
                    if research:
                        try:
                            research_callback(*research)
                        except Exception:
                            pass
        except (OSError, ValueError):
            pass
        finally:
            # EOF invalidates both gesture and PC state on the owner loop.
            pc_callback = getattr(self, "_on_pc_session", None)
            if pc_callback is not None:
                try:
                    pc_callback(None)
                except Exception:
                    pass
            # Only the VoiceEngine owner loop may cancel a matching recorder.
            callback = getattr(self, "_on_gesture_session", None)
            if callback is not None:
                try:
                    callback(None)
                except Exception:
                    pass
            # The GUI is a best-effort child: its crash must not terminate
            # voice. Surface an unexpected exit in the owning terminal,
            # without attempting an unapproved automatic UI relaunch.
            if not self._closed:
                if os.environ.get("SATOU_CAPRI_WINDOWED_LAUNCH") == "1":
                    # No terminal remains to supervise an orphaned voice session.
                    self._launcher_pipe_ended = True
                    exit_callback = getattr(self, "_on_capri_exit", None)
                    if exit_callback is not None:
                        exit_callback()
                poll = getattr(self._process, "poll", None)
                code = poll() if callable(poll) else None
                if code is not None:
                    print(
                        f"[Satou] Proses Avatar GUI berakhir (exit code {code}); "
                        "Voice terminal tetap berjalan. "
                        "Lihat %LOCALAPPDATA%\\Satou\\desktop-errors.log "
                        "untuk penanda hidden/closing/feed/error.",
                        flush=True,
                    )
                else:
                    print(
                        "[Satou] Saluran event Avatar GUI terputus; "
                        "status proses belum pasti. Periksa proses desktop "
                        "dan log lokal (tanpa isi percakapan).",
                        flush=True,
                    )

    def publish_pc_session_result(self, request_id: str, accepted: bool,
                                  state: str, generation: int,
                                  sequence: int) -> bool:
        """Bounded owner ACK of a PC lifecycle transition (not tool approval)."""
        from satou.desktop_bridge.pc_session_h36c2 import MAX_GENERATION
        if (self._closed or self._process.poll() is not None or
                type(request_id) is not str or
                re.fullmatch(r"pc-[a-f0-9]{32}", request_id) is None or
                type(accepted) is not bool or state not in
                {"off", "read_only", "paused"} or
                type(generation) is not int or
                not 1 <= generation <= MAX_GENERATION or
                type(sequence) is not int or
                not 1 <= sequence <= MAX_GENERATION):
            return False
        packet = _VoiceControlAck(json.dumps({
            "version": 1, "type": "pc.session.result",
            "request_id": request_id,
            "payload": {
                "accepted": accepted, "state": state,
                "generation": generation, "sequence": sequence,
            },
        }, separators=(",", ":")))
        return self._messages.put_latest(packet) is True

    def publish_pc_action_preview(self, request_id: str, token: str,
                                  description: str) -> bool:
        """Private managed child only: no title, PID, HWND or raw tool output."""
        from satou.desktop_bridge.pc_action_wire_h36c3b import _ID, _TOKEN
        from satou.control.pc_action_gateway_h36c3a import _DESCRIPTION
        if (self._closed or self._process.poll() is not None
                or type(request_id) is not str or not _ID.fullmatch(request_id)
                or type(token) is not str or not _TOKEN.fullmatch(token)
                or description != _DESCRIPTION):
            return False
        packet = _VoiceControlAck(json.dumps({
            "version": 1, "type": "pc.action.preview",
            "request_id": request_id,
            "payload": {"action": "focus_notepad", "description": _DESCRIPTION,
                        "token": token},
        }, ensure_ascii=False, separators=(",", ":")))
        return self._messages.put_latest(packet) is True

    def publish_pc_action_result(self, request_id: str, ok: bool, reason: str) -> bool:
        from satou.desktop_bridge.pc_action_wire_h36c3b import _ID
        allowed = {
            "preview_failed", "pc_session_unavailable", "session_changed",
            "notepad_missing", "ambiguous_notepad", "unsupported_platform",
            "not_installed", "desktop_input_busy", "preflight_failed",
            "approved", "denied", "request_already_used", "not_pending",
            "not_approved", "session_revoked", "session_revoked_during_action",
            "operation_failed", "stale_target", "verification_failed",
            "delivery_unknown", "command_failed", "timeout",
            "unsupported_protocol", "focus_verified", "busy", "cancelled",
        }
        if (self._closed or self._process.poll() is not None
                or type(request_id) is not str or not _ID.fullmatch(request_id)
                or type(ok) is not bool or type(reason) is not str
                or reason not in allowed):
            return False
        packet = _VoiceControlAck(json.dumps({
            "version": 1, "type": "pc.action.result",
            "request_id": request_id,
            "payload": {"ok": ok, "reason": reason},
        }, separators=(",", ":")))
        return self._messages.put_latest(packet) is True

    def publish_command_approval_prompt(self, prompt) -> bool:
        """Publish one bounded CTR-02C3 prompt to the managed local WinForms child."""
        from satou.desktop_bridge.capri_command_approval_wire_ctr02 import (
            ApprovalPrompt, build_prompt_packet,
        )
        if (self._closed or self._process.poll() is not None
                or self._command_approval_nonce is None
                or type(prompt) is not ApprovalPrompt):
            return False
        packet = build_prompt_packet(prompt)
        if packet is None:
            return False
        return self._messages.put_latest(_CommandApprovalPrompt(packet)) is True

    def publish_command_approval_result(self, approval_id: str, status: str) -> bool:
        """Acknowledge a decision without exposing the ledger handle to the UI."""
        from satou.desktop_bridge.capri_command_approval_wire_ctr02 import _APPROVAL_ID
        allowed = {"recorded", "denied", "expired", "unavailable", "cancelled"}
        if (self._closed or self._process.poll() is not None
                or type(approval_id) is not str or not _APPROVAL_ID.fullmatch(approval_id)
                or type(status) is not str or status not in allowed):
            return False
        packet = json.dumps({
            "version": 1, "type": "capri.command.approval.result",
            "request_id": approval_id, "payload": {"status": status},
        }, separators=(",", ":"))
        return self._messages.put_latest(_CommandApprovalPrompt(packet)) is True

    def publish_headpat_voice_state(self, request_id: str, state: str) -> None:
        from satou.voice.aie_headpat_audio import valid_id
        if (not valid_id(request_id) or state not in ("started", "speaking", "done", "cancelled")
                or self._closed or self._process.poll() is not None):
            return
        self._enqueue(_VoiceControlAck(json.dumps({
            "version": 1, "type": "avatar.headpat.voice.state",
            "request_id": request_id, "payload": {"state": state},
        }, separators=(",", ":"))))

    def publish_capri_screen_result(self, request_id, result):
        from satou.desktop_bridge.capri_screen_cui import valid_id, validate_result
        clean = validate_result(result)
        if (not valid_id(request_id) or clean is None or self._closed
                or self._process.poll() is not None):
            return
        self._enqueue(_VoiceControlAck(json.dumps({
            "version": 1, "type": "capri.screen.result", "request_id": request_id,
            "payload": clean,
        }, separators=(",", ":"))))

    def publish_gesture_dictation_state(self, session_id, request_id, state):
        """Owner status only; never publish the dictated transcript."""
        import re
        if (type(session_id) is not str or re.fullmatch(r"[a-f0-9]{32}", session_id) is None
                or type(request_id) is not str or re.fullmatch(r"gmic-[a-f0-9]{32}", request_id) is None
                or state not in ("recording", "transcribing", "submitted", "target_blocked",
                                 "invalid_text", "cancelled", "blocked", "unverified", "recorder_blocked")
                or self._closed or self._process.poll() is not None):
            return
        self._enqueue(_VoiceControlAck(json.dumps({
            "version": 1, "type": "gesture.dictation.state", "request_id": request_id,
            "payload": {"session_id": session_id, "state": state},
        }, separators=(",", ":"))))

    def publish_gesture_mic_state(self, state: str) -> None:
        """Display-only owned mic status; no frame, audio or transcript."""
        if state not in ("started", "ended", "cancelled", "failed"):
            return
        if self._closed or self._process.poll() is not None:
            return
        self._enqueue(_VoiceControlAck(json.dumps({
            "version": 1, "type": "gesture.mic.state",
            "request_id": "gesture-mic-state",
            "payload": {"state": state},
        }, separators=(",", ":"))))

    def publish_groq_control_result(self, request_id: str, *, active: bool,
                                    reason: str) -> bool:
        """Non-evictable consent receipt; no tokens, user text or model data."""
        reasons = {"enabled", "disabled", "already_off", "busy",
                   "not_allowed", "not_configured", "unavailable",
                   "status", "error"}
        if (self._closed or self._process.poll() is not None
                or type(request_id) is not str or _GROQ_ID.fullmatch(request_id) is None
                or type(active) is not bool or reason not in reasons):
            return False
        packet = _GroqControlAck(json.dumps({
            "version": 1, "type": "groq.control.result",
            "request_id": request_id,
            "payload": {"active": active, "reason": reason},
        }, separators=(",", ":")))
        return (self._messages.put_latest(packet) is True
                if isinstance(self._messages, _VisualQueue) else False)

    def publish_chat_backend(self, request_id: str, backend: str) -> None:
        """Fixed display-only label, not user/model-generated metadata."""
        # Fixed avatar dialogue, recall, and guided replay are all local
        # results. Only an actual Qwen route gets the Qwen indicator.
        label = ("groq" if backend == "groq" else "qwen"
                 if backend.startswith("qwen-") else "local")
        if (type(request_id) is not str or _REQUEST_ID.fullmatch(request_id) is None
                or self._closed or self._process.poll() is not None):
            return
        self._enqueue(json.dumps({
            "version": 1, "type": "chat.backend", "request_id": request_id,
            "payload": {"provider": label},
        }, separators=(",", ":")))

    def publish_voice_ready(self) -> None:
        """The GUI mic is disabled until the F9 keyboard listener is active."""
        self._enqueue(_VoiceControlAck(json.dumps({
            "version": 1, "type": "voice.ready",
            "request_id": "voice-ready", "payload": {"ready": True},
        }, separators=(",", ":"))))

    def publish_voice_control_result(self, request_id: str, ok: bool,
                                     phase: str, reason: str) -> None:
        """Bounded, text-free acknowledgment for the single local recorder."""
        if (self._closed or self._process.poll() is not None or
                type(request_id) is not str or _MIC_ID.fullmatch(request_id) is None or
                type(ok) is not bool or phase not in ALLOWED_PHASES or
                reason not in {"started", "stopped", "busy", "unavailable", "error"}):
            return
        self._enqueue(_VoiceControlAck(json.dumps({
            "version": 1, "type": "voice.control.result",
            "request_id": request_id,
            "payload": {"ok": ok, "phase": phase, "reason": reason},
        }, separators=(",", ":"))))

    def publish_tool_preview(self, request_id: str, token: str, tool: str, arguments: dict) -> None:
        if not _REQUEST_ID.fullmatch(request_id):
            return
        self._enqueue(json.dumps({
            "version": 1, "type": "tools.preview", "request_id": request_id,
            "payload": {"token": token, "text": f"{tool}\n{json.dumps(arguments, ensure_ascii=False)}"},
        }, ensure_ascii=False))

    def publish_result(self, request_id: str, answer: str, *, error: bool = False,
                       guided_replay: bool = False) -> None:
        """Bounded display text; a fixed replay flag prevents subtitle overwrite.

        guided_replay is only set by the trusted owner for a user-selected
        cached full answer. Never inferred from arbitrary model response text.
        """
        if self._closed or self._process.poll() is not None:
            return
        if type(request_id) is not str or not _REQUEST_ID.fullmatch(request_id):
            return
        if type(answer) is not str:
            return
        kind = "chat.error" if error else "chat.result"
        payload = {"text": answer[:MAX_GUI_RESULT_CHARS]}
        if guided_replay is True and not error:
            payload["guided_replay"] = True
        line = json.dumps({
            "version": 1, "type": kind, "request_id": request_id,
            "payload": payload,
        }, ensure_ascii=False, separators=(",", ":"))
        self._enqueue(line)

    def publish_voice_confirmation(self, request_id: str, transcript: str,
                                   dialogue: str = "", *, open_editor: bool = False) -> None:
        """Show a pending confirmation or open its existing correction editor."""
        if (type(request_id) is not str or
                _CONFIRM_ID.fullmatch(request_id) is None or
                type(transcript) is not str or len(transcript) > 500 or
                type(dialogue) is not str or len(dialogue) > 1200):
            # Never present a truncated transcript alongside a 'Benar'
            # button that would unknowingly approve unseen trailing text.
            # The owner still has the complete terminal F7/F8/F9 flow.
            return
        self._enqueue(_VoiceConfirmationPrompt(json.dumps({
            "version": 1, "type": "voice.confirm.prompt",
            "request_id": request_id,
            "payload": {"text": transcript, "message": dialogue,
                        **({"open_editor": True} if open_editor else {})},
        }, ensure_ascii=False, separators=(",", ":"))))

    def publish_guided_options(self, request_id: str, stage: str) -> None:
        """One-way fixed-choice UI hint; never a cloud grant or tool action."""
        if (type(request_id) is not str or
                _REQUEST_ID.fullmatch(request_id) is None or
                type(stage) is not str or
                stage not in {"choose", "full_offer", "off"}):
            return
        packet = _GuidedChoiceOptions(json.dumps({
            "version": 1, "type": "voice.guided.options",
            "request_id": request_id,
            "payload": {"stage": stage},
        }, ensure_ascii=False, separators=(",", ":")))
        self._enqueue(packet)

    def publish_planner_review(self, request_id: str, state: str, *,
                               intent: str = "", token: str = "",
                               canonical: str = "") -> bool:
        """Display source-controlled canonical text for separate GUI cloud consent."""
        from satou.desktop_bridge.planner_gui_h36c6c import safe_review_packet
        packet = safe_review_packet(
            request_id, state, intent=intent, token=token,
            canonical=canonical)
        if packet is None or self._closed or self._process.poll() is not None:
            return False
        self._enqueue(_PlannerUiAck(json.dumps(packet, separators=(",", ":"))))
        return True

    def publish_planner_proposal(self, request_id: str, state: str,
                                 tool_id: str = "") -> bool:
        """ONLY a model suggestion. Never executes or approves a local tool."""
        from satou.desktop_bridge.planner_gui_h36c6c import safe_proposal_packet
        packet = safe_proposal_packet(request_id, state, tool_id)
        if packet is None or self._closed or self._process.poll() is not None:
            return False
        self._enqueue(_PlannerUiAck(json.dumps(packet, separators=(",", ":"))))
        return True

    def publish_planner_auto_result(self, request_id: str, tool_id: str,
                                    result: dict) -> bool:
        """Owner-only preapproved low-risk local read; no model data/output."""
        from satou.tools.capri_cloud_tool_consent_h36c6d import (
            safe_auto_result_packet,
        )
        packet = safe_auto_result_packet(request_id, tool_id, result)
        if packet is None or self._closed or self._process.poll() is not None:
            return False
        self._enqueue(_PlannerUiAck(json.dumps(
            packet, separators=(",", ":"), ensure_ascii=True)))
        return True

    def publish_capri_voice_tool(self, request_id: str, stage: str,
                                tool_id: str = "") -> bool:
        """Fixed local choice sent only by the owner loop after F8 review.

        No desktop UI text, window identity, model content or approval token.
        The WinForms client must independently validate the item against the
        locally supplied tool catalog and re-use its explicit permission UI.
        """
        from satou.voice.capri_tool_voice_h36c5 import SELECTABLE_TOOLS
        if (self._closed or self._process.poll() is not None or
                type(request_id) is not str or
                re.fullmatch(r"vtool-[a-f0-9]{32}", request_id) is None or
                stage not in {"choose", "selected", "off", "expired",
                              "unknown", "blocked"} or
                type(tool_id) is not str or
                (stage == "selected" and tool_id not in SELECTABLE_TOOLS) or
                (stage != "selected" and tool_id != "")):
            return False
        self._enqueue(_VoiceToolChoice(json.dumps({
            "version": 1, "type": "voice.tool.choice",
            "request_id": request_id,
            "payload": {"stage": stage, "tool_id": tool_id},
        }, separators=(",", ":"))))
        return True

    def publish_face_caption(self, text: str) -> None:
        """Local display-only playback text, separate from chat/history."""
        if type(text) is not str or not text or self._closed or self._process.poll() is not None:
            return
        self._enqueue(json.dumps({"version": 1, "type": "voice.face.caption",
            "request_id": "face-caption", "payload": {"text": text[:12000]}},
            ensure_ascii=False, separators=(",", ":")))

    def publish_ace_action_voice_result(self, request_id: str, outcome: str) -> None:
        from satou.voice.ace_action_audio import valid_id
        if not valid_id(request_id) or outcome not in ("completed", "cancelled", "failed", "rejected"):
            return
        self._enqueue(_VoiceToolChoice(json.dumps({
            "version": 1, "type": "avatar.action.voice.result",
            "request_id": request_id, "payload": {"outcome": outcome},
        }, separators=(",", ":"))))

    def publish_reviewed_avatar_command(self, request_id: str, action: str) -> None:
        """Fixed action enum from the reviewed VoiceEngine path, never model text."""
        from satou.voice.capri_avatar_command_ace01 import valid_action
        if (type(request_id) is not str or
                re.fullmatch(r"ace-[a-f0-9]{32}", request_id) is None or
                type(action) is not str or not valid_action(action)):
            return
        self._enqueue(_VoiceToolChoice(json.dumps({
            "version": 1, "type": "avatar.command.reviewed",
            "request_id": request_id, "payload": {"action": action},
        }, ensure_ascii=False, separators=(",", ":"))))

    def publish_voice_text(self, kind: str, request_id: str, text: str) -> None:
        """One-way subtitle display, never executable input or approval."""
        if kind not in {"voice.preview", "voice.question", "voice.partial"}:
            return
        if (type(text) is not str or type(request_id) is not str or
                not (request_id == "voice-preview" if kind == "voice.preview"
                     else _REQUEST_ID.fullmatch(request_id))):
            return
        # Full Guided replay may expose up to 12k characters in ChatPanel.
        # Keep subtitle synchronization aligned with that SAME visible text,
        # rather than freezing the partial subtitle at the former 4k cap.
        # Uncertain transcript/review streams retain their old 4k bound.
        limit = MAX_GUI_RESULT_CHARS if kind == "voice.partial" else 4000
        self._enqueue(json.dumps({"version": 1, "type": kind,
            "request_id": request_id, "payload": {"text": text[:limit]}},
            ensure_ascii=False, separators=(",", ":")))

    def _enqueue(self, line: str) -> None:
        if self._closed or self._process.poll() is not None:
            return
        if isinstance(self._messages, _VisualQueue):
            self._messages.put_latest(line)
            return
        try:
            self._messages.put_nowait(line)
        except queue.Full:
            try:
                self._messages.get_nowait()
            except queue.Empty:
                pass
            try:
                self._messages.put_nowait(line)
            except queue.Full:
                pass

    def publish(self, phase: object) -> None:
        """Discard outdated status if GUI is slow; never block the audio loop."""
        if self._closed or self._process.poll() is not None:
            return
        value = getattr(phase, "value", phase)
        if type(value) is not str or value not in ALLOWED_PHASES:
            return
        self._sequence += 1
        line = json.dumps({
            "version": 1, "type": "voice.phase",
            "request_id": "voice-" + str(self._sequence),
            "payload": {"phase": value},
        }, separators=(",", ":"))
        self._enqueue(line)

    def _write_loop(self) -> None:
        stream = self._process.stdin
        if stream is None:
            return
        while True:
            item = self._messages.get()
            if item is None:
                return
            try:
                stream.write((item + "\n").encode("utf-8"))
                stream.flush()
            except (OSError, ValueError):
                return

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        while True:
            try:
                self._messages.get_nowait()
            except queue.Empty:
                break
        try:
            self._messages.put_nowait(None)
        except queue.Full:
            pass
        self._worker.join(timeout=0.4)
        process = self._process
        if process.poll() is None and self._worker.is_alive():
            process.terminate()
        try:
            if process.stdin:
                process.stdin.close()
        except OSError:
            pass
        try:
            process.wait(timeout=0.75)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=0.75)
