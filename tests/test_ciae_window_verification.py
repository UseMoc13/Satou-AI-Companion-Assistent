"""Offline CIAE-08 tests; no native processes, windows or network."""
import unittest
from unittest.mock import Mock,patch
from satou.tools.ciae_launch_list import validated,execute_entry
from satou.tools.ciae_window_observation import observed,wait_for_window
from satou.tools.ciae_action_feedback import format_action
from satou.tools.agent_desktop_suite_catalog_h36 import classify_registered,REGISTERED_LAUNCH_TOOL


class WindowVerificationTests(unittest.TestCase):
    def setUp(self):
        self.digest="h41-explicit-v1:"+"a"*64
        self.entry=validated({"name":"discord","kind":"app","target":r"C:\Apps\Discord.exe",
                              "digest":self.digest})
        self.launch=Mock()
        self.allowed=True
        self.discovery=True
        self.kw=dict(authorize=lambda:self.allowed,observe_authorize=lambda:self.discovery,
                     identity=lambda p:(self.digest,1),platform="win32",lock=lambda f:f(),
                     launch=self.launch)

    def test_already_open_does_not_duplicate_launch(self):
        observe=Mock(return_value=True)
        result=execute_entry(self.entry,observe=observe,**self.kw)
        self.assertEqual(result.status,"already_open_verified")
        observe.assert_called_once_with(self.entry.target)
        self.launch.assert_not_called()

    def test_new_window_verified_after_single_dispatch(self):
        observe=Mock(side_effect=[False,True])
        result=execute_entry(self.entry,observe=observe,**self.kw)
        self.assertEqual(result.status,"window_verified")
        self.assertEqual(observe.call_count,2)
        self.launch.assert_called_once_with(self.entry.target)

    def test_unavailable_observation_not_verified(self):
        result=execute_entry(self.entry,observe=Mock(return_value=None),**self.kw)
        self.assertEqual(result.status,"delivered_unverified")
        self.launch.assert_called_once()

    def test_no_discovery_consent_no_observation(self):
        self.discovery=False
        observe=Mock(return_value=True)
        result=execute_entry(self.entry,observe=observe,**self.kw)
        self.assertEqual(result.status,"delivered_unverified")
        observe.assert_not_called()
        self.launch.assert_called_once()

    def test_revocation_during_precheck_prevents_launch(self):
        def revoke(path):
            self.allowed=False
            return True
        result=execute_entry(self.entry,observe=revoke,**self.kw)
        self.assertEqual(result.status,"denied")
        self.launch.assert_not_called()

    def test_revocation_after_dispatch_no_success_claim(self):
        def probe(path):
            if self.launch.called:
                self.allowed=False
                return True
            return False
        result=execute_entry(self.entry,observe=probe,**self.kw)
        self.assertEqual(result.status,"cancelled_after_dispatch")
        self.launch.assert_called_once()

    def test_timeout_no_retry(self):
        with patch("satou.tools.ciae_window_observation.wait_for_window",return_value=False) as wait:
            result=execute_entry(self.entry,observe=Mock(return_value=False),**self.kw)
        self.assertEqual(result.status,"delivered_unverified")
        wait.assert_called_once()
        self.launch.assert_called_once()

    def test_website_never_uses_window_verification(self):
        entry=validated({"name":"kampus","kind":"url","target":"https://example.org","digest":""})
        observe=Mock(return_value=True)
        send=Mock()
        result=execute_entry(entry,observe=observe,open_url=send,**self.kw)
        self.assertEqual(result.status,"delivered_unverified")
        observe.assert_not_called()
        self.launch.assert_not_called()
        send.assert_called_once_with(entry.target)

    def test_poll_bounded_no_real_sleep(self):
        clock=Mock(return_value=0)
        sleep=Mock()
        observe=Mock(return_value=False)
        self.assertIs(wait_for_window(self.entry.target,authorize=lambda:True,observe=observe,
                                     clock=clock,sleep=sleep),False)
        self.assertEqual(observe.call_count,13)
        self.assertEqual(sleep.call_count,12)

    def test_probe_invalid_or_exception_is_unknown(self):
        for probe in (Mock(return_value="true"),Mock(side_effect=OSError)):
            self.assertIsNone(observed(self.entry.target,authorize=lambda:True,observe=probe))

    def test_response_distinguishes_existing_and_new_window(self):
        intent=classify_registered("Buka Discord")
        for message,expected in (
            ("Jendela aplikasi sudah terdeteksi; tidak dibuka ulang.","Discord sudah terbuka, kok."),
            ("Jendela aplikasi terdeteksi setelah permintaan buka.","Jendela Discord sudah terbuka.")):
            result=format_action(REGISTERED_LAUNCH_TOOL,{"ok":True,"reason":"verified","message":message},
                                 intent,choose=lambda variants:variants[0])
            self.assertEqual(result,expected)


if __name__=="__main__":
    unittest.main()
