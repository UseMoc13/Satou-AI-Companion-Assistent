"""Cold-start synchronization and confirmed-transcript regression (offline)."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch

from satou.tools.ciae_launch_readiness import wait_ready,WAIT_SECONDS,STABLE_SECONDS
from satou.tools.ciae_registered_window import Window
from satou.tools.ciae_launch_list import validated,execute_entry
from satou.tools.ciae_task_plan import compile_plan,TOOL,clarify_unparsed
from satou.tools.ciae_action_registry import signature
from satou.voice.capri_desktop_suite_voice_h36 import recognize,respond


class ReadinessTests(unittest.TestCase):
    def setUp(self):
        self.now=0.0
        self.allowed=True
        self.row=Window(1,2,3)
        self.api=Mock()
        self.api.windows.return_value=(self.row,)
        self.api.ready.return_value=True
        self.entry=validated({"name":"firefox","kind":"app","target":r"C:\Apps\firefox.exe",
                              "digest":"h41-explicit-v1:"+"a"*64})
        self.launch=Mock()
        self.kw=dict(authorize=lambda:self.allowed,observe_authorize=lambda:True,
                     identity=lambda p:(self.entry.digest,1),platform="win32",
                     lock=lambda fn:fn(),launch=self.launch,planned=True)

    def sleep(self,seconds):
        self.now+=seconds

    def wait(self):
        return wait_ready(self.entry.target,authorize=lambda:self.allowed,native=lambda p:self.api,
                          clock=lambda:self.now,sleep=self.sleep)

    def test_cold_start_waits_beyond_old_three_second_limit(self):
        self.api.windows.side_effect=lambda:() if self.now<5 else (self.row,)
        self.assertEqual(self.wait(),"ready")
        self.assertGreaterEqual(self.now,5+STABLE_SECONDS)
        self.assertLess(self.now,WAIT_SECONDS)

    def test_unresponsive_then_stable(self):
        self.api.ready.side_effect=lambda row:self.now>=2
        self.assertEqual(self.wait(),"ready")
        self.assertGreaterEqual(self.now,2+STABLE_SECONDS)

    def test_transient_replaced_window_resets_stability(self):
        new=Window(4,2,3)
        self.api.windows.side_effect=lambda:(self.row,) if self.now<0.5 else (new,)
        self.assertEqual(self.wait(),"ready")
        self.assertGreaterEqual(self.now,0.5+STABLE_SECONDS)

    def test_timeout_is_bounded(self):
        self.api.windows.return_value=()
        self.assertEqual(self.wait(),"timeout")
        self.assertLessEqual(self.now,WAIT_SECONDS)
        self.assertLessEqual(self.api.windows.call_count,49)

    def test_ambiguous_or_incomplete_does_not_continue(self):
        for rows,status in (((self.row,Window(2,3,4)),"ambiguous"),(None,"incomplete")):
            self.api.windows.return_value=rows
            self.assertEqual(self.wait(),status)
        self.api.ready.assert_not_called()

    def test_revocation_during_poll(self):
        def revoke():
            self.allowed=False
            return (self.row,)
        self.api.windows.side_effect=revoke
        self.assertEqual(self.wait(),"cancelled")
        self.api.ready.assert_not_called()

    def test_launch_once_waits_instead_of_short_observation(self):
        def barrier(path,*,authorize):
            self.launch.assert_called_once_with(self.entry.target)
            self.assertTrue(authorize())
            return "ready"
        with patch("satou.tools.ciae_launch_readiness.wait_ready",side_effect=barrier) as wait:
            out=execute_entry(self.entry,observe=lambda p:False,**self.kw)
        self.assertEqual(out.status,"window_verified")
        wait.assert_called_once()
        self.launch.assert_called_once()

    def test_timeout_never_relaunches(self):
        with patch("satou.tools.ciae_launch_readiness.wait_ready",return_value="timeout"):
            out=execute_entry(self.entry,observe=lambda p:False,**self.kw)
        self.assertEqual(out.status,"delivered_unverified")
        self.launch.assert_called_once()

    def test_existing_ambiguous_window_not_relaunched(self):
        with patch("satou.tools.ciae_launch_readiness.wait_ready",return_value="ambiguous"):
            out=execute_entry(self.entry,observe=lambda p:True,**self.kw)
        self.assertEqual(out.status,"readiness_unavailable")
        self.launch.assert_not_called()

    def test_incomplete_precheck_not_launched(self):
        with patch("satou.tools.ciae_launch_readiness.wait_ready") as wait:
            out=execute_entry(self.entry,observe=lambda p:None,**self.kw)
        self.assertEqual(out.status,"readiness_unavailable")
        self.launch.assert_not_called()
        wait.assert_not_called()


class TranscriptTests(unittest.TestCase):
    def setUp(self):
        self.settings=SimpleNamespace(character_id="capri",capri_suite_task_plan="ciae-plan-v1")

    def test_owner_transcript_spacing_and_typo(self):
        for suffix in ("jendela nya","jindalanya","jendelanya","aplikasi nya"):
            text="Buka Firefox, lalu besarkan "+suffix+"."
            plan=compile_plan(text)
            self.assertEqual(signature(plan),[{"action":"launch","app":"firefox"},
                                               {"action":"maximize","app":"firefox"}])
            with patch("satou.voice.capri_desktop_suite_voice_h36.capability_answer",return_value=None):
                kind,item=recognize(self.settings,text)
            self.assertEqual((kind,item.tool_id),("run",TOOL))

    def test_unapproved_app_is_not_fuzzy_rewritten(self):
        for target in ("firepog","firebox"):
            text="Buka "+target+", lalu besarkan jendelanya."
            self.assertEqual(signature(compile_plan(text))[0]["app"],target)

    def test_unparsed_compound_returns_local_clarification(self):
        text="Buka Firefox lalu besarkan jendela salah?"
        self.assertIsNotNone(clarify_unparsed(text))
        with patch("satou.voice.capri_desktop_suite_voice_h36.capability_answer",return_value=None):
            result=recognize(self.settings,text)
        self.assertEqual(result[0],"explain")
        self.assertIn("belum ada tindakan",result[1])

    def test_no_automatic_action_without_review(self):
        with patch("satou.voice.capri_desktop_suite_voice_h36.capability_answer",return_value=None):
            recognized=recognize(self.settings,"Buka Firefox lalu besarkan jendela nya")
        with patch("satou.voice.capri_desktop_suite_voice_h36.execute") as dispatch:
            self.assertIsNone(respond(None,recognized,Mock(is_set=lambda:False),confirmed=False,feed=None))
        dispatch.assert_not_called()


if __name__=="__main__":
    unittest.main()
