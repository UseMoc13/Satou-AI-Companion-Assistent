import json
import unittest
from unittest.mock import patch

from satou.tools.agent_desktop_suite_catalog_h36 import SPECS
from satou.tools.ciae_tool_catalog_h40 import catalog, schema, decode, shortlist
from satou.tools.ciae_retrieval_benchmark_h40 import compare
from satou.providers.ciae_native_proposal_h40 import fixture_payload, parse_reply

from satou.providers.ciae_model_benchmark_h40 import request_fixture, evaluate

P = "agent_desktop_"


def groq(name, args, finish="tool_calls"):
    return json.dumps({"choices":[{"finish_reason":finish,"message":{
        "role":"assistant","tool_calls":[{"type":"function","function":{
            "name":name,"arguments":args}}]}}]})


def ollama(name, args):
    return json.dumps({"done":True,"done_reason":"stop","message":{
        "role":"assistant","tool_calls":[{"function":{"name":name,"arguments":args}}]}})


class CatalogTests(unittest.TestCase):
    def test_all_single_step_specs_projected(self):
        ids={entry.tool_id for entry in catalog()}
        self.assertEqual(ids,set(SPECS)-{P+"sequence",P+"browser_navigate",P+"registered_launch",P+"registered_window",P+"task_plan"})
        for name in ids:
            definition=schema(name)["function"]["parameters"]
            self.assertFalse(definition["additionalProperties"])
            self.assertEqual(set(definition["required"]),set(definition["properties"]))

    def test_schema_is_independent(self):
        first=schema(P+"launch")
        first["function"]["parameters"]["properties"]["app"]["enum"].append("malicious")
        self.assertNotIn("malicious",schema(P+"launch")["function"]["parameters"]["properties"]["app"]["enum"])

    def test_exact_arguments_and_types(self):
        name=P+"resize_window"
        self.assertEqual(decode(name,{"height":600,"width":800,"app":"notepad"},(name,)).args,
                         ("notepad",800,600))
        for args in ({"app":"notepad","width":True,"height":600},
                     {"app":"notepad","width":800,"height":0},
                     {"app":"notepad","width":800,"height":600,"extra":1}):
            with self.assertRaises(ValueError):
                decode(name,args,(name,))

    def test_scope_enum_and_protected_target(self):
        for name,args in ((P+"launch",{"app":"powershell"}),
                          (P+"snapshot",{"app":"capri"}),
                          (P+"type",{"app":"calculator","text":"test"}),
                          (P+"press",{"app":"notepad","key":"ctrl+s"}),
                          (P+"set_value",{"app":"notepad","text":"x\n"})):
            with self.assertRaises(ValueError):
                decode(name,args,(name,))

    def test_shortlist_bounded_deterministic(self):
        a=shortlist("Baca isi Notepad",k=6)
        self.assertEqual(a,shortlist("Baca isi Notepad",k=6))
        self.assertLessEqual(len(a),6)
        self.assertIn(P+"read_notepad",{name for name,_ in a})
        self.assertTrue(all(0 < score <= 1.000001 for _,score in a))

    def test_known_limitation_not_default_candidate(self):
        self.assertNotIn(P+"list_notifications",{name for name,_ in shortlist("Baca notifikasi",k=12)})
        self.assertIn(P+"list_notifications",{name for name,_ in shortlist("Baca notifikasi",k=12,include_limited=True)})

    def test_no_execution_or_network_in_benchmark(self):
        report=compare()
        self.assertEqual(report["execution_count"],0)
        self.assertEqual(report["network_count"],0)
        self.assertEqual(report["rules"]["cases"],32)
        self.assertEqual(len(report["retrieval"]),2)
        for row in report["retrieval"]:
            self.assertLessEqual(row["top_1"],row["recall_at_6"])
            self.assertLessEqual(row["recall_at_6"],row["cases"])


class ProviderTests(unittest.TestCase):
    def test_only_source_fixture_inputs(self):
        with self.assertRaises(ValueError):
            fixture_payload("arbitrary private chat","groq")
        for provider in ("groq","ollama"):
            body, allowed=fixture_payload("D01",provider)
            self.assertEqual(body["messages"][1]["content"],"Buka kalkulator")
            self.assertLessEqual(len(allowed),6)
            self.assertEqual(tuple(x["function"]["name"] for x in body["tools"]),allowed)
            self.assertFalse(body["stream"])

    def test_valid_native_formats(self):
        name=P+"launch"
        a=parse_reply(groq(name,'{"app":"calculator"}'),"groq",(name,))
        b=parse_reply(ollama(name,{"app":"calculator"}),"ollama",(name,))
        self.assertEqual(a,b)
        self.assertEqual(a.args,("calculator",))

    def test_duplicate_keys_and_wrong_types_rejected(self):
        name=P+"launch"
        for args in ('{"app":"calculator","app":"notepad"}','{"app":true}',
                     '{"app":"calculator","extra":null}','{"app":"calculator","x":NaN}'):
            with self.assertRaises(ValueError):
                parse_reply(groq(name,args),"groq",(name,))

    def test_no_call_content_is_not_a_command(self):
        raw=json.dumps({"choices":[{"finish_reason":"stop","message":{
            "role":"assistant","content":'{"name":"agent_desktop_launch","arguments":{"app":"calculator"}}'}}]})
        self.assertIsNone(parse_reply(raw,"groq",(P+"launch",)))

    def test_wrong_tool_and_incomplete_reply_rejected(self):
        name=P+"launch"
        for raw,provider,allowed in (
            (groq(name,'{"app":"calculator"}'),"groq",(P+"snapshot",)),
            (groq(name,'{"app":"calculator"}',"length"),"groq",(name,)),
            (groq(name,'{"app":"calculator"}',"stop"),"groq",(name,)),
            (json.dumps({"done":False}),"ollama",(name,)),
        ):
            with self.assertRaises(ValueError):
                parse_reply(raw,provider,allowed)

    def test_parallel_call_rejected(self):
        name=P+"launch"
        raw=json.loads(groq(name,'{"app":"calculator"}'))
        calls=raw["choices"][0]["message"]["tool_calls"]
        calls.append(calls[0])
        with self.assertRaises(ValueError):
            parse_reply(json.dumps(raw),"groq",(name,))


class TransportTests(unittest.TestCase):
    def test_opt_in_and_fixture_check_before_transport(self):
        def forbidden(*args,**kwargs):
            self.fail("transport called")
        with self.assertRaises(PermissionError):
            request_fixture("D01","groq",transport=forbidden)
        with self.assertRaises(ValueError):
            request_fixture("private user input","groq",opt_in=True,transport=forbidden)
        with self.assertRaises(PermissionError):
            evaluate("ollama",transport=forbidden)

    def test_fixed_endpoints_and_redacted_summary(self):
        calls=[]
        class Response:
            status=200
            def __enter__(self):
                return self
            def __exit__(self,*args):
                return False
            def read(self,limit):
                return groq(P+"launch",'{"app":"calculator"}').encode()
        def send(req,timeout):
            calls.append((req,timeout))
            return Response()
        with patch.dict("os.environ",{"GROQ_API_KEY":"gsk_synthetic_fixture_key_not_real"}):
            out=evaluate("groq",opt_in=True,limit=1,transport=send)
        self.assertEqual(out["matches"],1)
        self.assertEqual(out["execution_count"],0)
        self.assertEqual(len(calls),1)
        self.assertEqual(calls[0][0].full_url,"https://api.groq.com/openai/v1/chat/completions")
        self.assertEqual(calls[0][1],30)
        self.assertNotIn("gsk_",json.dumps(out))
        self.assertNotIn("calculator",json.dumps(out))


if __name__ == "__main__":
    unittest.main()
