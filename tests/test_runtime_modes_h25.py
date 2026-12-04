"""Assistant/Companion switches through terminal, voice, and chat entry points."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from satou import cli
from satou.core.assistant import Assistant
from satou.core.character_session import configure_character
from satou.memory.character_context import CharacterContext
from satou.settings import Settings
from satou.tools.registry import SafeToolRegistry
from satou.tools.structured_router_s10 import StructuredRoute
from satou.voice.engine import VoiceEngine


class RuntimeModeTests(unittest.TestCase):
    def test_modes_allow_all_four_combinations(self):
        for tools, companion in ((True, True), (True, False), (False, True), (False, False)):
            with self.subTest(tools=tools, companion=companion), TemporaryDirectory() as folder:
                settings = configure_character(Settings(
                    data_dir=Path(folder), assistant_enabled=tools, companion_enabled=companion,
                    profile=False, conversation_log=False, enable_cloud=False,
                ), "capri")
                assistant = Assistant(settings)
                assistant.local = Mock()
                assistant.local.chat.return_value = "Jawaban biasa."
                assistant.local.chat_stream.return_value = iter(["Jawaban streaming."])

                answer, backend = assistant.reply("Berapa 2 ditambah 2?")
                self.assertEqual(backend, "arithmetic" if tools else "chat")
                if tools:
                    self.assertIn("4", answer)
                else:
                    assistant.local.chat.assert_called_once()

                assistant.reply("Uraikan secara sederhana apa itu abstraksi.")
                prompt = assistant.local.chat.call_args.args[1][0]["content"]
                self.assertEqual("Gaya komunikasi: " in prompt, companion)
                self.assertEqual("Tool aplikasi dinonaktifkan" in prompt, not tools)
                streamed = "".join(assistant.reply_stream("Berapa 8 ditambah 1?"))
                if tools:
                    self.assertIn("9", streamed)
                    assistant.local.chat_stream.assert_not_called()
                else:
                    self.assertEqual(streamed, "Jawaban streaming.")

    def test_companion_off_pauses_existing_history_and_automatic_memory(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            context = CharacterContext(root / "character_context.db")
            for character in ("satou", "capri"):
                context.configure(character, True)
                context.append(character, "Jadwal latihan kemarin pukul enam.", "Baik.")
            settings = configure_character(Settings(
                data_dir=root, companion_enabled=False, companion_auto_capture=True,
                memory_suggest_enabled=True, memory_conversational_enabled=True,
                topic_tracking_enabled=True, perception_enabled=True, initiative_mode="gentle",
                profile=False, conversation_log=False, enable_cloud=False,
            ), "satou")
            assistant = Assistant(settings)
            assistant.local = Mock()
            assistant.local.chat.return_value = "Baik."
            self.assertEqual(assistant.history, [])
            self.assertEqual(assistant._initiative_mode(), "off")

            assistant.reply("Saya suka bersepeda.")
            assistant.reply("Masih inget jadwal latihan?")
            self.assertEqual(assistant.local.chat.call_count, 2)
            self.assertNotIn("pukul enam", str(assistant.local.chat.call_args.args[1]))
            self.assertEqual(len(context.history("satou")), 2)
            self.assertFalse((root / "topic_engagement.db").exists())
            self.assertIsNone(assistant._suggestion_store)
            self.assertIn("asisten AI desktop", assistant.reply("Siapa kamu?")[0])
            self.assertEqual(assistant.prepare_character_switch("capri")[2], [])

            restored = Assistant(replace(settings, companion_enabled=True))
            self.assertEqual(restored.history, context.history("satou"))
            self.assertIn("pukul enam", restored.reply("Masih inget jadwal latihan?")[0])

    def test_disabled_assistant_blocks_commands_before_approval_or_execution(self):
        assistant = SimpleNamespace(settings=SimpleNamespace(assistant_enabled=False))
        commands = [
            '/tool system_status', '/ask cek status komputer', '/route Cari tombol Save',
            '/screen capture', '/screen find-text Save', '/search Python', '/research Python',
            '/knowledge-index', '/research-local job-1', '/open https://example.com',
            '/app notepad', '/read notes.txt',
        ]
        with (
            patch("builtins.input") as approval,
            patch.object(SafeToolRegistry, "execute") as execute,
            patch("builtins.print") as output,
        ):
            for command in commands:
                with self.subTest(command=command):
                    self.assertTrue(cli.handle_command(command, assistant))
        self.assertEqual(output.call_count, len(commands))
        self.assertTrue(all("Mode Assistant nonaktif" in call.args[0] for call in output.call_args_list))
        approval.assert_not_called()
        execute.assert_not_called()
        self.assertFalse(cli.handle_command("/exit", assistant))

    def test_disabled_assistant_skips_screen_and_automatic_web_routing(self):
        with TemporaryDirectory() as folder:
            settings = SimpleNamespace(
                assistant_enabled=False, character_id="", workspace=Path(folder), name="Satou",
                screen_natural_language_enabled=True, screen_local_intent_enabled=True,
                web_search_mode="manual", web_router_mode="smart",
            )
            assistant = SimpleNamespace(
                settings=settings, reply=Mock(return_value=("Balasan chat.", "chat")),
            )
            prompt = "Cari tombol Save di layar."
            with (
                patch("satou.cli.Settings", return_value=settings),
                patch("satou.cli.Assistant", return_value=assistant),
                patch("sys.argv", ["main.py"]),
                patch("builtins.input", side_effect=[prompt, "/exit"]),
                patch("builtins.print"),
                patch("satou.tools.natural_screen_intent.natural_screen_query") as literal,
                patch("satou.tools.local_screen_intent.may_request_screen_search") as proposer,
                patch("satou.cli.needs_web_search") as web_router,
            ):
                cli.main()
            assistant.reply.assert_called_once_with(prompt)
            literal.assert_not_called()
            proposer.assert_not_called()
            web_router.assert_not_called()

    def test_assistant_only_still_requires_exact_tool_approval(self):
        with TemporaryDirectory() as folder:
            settings = SimpleNamespace(
                assistant_enabled=True, companion_enabled=False, workspace=Path(folder),
                structured_tool_router_enabled=True, chat_model="gemma3:4b",
            )
            assistant = SimpleNamespace(settings=settings, memory=Mock(), local=Mock())
            proposal = StructuredRoute("system_status", {}, "status")
            with (
                patch("satou.tools.structured_router_s10.propose_structured_route", return_value=proposal),
                patch("builtins.input", side_effect=["ya", "YA"]) as approval,
                patch("builtins.print"),
                patch.object(SafeToolRegistry, "execute", return_value={}) as execute,
            ):
                cli.handle_command("/route cek status komputer", assistant)
                execute.assert_not_called()
                cli.handle_command("/route cek status komputer", assistant)
                execute.assert_called_once_with("system_status", {})
            self.assertEqual(approval.call_count, 2)

    def test_disabled_assistant_skips_voice_proposals_and_pending_approvals(self):
        settings = SimpleNamespace(
            assistant_enabled=False, voice_structured_router_enabled=True,
            structured_tool_router_enabled=True, voice_tool_execute=True, voice_tool_preview=True,
            voice_confirmation=True, stt_phrase_correction=False, tts_backend="windows",
            piper_model="", llm_streaming=False, profile=False, name="Satou",
        )
        assistant = SimpleNamespace(settings=settings, reply=Mock(return_value=("chat", "chat")))
        engine = VoiceEngine(assistant)
        pending = StructuredRoute("system_status", {}, "status")
        with (
            patch("satou.tools.structured_router_s10.propose_structured_route") as structured,
            patch("satou.voice.action_preview.preview_voice_tool") as preview,
            patch("builtins.input") as approval,
            patch("builtins.print"),
            patch.object(SafeToolRegistry, "execute") as execute,
            patch.object(engine, "_speak"),
        ):
            engine._process_turn(None, engine._cancel, "Cek status komputer")
            engine._approve_voice_structured_tool(engine._cancel, pending)
            engine._approve_voice_readonly_tool(engine._cancel, Mock())
        assistant.reply.assert_called_once_with("Cek status komputer")
        structured.assert_not_called()
        preview.assert_not_called()
        approval.assert_not_called()
        execute.assert_not_called()
        self.assertFalse(any(event[0].endswith("_approval") for event in engine.events.queue))


if __name__ == "__main__":
    unittest.main()
