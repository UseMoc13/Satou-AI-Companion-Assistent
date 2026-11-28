"""C16 G23.4a: synthetic-only evidence and no-input regression tests."""
import ctypes
from ctypes import wintypes
from contextlib import redirect_stdout
import io
import unittest
from unittest.mock import patch

from satou.control.gesture_win32_move_evidence_g234a import (
    StageEvidence, _STOP_RESULTS, classify_error, classify_readback,
    main, run_stage,
)


class FakeWindows:
    """Implements ONLY the 6 Win32 calls used by a bounded stage."""

    def __init__(self, *, set_mode="success", send_mode="success",
                 origin=(100, 100), clip="full", f12=False, buttons=False):
        self.position = origin
        self.origin = origin
        self.set_mode = set_mode
        self.send_mode = send_mode
        self.f12 = f12
        self.buttons = buttons
        self.clip = clip
        self.set_calls = 0
        self.send_calls = 0
        self.seen_flags = []
        self.cursor_reads = 0

    def GetSystemMetrics(self, index):
        return {76: 0, 77: 0, 78: 1920, 79: 1080}.get(index, 0)

    def GetCursorPos(self, ptr):
        self.cursor_reads += 1
        val = ctypes.cast(ptr, ctypes.POINTER(wintypes.POINT)).contents
        val.x, val.y = self.position
        return 1

    def GetClipCursor(self, ptr):
        rect = ctypes.cast(ptr, ctypes.POINTER(wintypes.RECT)).contents
        if self.clip == "full":
            rect.left, rect.top, rect.right, rect.bottom = 0, 0, 1920, 1080
        else:
            rect.left, rect.top, rect.right, rect.bottom = 10, 10, 800, 600
        return 1

    def GetAsyncKeyState(self, key):
        if key == 0x7B:
            return 0x8000 if self.f12 else 0
        if key in (0x01, 0x02, 0x04, 0x05, 0x06):
            return 0x8000 if self.buttons else 0
        return 0

    def SetCursorPos(self, x, y):
        self.set_calls += 1
        if self.set_mode == "failure":
            return 0
        if self.set_mode == "success":
            self.position = (x, y)
        return 1

    def SendInput(self, n, packet, size):
        self.send_calls += 1
        self.seen_flags.append(packet[0].mi.dwFlags)
        if self.send_mode == "failure":
            return 0
        if self.send_mode == "success":
            self.position = (self.position[0] + 48, self.position[1])
        return 1


def no_sleep(api, seconds):
    return True


class MoveEvidenceTests(unittest.TestCase):
    def test_known_win32_errors_are_categories(self):
        self.assertEqual(classify_error(5), "access_denied")
        self.assertEqual(classify_error(6), "invalid_handle")
        self.assertEqual(classify_error(8), "memory")
        self.assertEqual(classify_error(87), "invalid_parameter")
        self.assertEqual(classify_error(170), "busy")

    def test_unknown_windows_error_never_prints_raw_number(self):
        self.assertEqual(classify_error(987654321), "other")
        self.assertEqual(classify_error(True), "other")
        self.assertEqual(classify_error(-1), "other")

    def test_zero_error_is_not_a_proven_uipi_denial(self):
        self.assertEqual(classify_error(0), "no_extended_error")

    def test_position_target_first(self):
        self.assertEqual(classify_readback((148, 100), (100, 100),
                                           (148, 100)), "target")

    def test_position_origin(self):
        self.assertEqual(classify_readback((100, 100), (100, 100),
                                           (148, 100)), "origin")

    def test_position_other_and_unavailable(self):
        self.assertEqual(classify_readback((125, 100), (100, 100),
                                           (148, 100)), "other")
        self.assertEqual(classify_readback(None, (100, 100),
                                           (148, 100)), "unavailable")
        self.assertEqual(classify_readback((True, 0), (100, 100),
                                           (148, 100)), "unavailable")

    def test_allowlisted_fixed_status_no_coordinates(self):
        line = StageEvidence(
            "send_failed", "access_denied", "full", "full",
            "origin", "origin").safe_line("SetCursorPos")
        self.assertEqual(
            line,
            "[G23.4a] backend=SetCursorPos result=send_failed "
            "error=access_denied clip=full/full point=origin/origin")
        self.assertNotIn("100", line)

    def test_unknown_status_never_echoes_untrusted_strings(self):
        self.assertIsNone(StageEvidence(
            "Discord private window", "none", "full", "full",
            "origin", "origin").safe_line("SetCursorPos"))
        self.assertIsNone(StageEvidence(
            "send_failed", "owner-secret", "full", "full",
            "origin", "origin").safe_line("SendInput"))
        self.assertIsNone(StageEvidence(
            "send_failed", "none", "full", "full",
            "origin", "origin").safe_line("PrivateApp"))

    def test_setcursorpos_normal_success(self):
        api = FakeWindows()
        evidence = run_stage(api, "SetCursorPos", wait=no_sleep)
        self.assertEqual(evidence.status, "readback_ok")
        self.assertEqual(evidence.immediate, "target")
        self.assertEqual(evidence.delayed, "target")
        self.assertEqual(evidence.clip_before, "full")
        self.assertEqual(evidence.clip_after, "full")
        self.assertEqual(api.set_calls, 1)
        self.assertEqual(api.send_calls, 0)

    def test_setcursorpos_failure_captures_immediate_error(self):
        api = FakeWindows(set_mode="failure")
        observed = []
        evidence = run_stage(
            api, "SetCursorPos", wait=no_sleep,
            read_error=lambda: observed.append("called") or 5)
        self.assertEqual(observed, ["called"])
        self.assertEqual(evidence.status, "send_failed")
        self.assertEqual(evidence.error, "access_denied")
        self.assertEqual(evidence.immediate, "origin")
        self.assertEqual(evidence.delayed, "origin")
        self.assertEqual(api.set_calls, 1)

    def test_setcursorpos_reads_error_before_cursor_readback(self):
        api = FakeWindows(set_mode="failure")
        calls = []
        def error_immediately():
            calls.append(api.cursor_reads)
            return 5
        evidence = run_stage(
            api, "SetCursorPos", wait=no_sleep, read_error=error_immediately)
        self.assertEqual(calls, [2])  # only origin and pre-move takeover
        self.assertEqual(evidence.error, "access_denied")

    def test_sendinput_denial_captures_error_before_readback(self):
        api = FakeWindows(send_mode="failure")
        calls = []
        def error_immediately():
            calls.append((api.send_calls, api.cursor_reads))
            return 87
        evidence = run_stage(
            api, "SendInput", wait=no_sleep, read_error=error_immediately)
        self.assertEqual(calls, [(1, 2)])
        self.assertEqual(evidence.status, "send_failed")
        self.assertEqual(evidence.error, "invalid_parameter")
        self.assertEqual(api.set_calls, 0)

    def test_sendinput_success_but_cursor_stuck(self):
        api = FakeWindows(send_mode="ignored")
        evidence = run_stage(api, "SendInput", wait=no_sleep)
        self.assertEqual(evidence.status, "readback_mismatch")
        self.assertEqual(evidence.error, "none")
        self.assertEqual(evidence.immediate, "origin")
        self.assertEqual(evidence.delayed, "origin")
        self.assertEqual(api.set_calls, 0)
        self.assertEqual(api.send_calls, 1)
        self.assertEqual(api.seen_flags, [0xC001])  # MOVE | ABS | VIRTUALDESK

    def test_sendinput_success_and_cursor_target(self):
        api = FakeWindows()
        evidence = run_stage(api, "SendInput", wait=no_sleep)
        self.assertEqual(evidence.status, "readback_ok")
        self.assertEqual(evidence.immediate, "target")
        self.assertEqual(evidence.delayed, "target")
        self.assertEqual(api.send_calls, 1)

    def test_delayed_os_snapback_is_detected(self):
        api = FakeWindows()
        def warp_back(api, seconds):
            api.position = api.origin
            return True
        evidence = run_stage(api, "SetCursorPos", wait=warp_back)
        self.assertEqual(evidence.status, "repositioned_after_move")
        self.assertEqual(evidence.immediate, "target")
        self.assertEqual(evidence.delayed, "origin")

    def test_clip_later_becomes_restricted(self):
        api = FakeWindows()
        def confine(api, seconds):
            api.clip = "restricted"
            return True
        evidence = run_stage(api, "SetCursorPos", wait=confine)
        self.assertEqual(evidence.status, "readback_ok")
        self.assertEqual(evidence.clip_before, "full")
        self.assertEqual(evidence.clip_after, "restricted")

    def test_restricted_clip_refuses_all_injection(self):
        api = FakeWindows(clip="restricted")
        evidence = run_stage(api, "SendInput", wait=no_sleep)
        self.assertEqual(evidence.status, "clip_restricted")
        self.assertEqual(api.send_calls, 0)
        self.assertEqual(api.set_calls, 0)

    def test_f12_refuses_all_injection(self):
        api = FakeWindows(f12=True)
        evidence = run_stage(api, "SendInput", wait=no_sleep)
        self.assertEqual(evidence.status, "emergency_f12")
        self.assertEqual(api.send_calls, 0)

    def test_physical_button_refuses_all_injection(self):
        api = FakeWindows(buttons=True)
        evidence = run_stage(api, "SetCursorPos", wait=no_sleep)
        self.assertEqual(evidence.status, "button_held")
        self.assertEqual(api.set_calls, 0)

    def test_f12_during_wait_stops(self):
        api = FakeWindows()
        def press_f12(api, seconds):
            api.f12 = True
            return False
        evidence = run_stage(api, "SetCursorPos", wait=press_f12)
        self.assertEqual(evidence.status, "emergency_f12")
        self.assertIn(evidence.status, _STOP_RESULTS)

    def test_unknown_arg_does_not_load_win32_or_move(self):
        output = io.StringIO()
        with (patch(
                "satou.control.gesture_win32_move_evidence_g234a._native_api",
                side_effect=AssertionError("native must not initialize")),
              redirect_stdout(output)):
            self.assertEqual(main([]), 2)
        self.assertIn("No camera, mouse movement or Win32 calls.", output.getvalue())


if __name__ == "__main__":
    unittest.main()
