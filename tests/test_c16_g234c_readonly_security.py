"""C16 G23.4c read-only local Windows integrity / station audit tests.

The entire suite is synthetic; never opens another process or window
station, moves a pointer, calls UAC, or reads a camera.
"""
import ctypes
from ctypes import wintypes
from contextlib import redirect_stdout
import io
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import satou.control.gesture_win32_integrity_audit_g234c as g


class FakeStation:
    def __init__(self, opened=91):
        self.opened = opened
        self.closed = []
        self.request = None
    def GetProcessWindowStation(self):
        return 20
    def OpenWindowStationW(self, name, inherit, rights):
        self.request = (name, inherit, rights)
        return self.opened
    def CloseWindowStation(self, handle):
        self.closed.append(handle)
        return 1


class FakeKernel:
    def __init__(self):
        self.closed = []
        self.process_rights = []
    def OpenProcess(self, rights, inherit, pid):
        self.process_rights.append((rights, inherit, pid))
        return 45
    def CloseHandle(self, handle):
        self.closed.append(handle.value if hasattr(handle, "value") else handle)
        return 1
    def GetCurrentProcess(self):
        return 8


class FakeUser32:
    def GetWindowThreadProcessId(self, hwnd, out_pid):
        ctypes.cast(out_pid, ctypes.POINTER(wintypes.DWORD))[0] = 33
        return 1


class FakeAdvapi:
    def __init__(self, token_success=True):
        self.token_success = token_success
        self.rights = None
    def OpenProcessToken(self, process, rights, out_token):
        self.rights = rights
        if not self.token_success:
            return False
        ctypes.cast(out_token, ctypes.POINTER(wintypes.HANDLE))[0] = 432
        return True


class ReadOnlySecurityTests(unittest.TestCase):
    def test_integrity_boundaries(self):
        cases = [
            (0, "untrusted"), (0x1000, "low"),
            (0x1FFF, "low"), (0x2000, "medium"),
            (0x20FF, "medium"), (0x2100, "medium_plus"),
            (0x2FFF, "medium_plus"), (0x3000, "high"),
            (0x4000, "system"), (0x5000, "protected"),
        ]
        for rid, label in cases:
            with self.subTest(rid=rid):
                self.assertEqual(g.integrity_label(rid), label)

    def test_integrity_unknown_rejects_non_integer(self):
        for val in (None, True, -2, "8192", 0.5):
            self.assertEqual(g.integrity_label(val), "unknown")

    def test_medium_plus_rank_not_same_as_medium(self):
        self.assertEqual(g.integrity_relation(0x2000, 0x2100), "higher")
        self.assertEqual(g.integrity_relation(0x2100, 0x2000), "lower")
        self.assertEqual(g.integrity_relation(0x2000, 0x2000), "same")

    def test_bad_integrity_relation_unknown(self):
        for val in (True, None, -1, 2**40):
            self.assertEqual(g.integrity_relation(0x2000, val), "unknown")
            self.assertEqual(g.integrity_relation(val, 0x2000), "unknown")

    def test_privilege_gap_is_a_signal_not_proven_uipi(self):
        self.assertEqual(g.interpret_signal("higher", "available",
                                             "same", "stable"),
                         "potential_integrity_gap")

    def test_station_denied_precedence(self):
        self.assertEqual(g.interpret_signal("higher", "denied",
                                             "same", "stable"),
                         "potential_station_access")

    def test_equal_integrity_and_station_available_no_signal(self):
        self.assertEqual(g.interpret_signal("same", "available",
                                             "same", "stable"),
                         "no_privilege_signal")
        self.assertEqual(g.interpret_signal("lower", "available",
                                             "same", "stable"),
                         "no_privilege_signal")

    def test_unknown_or_focus_change_is_inconclusive(self):
        for relation, winsta, desktop, focus in [
            ("unknown", "available", "same", "stable"),
            ("same", "unknown", "same", "stable"),
            ("higher", "available", "unknown", "stable"),
            ("higher", "available", "same", "changed"),
        ]:
            self.assertEqual(
                g.interpret_signal(relation, winsta, desktop, focus),
                "inconclusive")

    def test_output_contains_only_fixed_categories(self):
        line = g.bounded_line("medium", "high", "higher", "no", "yes",
                              "available", "same", "stable")
        self.assertEqual(
            line,
            "[G23.4c] self_il=medium target_il=high relation=higher "
            "self_elevated=no target_elevated=yes station_write=available "
            "desktop=same focus=stable verdict=potential_integrity_gap")
        for sensitive in ("PID", "HWND", "S-1-", "WinSta0", "Discord.exe"):
            self.assertNotIn(sensitive, line)

    def test_output_rejects_untrusted_strings_and_nonstrings(self):
        self.assertIsNone(g.bounded_line("medium", "Discord chat", "same",
                                         "no", "no", "available", "same",
                                         "stable"))
        self.assertIsNone(g.bounded_line("medium", "medium", "same",
                                         "no", "no", "available",
                                         "private-desktop", "stable"))
        self.assertIsNone(g.bounded_line([], "medium", "same",
                                         "no", "no", "available",
                                         "same", "stable"))

    def test_winsta_write_rights_constant_is_0010_not_0020(self):
        self.assertEqual(g.WINSTA_WRITEATTRIBUTES, 0x0010)

    def test_station_open_with_write_right_no_attribute_mutation(self):
        api = FakeStation()
        with patch.object(g, "_object_name", return_value="WinSta0"):
            self.assertEqual(g._station_write_access(api), "available")
        self.assertEqual(api.request, ("WinSta0", False, 0x0010))
        self.assertEqual(api.closed, [91])

    def test_station_access_denied_is_coarse(self):
        api = FakeStation(opened=0)
        with (patch.object(g, "_object_name", return_value="WinSta0"),
              patch.object(g.ctypes, "get_last_error",
                           return_value=5, create=True)):
            self.assertEqual(g._station_write_access(api), "denied")
        self.assertEqual(api.closed, [])

    def test_station_unknown_windows_error_not_claimed_denied(self):
        api = FakeStation(opened=0)
        with (patch.object(g, "_object_name", return_value="WinSta0"),
              patch.object(g.ctypes, "get_last_error",
                           return_value=87, create=True)):
            self.assertEqual(g._station_write_access(api), "unknown")

    def test_station_without_name_never_opens_handle(self):
        api = FakeStation()
        with patch.object(g, "_object_name", return_value=None):
            self.assertEqual(g._station_write_access(api), "unknown")
        self.assertIsNone(api.request)

    def test_station_close_failure_never_exposes_exception(self):
        api = FakeStation()
        def fail_close(handle):
            raise OSError("not for user logs")
        api.CloseWindowStation = fail_close
        with patch.object(g, "_object_name", return_value="WinSta0"):
            self.assertEqual(g._station_write_access(api), "available")

    def test_openprocess_limited_info_and_close_handle(self):
        api = FakeUser32()
        kernel = FakeKernel()
        with patch.object(g, "_process_security", return_value=(0x3000, "yes")):
            self.assertEqual(g._target_security(api, kernel, None, 99),
                             (0x3000, "yes"))
        self.assertEqual(kernel.process_rights,
                         [(g.PROCESS_QUERY_LIMITED_INFORMATION, False, 33)])
        self.assertEqual(kernel.closed, [45])

    def test_openprocess_exception_still_closes_handle(self):
        api = FakeUser32()
        kernel = FakeKernel()
        with patch.object(g, "_process_security",
                          side_effect=OSError("private error")):
            with self.assertRaises(OSError):
                g._target_security(api, kernel, None, 99)
        self.assertEqual(kernel.closed, [45])

    def test_process_security_closes_queried_token(self):
        kernel = FakeKernel()
        adv = FakeAdvapi()
        with patch.object(g, "_token_category", return_value=(8192, "no")):
            self.assertEqual(g._process_security(kernel, adv, 45),
                             (8192, "no"))
        self.assertEqual(adv.rights, g.TOKEN_QUERY)
        self.assertEqual(kernel.closed, [432])

    def test_failed_token_open_never_closes_unowned_handle(self):
        kernel = FakeKernel()
        adv = FakeAdvapi(token_success=False)
        self.assertEqual(g._process_security(kernel, adv, 45),
                         (None, "unknown"))
        self.assertEqual(kernel.closed, [])

    def test_snapshot_has_no_raw_identity_or_handle(self):
        user32 = object()
        kernel = FakeKernel()
        with (patch.object(g, "_process_security",
                           return_value=(0x2000, "no")),
              patch.object(g, "_target_security",
                           return_value=(0x3000, "yes")),
              patch.object(g, "_station_write_access",
                           return_value="available"),
              patch.object(g, "_foreground", return_value=123)):
            line = g.read_snapshot(
                user32, kernel, None, 123,
                desktop_reader=lambda *_: ("same", "present"))
        self.assertIn("verdict=potential_integrity_gap", line)
        self.assertNotIn("123", line)

    def test_changed_focus_snapshot_not_a_positive_signal(self):
        kernel = FakeKernel()
        with (patch.object(g, "_process_security",
                           return_value=(0x2000, "no")),
              patch.object(g, "_target_security",
                           return_value=(0x3000, "yes")),
              patch.object(g, "_station_write_access",
                           return_value="available"),
              patch.object(g, "_foreground", return_value=999)):
            line = g.read_snapshot(
                object(), kernel, None, 123,
                desktop_reader=lambda *_: ("same", "present"))
        self.assertIn("focus=changed", line)
        self.assertIn("verdict=inconclusive", line)

    def test_synthetic_token_integrity_sid_and_elevation_high(self):
        class FakeTokenInfo:
            def __init__(self, rid, elevated):
                self._rid = wintypes.DWORD(rid)
                self._count = ctypes.c_ubyte(1)
                self._dummy_sid = (ctypes.c_ubyte * 12)()
                self._elevated = elevated
                self.queries = []

            def GetTokenInformation(self, token, klass, output, length, wanted):
                self.queries.append(klass)
                requested = (ctypes.sizeof(g._TokenMandatoryLabel)
                             if klass == g.TOKEN_INTEGRITY_LEVEL else
                             ctypes.sizeof(wintypes.DWORD))
                ctypes.cast(wanted, ctypes.POINTER(wintypes.DWORD))[0] = requested
                if not output:
                    return False
                if klass == g.TOKEN_INTEGRITY_LEVEL:
                    value = ctypes.cast(
                        output, ctypes.POINTER(g._TokenMandatoryLabel))
                    value.contents.Label.Sid = ctypes.addressof(self._dummy_sid)
                else:
                    ctypes.cast(output, ctypes.POINTER(wintypes.DWORD))[0] = (
                        self._elevated)
                return True

            def IsValidSid(self, sid):
                return True

            def GetSidSubAuthorityCount(self, sid):
                return ctypes.pointer(self._count)

            def GetSidSubAuthority(self, sid, index):
                if index != 0:
                    return None
                return ctypes.pointer(self._rid)

        api = FakeTokenInfo(0x3000, 1)
        self.assertEqual(g._token_category(api, 987), (0x3000, "yes"))
        self.assertEqual(api.queries,
                         [g.TOKEN_INTEGRITY_LEVEL, g.TOKEN_INTEGRITY_LEVEL,
                          g.TOKEN_ELEVATION])

    def test_synthetic_token_integrity_medium_not_elevated(self):
        class FakeTokenInfo:
            def __init__(self):
                self.rid = wintypes.DWORD(0x2000)
                self.count = ctypes.c_ubyte(1)
                self.dummy = (ctypes.c_ubyte * 12)()

            def GetTokenInformation(self, token, klass, buf, size, needed):
                length = (ctypes.sizeof(g._TokenMandatoryLabel)
                          if klass == 25 else ctypes.sizeof(wintypes.DWORD))
                ctypes.cast(needed, ctypes.POINTER(wintypes.DWORD))[0] = length
                if not buf:
                    return False
                if klass == 25:
                    ctypes.cast(
                        buf, ctypes.POINTER(g._TokenMandatoryLabel)
                    ).contents.Label.Sid = ctypes.addressof(self.dummy)
                else:
                    ctypes.cast(buf, ctypes.POINTER(wintypes.DWORD))[0] = 0
                return True

            def IsValidSid(self, sid):
                return True

            def GetSidSubAuthorityCount(self, sid):
                return ctypes.pointer(self.count)

            def GetSidSubAuthority(self, sid, index):
                return ctypes.pointer(self.rid)

        self.assertEqual(g._token_category(FakeTokenInfo(), 1),
                         (0x2000, "no"))

    def test_cli_without_flag_never_queries_os(self):
        output = io.StringIO()
        with (patch.object(g.ctypes, "WinDLL",
                           side_effect=AssertionError("native forbidden"),
                           create=True),
              redirect_stdout(output)):
            self.assertEqual(g.main([]), 2)
        self.assertIn("No Windows APIs", output.getvalue())

    def test_invalid_consent_never_loads_native_win32(self):
        output = io.StringIO()
        with (patch.object(g.sys, "platform", "win32"),
              patch.object(g.sys, "stdin",
                           SimpleNamespace(isatty=lambda: True)),
              patch("builtins.input", return_value="YES"),
              patch.object(g.ctypes, "WinDLL",
                           side_effect=AssertionError("native forbidden"),
                           create=True),
              redirect_stdout(output)):
            self.assertEqual(g.main(["--audit"]), 1)
        self.assertIn("incorrect consent", output.getvalue())

    def test_manual_consent_is_distinct(self):
        self.assertEqual(g.CONSENT, "UJI HAK AKSES G23.4C")


if __name__ == "__main__":
    unittest.main()
