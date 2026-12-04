import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


class CapriCtr03RouteAuditTests(unittest.TestCase):
    def test_typed_capri_commands_are_intercepted_before_model_submission(self):
        chat = read("apps/satou-desktop/ChatPanel.cs")
        send = chat[chat.index("private void SendCurrent()"):chat.index("internal static bool IsCatalogCommand")]
        self.assertLess(send.index("avatarCommand(question)"), send.index("SendQuestion(question"))
        avatar = read("apps/satou-desktop/AvatarForm.CapriAvatarCommand.cs")
        route = avatar[avatar.index("private string? TryAvatarChat"):avatar.index("private string AceSettingsCommand")]
        self.assertLess(route.index("TryCapriScreenChat(text)"), route.index("CapriCapabilityIntentPolicy.GestureAction(text)"))
        self.assertLess(route.index("CapriCapabilityIntentPolicy.GestureAction(text)"), route.index("CapriAceWindowControlPolicy.TryParse(text"))

    def test_f8_voice_route_has_separate_local_handlers_before_companion_chat(self):
        engine = read("satou/voice/engine.py")
        start = engine.index("is_capri_tool_trigger")
        ace = engine.index("resolve_avatar_intent", start)
        suite = engine.index("from satou.voice.capri_desktop_suite_voice_h36 import recognize, respond", ace)
        screen = engine.index("from satou.tools.structured_router_s10 import", suite)
        model = engine.index("managed_mic_route", screen)
        self.assertLess(start, ace)
        self.assertLess(ace, suite)
        self.assertLess(suite, screen)
        self.assertLess(screen, model)
        self.assertIn("confirmed_text is None", engine[start:screen])

    def test_h36_voice_suite_requires_f8_and_independent_voice_and_action_grants(self):
        voice = read("satou/voice/capri_desktop_suite_voice_h36.py")
        self.assertIn("confirmed is not True", voice)
        self.assertIn('group_granted(settings,"voice")', voice)
        self.assertIn('mode(settings) != "auto"', voice)
        self.assertIn("not permitted()", voice)
        self.assertIn("reserve_budget(engine,item)", voice)

    def test_typed_tool_router_does_not_consume_voice_origin_ids(self):
        routing = read("satou/voice/capri_local_tool_routing_h36c7b.py")
        self.assertRegex(routing, r'ident\.startswith\(\(\s*"chat-ws-",\s*"chat-voice-"\s*\)\)')
        self.assertIn('feed.publish_chat_backend(ident, "local")', routing)
        self.assertIn("runtime_with_context(settings,text,context)", routing)

    def test_c5_voice_tool_selector_is_not_general_execution_authority(self):
        choice = read("apps/satou-desktop/CapriVoiceToolChoice.cs")
        self.assertIn('"system_status"', choice)
        self.assertIn('"workspace_files"', choice)
        self.assertIn('"agent_desktop_status"', choice)
        self.assertIn('"agent_desktop_notepad_summary"', choice)
        self.assertIn('toolId == "pc_control"', choice)
        chat = read("apps/satou-desktop/ChatPanel.cs")
        self.assertIn("RequestTool(selected)", chat)
        self.assertIn("existing explicit tool approval popup", chat)

    def test_screen_policy_is_closed_and_typed_route_is_local(self):
        policy = read("apps/satou-desktop/CapriScreenCommandPolicy.cs")
        self.assertIn("if (Compound.IsMatch(c)) return Unsupported();", policy)
        self.assertIn('new("capture", "screen", "")', policy)
        self.assertIn('new("capture", "crop", "")', policy)
        chat = read("apps/satou-desktop/ChatPanel.cs")
        self.assertIn("CapriScreenCommandPolicy.Parse(question)", chat)

    def test_suite_catalog_and_deferred_operations_are_explicit(self):
        catalog = read("satou/tools/agent_desktop_suite_catalog_h36.py")
        block = catalog.split("_ROWS = (", 1)[1].split(")\nSPECS", 1)[0]
        ids = re.findall(r'\("(agent_desktop_[a-z0-9_]+)",\s*"([a-z_]+)"', block)
        self.assertEqual(len(ids), 46)
        self.assertEqual(len({name for name, _ in ids}), 46)
        for constant in ("TASK_PLAN_TOOL", "REGISTERED_WINDOW_TOOL", "REGISTERED_LAUNCH_TOOL", "BROWSER_TOOL"):
            self.assertIn(constant, catalog)
        for deferred in ("close-app --force", "raw batch/session/trace/cursor-overlay", "permissions --request"):
            self.assertIn(deferred, catalog)
        adapter = read("satou/tools/agent_desktop_suite_adapter_h36.py")
        self.assertIn("shell=False", adapter)
        self.assertIn("physical_state()", adapter)

    def test_task_plan_preflights_each_step_and_stops_on_uncertain_result(self):
        plan = read("satou/tools/ciae_task_plan.py")
        self.assertIn("MAX_STEPS=4", plan)
        self.assertIn("def preflight(", plan)
        self.assertIn("permission(step) is not True", plan)
        self.assertIn('if data["reason"]!="verified":', plan)
        self.assertIn("Langkah berikutnya tidak dijalankan.", plan)

    def test_browser_route_requires_saved_receipt_for_explicit_browser(self):
        consent = read("satou/tools/capri_local_tool_consent_h36c7b.py")
        self.assertIn("persisted_receipt(settings,plan.browser,root=root)", consent)
        self.assertIn("resolve_approval(settings,plan.browser,root=root", consent)
        self.assertIn("browser_receipt=receipt", consent)
        receipt = read("satou/tools/ciae_browser_receipt_h41.py")
        self.assertIn("def persisted_receipt", receipt)
        self.assertIn("def resolve_approval", receipt)

    def test_gesture_chat_command_is_not_misreported_as_f8_voice_support(self):
        avatar = read("apps/satou-desktop/AvatarForm.CapriAvatarCommand.cs")
        engine = read("satou/voice/engine.py")
        self.assertIn("CapriCapabilityIntentPolicy.GestureAction(text)", avatar)
        self.assertNotIn("CapriCapabilityIntentPolicy.GestureAction", engine)

    def test_retired_facts_callback_removed_and_bulk_audio_is_correlated(self):
        settings = read("apps/satou-desktop/SettingsForm.cs")
        avatar = read("apps/satou-desktop/AvatarForm.cs")
        self.assertNotIn("receiveFacts", settings)
        self.assertNotIn("ApplyFactsResult", settings)
        self.assertNotIn("RequestFacts", avatar)
        self.assertNotIn("ApplyFactsResult", avatar)
        bulk = read("apps/satou-desktop/AvatarForm.CapriAceBulkWindow.cs")
        self.assertIn("aceBulkVoiceBatchId", bulk)
        self.assertIn("run.Id", bulk)
        self.assertIn("ctr-bulk-voice-queued-", bulk)
        self.assertIn("ctr-bulk-voice-requested-", bulk)


if __name__ == "__main__":
    unittest.main()
