import unittest

from satou.tools.ciae_intent_gate_h40 import bind
from satou.tools.agent_desktop_suite_catalog_h36 import request
from satou.tools.ciae_application_preview_h41 import BrowserPlan, app_candidate
from satou.tools.ciae_browser_delivery_h41 import deliver
from satou.control.desktop_input_lock_g7 import InputLockDenied

P="agent_desktop_"


class IntentBindingTests(unittest.TestCase):
    def test_exact_match_and_mismatch(self):
        self.assertEqual(bind("Buka kalkulator",request(P+"launch","calculator")).status,"bound_candidate")
        self.assertEqual(bind("Buka kalkulator",request(P+"launch","notepad")).status,"proposal_mismatch")
        self.assertEqual(bind("Buka kalkulator",None).status,"missing_proposal")

    def test_negation_information_and_unknown_do_not_bind(self):
        action=request(P+"launch","calculator")
        for text,status in (("Jangan buka kalkulator","no_action"),
                            ("Apa fungsi membuka kalkulator?","information_only"),
                            ("Aku mau pakai kalkulator","review_required"),
                            ("Buka itu","review_required"),
                            ("Buka kalkulator lalu lihat UI kalkulator","sequence_review_required")):
            with self.subTest(text=text):
                self.assertEqual(bind(text,action).status,status)

    def test_condition_is_not_silently_removed(self):
        click=request(P+"click","calculator","One")
        result=bind('Klik tombol "One" di kalkulator (display awal 0)',click)
        self.assertEqual(result.status,"condition_review_required")
        self.assertEqual(result.condition,"calculator_display_equals_0")
        self.assertEqual(result.intent,click)
        self.assertEqual(bind("Buka kalkulator jika siap",request(P+"launch","calculator")).status,
                         "condition_review_required")

    def test_quoted_negation_is_data(self):
        text='Tulis di Notepad: "jangan tutup"'
        self.assertEqual(bind(text,request(P+"set_value","notepad","jangan tutup")).status,"bound_candidate")


class BrowserDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.calls=[]
        self.path=r"C:\Program Files\Mozilla Firefox\firefox.exe"
        self.row=app_candidate("firefox.exe",self.path,"hklm_app_paths")
        self.plan=BrowserPlan("firefox","youtube")
        self.kw={"authorize":lambda:True,"platform":"win32","lock":lambda f:f(),
                 "approved_executable":self.path,"inventory":lambda:(self.row,),
                 "identity":lambda p:(p,1),
                 "explicit_open":lambda p,u:self.calls.append((p,u)),
                 "default_open":lambda u:self.calls.append((u,))}

    def run_delivery(self,text="Buka YouTube di Firefox",plan=None,**overrides):
        return deliver(text,self.plan if plan is None else plan,**{**self.kw,**overrides})

    def test_explicit_browser_once_and_unverified(self):
        out=self.run_delivery()
        self.assertEqual(out.status,"delivered_unverified")
        self.assertEqual(self.calls,[(self.path,"https://www.youtube.com/")])

    def test_default_and_no_profile_claim(self):
        out=self.run_delivery("Buka beranda YouTube-ku",BrowserPlan("default","youtube"))
        self.assertEqual(out.status,"delivered_unverified")
        self.assertIn("belum terverifikasi",out.message)
        self.assertEqual(self.calls,[("https://www.youtube.com/",)])

    def test_wrong_intent_no_action(self):
        for text in ("Jangan buka YouTube","Buka Google di Firefox","Buka YouTube di browser"):
            self.assertEqual(self.run_delivery(text).status,"intent_mismatch")
        self.assertFalse(self.calls)

    def test_permission_and_platform_precede_inventory(self):
        def forbidden():
            self.fail("inventory called")
        self.assertEqual(self.run_delivery(authorize=lambda:False,inventory=forbidden).status,"denied")
        self.assertEqual(self.run_delivery(platform="linux",inventory=forbidden).status,"unsupported_platform")
        self.assertFalse(self.calls)

    def test_missing_approval_and_changed_inventory(self):
        self.assertEqual(self.run_delivery(approved_executable=None).status,"approval_required")
        wrong=app_candidate("firefox.exe",r"D:\Apps\firefox.exe","hklm_app_paths")
        self.assertEqual(self.run_delivery(inventory=lambda:(wrong,)).status,"identity_mismatch")
        self.assertEqual(self.run_delivery(inventory=lambda:(self.row,wrong)).status,"ambiguous")
        self.assertFalse(self.calls)

    def test_identity_change_or_revocation_before_dispatch(self):
        values=iter([("old",),("new",)])
        self.assertEqual(self.run_delivery(identity=lambda p:next(values)).status,"identity_mismatch")
        checks=iter([True,True,False])
        self.assertEqual(self.run_delivery(authorize=lambda:next(checks)).status,"denied")
        self.assertFalse(self.calls)

    def test_no_repeat_after_uncertain_delivery(self):
        def fail(path,url):
            self.calls.append((path,url))
            raise OSError("test")
        self.assertEqual(self.run_delivery(explicit_open=fail).status,"delivery_uncertain")
        self.assertEqual(len(self.calls),1)

    def test_lock_denial_no_mutation(self):
        def busy(action):
            raise InputLockDenied("test")
        self.assertEqual(self.run_delivery(lock=busy).status,"desktop_busy")
        self.assertFalse(self.calls)

    def test_revoke_after_dispatch_never_claim_success(self):
        active=[True]
        def send(path,url):
            self.calls.append((path,url))
            active[0]=False
        self.assertEqual(self.run_delivery(authorize=lambda:active[0],explicit_open=send).status,
                         "cancelled_after_dispatch")
        self.assertEqual(len(self.calls),1)


if __name__=="__main__":
    unittest.main()
