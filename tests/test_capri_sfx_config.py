import json
import re
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

class SfxConfigTests(unittest.TestCase):
    def setUp(self):
        self.p=json.loads((ROOT/"config/capri-sfx.defaults.json").read_text(encoding="utf-8"))
        self.source=(ROOT/"apps/satou-desktop/CapriSfxPreferences.cs").read_text(encoding="utf-8")
    def test_complete_catalog(self):
        catalog=dict(re.findall(r'\["([a-z0-9-]+)"\]="([^"]+)",',self.source))
        self.assertEqual(set(catalog),set(self.p["events"]))
        self.assertEqual(set(catalog.values()),set(self.p["groups"]))
    def test_defaults_safe(self):
        self.assertFalse(self.p["enabled"])
        self.assertFalse(self.p["groups"]["Floating Face"])
        for key,e in self.p["events"].items():
            if key.startswith("face-"):self.assertFalse(e["enabled"])
            self.assertNotIn(e["sound"],("chip_in","chip_out"))
            self.assertTrue(0<=e["volume"]<=100)
            self.assertTrue(250<=e["cooldown"]<=30000)
    def test_no_mixer_or_voice_cancel(self):
        for name in ("CapriSfxPlayer.cs","AvatarForm.CapriSfx.cs"):
            s=(ROOT/"apps/satou-desktop"/name).read_text(encoding="utf-8")
            self.assertNotIn("CancelLivingVoice(",s)
            self.assertNotIn("WriteGuiPacket(",s)
        self.assertIn("capriSfx.Tick", (ROOT/"apps/satou-desktop/AvatarForm.CapriSfx.cs").read_text())

    def test_teleport_hooks_and_diagnostics(self):
        avatar=(ROOT/"apps/satou-desktop/AvatarForm.cs").read_text(encoding="utf-8")
        self.assertEqual(avatar.count('PlayCapriSfx("teleport-vanish")'),1)
        self.assertEqual(avatar.count('PlayCapriSfx("teleport-appear")'),1)
        self.assertIn('CancelSceneTeleport();\n                PlayCapriSfx("teleport-appear");',avatar)
        player=(ROOT/"apps/satou-desktop/CapriSfxPlayer.cs").read_text(encoding="utf-8")
        for code in ("MASTER_OFF","CATEGORY_OFF","EVENT_OFF","MISSING_WAV","COOLDOWN"):
            self.assertIn(code,player)

    def test_mode_possession_and_seat_hooks(self):
        face=(ROOT/"apps/satou-desktop/AvatarForm.CapriLiveFace.cs").read_text(encoding="utf-8")
        for cue in ("mode-vanish","mode-appear","possession-vanish","possession-appear"):
            self.assertIn('PlayCapriSfx("'+cue+'")',face)
        self.assertIn('if(renderAlpha>0 && liveFace.Visible)',face)
        self.assertIn('sfxPossessionRevealUntil=-1;',face)
        avatar=(ROOT/"apps/satou-desktop/AvatarForm.cs").read_text(encoding="utf-8")
        self.assertIn('priorPose!=pose && sceneSeated',avatar)
    def test_preview_replaces_only_preview(self):
        player=(ROOT/"apps/satou-desktop/CapriSfxPlayer.cs").read_text(encoding="utf-8")
        self.assertIn('if(Active&&preview&&activeEvent=="preview")Stop();',player)
        self.assertIn('until=Environment.TickCount64+',player)
        self.assertIn('if(Active)return "BUSY";',player)

    def test_dock_recall_uses_existing_transform_events(self):
        avatar=(ROOT/"apps/satou-desktop/AvatarForm.cs").read_text(encoding="utf-8")
        self.assertEqual(avatar.count('PlayCapriSfx("avatar-appear")'),2)
        self.assertEqual(avatar.count('PlayCapriSfx("avatar-vanish")'),3)
        self.assertIn('if(stage is DockTransitSequence.Stage.RecallIn or DockTransitSequence.Stage.SummonIn)',avatar)
        self.assertIn('finally { sfxPreparingDockLanding=false; }',avatar)
        self.assertIn('if(!sfxPreparingDockLanding && priorPose!=pose',avatar)
        player=(ROOT/"apps/satou-desktop/CapriSfxPlayer.cs").read_text(encoding="utf-8")
        self.assertIn('id is ("avatar-appear" or "teleport-appear"',player)
