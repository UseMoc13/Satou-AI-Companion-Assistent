"""C16-1 read-only Capri desktop/voice integration inventory and regressions.

This module does NOT route messages, instantiate providers, read .env, access
the microphone or change desktop UI. It inspects known repository *source*
markers only and prints missing gate names, never source lines or user data.
All contract paths are relative to the repository root. Source markers are
review aids, not runtime security enforcement.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath


@dataclass(frozen=True)
class SourceGate:
    key: str
    path: str
    markers: tuple[str, ...]

    def __post_init__(self):
        if not self.key or not self.path or not self.markers:
            raise ValueError("Incomplete source gate")


# These anchors are grounded in the C6.13 -> S16 A9 source snapshot.
# A missing anchor means inspect it before merging; it is NOT proof of an exploit.
GATES: tuple[SourceGate, ...] = (
    SourceGate("chat-ui-owner", "apps/satou-desktop/ChatPanel.cs", (
        "CapriAnswerChanged", "private List<ChatTurn> turns",
        "internal bool TrySubmitQuick", "private void SendCurrent",
    )),
    SourceGate("capri-bubble-review", "apps/satou-desktop/AvatarForm.cs", (
        "private void ShowCapriReviewBubble", "capriAnswerBox.ApplyVoiceReview",
        "private void EndCapriReviewBubble", "private void OnCapriAnswerChanged",
        "guiMicBubblePending", "guiMicQuestionAccepted",
    )),
    SourceGate("capri-all-chat", "apps/satou-desktop/AvatarForm.cs", (
        "private void OpenAllChatPanel", "chatPanel.ShowAllNear",
        "chatPanel.CapriAnswerChanged += OnCapriAnswerChanged",
    )),
    SourceGate("gui-chat-submit", "apps/satou-desktop/AvatarForm.cs", (
        "private bool SendTypedChat", '"chat.submit"',
        "WriteGuiPacket", "chatPanel.TrySubmitQuick",
    )),
    SourceGate("capri-mic-control", "apps/satou-desktop/AvatarForm.cs", (
        "private void ToggleCapriMicrophone", '"voice.control"',
        "CapriMicControlPolicy.CanRequest",
    )),
    SourceGate("voice-review-actions", "apps/satou-desktop/AvatarForm.cs", (
        '"voice.confirm.action"', "OpenCapriVoiceCorrection",
        "ShowCapriReviewBubble", "Confirm",
    )),
    SourceGate("bridge-read-validation", "satou/desktop_bridge/voice_feed.py", (
        "def validate_gui_chat", "def validate_gui_voice_control",
        "def validate_gui_voice_confirmation",
        "def _read_gui_loop", "validate_gui_chat(line)",
        "def publish_result", '"chat.result"', '"chat.error"',
        "def publish_voice_text", '"voice.question"', '"voice.partial"',
    )),
    SourceGate("voice-processing-owner", "satou/voice/engine.py", (
        'if action in ("gui_chat", "gui_research")',
        "validate_gui_chat", "self._process_gui_chat",
        "self.assistant.reply_stream", "feed.publish_result",
    )),
    SourceGate("mic-authority", "satou/voice/engine.py", (
        'if action == "gui_voice_control"',
        "self._handle(\"f9\")", "self._pending_transcript",
        'if action == "gui_voice_confirmation"', "self._handle(\"f8\")",
    )),
    SourceGate("voice-answer-owner", "satou/voice/engine.py", (
        'self._visual("publish_voice_text", "voice.question"',
        "self.assistant.reply_stream", "self.assistant.reply(transcript)",
    )),
    SourceGate("provider-privacy-gate", "satou/core/provider_privacy_contract_s16.py", (
        "class Source", "TYPED_DESKTOP", "MICROPHONE",
        "def decide", "PUBLIC_SYNTHETIC", "synthetic_preview_messages",
    )),
    SourceGate("no-live-cloud-fallback", "satou/core/provider_runtime_adapter_s16.py", (
        "def simulate_turn", "synthetic_preview_messages",
        "LOCAL_MODEL", "runtime_status_lines",
    )),
    SourceGate("confirmation-audio", "satou/voice/confirmation_cache.py", (
        "def ",  # Module exists and retains the reviewed cache boundary.
    )),
    SourceGate("tts-cache", "satou/voice/audio_cache_store.py", (
        "def ",  # Module exists; contents need full runtime regression.
    )),
    SourceGate("capri-window-stack", "apps/satou-desktop/AvatarForm.cs", (
        "EnsureTopmost", "FollowCapriAnswerBubble",
    )),
    SourceGate("desktop-smoke", "apps/satou-desktop-smoke/Program.cs", (
        "CapriVoiceConfirmationPlacement", "CapriChatPlacement",
    )),
)


@dataclass(frozen=True)
class GateResult:
    name: str
    passed: bool
    missing_markers: int = 0


def audit_source(root: Path, gates: tuple[SourceGate, ...] = GATES
                 ) -> tuple[GateResult, ...]:
    """Check source invariants with bounded read-only access, no content echo."""
    if not isinstance(root, Path):
        raise TypeError("Path required")
    results = []
    for gate in gates:
        # Reject *both* POSIX and Windows absolute / rooted / drive paths on
        # every host. Windows Path('/tmp/x.py').is_absolute() is False.
        posix = PurePosixPath(gate.path)
        windows = PureWindowsPath(gate.path)
        rel = Path(gate.path)
        if (posix.is_absolute() or windows.root or windows.drive
                or ".." in posix.parts or ".." in windows.parts
                or rel.suffix not in {".py", ".cs"}):
            raise ValueError("Untrusted audit path")
        target = root / rel
        try:
            # Refuse symlinked parent directories as well as final symlinks.
            if not target.resolve().is_relative_to(root.resolve()):
                raise OSError("source escaped audit root")
            if target.is_symlink() or not target.is_file():
                raise OSError("missing or symlink source")
            if target.stat().st_size > 1_000_000:
                raise OSError("unbounded source")
            content = target.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            results.append(GateResult(gate.key, False, len(gate.markers)))
            continue
        missing = sum(marker not in content for marker in gate.markers)
        results.append(GateResult(gate.key, missing == 0, missing))
    return tuple(results)


def audit_lines(results: tuple[GateResult, ...]) -> tuple[str, ...]:
    if not isinstance(results, tuple) or not all(
        isinstance(result, GateResult) for result in results
    ):
        raise TypeError("GateResult tuple required")
    failed = [r.name for r in results if not r.passed]
    return (
        "[C16-1] Audit source Capri: baca-saja; tidak mengaktifkan model, Mic atau tools.",
        f"[C16-1] Source gate: {len(results) - len(failed)}/{len(results)} ditemukan.",
        "[C16-1] Perlu review: " + (", ".join(failed) if failed else "tidak ada."),
        "[C16-1] Ini bukan pengujian GUI/voice live dan bukan persetujuan Groq.",
    )


def current_audit_lines() -> tuple[str, ...]:
    return audit_lines(audit_source(Path(__file__).resolve().parents[2]))
