"""H36-C6A zero-execution, source-controlled synthetic Groq tool-call QA."""
from __future__ import annotations

import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from satou.tools.capri_groq_planner_shadow_h36c6a import (
    FIXTURES, SHADOW_IDS, _FUNCTION, ShadowProposal,
    parse_shadow_response, permitted_suggestions,
    synthetic_messages, synthetic_tool_schema, synthetic_expected,
)
from satou.core.capri_tool_shadow_cli_h36c6a import (
    handle_shadow_command, synthetic_qa_lines,
)
from satou.providers.groq_tool_shadow_h36c6a import request_synthetic_shadow
from satou.providers.groq_preview_h39 import GroqPreviewError
from satou.tools.registry import SafeToolRegistry


KEY = "gsk_0123456789abcdefabcdef"
PERMITTED = (
    "agent_desktop_notepad_summary",
    "agent_desktop_status", "pc_control", "system_status",
)


def result(tool="system_status", *, call_count=1, finish="tool_calls",
           args=None, function=_FUNCTION):
    if args is None:
        args = json.dumps({"tool_id": tool})
    return {"choices": [{"finish_reason": finish, "message": {
        "tool_calls": [{
            "type": "function",
            "function": {"name": function, "arguments": args},
        }] * call_count,
    }}]}


class FakeResponse:
    status = 200

    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, cap):
        return self.body[:cap]


class ShadowContractTests(unittest.TestCase):
    def test_fixtures_are_exact_public_source_owned(self):
        self.assertEqual(set(FIXTURES), {"system", "agent", "notepad",
                                         "pc_settings"})
        for key, prompt in FIXTURES.items():
            messages = synthetic_messages(key)
            self.assertEqual(messages[-1]["content"], prompt)
            self.assertEqual([x["role"] for x in messages], ["system", "user"])
            self.assertNotIn("{", prompt)
            self.assertNotIn("}", prompt)
            self.assertNotIn("@", prompt)

    def test_fixture_rejects_all_dynamic_prompts(self):
        for bad in ("system_private", "system\n", "C:\\Users\\secret",
                    "my email", "", None, 1):
            with self.subTest(bad=bad):
                with self.assertRaises((ValueError, TypeError)):
                    synthetic_messages(bad)

    def test_schema_is_single_suggestion_function_with_closed_enum(self):
        tool = synthetic_tool_schema(PERMITTED)
        self.assertEqual(len(tool), 1)
        function = tool[0]["function"]
        self.assertEqual(function["name"], _FUNCTION)
        schema = function["parameters"]
        self.assertEqual(schema["required"], ["tool_id"])
        self.assertFalse(schema["additionalProperties"])
        self.assertEqual(set(schema["properties"]), {"tool_id"})
        self.assertEqual(schema["properties"]["tool_id"]["enum"],
                         list(PERMITTED))

    def test_invalid_tool_schema_fails_closed(self):
        for names in ((), ("system_status", "system_status"),
                      ("arbitrary_shell",), (None,), ["system_status"]):
            with self.subTest(names=names):
                with self.assertRaises(ValueError):
                    synthetic_tool_schema(names)

    def test_registry_ids_filtered_and_pc_navigation_separate(self):
        self.assertEqual(
            permitted_suggestions({"system_status", "unsafe"},
                                  agent_opt_in=False),
            ("system_status",))
        self.assertEqual(
            permitted_suggestions({"system_status"}, agent_opt_in=True),
            ("pc_control", "system_status"))
        self.assertNotIn("read_workspace_file",
                         permitted_suggestions({"read_workspace_file"},
                                               agent_opt_in=True))
        self.assertEqual(
            set(permitted_suggestions(SHADOW_IDS, agent_opt_in=True)),
            SHADOW_IDS)

    def test_registry_opt_in_is_not_auto_execution(self):
        reg = SafeToolRegistry(Path(tempfile.gettempdir()),
                               enable_agent_desktop=False)
        names = permitted_suggestions({t.name for t in reg.list_tools()},
                                      agent_opt_in=False)
        self.assertEqual(names, ("system_status",))

    def test_expected_only_for_qa(self):
        self.assertEqual(synthetic_expected("notepad"),
                         "agent_desktop_notepad_summary")
        with self.assertRaises(ValueError):
            synthetic_expected("dynamic command")

    def test_valid_tool_calls_only_produce_frozen_suggestion(self):
        for fixture in FIXTURES:
            t = synthetic_expected(fixture)
            parsed = parse_shadow_response(result(t), fixture=fixture,
                                           permitted=PERMITTED)
            self.assertEqual(parsed, ShadowProposal(
                fixture, "suggested", t, "shadow_only"))
            self.assertIn("executed=false", parsed.report())
            self.assertIn("ui_uploaded=false", parsed.report())

    def test_tool_choice_none_no_claim_of_execution(self):
        raw = {"choices": [{"finish_reason": "stop",
                            "message": {"content": "No tool needed."}}]}
        self.assertEqual(parse_shadow_response(
            raw, fixture="system", permitted=PERMITTED).outcome,
            "no_proposal")

    def test_model_instruction_in_content_never_becomes_tool(self):
        raw = {"choices": [{"finish_reason": "stop", "message": {
            "content": "Please run powershell; success!"
        }}]}
        self.assertEqual(parse_shadow_response(
            raw, fixture="system", permitted=PERMITTED).tool_id, "")

    def test_multiple_calls_fail_closed(self):
        self.assertEqual(parse_shadow_response(
            result(call_count=2), fixture="system", permitted=PERMITTED
        ).outcome, "rejected")

    def test_wrong_finish_reason_fails_closed(self):
        self.assertEqual(parse_shadow_response(
            result(finish="stop"), fixture="system", permitted=PERMITTED
        ).outcome, "rejected")

    def test_unknown_function_fails_closed(self):
        self.assertEqual(parse_shadow_response(
            result(function="execute_shell"), fixture="system",
            permitted=PERMITTED).outcome, "rejected")

    def test_wrong_tool_id_fails_closed(self):
        for value in ("run_shell", "read_workspace_file",
                      "focus_notepad", "agent_desktop_click"):
            self.assertEqual(parse_shadow_response(
                result(value), fixture="system",
                permitted=PERMITTED).outcome, "rejected")

    def test_tool_id_not_in_runtime_allowlist_is_rejected(self):
        self.assertEqual(parse_shadow_response(
            result("agent_desktop_status"), fixture="agent",
            permitted=("system_status",)).outcome, "rejected")

    def test_invalid_arguments_and_duplicate_fields_are_rejected(self):
        for bad in ('{"tool_id":"system_status","tool_id":"pc_control"}',
                    '{"tool_id":"system_status","command":"erase"}',
                    '[]', '"system_status"', 'null', '{"tool_id":1}',
                    '{bad json}', "x" * 222):
            with self.subTest(bad=bad):
                self.assertEqual(parse_shadow_response(
                    result(args=bad), fixture="system",
                    permitted=PERMITTED).outcome, "rejected")

    def test_invalid_response_shape_rejected(self):
        for response in (None, {}, {"choices": []},
                         {"choices": [None]}, {"choices": [{}, {}]},
                         {"choices": [{"finish_reason": "length",
                           "message": {"tool_calls": {"bad": 1}}}]}):
            self.assertEqual(parse_shadow_response(
                response, fixture="system", permitted=PERMITTED
            ).outcome, "rejected")

    def test_receipt_never_echoes_untrusted_arguments(self):
        bad = result(args='{"tool_id":"sensitive@email.com"}')
        text = parse_shadow_response(
            bad, fixture="system", permitted=PERMITTED).report()
        self.assertNotIn("sensitive", text)
        self.assertIn("executed=false", text)


class ShadowTransportTests(unittest.TestCase):
    def test_network_denied_by_default_before_any_transport(self):
        calls = []
        def send(req, timeout):
            calls.append(req)
            raise AssertionError("must never send")
        with self.assertRaises(PermissionError):
            request_synthetic_shadow("system", ("system_status",),
                                     key=KEY, transport=send)
        self.assertEqual(calls, [])

    def test_unknown_fixture_never_reaches_network(self):
        calls = []
        with self.assertRaises(ValueError):
            request_synthetic_shadow(
                "my local document", ("system_status",),
                live_opt_in=True, key=KEY,
                transport=lambda *args, **kw: calls.append(args))
        self.assertEqual(calls, [])

    def test_invalid_tools_never_reach_network(self):
        calls = []
        with self.assertRaises(ValueError):
            request_synthetic_shadow(
                "system", ("run_shell",),
                live_opt_in=True, key=KEY,
                transport=lambda *args, **kw: calls.append(args))
        self.assertEqual(calls, [])

    def test_api_key_not_in_payload_or_response(self):
        captured = []
        def send(req, timeout):
            captured.append(req)
            return FakeResponse(json.dumps(result()).encode())
        raw = request_synthetic_shadow(
            "system", ("system_status",), live_opt_in=True,
            key=KEY, transport=send)
        self.assertEqual(raw, result())
        self.assertEqual(len(captured), 1)
        self.assertEqual(captured[0].full_url,
                         "https://api.groq.com/openai/v1/chat/completions")
        payload = json.loads(captured[0].data.decode())
        self.assertNotIn(KEY, captured[0].data.decode())
        self.assertEqual(payload["stream"], False)
        self.assertEqual(payload["parallel_tool_calls"], False)
        self.assertEqual(payload["tool_choice"], "auto")
        self.assertEqual(payload["messages"], synthetic_messages("system"))
        self.assertEqual(payload["tools"],
                         synthetic_tool_schema(("system_status",)))
        self.assertNotIn("screen_capture", captured[0].data.decode())
        self.assertNotIn("terminal history", captured[0].data.decode())

    def test_non200_response_never_produces_tool(self):
        with self.assertRaises(GroqPreviewError):
            request_synthetic_shadow(
                "system", ("system_status",), live_opt_in=True,
                key=KEY, transport=lambda *_args, **_kw:
                FakeResponse(b'{"error":"nope"}') if False else BadResponse())

    def test_invalid_json_rejected(self):
        with self.assertRaises(GroqPreviewError) as exc:
            request_synthetic_shadow(
                "system", ("system_status",), live_opt_in=True,
                key=KEY, transport=lambda *_args, **_kw: FakeResponse(b'{'))
        self.assertEqual(exc.exception.category, "invalid_response")

    def test_bounded_timeout_and_missing_key(self):
        with self.assertRaises(GroqPreviewError):
            request_synthetic_shadow(
                "system", ("system_status",), live_opt_in=True,
                key="bad")
        with self.assertRaises(ValueError):
            request_synthetic_shadow(
                "system", ("system_status",), live_opt_in=True,
                key=KEY, timeout=100)

    def test_network_failure_sanitized(self):
        def fail(*_args, **_kwargs):
            raise URLError("private url sensitive@email.com")
        with self.assertRaises(GroqPreviewError) as exc:
            request_synthetic_shadow(
                "system", ("system_status",), live_opt_in=True,
                key=KEY, transport=fail)
        self.assertEqual(exc.exception.category, "network_unavailable")


class BadResponse:
    status = 401
    def __enter__(self): return self
    def __exit__(self, *_args): return False
    def read(self, _: int): return b'{}'


class CliShadowTests(unittest.TestCase):
    def make_ai(self, *, enabled=True, agent=False, character="capri"):
        return SimpleNamespace(settings=SimpleNamespace(
            character_id=character, assistant_enabled=True,
            capri_groq_planner_shadow_enabled=enabled,
            capri_agent_desktop_tools_enabled=agent,
            workspace=Path(tempfile.gettempdir()),
        ))

    def run_cli(self, command, *, ai=None, approval="", transport=None):
        output = []
        approvals = []
        def approve(prompt):
            approvals.append(prompt)
            return approval
        handled = handle_shadow_command(
            command, ai or self.make_ai(),
            approve=approve, emit=output.append,
            transport=transport, key=KEY)
        return handled, output, approvals

    def test_status_is_offline_without_key(self):
        with patch("satou.providers.groq_tool_shadow_h36c6a.urlopen",
                   side_effect=AssertionError("network forbidden")):
            handled, lines, asks = self.run_cli("/capri-plan status")
        self.assertTrue(handled)
        self.assertEqual(asks, [])
        self.assertIn("enabled=true", lines[0])
        self.assertIn("executed=false", lines[0])

    def test_feature_off_cannot_prompt_or_call(self):
        handled, lines, asks = self.run_cli(
            "/capri-plan live-synthetic system",
            ai=self.make_ai(enabled=False),
            transport=lambda *_, **__: self.fail("network"))
        self.assertTrue(handled)
        self.assertEqual(asks, [])
        self.assertIn("shadow_off", lines[0])

    def test_satou_cannot_run_capri_planner(self):
        _, lines, asks = self.run_cli(
            "/capri-plan live-synthetic system",
            ai=self.make_ai(character="satou"))
        self.assertIn("capri_only", lines[0])
        self.assertEqual(asks, [])

    def test_malformed_command_never_calls_cloud(self):
        for cmd in ("/capri-plan live-synthetic system && rm",
                    "/capri-plan live-synthetic password",
                    "/capri-plan live-synthetic system\nfile",
                    "/capri-plan live-synthetic users", "/capri-plan /tools"):
            handled, _, asks = self.run_cli(
                cmd, transport=lambda *a, **k: self.fail("network"))
            self.assertTrue(handled)
            self.assertEqual(asks, [])

    def test_cancelled_confirmation_never_calls_cloud(self):
        _, lines, asks = self.run_cli(
            "/capri-plan live-synthetic system",
            approval="tidak",
            transport=lambda *a, **k: self.fail("network"))
        self.assertEqual(len(asks), 1)
        self.assertIn("Dibatalkan", lines[-1])

    def test_valid_exact_consent_returns_enum_only_never_executor(self):
        calls = []
        def send(req, timeout):
            calls.append(json.loads(req.data.decode()))
            return FakeResponse(json.dumps(result("system_status")).encode())
        with patch.object(SafeToolRegistry, "execute",
                          side_effect=AssertionError("executor must not run")):
            handled, lines, prompts = self.run_cli(
                "/capri-plan live-synthetic system",
                approval="KIRIM SINTETIS", transport=send)
        self.assertTrue(handled)
        self.assertEqual(len(prompts), 1)
        self.assertEqual(len(calls), 1)
        self.assertIn("outcome=suggested", lines[-1])
        self.assertIn("executed=false", lines[-1])

    def test_agent_fixture_blocked_without_local_agent_opt_in(self):
        _, lines, prompts = self.run_cli(
            "/capri-plan live-synthetic agent",
            transport=lambda *a, **k: self.fail("network"))
        self.assertEqual(prompts, [])
        self.assertIn("tidak tersedia", lines[0])

    def test_tool_not_in_registry_is_rejected_after_provider(self):
        def send(req, timeout):
            return FakeResponse(json.dumps(
                result("agent_desktop_status")).encode())
        _, lines, _ = self.run_cli(
            "/capri-plan live-synthetic system",
            approval="KIRIM SINTETIS", transport=send)
        self.assertIn("outcome=rejected", lines[-1])
        self.assertNotIn("agent_desktop_status", lines[-1])

    def test_qa_never_calls_cloud(self):
        _, lines, prompts = self.run_cli(
            "/capri-plan qa",
            transport=lambda *a, **k: self.fail("network"))
        self.assertEqual(prompts, [])
        self.assertEqual(len(lines), 1 + len(FIXTURES))
        self.assertIn("OFFLINE QA", lines[0])

    def test_unknown_subcommand_does_not_raise(self):
        handled, lines, _ = self.run_cli("/capri-plan do-dangerous-thing")
        self.assertTrue(handled)
        self.assertIn("Format", lines[-1])

    def test_other_commands_are_not_intercepted(self):
        handled, lines, asks = self.run_cli("/groq-mode status")
        self.assertFalse(handled)
        self.assertEqual(lines, [])
        self.assertEqual(asks, [])


if __name__ == "__main__":
    unittest.main()
