"""G23.4b final read-only Windows input context A/B synthetic tests."""
from contextlib import redirect_stdout
from types import SimpleNamespace
import io
import unittest
from unittest.mock import patch

from satou.control.gesture_win32_foreground_desktop_g234b import (
    CONSENT, DESKTOP_READOBJECTS, context_line, desktop_name_match,
    fixed_backend_line, focus_class, main, read_input_desktop,
    settle_foreground,
)
from satou.control.gesture_win32_move_evidence_g234a import (
    _STOP_RESULTS, StageEvidence, run_stage,
)
from test_c16_g234a_move_evidence import FakeWindows, no_sleep


class DesktopApi:
    def __init__(self, *, names=("Default", "Default"),
                 allow_open=True, with_station=True):
        self.names = names
        self.allow_open = allow_open
        self.with_station = with_station
        self.closed = []
        self.requested_rights = None

    def GetProcessWindowStation(self):
        return 91 if self.with_station else 0

    def GetThreadDesktop(self, thread):
        return 12 if thread == 77 else 0

    def OpenInputDesktop(self, flags, inherit, rights):
        self.requested_rights = rights
        return 34 if self.allow_open else 0

    def CloseDesktop(self, handle):
        self.closed.append(handle)
        return True


class ForegroundDesktopAuditTests(unittest.TestCase):
    def test_focus_equality_not_name(self):
        self.assertEqual(focus_class(10, 10), "stable")
        self.assertEqual(focus_class(10, 20), "changed")

    def test_focus_unknown_cases(self):
        for x in (None, 0, -1, True, "10"):
            self.assertEqual(focus_class(x, 100), "unavailable")
            self.assertEqual(focus_class(100, x), "unavailable")

    def test_desktop_compare_name_internal_only(self):
        self.assertEqual(desktop_name_match("Default", "Default"), "same")
        self.assertEqual(desktop_name_match("Default", "Winlogon"), "different")

    def test_desktop_unknown_names_fail_closed(self):
        for name in ("", None, "X" * 257):
            self.assertEqual(desktop_name_match(name, "Default"), "unknown")

    def test_context_has_no_raw_identifiers(self):
        line = context_line("stable", "same", "present")
        self.assertEqual(
            line,
            "[G23.4b] focus=stable input_desktop=same window_station=present")
        self.assertNotIn("HWND", line)
        self.assertNotIn("Default", line)

    def test_context_never_echoes_names(self):
        self.assertIsNone(context_line("Discord secret", "same", "present"))
        self.assertIsNone(context_line("stable", "Admin desktop", "present"))
        self.assertIsNone(context_line("stable", "same", "secret"))

    def test_read_input_desktop_same_closes_only_opened_handle(self):
        api = DesktopApi()
        kernel = SimpleNamespace(GetCurrentThreadId=lambda: 77)
        with patch(
            "satou.control.gesture_win32_foreground_desktop_g234b._object_name",
            side_effect=lambda _api, handle: {12: "Default", 34: "Default"}[handle],
        ):
            state = read_input_desktop(api, kernel)
        self.assertEqual(state, ("same", "present"))
        self.assertEqual(api.requested_rights, DESKTOP_READOBJECTS)
        self.assertEqual(api.closed, [34])

    def test_read_input_desktop_different_no_switch(self):
        api = DesktopApi()
        kernel = SimpleNamespace(GetCurrentThreadId=lambda: 77)
        with patch(
            "satou.control.gesture_win32_foreground_desktop_g234b._object_name",
            side_effect=lambda _api, handle: {12: "Default", 34: "Other"}[handle],
        ):
            state = read_input_desktop(api, kernel)
        self.assertEqual(state, ("different", "present"))
        self.assertEqual(api.closed, [34])

    def test_read_input_desktop_unavailable_does_not_close_null(self):
        api = DesktopApi(allow_open=False)
        kernel = SimpleNamespace(GetCurrentThreadId=lambda: 77)
        self.assertEqual(read_input_desktop(api, kernel), ("unknown", "present"))
        self.assertEqual(api.closed, [])

    def test_read_input_desktop_no_station_is_not_write_grant(self):
        api = DesktopApi(with_station=False)
        kernel = SimpleNamespace(GetCurrentThreadId=lambda: 77)
        with patch(
            "satou.control.gesture_win32_foreground_desktop_g234b._object_name",
            return_value="Default",
        ):
            self.assertEqual(read_input_desktop(api, kernel),
                             ("same", "unknown"))
        self.assertEqual(api.closed, [34])

    def test_read_input_desktop_unknown_name_still_closes_handle(self):
        api = DesktopApi()
        kernel = SimpleNamespace(GetCurrentThreadId=lambda: 77)
        with patch(
            "satou.control.gesture_win32_foreground_desktop_g234b._object_name",
            return_value=None,
        ):
            self.assertEqual(read_input_desktop(api, kernel),
                             ("unknown", "present"))
        self.assertEqual(api.closed, [34])

    def test_settle_stable(self):
        api = object()
        with patch(
            "satou.control.gesture_win32_foreground_desktop_g234b._foreground",
            side_effect=[101, 101, 101, 101],
        ):
            self.assertEqual(settle_foreground(
                api, sleep=lambda *_: True), (101, "stable"))

    def test_settle_detects_fast_switch(self):
        api = object()
        with patch(
            "satou.control.gesture_win32_foreground_desktop_g234b._foreground",
            side_effect=[101, 101, 202],
        ):
            self.assertEqual(settle_foreground(
                api, sleep=lambda *_: True), (None, "changed"))

    def test_settle_abort_no_input(self):
        api = object()
        with patch(
            "satou.control.gesture_win32_foreground_desktop_g234b._foreground",
            return_value=101,
        ):
            self.assertEqual(settle_foreground(
                api, sleep=lambda *_: False), (None, "unavailable"))

    def test_settle_invalid_sample_count(self):
        self.assertEqual(settle_foreground(
            object(), samples=0), (None, "unavailable"))

    def test_changed_focus_before_injection_sends_nothing(self):
        api = FakeWindows()
        evidence = run_stage(api, "SetCursorPos", wait=no_sleep,
                             foreground_guard=lambda: "changed")
        self.assertEqual(evidence.status, "foreground_changed")
        self.assertEqual(api.set_calls, 0)
        self.assertEqual(api.send_calls, 0)
        self.assertIn(evidence.status, _STOP_RESULTS)

    def test_unknown_focus_before_sendinput_sends_nothing(self):
        api = FakeWindows()
        evidence = run_stage(api, "SendInput", wait=no_sleep,
                             foreground_guard=lambda: "unavailable")
        self.assertEqual(evidence.status, "foreground_unavailable")
        self.assertEqual(api.send_calls, 0)

    def test_focus_changes_after_setcursorpos_is_reported(self):
        api = FakeWindows()
        values = iter(("stable", "changed", "changed"))
        evidence = run_stage(api, "SetCursorPos", wait=no_sleep,
                             foreground_guard=lambda: next(values))
        self.assertEqual(evidence.status, "foreground_changed")
        self.assertEqual(api.set_calls, 1)

    def test_focus_changes_after_delay_is_reported(self):
        api = FakeWindows()
        values = iter(("stable", "stable", "changed"))
        evidence = run_stage(api, "SendInput", wait=no_sleep,
                             foreground_guard=lambda: next(values))
        self.assertEqual(evidence.status, "foreground_changed")
        self.assertEqual(api.send_calls, 1)

    def test_guarded_stable_win32_move_still_valid(self):
        api = FakeWindows()
        evidence = run_stage(api, "SendInput", wait=no_sleep,
                             foreground_guard=lambda: "stable")
        self.assertEqual(evidence.status, "readback_ok")
        self.assertEqual(api.send_calls, 1)

    def test_status_line_is_strict(self):
        evidence = StageEvidence("readback_ok", "none", "full", "full",
                                 "target", "target")
        self.assertEqual(
            fixed_backend_line("SendInput", evidence),
            "[G23.4b] backend=SendInput result=readback_ok "
            "error=none clip=full/full point=target/target")

    def test_untrusted_win32_output_suppressed(self):
        evidence = StageEvidence("private-window", "none", "full", "full",
                                 "target", "target")
        self.assertIsNone(fixed_backend_line("SetCursorPos", evidence))

    def test_without_probe_flag_no_native_access(self):
        output = io.StringIO()
        with (patch(
            "satou.control.gesture_win32_foreground_desktop_g234b._native_api",
            side_effect=AssertionError("native input must not initialize")),
              redirect_stdout(output)):
            self.assertEqual(main([]), 2)
        self.assertIn("No camera, mouse movement or Win32 calls.",
                      output.getvalue())

    def test_main_unknown_input_desktop_never_injects(self):
        api = FakeWindows()
        output = io.StringIO()
        module = "satou.control.gesture_win32_foreground_desktop_g234b"
        with (patch(module + ".sys.platform", "win32"),
              patch(module + ".sys.stdin",
                    SimpleNamespace(isatty=lambda: True)),
              patch("builtins.input", return_value=CONSENT),
              patch(module + "._native_api", return_value=api),
              patch(module + ".bind_context_api", return_value=object()),
              patch(module + "._sleep_cancelable", return_value=True),
              patch(module + ".settle_foreground", return_value=(55, "stable")),
              patch(module + ".read_input_desktop",
                    return_value=("unknown", "present")),
              patch(module + ".run_stage",
                    side_effect=AssertionError("never inject")),
              redirect_stdout(output)):
            self.assertEqual(main(["--probe"]), 1)
        self.assertIn("input_desktop=unknown", output.getvalue())
        self.assertEqual(api.set_calls + api.send_calls, 0)

    def test_main_detects_focus_change_before_second_move(self):
        api = FakeWindows()
        output = io.StringIO()
        module = "satou.control.gesture_win32_foreground_desktop_g234b"
        evidence = StageEvidence("readback_ok", "none", "full", "full",
                                 "target", "target")
        with (patch(module + ".sys.platform", "win32"),
              patch(module + ".sys.stdin",
                    SimpleNamespace(isatty=lambda: True)),
              patch("builtins.input", return_value=CONSENT),
              patch(module + "._native_api", return_value=api),
              patch(module + ".bind_context_api", return_value=object()),
              patch(module + "._sleep_cancelable", return_value=True),
              patch(module + ".settle_foreground", return_value=(55, "stable")),
              patch(module + ".read_input_desktop",
                    return_value=("same", "present")),
              patch(module + "._foreground", side_effect=(55, 99)),
              patch(module + ".run_stage", return_value=evidence) as move,
              redirect_stdout(output)):
            self.assertEqual(main(["--probe"]), 1)
            self.assertEqual(move.call_count, 1)
        self.assertIn("foreground changed before stage", output.getvalue())

    def test_exact_manual_consent_is_unique(self):
        self.assertEqual(CONSENT, "UJI FINAL G23.4B")


if __name__ == "__main__":
    unittest.main()
