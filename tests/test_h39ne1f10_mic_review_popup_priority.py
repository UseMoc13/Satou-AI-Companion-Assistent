"""H39-NE1F10: Mic-confirmation priority over Guided/Suggestion popup.

Synthetic policy/source contract tests; native Windows display acceptance is
separate. No cloud, microphone or privileged tool execution in CI.
"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
import unittest

from satou.voice.capri_guided_speech_h39ne1f7 import (
    FOLLOW_UP, resolve_guided_speech, start_guided_speech,
)

ROOT = Path(__file__).resolve().parents[1]
POPUP = ROOT / "apps/satou-desktop/CapriGuidedChoicesPopup.cs"
AVATAR = ROOT / "apps/satou-desktop/AvatarForm.cs"
MIC = ROOT / "apps/satou-desktop/CapriVoiceConfirmationPopup.cs"

ANSWER = (
    "Optimasi PostgreSQL membutuhkan bukti query plan sebelum membuat indeks.\n"
    "Periksa hasil EXPLAIN (ANALYZE, BUFFERS) terhadap query bermasalah.\n"
) * 5


def config():
    return SimpleNamespace(
        character_id="capri", capri_chat_speech_mode="guided",
    )


class MicReviewPriorityTests(unittest.TestCase):
    def test_python_guided_turn_remains_usable_after_visual_hide(self):
        # UI suspension is deliberately NOT an owner event or an instruction
        # to clear the deterministic Guided choice in Python RAM.
        _, session = start_guided_speech(config(), ANSWER, now=100)
        self.assertIsNotNone(session)
        selected = resolve_guided_speech(config(), session, "cuplikan", now=101)
        self.assertEqual(selected.choice, "preview")
        self.assertIn(FOLLOW_UP, selected.spoken)
        self.assertEqual(
            resolve_guided_speech(
                config(), selected.next_session, "iya", now=102,
            ).spoken, ANSWER,
        )
        self.assertIsNone(
            resolve_guided_speech(config(), session, "cuplikan", now=341),
        )

    def test_popup_does_not_show_while_mic_review_has_priority(self):
        s = POPUP.read_text(encoding="utf-8")
        self.assertIn("private bool suspendedForMicReview;", s)
        self.assertIn("internal void SuspendForMicReview(bool suspend)", s)
        self.assertIn("suspendedForMicReview = suspend;", s)
        self.assertIn("if (Visible) Hide();", s)
        self.assertIn("if (!suspendedForMicReview && !Visible) Show();", s)
        self.assertEqual(s.count("if (!suspendedForMicReview && !Visible) Show();"), 2)
        self.assertIn("if (!suspendedForMicReview) BringToFront();", s)
        self.assertIn("if (!IsDisposed && PendingId.Length > 0 && !Visible)", s)
        self.assertIn("if (!ready || suspendedForMicReview || PendingId.Length == 0", s)
        self.assertIn("buttons[i].Enabled = ready && !suspendedForMicReview", s)
        self.assertIn("expiry.Stop();", s)
        self.assertIn('closeButton.Click += (_, _) => Dismiss()', s)
        self.assertIn('PendingId = "";', s)
        # Critical: suspend itself never resets TTL/session ID or submits
        # chat, a tool permission, microphone approval or cloud consent.
        part = s.split("internal void SuspendForMicReview(bool suspend)", 1)[1]
        part = part.split("internal void SetReady(bool value)", 1)[0]
        for forbidden in (
            "PendingId = \"\"", "expiry.Stop()", "submitChoice(",
            "submitSuggestion(", "voice.confirm.action", "groq.control",
        ):
            self.assertNotIn(forbidden, part)

    def test_mic_state_latched_across_async_phase_and_packets(self):
        s = AVATAR.read_text(encoding="utf-8")
        self.assertIn("private bool capriMicChoiceSuspended;", s)
        self.assertIn('if (value is "recording" or "confirming")', s)
        self.assertIn('else if (value == "idle")', s)
        self.assertIn("capriMicChoiceSuspended = true;", s)
        self.assertIn("capriMicChoiceSuspended = false;", s)
        self.assertIn("capriGuidedChoices?.SuspendForMicReview(true);", s)
        self.assertIn("capriGuidedChoices?.SuspendForMicReview(false);", s)
        self.assertIn("chooser.SuspendForMicReview(true);", s)
        self.assertIn("capriMicChoiceSuspended ||", s)
        self.assertIn('voicePhase is "recording" or "confirming"', s)
        self.assertIn("capriVoiceConfirmation is { Visible: true }", s)
        self.assertIn('chooser.SetReady(voicePhase == "idle")', s)
        # An owner stage (e.g. user said 'cuplikan') can update while the
        # review is showing but must not make the hidden popup visible.
        self.assertIn("chooser.Present(optionId, optionStage,", s)
        self.assertIn("chooser.SuspendForMicReview(true);", s)

    def test_transcript_review_is_above_other_overlays(self):
        s = AVATAR.read_text(encoding="utf-8")
        order = s.split("if (packId == \"capri-desktop\")", 1)[1].split(
            "catch (Exception ex)", 1)[0]
        self.assertLess(order.index("ReassertCapriOverlay(capriGuidedChoices);"),
                        order.index("ReassertCapriOverlay(capriVoiceConfirmation);"))
        self.assertLess(order.index("ReassertCapriOverlay(capriHoverBar);"),
                        order.index("ReassertCapriOverlay(capriVoiceConfirmation);"))
        confirm = s.split('if (packetType == "voice.confirm.prompt")', 1)[1]
        confirm = confirm.split('if (packetType == "voice.ready")', 1)[0]
        self.assertLess(confirm.index("capriGuidedChoices?.SuspendForMicReview(true)"),
                        confirm.index("capriVoiceConfirmation.Present("))
        # The original Mic transcript review actions are NOT repurposed.
        mic = MIC.read_text(encoding="utf-8")
        for text in ('Make("Bicara Lagi"', 'Make("Ketik Ulang"',
                     'Make("Benar"', 'Make("Batal"'):
            self.assertIn(text, mic)

    def test_existing_choice_settings_privacy_and_exact_voice_choice(self):
        s = AVATAR.read_text(encoding="utf-8")
        self.assertIn("capriSuggestionButtonsEnabled", s)
        self.assertIn("capriMicChoiceSuspended ||", s)
        guided = (ROOT / "satou/voice/capri_guided_speech_h39ne1f7.py").read_text(
            encoding="utf-8",
        )
        self.assertIn('"cuplikan"', guided)
        self.assertIn('"iya"', guided)
        self.assertIn('"tidak"', guided)
        gateway = (ROOT / "satou/core/groq_chat_gateway_h39.py").read_text(
            encoding="utf-8",
        )
        self.assertIn("if not cloud_text_allowed(text):", gateway)
        self.assertIn('"qwen-local-privacy"', gateway)


if __name__ == "__main__":
    unittest.main()
