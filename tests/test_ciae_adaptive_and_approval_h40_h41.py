"""Offline adaptive routing and isolated H41 approval regression tests."""
import unittest

from satou.tools.ciae_adaptive_router_h40 import route
from satou.tools.ciae_adaptive_eval_h40 import CASES, evaluate
from satou.tools.ciae_application_preview_h41 import app_candidate
from satou.tools.ciae_app_approval_h41 import (
    issue_approval, launch_approved, deliver_approved_browser, launch_name,
)


class AdaptiveTests(unittest.TestCase):
    def test_contrast_fixture(self):
        report=evaluate()
        self.assertEqual(report["cases"],36)
        self.assertEqual(report["matches"],36,report["results"])
        self.assertEqual(report["unexpected_fast_candidates"],0)
        self.assertEqual(report["execution_count"],0)
        self.assertEqual(report["network_count"],0)
        self.assertEqual(len({c.text for c in CASES}),36)

    def test_sensitive_and_unsupported_targets_not_fast(self):
        for text in ("Fokus ke cmd","Buka aplikasi Discord","Screenshot Paint",
                     "Tulis di Notepad: \"jangan buka Paint\"","Buka Paint?"):
            with self.subTest(text=text):
                self.assertIsNone(route(text).intent)

    def test_contrast_negation_and_conditions(self):
        for text in ("Jgn buka Paint","Tidak perlu buka Paint","Buka Paint seandainya siap",
                     "Buka Paint setelah aku bilang","Buka Paint jika siap"):
            with self.subTest(text=text):
                self.assertIn(route(text).lane,("no_action","review"))
                self.assertIsNone(route(text).intent)


class ApprovalTests(unittest.TestCase):
    def setUp(self):
        self.app=app_candidate("musicplayer.exe",r"C:\Apps\musicplayer.exe","hklm_app_paths")
        self.browser=app_candidate("firefox.exe",r"C:\Apps\firefox.exe","hklm_app_paths")
        self.rows=(self.app,self.browser)
        self.calls=[]
        self.allowed=True
        self.fingerprint=("identity",1)
        self.common={"authorize":lambda:self.allowed,"inventory":lambda:self.rows,
                     "identity":lambda p:self.fingerprint,"platform":"win32"}
        self.app_receipt=self.approve(self.app,"launch")
        self.browser_receipt=self.approve(self.browser,"browser")

    def approve(self,app,scope,**kwargs):
        return issue_approval(app,scope=scope,**{**self.common,"confirmed":True,**kwargs})

    def start(self,text="Buka aplikasi musicplayer",**kwargs):
        return launch_approved(text,**{**self.common,"receipt":self.app_receipt,
                               "lock":lambda f:f(),"launch":self.calls.append,**kwargs})

    def browse(self,text="Buka YouTube di Firefox",**kwargs):
        return deliver_approved_browser(text,**{**self.common,"receipt":self.browser_receipt,
                                "lock":lambda f:f(),"explicit_open":lambda p,u:self.calls.append((p,u)),
                                **kwargs})

    def test_approval_requires_confirmation_and_authorization(self):
        self.assertIsNone(self.approve(self.app,"launch",confirmed=False))
        self.assertIsNone(self.approve(self.app,"launch",authorize=lambda:False))
        self.assertIsNone(self.approve(self.app,"launch",platform="linux"))
        self.assertIsNone(self.approve(self.app,"browser"))
        self.assertIsNone(self.approve(self.browser,"launch"))
        self.assertFalse(self.calls)

    def test_approval_rejects_ambiguous_inventory_and_shell(self):
        other=app_candidate("musicplayer.exe",r"D:\Apps\musicplayer.exe","hkcu_app_paths")
        self.assertIsNone(self.approve(self.app,"launch",inventory=lambda:(self.app,other)))
        shell=app_candidate("cmd.exe",r"C:\Windows\System32\cmd.exe","hklm_app_paths")
        self.assertIsNone(self.approve(shell,"launch",inventory=lambda:(shell,)))
        self.assertFalse(self.calls)

    def test_launch_matches_exact_request_and_no_args(self):
        self.assertIsNotNone(self.app_receipt)
        self.assertEqual(self.start().status,"delivered_unverified")
        self.assertEqual(self.calls,[self.app.executable])

    def test_no_launch_for_wrong_scope_or_request(self):
        self.assertEqual(self.start(receipt=self.browser_receipt).status,"approval_required")
        self.assertEqual(self.start("Buka aplikasi other").status,"approval_required")
        for text in ("Buka aplikasi musicplayer?", "Buka aplikasi musicplayer dan Paint",
                     r"Buka aplikasi C:\Apps\musicplayer.exe","Jangan buka aplikasi musicplayer",
                     "Buka aplikasi cmd"):
            self.assertIsNone(launch_name(text))
            self.assertEqual(self.start(text).status,"intent_mismatch")
        self.assertFalse(self.calls)

    def test_changed_identity_after_approval_blocks(self):
        self.fingerprint=("identity",2)
        self.assertNotEqual(self.start().status,"delivered_unverified")
        self.assertNotEqual(self.browse().status,"delivered_unverified")
        self.assertFalse(self.calls)

    def test_revocation_blocks_both(self):
        self.allowed=False
        self.assertEqual(self.start().status,"denied")
        self.assertEqual(self.browse().status,"denied")
        self.assertFalse(self.calls)

    def test_uncertain_launch_not_retried(self):
        def fail(path):
            self.calls.append(path)
            raise OSError("fixture")
        self.assertEqual(self.start(launch=fail).status,"delivery_uncertain")
        self.assertEqual(len(self.calls),1)

    def test_explicit_browser_exact_approval(self):
        self.assertEqual(self.browse().status,"delivered_unverified")
        self.assertEqual(self.calls,[(self.browser.executable,"https://www.youtube.com/")])
        self.assertEqual(self.browse("Buka YouTube di Chrome").status,"approval_required")
        self.assertEqual(self.browse("Buka YouTube di browser").status,"approval_required")
        self.assertEqual(len(self.calls),1)


if __name__=="__main__":
    unittest.main()
