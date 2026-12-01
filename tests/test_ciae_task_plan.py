"""CIAE bounded planner, shadow resolver and real permission-gateway regression."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch

from satou.tools.agent_desktop_suite_catalog_h36 import (
    SPECS,GROUPS,PREFIX,group_version,REGISTERED_LAUNCH_TOOL,REGISTERED_WINDOW_TOOL,BROWSER_TOOL,request,
)
from satou.tools.agent_desktop_suite_adapter_h36 import validate_intent,validated_result
from satou.tools.capri_local_tool_consent_h36c7b import MODE,TERMS,VERSION,GRANTS,request_granted,execute
from satou.tools.ciae_launch_list import read_list
from satou.tools.ciae_task_plan import TOOL,compile_plan,classify_plan,run
from satou.tools.ciae_action_registry import catalog,signature,match_proposal,proposal_schema
from satou.tools.ciae_action_feedback import CACHEABLE
from satou.tools.ciae_browser_delivery_h41 import Delivery
from satou.voice.capri_local_tool_routing_h36c7b import runtime_intent,runtime_with_context,reserve_budget,spoken_result
from satou.tools.ciae_working_context import Context


TEXT="Buka Firefox lalu besarkan jendelanya"
BROWSER_TEXT="Capri, buka Firefox, besarkan jendelanya, terus buka YouTube dan cari lagu Mabagal."
VERIFIED={"ok":True,"reason":"verified","message":"fixture"}
UNVERIFIED={"ok":True,"reason":"unverified","message":"fixture"}


class PlanTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        (self.root/"data").mkdir()
        self.path=self.root/"data"/"capri-launch-list.json"
        self.row={"name":"firefox","kind":"app","target":r"C:\Apps\firefox.exe",
                  "digest":"h41-explicit-v1:"+"a"*64}
        self.path.write_text(json.dumps([self.row]),encoding="utf-8")
        self.settings=SimpleNamespace(character_id="capri",assistant_enabled=True,
            capri_agent_desktop_tools_enabled=True,capri_local_tool_mode="auto",
            capri_local_tool_terms=VERSION,capri_launch_list=read_list(self.root),workspace=self.root,
            **{"capri_suite_"+g:group_version(g) for g in GROUPS})
        self.values={MODE:"auto",TERMS:VERSION,**{key:"false" for key,_ in GRANTS.values()},
                     **{PREFIX+v[0]:group_version(g) for g,v in GROUPS.items()}}
        self.save()
        self.dispatch=Mock(return_value=VERIFIED)
        self.cancelled=False
        self.authorized=True

    def save(self):
        (self.root/".env").write_text("\n".join(k+"="+v for k,v in self.values.items()),encoding="utf-8")

    def run_plan(self,text=TEXT,**kwargs):
        opts=dict(root=self.root,authorize=lambda:self.authorized,cancelled=lambda:self.cancelled,
                  permission=lambda step:request_granted(self.settings,step,root=self.root),
                  dispatch=self.dispatch,check=lambda tool,data:validated_result(data))
        return run(self.settings,text,**{**opts,**kwargs})

    def test_compile_explicit_plan_and_contextual_reference(self):
        steps=signature(compile_plan(BROWSER_TEXT))
        self.assertEqual(steps,[{"action":"launch","app":"firefox"},
            {"action":"maximize","app":"firefox"},
            {"action":"navigate","browser":"firefox","site":"youtube","query":"lagu Mabagal"}])
        self.assertTrue(validate_intent(classify_plan(TEXT)))

    def test_unsafe_or_partial_plan_is_never_compiled(self):
        for text in ("Jangan buka Firefox lalu besarkan jendelanya",
                     "Buka Firefox lalu besarkan jendelanya?",
                     "Buka Firefox jika siap lalu minimize Firefox",
                     "Buka Firefox lalu hapus file",
                     "Buka Firefox lalu buka YouTube lalu klik video",
                     "Buka Firefox lalu buka YouTube dan cari lagu dan kirim pesan",
                     "Besarkan jendelanya lalu buka Firefox",
                     "Buka Firefox lalu buka Firefox",
                     "Buka Firefox lalu maximize Firefox lalu minimize Firefox lalu restore Firefox lalu buka YouTube",
                     'Buka Firefox lalu cari "lagu" di YouTube'):
            self.assertIsNone(compile_plan(text),text)

    def test_plan_scope_independent_and_all_child_grants(self):
        intent=classify_plan(TEXT)
        self.assertTrue(request_granted(self.settings,intent,root=self.root))
        for g in ("task_plan","orchestration","app_launch","registered_window","discovery","windows"):
            key=PREFIX+GROUPS[g][0]
            prior=self.values[key]
            self.values[key]="off"
            self.save()
            self.assertFalse(request_granted(self.settings,intent,root=self.root),g)
            self.values[key]=prior
            self.save()

    def test_browser_receipt_required_before_any_step(self):
        self.assertFalse(request_granted(self.settings,classify_plan(BROWSER_TEXT),root=self.root))
        result=self.run_plan(BROWSER_TEXT)
        self.assertFalse(result["ok"])
        self.dispatch.assert_not_called()

    def test_plan_route_optin_and_budget(self):
        intent=classify_plan(TEXT)
        self.assertEqual(runtime_intent(self.settings,TEXT)[0],intent)
        self.assertEqual(runtime_with_context(self.settings,TEXT,Context("chrome","youtube",99))[0],intent)
        engine=SimpleNamespace()
        self.assertTrue(reserve_budget(engine,intent))
        self.assertEqual(engine._capri_suite_runs,2)
        self.settings.capri_suite_task_plan="off"
        self.assertNotEqual(runtime_intent(self.settings,TEXT)[0],intent)

    def test_site_first_context_is_not_a_plan(self):
        item,_,_,contextual=runtime_with_context(self.settings,"Di YouTube, cari lagu mabagal",Context("firefox","youtube",99))
        self.assertEqual(item.tool_id,BROWSER_TOOL)
        self.assertTrue(contextual)

    def test_all_verified_dispatch_once_in_order(self):
        out=self.run_plan()
        self.assertEqual(out["reason"],"verified")
        self.assertEqual([c.args[0].tool_id for c in self.dispatch.call_args_list],
                         [REGISTERED_LAUNCH_TOOL,REGISTERED_WINDOW_TOOL])

    def test_progress_is_bounded_and_before_each_dispatch(self):
        events=[]
        def progress(index,total,tool):
            events.append(("progress",index,total,tool))
        def dispatch(step,stop):
            events.append(("dispatch",step.tool_id))
            return VERIFIED
        result=self.run_plan(progress=progress,dispatch=dispatch)
        self.assertEqual(result["reason"],"verified")
        self.assertEqual(events,[
            ("progress",1,2,REGISTERED_LAUNCH_TOOL),("dispatch",REGISTERED_LAUNCH_TOOL),
            ("progress",2,2,REGISTERED_WINDOW_TOOL),("dispatch",REGISTERED_WINDOW_TOOL)])

    def test_cancel_during_progress_prevents_dispatch(self):
        def progress(index,total,tool):
            self.cancelled=True
        result=self.run_plan(progress=progress)
        self.assertEqual(result["reason"],"cancelled")
        self.dispatch.assert_not_called()

    def test_unverified_intermediate_stops_without_retry(self):
        self.dispatch.return_value=UNVERIFIED
        out=self.run_plan()
        self.assertFalse(out["ok"])
        self.assertIn("1/2",out["message"])
        self.dispatch.assert_called_once()

    def test_final_navigation_unverified_not_claimed_success(self):
        self.dispatch.side_effect=[VERIFIED,VERIFIED,UNVERIFIED]
        with patch("satou.tools.ciae_browser_receipt_h41.persisted_receipt",return_value="fixture"):
            out=self.run_plan(BROWSER_TEXT)
        self.assertEqual(out["reason"],"unverified")
        self.assertIn("2 langkah terverifikasi",out["message"])
        self.assertEqual(self.dispatch.call_count,3)

    def test_missing_app_and_url_never_dispatch(self):
        self.path.write_text("[]",encoding="utf-8")
        self.assertFalse(self.run_plan()["ok"])
        row={"name":"kampus","kind":"url","target":"https://example.org","digest":""}
        self.path.write_text(json.dumps([row]),encoding="utf-8")
        self.settings.capri_launch_list=read_list(self.root)
        self.assertFalse(self.run_plan("Buka kampus lalu minimize kampus")["ok"])
        self.dispatch.assert_not_called()

    def test_revocation_between_steps(self):
        def revoke(step,stop):
            self.path.write_text("[]",encoding="utf-8")
            self.assertTrue(stop())
            return VERIFIED
        self.dispatch.side_effect=revoke
        self.assertFalse(self.run_plan()["ok"])
        self.dispatch.assert_called_once()

    def test_cancel_and_deadline_prevent_second_dispatch(self):
        def cancel(step,stop):
            self.cancelled=True
            self.assertTrue(stop())
            return VERIFIED
        self.dispatch.side_effect=cancel
        self.assertEqual(self.run_plan()["reason"],"cancelled")
        self.dispatch.assert_called_once()
        self.dispatch.reset_mock()
        self.cancelled=False
        self.dispatch.side_effect=None
        self.assertEqual(self.run_plan(clock=Mock(side_effect=[0,46]))["reason"],"cancelled")
        self.dispatch.assert_not_called()

    def test_invalid_result_stops(self):
        self.dispatch.return_value={"ok":True,"reason":"invented","message":"fixture"}
        self.assertFalse(self.run_plan()["ok"])
        self.dispatch.assert_called_once()

    def test_real_gateway_dispatches_only_registered_child_adapters(self):
        intent=classify_plan(TEXT)
        with patch("satou.tools.ciae_registered_launch.execute_registered",
                   return_value=Delivery("window_verified","fixture")) as launch, \
             patch("satou.tools.ciae_registered_window.execute",
                   return_value=Delivery("verified","fixture")) as window:
            out=execute(self.settings,TOOL,root=self.root,intent=intent)
        self.assertEqual(out["reason"],"verified")
        launch.assert_called_once()
        self.assertTrue(launch.call_args.kwargs["planned"])
        window.assert_called_once()

    def test_legacy_sequence_and_direct_native_adapter_cannot_run_plan(self):
        self.assertFalse(validate_intent(request("agent_desktop_sequence",classify_plan(TEXT),request("agent_desktop_wait",1))))
        from satou.tools.agent_desktop_suite_adapter_h36 import execute as direct
        self.assertFalse(direct(classify_plan(TEXT),self.root,lambda:True,platform="win32")["ok"])

    def test_registry_projection_unique_and_no_model_execution(self):
        rows=catalog()
        self.assertEqual(len(rows),len({r.tool_id for r in rows}))
        self.assertTrue(set(SPECS)<=set(r.tool_id for r in rows))
        self.assertFalse(next(r for r in rows if r.tool_id==TOOL).proposal_only)
        self.assertIn("steps",proposal_schema()["properties"])

    def test_shadow_binding_rejects_altered_target_order_and_extra_fields(self):
        plan=signature(compile_plan(TEXT))
        raw=json.dumps({"steps":plan})
        self.assertEqual(match_proposal(TEXT,raw),"matched")
        self.assertEqual(match_proposal("Aku ingin Firefox",raw),"review")
        self.assertEqual(match_proposal(TEXT,json.dumps({"steps":plan[::-1]})),"mismatch")
        self.assertEqual(match_proposal(TEXT,json.dumps({"steps":[{**plan[0],"app":"chrome"},plan[1]]})),"mismatch")
        self.assertEqual(match_proposal(TEXT,json.dumps({"steps":[{**plan[0],"path":"C:/secret"},plan[1]]})),"invalid")
        self.assertEqual(match_proposal(TEXT,'{"steps":[],"steps":[]}'),"invalid")

    def test_completed_plan_remembers_final_browser_not_query(self):
        from satou.tools.ciae_working_context import remember, current, KEY, VERSION as CONTEXT_VERSION
        self.settings.capri_context_route=CONTEXT_VERSION
        self.values[KEY]=CONTEXT_VERSION
        self.save()
        engine=SimpleNamespace(settings=self.settings,_visual_feed=object())
        with patch("satou.settings.ROOT",self.root):
            remember(engine,classify_plan(BROWSER_TEXT),UNVERIFIED,now=10)
            self.assertEqual(current(engine,now=11),Context("firefox","youtube",100))
            self.assertNotIn("Mabagal",repr(engine._ciae_context[2]))
            remember(engine,classify_plan(BROWSER_TEXT),{"ok":False,"reason":"execution_failed","message":"fixture"},now=12)
            self.assertIsNone(current(engine,now=13))

    def test_final_speech_cache_preserves_outcome(self):
        for ok,reason in ((True,"verified"),(True,"unverified"),(False,"execution_failed")):
            msg=spoken_result(TOOL,"private fixture",ok=ok,reason=reason)
            self.assertIn(msg,CACHEABLE)
            self.assertNotIn("private",msg)
        self.assertIn(spoken_result(REGISTERED_WINDOW_TOOL,"private",ok=False,reason="missing"),CACHEABLE)


if __name__=="__main__":
    unittest.main()
