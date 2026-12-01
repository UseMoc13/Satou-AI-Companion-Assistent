"""No live provider or desktop calls during CIAE regression."""
import io
import json
import unittest
from unittest.mock import Mock,patch
from urllib.error import URLError
from satou.tools.ciae_registered_launch import launch_target
from satou.tools.ciae_registered_window import parse
from satou.providers.ciae_native_proposal_h40 import OLLAMA_MODEL
from satou.tools.ciae_intent_resolver import decode,review,schema,local_signature
from satou.providers.ciae_intent_review_pilot import (
    ROWS,ENDPOINT,TAGS_ENDPOINT,preflight,propose,evaluate,offline_report,app,nav,
)


def wire(steps):
    return json.dumps({"steps":steps})


def response(steps,**extra):
    data={"done":True,"done_reason":"stop","message":{"role":"assistant","content":wire(steps)},**extra}
    stream=Mock()
    stream.status=200
    stream.read.return_value=json.dumps(data).encode()
    cm=Mock()
    cm.__enter__=Mock(return_value=stream)
    cm.__exit__=Mock(return_value=False)
    return cm


class ContractTests(unittest.TestCase):
    def test_fixture_labels_roundtrip(self):
        self.assertEqual(len(ROWS),28)
        self.assertEqual(len({r[0] for r in ROWS}),28)
        for ident,_,_,expected in ROWS:
            with self.subTest(ident=ident):
                rows,command=decode(wire(expected))
                self.assertEqual(rows,expected)
                if expected:
                    self.assertEqual(local_signature(command),expected)
                else:
                    self.assertIsNone(command)

    def test_single_and_multiple_and_abstention_schema(self):
        steps=schema()["properties"]["steps"]
        self.assertEqual((steps["minItems"],steps["maxItems"]),(0,4))
        self.assertEqual(decode(wire([])),([],None))
        self.assertEqual(decode(wire([app("launch","firefox")]))[1],"Buka firefox")

    def test_extra_fields_wrong_types_and_duplicate_keys_rejected(self):
        for raw in ('{"steps":[],"steps":[]}','{"steps":[{"action":"launch","app":null}]}',
                    '{"steps":[{"action":"launch","app":"firefox","path":"C:/x.exe"}]}',
                    '{"steps":[],"execute":true}', '{"steps":NaN}',
                    wire([app("launch","powershell")]),wire([app("launch","C:/foo.exe")]),
                    wire([app("maximize","Firefox")]),wire([app("launch","firefox")]*5)):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    decode(raw)

    def test_navigation_is_final_and_explicit_browser_roundtrips(self):
        with self.assertRaises(ValueError):
            decode(wire([nav("default","youtube"),app("launch","firefox")]))
        rows=[app("launch","firefox"),nav("default","youtube","musik")]
        self.assertEqual(decode(wire(rows))[0],rows)
        with self.assertRaises(ValueError):
            decode(wire([nav("firefox","youtube","musik dan hapus file")]))

    def test_changed_known_intent_not_suggested(self):
        self.assertEqual(review("Buka Firefox",wire([app("launch","discord")])).status,"mismatch")
        self.assertIsNone(review("Buka Firefox",wire([app("launch","discord")])).command)

    def test_paraphrase_needs_new_owner_command(self):
        out=review("Munculin Firefox dong.",wire([app("launch","firefox")]))
        self.assertEqual(out.status,"review_required")
        self.assertEqual(out.command,"Buka firefox")

    def test_negative_and_ambiguous_blocked(self):
        for text in ("Jangan buka Firefox","Buka aplikasi yang tadi","Aku ingin pakai Firefox nanti",
                     "Buka Firefox?","Buka Firefox lalu hapus file"):
            result=review(text,wire([app("launch","firefox")]))
            self.assertEqual(result.status,"blocked")
            self.assertIsNone(result.command)

    def test_unresolved_app_reference_never_becomes_alias(self):
        for suffix in ("yang tadi","yang sebelumnya","yang terakhir","yang barusan","yang sedang aktif","yang aktif"):
            self.assertIsNone(launch_target("Buka aplikasi "+suffix))
            self.assertIsNone(parse("Besarkan "+suffix))
        self.assertIsNone(local_signature("Buka aplikasi yang tadi."))
        self.assertEqual(offline_report()["groups"]["ambiguous"]["unexpected_proposals"],0)

    def test_exact_match_still_only_review(self):
        out=review("Buka Firefox lalu besarkan jendelanya",wire([app("launch","firefox"),app("maximize","firefox")]))
        self.assertEqual(out.status,"matched")
        self.assertIsNotNone(out.command)


class PilotTests(unittest.TestCase):
    def test_offline_report_no_network(self):
        with patch("satou.providers.ciae_intent_review_pilot.build_opener") as send:
            report=offline_report()
        self.assertEqual(report["cases"],28)
        self.assertEqual(report["execution_count"],0)
        send.assert_not_called()

    def test_optin_precedes_payload_and_transport(self):
        send=Mock()
        with self.assertRaises(PermissionError):
            propose("Buka Firefox",transport=send)
        with self.assertRaises(PermissionError):
            evaluate(transport=send)
        send.assert_not_called()

    def test_fixed_loopback_schema_and_no_secrets(self):
        steps=[app("launch","firefox")]
        send=Mock(return_value=response(steps))
        self.assertEqual(decode(propose("Munculin Firefox",opt_in=True,transport=send))[0],steps)
        req=send.call_args.args[0]
        self.assertEqual(req.full_url,ENDPOINT)
        self.assertEqual(send.call_args.kwargs["timeout"],45)
        body=json.loads(req.data)
        self.assertEqual(body["messages"][-1]["content"],"Munculin Firefox")
        self.assertEqual(body["format"],schema())
        self.assertNotIn("Authorization",dict(req.header_items()))
        self.assertNotIn("tools",body)

    def test_incomplete_or_tool_calls_rejected(self):
        for kwargs in ({"done_reason":"length"},{"done":False},
                       {"message":{"role":"assistant","content":wire([]),"tool_calls":[{}]}}):
            with self.assertRaises(ValueError):
                propose("Buka Firefox",opt_in=True,transport=Mock(return_value=response([],**kwargs)))

    def test_balanced_mock_pilot_reports_accuracy_without_echo(self):
        expected={text:steps for _,_,text,steps in ROWS}
        send=Mock(side_effect=lambda req,**kwargs:response(expected[json.loads(req.data)["messages"][-1]["content"]]))
        report=evaluate(opt_in=True,limit=7,transport=send)
        self.assertEqual(report["cases"],7)
        self.assertEqual(report["model_matches"],7)
        self.assertEqual(report["unexpected_proposals"],0)
        self.assertEqual(report["execution_count"],0)
        self.assertEqual(len({r["category"] for r in report["results"]}),7)
        self.assertNotIn("Buka Firefox",json.dumps(report))

    def test_preflight_optin_and_fixed_endpoint(self):
        send=Mock(return_value=response([],models=[{"name":OLLAMA_MODEL},{"name":"private-model"}]))
        with self.assertRaises(PermissionError):
            preflight(transport=send)
        send.assert_not_called()
        result=preflight(opt_in=True,transport=send)
        self.assertEqual(result["status"],"ok")
        self.assertTrue(result["model_installed"])
        req=send.call_args.args[0]
        self.assertEqual(req.full_url,TAGS_ENDPOINT)
        self.assertEqual(req.get_method(),"GET")
        self.assertIsNone(req.data)
        self.assertEqual(send.call_args.kwargs["timeout"],10)
        self.assertNotIn("private-model",json.dumps(result))

    def test_preflight_missing_model_never_downloads(self):
        send=Mock(return_value=response([],models=[{"name":"other-model"}]))
        result=preflight(opt_in=True,transport=send)
        self.assertEqual(result["status"],"model_missing")
        self.assertFalse(result["model_installed"])
        send.assert_called_once()

    def test_preflight_invalid_inventory(self):
        send=Mock(return_value=response([],models=["bad"]))
        self.assertEqual(preflight(opt_in=True,transport=send)["status"],"invalid_response")

    def test_timeout_and_connection_refused_differ(self):
        for exc,expected in ((TimeoutError("private detail"),"provider_timeout"),
                             (URLError(TimeoutError("private detail")),"provider_timeout"),
                             (ConnectionRefusedError("private detail"),"provider_connection_refused"),
                             (URLError(ConnectionRefusedError("private detail")),"provider_connection_refused")):
            with self.subTest(expected=expected):
                send=Mock(side_effect=exc)
                result=evaluate(opt_in=True,limit=14,transport=send,timeout=90)
                self.assertEqual(result["status_counts"],{expected:1})
                self.assertEqual(result["valid_responses"],0)
                self.assertEqual(result["unattempted_cases"],13)
                self.assertIsNone(result["accuracy_valid_only"])
                self.assertEqual(send.call_args.kwargs["timeout"],90)
                self.assertNotIn("private detail",json.dumps(result))
                send.assert_called_once()

    def test_invalid_timeout_rejected_before_transport(self):
        send=Mock()
        for value in (True,14,121,90.0):
            with self.assertRaises(ValueError):
                propose("Buka Firefox",opt_in=True,timeout=value,transport=send)
        send.assert_not_called()

    def test_preflight_connection_error_sanitized(self):
        send=Mock(side_effect=URLError(ConnectionRefusedError("private details")))
        result=preflight(opt_in=True,transport=send)
        self.assertEqual(result["status"],"provider_connection_refused")
        self.assertIsNone(result["model_installed"])
        self.assertNotIn("private details",json.dumps(result))

    def test_provider_unavailable_stops(self):
        send=Mock(side_effect=OSError("private detail"))
        report=evaluate(opt_in=True,transport=send)
        self.assertEqual(report["cases"],1)
        self.assertEqual(report["status_counts"],{"provider_unavailable":1})
        self.assertNotIn("private detail",json.dumps(report))
        send.assert_called_once()


if __name__=="__main__":
    unittest.main()
