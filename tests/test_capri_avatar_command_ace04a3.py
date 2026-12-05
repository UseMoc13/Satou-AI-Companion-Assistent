import json
import re
import unittest
from pathlib import Path
from satou.voice.ace_action_audio import (
    PHRASES, PC_RESULT_CUES, pc_result_voice_allowed, validate_packet, cache_path
)


class ActionVoiceTests(unittest.TestCase):
    def packet(self, cue):
        return {"version": 1, "type": "avatar.action.voice",
                "request_id": "acevoice-" + "a"*32, "payload": {"cue": cue}}

    def test_all_cues(self):
        self.assertEqual(len(PHRASES), 98)
        for cue in PHRASES:
            self.assertEqual(validate_packet(json.dumps(self.packet(cue))),
                             ("acevoice-"+"a"*32, cue))

    def test_invalid(self):
        for cue in ("say arbitrary text", "firefox.exe", "", [], None):
            self.assertIsNone(validate_packet(json.dumps(self.packet(cue))))
        packet = self.packet("close")
        packet["payload"]["text"] = "arbitrary"
        self.assertIsNone(validate_packet(json.dumps(packet)))
        self.assertIsNone(validate_packet('{"version":1,"version":1}'))

    def test_parity(self):
        source = (Path(__file__).resolve().parents[1] / "apps/satou-desktop/CapriAceActionVoicePolicy.cs").read_text(encoding="utf-8")
        bank = re.search(r"Cues=\{([^}]+)\}", source).group(1)
        self.assertEqual(set(re.findall(r'"([^"]+)"', bank)), set(PHRASES))
        pairs = dict(re.findall(r'"([^"]+)"=>"([^"]+)"', source))
        self.assertEqual({key: pairs[key] for key in PHRASES}, PHRASES)

    def test_pc_result_voice_is_scoped_to_settled_pc_session(self):
        self.assertEqual(len(PC_RESULT_CUES), 5)
        for cue in PC_RESULT_CUES:
            self.assertTrue(pc_result_voice_allowed(
                cue, session_state="read_only", lease_valid=True, action_idle=True))
            self.assertFalse(pc_result_voice_allowed(
                cue, session_state="read_only", lease_valid=False, action_idle=True))
            self.assertFalse(pc_result_voice_allowed(
                cue, session_state="read_only", lease_valid=True, action_idle=False))
        self.assertTrue(pc_result_voice_allowed(
            "pc-action-cancelled", session_state="paused",
            lease_valid=False, action_idle=True))
        self.assertFalse(pc_result_voice_allowed(
            "pc-focus-success", session_state="paused",
            lease_valid=False, action_idle=True))
        self.assertFalse(pc_result_voice_allowed(
            "pc-focus-success", session_state="off",
            lease_valid=False, action_idle=True))
        self.assertFalse(pc_result_voice_allowed(
            "window-focus", session_state="read_only",
            lease_valid=True, action_idle=True))
        self.assertFalse(pc_result_voice_allowed(
            [], session_state="read_only", lease_valid=True, action_idle=True))

    def test_no_arbitrary_cache(self):
        self.assertIsNone(cache_path("user transcript", object()))
        self.assertIsNone(cache_path(None, object()))


if __name__ == "__main__":
    unittest.main()
