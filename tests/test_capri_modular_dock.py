import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/"apps/satou-desktop"
def read(name):return (ROOT/name).read_text(encoding="utf-8-sig")
class ModularDockTests(unittest.TestCase):
    def test_modular_layout_and_legacy(self):
        s=read("DockLayout.cs")
        self.assertIn("bool modular=false",s)
        self.assertIn("Scale(chat),Scale(mic),Scale(tools),Scale(music)",s)
        self.assertEqual(s.count("if(modular)chat=Next"),2)
    def test_music_above_not_resize(self):
        s=read("CapriDockPanelPlacement.cs")
        self.assertIn("dock.Top-wanted.Height-6",s)
        self.assertIn("dock.Top-work.Top<wanted.Height+6",s)
        self.assertNotIn("dock.Bounds=",s)
    def test_media_is_session_targeted(self):
        s=read("CapriMusicPanel.cs")
        for x in ("Manager.RequestAsync()","GetSessions()","TryTogglePlayPauseAsync()","TrySkipNextAsync()","TrySkipPreviousAsync()"):
            self.assertIn(x,s)
        self.assertNotIn("SendKeys",s)
        self.assertNotIn("HttpClient",s)
        self.assertNotIn("Activate()",s.replace("// passive: no Activate()",""))
    def test_manual_collapse_does_not_pause(self):
        s=read("CapriMusicPanel.cs")
        body=s.split("private void Collapse()",1)[1].split("internal void HideTemporarily",1)[0]
        self.assertIn("suppressed=source",body)
        self.assertNotIn("Try",body)
        self.assertIn("suppressed!=source",s)
    def test_tools_preserve_permissions(self):
        s=read("AvatarForm.CapriDockModules.cs")
        self.assertIn("CapriGestureStartFlow.PromptAndStart",s)
        self.assertIn("StartPcSession(true)",s)
        self.assertIn("RunCapriScreenIntent(intent,dock,false)",s)
        self.assertNotIn("WriteGuiPacket",s)
    def test_settings_and_lifecycle(self):
        s=read("AvatarForm.cs")
        self.assertIn("StartDockModules();",s)
        self.assertIn("DisposeDockModules();",s)
        p=read("DockPreferences.cs")
        for key in ("Modular","MusicEnabled","MusicAutoExpand","MusicSpotify","MusicBrowser","MusicCollapsePaused","MusicShowTitle"):
            self.assertIn("bool "+key,p)
            self.assertIn(key,read("SettingsForm.cs"))
    def test_output_path_compatibility(self):
        s=read("Satou.Desktop.csproj")
        self.assertIn("net10.0-windows10.0.19041.0",s)
        self.assertIn("AppendTargetFrameworkToOutputPath>false",s)
        self.assertIn("net10.0-windows",s)

    def test_five_buttons_inline_and_mini(self):
        s=read("CompanionDock.cs")
        self.assertIn("BindDockInput",s)
        self.assertIn("submitDockInput(text)",s)
        self.assertNotIn('micButton=new',s)
        self.assertNotIn('musicButton=new',s)
        self.assertIn("ShowMini",read("CapriMusicPanel.cs"))
        self.assertIn("CapriDockToolTile",read("AvatarForm.CapriDockModules.cs"))
    def test_low_opacity(self):
        self.assertIn("OpacityPercent is >= 5 and <= 100",read("DockPreferences.cs"))
