import json
import unittest
from pathlib import Path
from satou.voice.ace_action_audio import PHRASES, validate_packet

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "apps/satou-desktop"


def source(name):
    return (DESKTOP / name).read_text(encoding="utf-8")


class Ctr02RegressionTests(unittest.TestCase):
    def test_cached_bulk_result_cues(self):
        bank = json.loads((ROOT / "config/capri-dialogue.defaults.json").read_text(encoding="utf-8"))
        for cue in ("bulk-complete", "bulk-partial"):
            packet = {"version": 1, "type": "avatar.action.voice",
                      "request_id": "acevoice-" + "a" * 32, "payload": {"cue": cue}}
            self.assertEqual(validate_packet(json.dumps(packet)), (packet["request_id"], cue))
            self.assertIn(PHRASES[cue], (DESKTOP / "CapriAceActionVoicePolicy.cs").read_text(encoding="utf-8"))
            self.assertEqual(bank["phrases"]["ace." + cue], PHRASES[cue])

    def test_persistent_mode_and_exact_target_dispatch(self):
        text = source("AvatarForm.CapriAceBulkWindow.cs")
        self.assertIn("capri-bulk-mode-v1.txt", text)
        self.assertIn("CapriHeadPatPreferences.SaveText(path,mode)", text)
        self.assertIn("acePossessionPending=current", text)
        self.assertIn("CapriAcePossessionPolicy.Same(target,attached)", text)
        self.assertIn("if(!PrepareAceBulkPossession(run,target,now))return;", text)
        self.assertIn("run.SelectionDeadline=now+30000", text)
        self.assertIn("RequestAceBulkWindowAction(target,run.Action)", text)
        self.assertIn("ace-bulk-mode-status", source("SettingsForm.CapriAvatarCommand.cs"))

    def test_result_voice_waits_and_handles_ack(self):
        text = source("AvatarForm.CapriAceBulkWindow.cs")
        self.assertIn('outcome=="rejected" && pending.Attempts<2', text)
        self.assertIn('voicePhase!="idle"', text)
        self.assertIn("SpeakAceAction(pending.Cue,id)", text)
        self.assertIn("ReceiveAceBulkVoiceOutcome(id,outcome)", source("AvatarForm.cs"))

    def test_head_pat_owns_passive_bubble(self):
        text = source("AvatarForm.cs")
        self.assertIn("bool cooldownTap=", text)
        self.assertIn("deferHeadPat && !cooldownTap", text)
        self.assertIn("if(patHintUntil>Environment.TickCount64){capriAnswerBox?.Hide();return;}", text)

    def test_global_settings_indexes_labels_and_scrolls(self):
        text = source("SettingsForm.cs")
        self.assertIn("IndexSettings(page,index,label,group)", text)
        self.assertIn("AccessibleName=label, AccessibleDescription=detail", text)
        self.assertIn("SelectPage(match.Page)", text)
        self.assertIn("scroll.ScrollControlIntoView(match.Target)", text)
        self.assertNotIn("match.Target.PerformClick()", text)


if __name__ == "__main__":
    unittest.main()
