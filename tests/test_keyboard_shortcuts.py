import json
import tempfile
import unittest
from pathlib import Path
from satou.voice.keyboard_shortcuts import DEFAULTS,VoiceShortcuts,parse_chord,validate,load
ROOT=Path(__file__).resolve().parents[1]

class KeyboardShortcutTests(unittest.TestCase):
    def test_default_catalog_parity(self):
        self.assertEqual(json.loads((ROOT/"config/keyboard-shortcuts.defaults.json").read_text(encoding="utf-8-sig")),DEFAULTS)
        cs=(ROOT/"apps/satou-desktop/KeyboardShortcuts.cs").read_text(encoding="utf-8-sig")
        for k,v in DEFAULTS.items():self.assertIn(f'["{k}"]="{v}"',cs)
    def test_single_and_combined(self):
        self.assertEqual(parse_chord("F9"),(0,0x78))
        self.assertEqual(parse_chord("Ctrl+Alt+P"),(3,ord("P")))
        self.assertEqual(parse_chord("Shift+F10"),(4,0x79))
        self.assertIsNone(parse_chord(""))
    def test_reserved_and_invalid(self):
        for chord in ("F12","Ctrl+F12","Esc","Ctrl+C","A","Shift+A","Ctrl+Ctrl+P","F09","Win+P"):
            with self.subTest(chord=chord),self.assertRaises(ValueError):parse_chord(chord)
    def test_conflict_across_owners(self):
        with self.assertRaises(ValueError):validate(dict(DEFAULTS,mic="Alt+Ctrl+P"))
    def test_repeat_and_modifier_release(self):
        s=VoiceShortcuts(dict(DEFAULTS,mic="Ctrl+Alt+M"))
        self.assertIsNone(s.press(0xA2));self.assertIsNone(s.press(0xA4))
        self.assertEqual(s.press(ord("M")),"f9")
        self.assertIsNone(s.press(ord("M")))
        s.release(ord("M"));s.release(0xA4)
        self.assertIsNone(s.press(ord("M")))
        s.release(ord("M"));s.release(0xA2)
        self.assertIsNone(s.press(0x78))
    def test_emergency_keys_remain(self):
        s=VoiceShortcuts(dict(DEFAULTS,mic="",confirm="",edit="",**{"cancel-extra":"F10"}))
        self.assertEqual(s.press(0x1B),"esc")
        self.assertEqual(s.press(0x7B),"f12")
        self.assertEqual(s.press(0x79),"esc")
    def test_disabled_listener_tracks_release(self):
        s=VoiceShortcuts(DEFAULTS)
        self.assertIsNone(s.press(0x78,enabled=False))
        self.assertIsNone(s.press(0x78))
        s.release(0x78)
        self.assertEqual(s.press(0x78),"f9")
    def test_config_and_invalid_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/"workspace/avatar/keyboard-shortcuts.json"
            self.assertEqual(load(root),(DEFAULTS,"default"))
            p.parent.mkdir(parents=True)
            custom=dict(DEFAULTS,mic="F10")
            p.write_text(json.dumps(custom), encoding="utf-8")
            self.assertEqual(load(root),(custom,"custom"))
            p.write_text('{"mic":"F9","mic":"F8"}', encoding="utf-8")
            self.assertEqual(load(root),(DEFAULTS,"invalid-default"))
    def test_prefill_never_submits_or_overwrites(self):
        source=(ROOT/"apps/satou-desktop/ChatPanel.cs").read_text(encoding="utf-8-sig")
        body=source.split("internal bool TryPrefillCapriAddress()",1)[1].split("\n    internal ",1)[0]
        self.assertIn('input.TextLength==0',body)
        self.assertIn('input.Text="capri, "',body)
        self.assertNotIn("SendCurrent(",body)
        self.assertNotIn("TrySubmit",body)
    def test_desktop_lifecycle_and_consent(self):
        source=(ROOT/"apps/satou-desktop/AvatarForm.KeyboardShortcuts.cs").read_text(encoding="utf-8-sig")
        self.assertIn("StartCapriGestureFromPalette();",source)
        self.assertIn('gestureProcess.RequestShutdown();return;',source)
        self.assertIn('chatPanel.TryPrefillCapriAddress();',source)
        avatar=(ROOT/"apps/satou-desktop/AvatarForm.cs").read_text(encoding="utf-8-sig")
        self.assertIn("StartDesktopShortcuts();",avatar)
        self.assertIn("desktopShortcuts?.Dispose();",avatar)

    def test_old_mapping_migration_keeps_custom_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/"workspace/avatar/keyboard-shortcuts.json";p.parent.mkdir(parents=True)
            old=dict(DEFAULTS);old.pop("dock-toggle");old["mic"]="Ctrl+Alt+D"
            p.write_text(json.dumps(old),encoding="utf-8")
            got,status=load(root)
            self.assertEqual(status,"custom")
            self.assertEqual(got["mic"],"Ctrl+Alt+D")
            self.assertEqual(got["dock-toggle"],"")

    def test_capture_pauses_voice_but_keeps_emergency_keys(self):
        s=VoiceShortcuts(DEFAULTS)
        self.assertIsNone(s.press(0x78,capturing=True))
        self.assertIsNone(s.press(0x78))
        s.release(0x78)
        self.assertEqual(s.press(0x78),"f9")
        self.assertEqual(s.press(0x1B,capturing=True),"esc")
        self.assertEqual(s.press(0x7B,capturing=True),"f12")
        s.release(0x78)
        self.assertIsNone(s.press(0x78,capturing=True))
        s.release(0x78)
        self.assertEqual(s.press(0x78),"f9")

    def test_capture_combination_tracks_modifier_release(self):
        s=VoiceShortcuts(dict(DEFAULTS,mic="Ctrl+Alt+M"))
        self.assertIsNone(s.press(0xA2,capturing=True))
        self.assertIsNone(s.press(0xA4,capturing=True))
        self.assertIsNone(s.press(ord("M"),capturing=True))
        s.release(ord("M"));s.release(0xA4);s.release(0xA2)
        self.assertIsNone(s.press(ord("M")))
        s.release(ord("M"))
        s.press(0xA2);s.press(0xA4)
        self.assertEqual(s.press(ord("M")),"f9")

    def test_capture_ui_and_native_lifecycle(self):
        base=ROOT/"apps/satou-desktop"
        settings=(base/"SettingsForm.KeyboardShortcuts.cs").read_text(encoding="utf-8-sig")
        dialog=(base/"KeyboardCaptureDialog.cs").read_text(encoding="utf-8-sig")
        native=(base/"KeyboardShortcuts.cs").read_text(encoding="utf-8-sig")
        engine=(ROOT/"satou/voice/engine.py").read_text(encoding="utf-8-sig")
        policy=(ROOT/"satou/voice/keyboard_shortcuts.py").read_text(encoding="utf-8-sig")
        self.assertNotIn("new TextBox",settings)
        self.assertIn("KeyboardCaptureDialog(draft[id]",settings)
        self.assertIn("KeyboardShortcuts.Save(projectRoot,draft",settings)
        self.assertIn("KeyboardShortcuts.TryCaptureChord(data",dialog)
        self.assertIn("conflict(chord)",dialog)
        self.assertIn("if(!marked)",dialog)
        self.assertIn("finally{DesktopShortcutWindow.SetCapture(false);}",dialog)
        self.assertIn("if(paused)UnregisterMapping();else RegisterMapping();",native)
        self.assertIn("CaptureChanged-=OnCaptureChanged",native)
        self.assertIn("Satou.KeyboardCapture.v1",dialog)
        self.assertIn("Satou.KeyboardCapture.v1",policy)
        self.assertIn("capturing=capturing",engine)

    def test_numpad_chords_and_distinct_main_digits(self):
        from satou.voice.keyboard_shortcuts import NUMPAD,virtual_key
        from types import SimpleNamespace
        for name,vk in NUMPAD.items():
            with self.subTest(name=name):
                self.assertEqual(parse_chord(name),(0,vk))
                self.assertEqual(parse_chord("Ctrl+"+name),(2,vk))
                self.assertEqual(virtual_key(SimpleNamespace(vk=vk,char="1")),vk)
        self.assertEqual(parse_chord("Ctrl+1"),(2,0x31))
        self.assertEqual(parse_chord("Ctrl+Num1"),(2,0x61))
        self.assertEqual(virtual_key(SimpleNamespace(vk=0x31,char="1")),0x31)
        for name in ("NumLock","NumEnter","Num10","Num01","NumSeparator","PrintScreen"):
            with self.subTest(name=name),self.assertRaises(ValueError):parse_chord(name)

    def test_numpad_runtime_capture_and_conflicts(self):
        s=VoiceShortcuts(dict(DEFAULTS,mic="Num1",confirm="Ctrl+NumAdd"))
        self.assertIsNone(s.press(0x31))
        self.assertIsNone(s.press(0x61,capturing=True))
        self.assertIsNone(s.press(0x61))
        s.release(0x61)
        self.assertEqual(s.press(0x61),"f9")
        s.release(0x61)
        self.assertIsNone(s.press(0x23)) # NumLock OFF End is not Num1.
        s.press(0xA2)
        self.assertEqual(s.press(0x6B),"f8")
        with self.assertRaises(ValueError):
            validate(dict(DEFAULTS,mic="Ctrl+Num2",chat="Ctrl+Num2"))
        validate(dict(DEFAULTS,mic="Ctrl+Num2",chat="Ctrl+2"))

    def test_native_numpad_capture_contract(self):
        base=ROOT/"apps/satou-desktop"
        cs=(base/"KeyboardShortcuts.cs").read_text(encoding="utf-8-sig")
        dialog=(base/"KeyboardCaptureDialog.cs").read_text(encoding="utf-8-sig")
        self.assertIn('vk>=0x60&&vk<=0x69?"Num"+(vk-0x60)',cs)
        self.assertIn('key=(uint)(0x60+k[3]-',cs)
        for name in ("NumMultiply","NumAdd","NumSubtract","NumDecimal","NumDivide"):
            self.assertIn(name,cs)
        self.assertIn("key==Keys.NumLock",dialog)
        self.assertIn("NumLock ON?",dialog)
