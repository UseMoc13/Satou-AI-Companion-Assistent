import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "apps/satou-desktop"


class CapriAutomaticModeTransitionTests(unittest.TestCase):
    def source(self, name):
        return (DESKTOP / name).read_text(encoding="utf-8")

    def test_body_actions_are_queued_from_face_instead_of_rejected(self):
        text = self.source("AvatarForm.CapriAvatarCommand.cs")
        self.assertIn("private string? TryQueueBodyModeAction(string action,string source)", text)
        self.assertIn("if(AceMode()!=CapriAvatarCommandMode.Face || !RequiresBodyMode(action))return null;", text)
        self.assertIn("RequestBodyMode();", text)
        self.assertIn("if(!exclusiveFace || !modeReturning)", text)
        self.assertIn('"QUEUED · MODE_TRANSITION', text)

    def test_dispatch_waits_for_verified_body_mode(self):
        text = self.source("AvatarForm.CapriAvatarCommand.cs")
        tick = text.split("private void TickAceModeAction()", 1)[1].split("private string BeginAceLocalAction", 1)[0]
        self.assertIn("AceMode()==CapriAvatarCommandMode.Face", tick)
        self.assertIn("if(!modeReturning)cancel=\"TRANSITION_ABORTED\"", tick)
        self.assertIn("AceMode()!=CapriAvatarCommandMode.Body || exclusiveFace", tick)
        self.assertIn("string result=RunAceLocalAction(pending.Action,pending.Source);", tick)
        self.assertIn("TRANSITION_TIMEOUT", tick)

    def test_speech_first_preflights_transition_without_switching_during_speech(self):
        text = self.source("AvatarForm.CapriAvatarCommand.cs")
        block = text.split("private string SpeechActionBlock", 1)[1].split("private bool RequiresBodyMode", 1)[0]
        self.assertIn("BodyModeTransitionBlock(action)", block)
        speech = text.split("private void TickAceSpeechAction()", 1)[1].split("private int aceResponsePreviewVariant", 1)[0]
        self.assertIn("AceMode()!=p.Mode", speech)
        self.assertIn("string actual=RunAceLocalAction(p.Action,p.Source);", speech)

    def test_face_actions_are_queued_from_body_and_wait_for_verified_face(self):
        text = self.source("AvatarForm.CapriAvatarCommand.cs")
        self.assertIn("private string? TryQueueFaceModeAction(string action,string source)", text)
        self.assertIn("CapriAvatarCommandMode.Face,", text)
        self.assertIn("ShowLiveFace(CapriFacePreferences.Load(FindProjectRoot()).Payload)", text)
        tick = text.split("private void TickAceModeAction()", 1)[1].split("private string BeginAceLocalAction", 1)[0]
        self.assertIn("pending.Target==CapriAvatarCommandMode.Body", tick)
        self.assertIn("!modeBodyCleared || !liveFace.Visible", tick)
        self.assertIn("AceMode()!=CapriAvatarCommandMode.Face", tick)
        self.assertIn("now-modeStartedAt<modeOptions.TotalMs", tick)

    def test_face_speech_first_preflights_without_switching_before_audio(self):
        text = self.source("AvatarForm.CapriAvatarCommand.cs")
        block = text.split("private string SpeechActionBlock", 1)[1].split("private bool RequiresBodyMode", 1)[0]
        self.assertIn("FaceModeTransitionBlock(action)", block)
        face_block = text.split("private string FaceModeTransitionBlock", 1)[1].split("private string? TryQueueFaceModeAction", 1)[0]
        self.assertIn("AceMode()!=CapriAvatarCommandMode.Body", face_block)
        self.assertIn("CanShowLiveFace()", face_block)
        speech = text.split("private void TickAceSpeechAction()", 1)[1].split("private int aceResponsePreviewVariant", 1)[0]
        self.assertIn("AceMode()!=p.Mode", speech)
        self.assertIn("RunAceLocalAction(p.Action,p.Source)", speech)

    def test_possessed_mode_does_not_bypass_explicit_release_flow(self):
        text = self.source("AvatarForm.CapriAvatarCommand.cs")
        face = text.split("private string? TryQueueFaceModeAction", 1)[1].split("private string? TryQueueBodyModeAction", 1)[0]
        self.assertIn("if(AceMode()!=CapriAvatarCommandMode.Body)return \"BLOCKED · MODE_NOT_BODY\";", face)
        self.assertIn("CapriAvatarCommandMode.Possessed", text)

    def test_stop_and_permission_guards_remain_independent(self):
        text = self.source("AvatarForm.CapriAvatarCommand.cs")
        self.assertIn("aceModeActionPending=null;", text)
        self.assertIn("CapriAvatarCommandPolicy.Block(command,CapriAvatarCommandMode.Body,aceEnabled,true,false)", text)
        self.assertIn('if(!aceEnabled)return "CONTROL_OFF";', text)
        self.assertIn('if(AceBusy())return "MODE_OR_ACTIVITY";', text)
        self.assertNotIn("aceWindowControlEnabled=true", text)

    def test_sequences_use_the_same_transition_path(self):
        text = self.source("AvatarForm.CapriAvatarCommand.cs")
        self.assertIn("TryQueueBodyModeAction(CapriBodySequencePolicy.Wire(steps),source)", text)
        self.assertIn("TickAceModeAction();", text)
        self.assertIn("Mode transition pending=", text)


if __name__ == "__main__":
    unittest.main()
