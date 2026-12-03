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
