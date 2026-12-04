"""H23 review uses real dialogue routing, SQLite, and a mock Ollama endpoint."""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
import unittest
from unittest.mock import patch

from satou.evaluation.character_dialogue import ReviewOllama, TURNS
from satou.evaluation.character_style import STYLE_TURNS, one_sentence_status
from satou.evaluation.natural_dialogue import SCENARIOS, execute_scenario
from satou.providers.ollama import ProviderError
from scripts.evaluate_character_dialogue import main


class CharacterDialogueReviewTests(unittest.TestCase):
    def setUp(self):
        self.catalog = [{"name": "gemma3:4b", "size": 1024}]
        self.show = {"details": {"family": "gemma3"}}
        self.requests = []
        self.redirect = False
        self.chat_answer = lambda payload: "Latihan piano selesai, saatnya rehat."
        review = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.respond()

            def do_POST(self):
                self.respond()

            def respond(self):
                length = int(self.headers.get("Content-Length", "0"))
                payload = json.loads(self.rfile.read(length)) if length else None
                review.requests.append((self.path, payload))
                if review.redirect and self.path == "/api/tags":
                    self.send_response(302)
                    self.send_header("Location", review.url + "/redirected")
                    self.end_headers()
                    return
                result = {
                    "/api/tags": {"models": review.catalog},
                    "/api/show": review.show,
                }.get(self.path)
                if self.path == "/api/chat":
                    result = {"message": {"content": review.chat_answer(payload)}}
                if result is None:
                    self.send_error(404)
                    return
                body = json.dumps(result).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        worker = Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01})
        self.addCleanup(self.server.server_close)
        self.addCleanup(worker.join)
        self.addCleanup(self.server.shutdown)
        worker.start()

    def test_plan_prints_turns_without_contacting_ollama(self):
        output = []
        self.assertEqual(main(["--ollama-url", self.url], emit=output.append), 0)
        self.assertEqual(self.requests, [])
        for turn in TURNS:
            self.assertIn(turn.case, "\n".join(output))

    def test_live_flow_uses_built_in_styles_separate_history_and_direct_recall(self):
        output = []
        with patch("satou.core.personality_profiles.personality_path") as saved_style:
            result = main(["--live-local", "--ollama-url", self.url, "--model", "gemma3:4b"], emit=output.append)
        saved_style.assert_not_called()
        self.assertEqual(result, 0)
        self.assertEqual([path for path, _ in self.requests],
                         ["/api/tags", "/api/show"] + ["/api/chat"] * 5)
        chats = [payload for path, payload in self.requests if path == "/api/chat"]
        first_satou, first_capri = chats[0]["messages"], chats[3]["messages"]
        self.assertEqual(first_satou[-1], first_capri[-1])
        self.assertEqual(len(first_satou), 2)
        self.assertEqual(len(first_capri), 2)
        self.assertIn("Hangat, tenang", first_satou[0]["content"])
        self.assertIn("Energik, playful", first_capri[0]["content"])
        self.assertIn(TURNS[1].message, str(chats[2]["messages"]))
        self.assertNotIn(TURNS[2].message, str(chats[-1]["messages"]))
        result_text = "\n".join(output)
        for turn in TURNS[-2:]:
            self.assertIn(f"{turn.case} ({turn.character}): ok, backend=companion-memory", result_text)
            self.assertIn(turn.expected_quote, result_text)

    def test_style_preview_lists_both_characters_without_contacting_ollama(self):
        output = []
        self.assertEqual(main(["--style-review", "--ollama-url", self.url], emit=output.append), 0)
        self.assertEqual(self.requests, [])
        for turn in STYLE_TURNS:
            self.assertIn(f"{turn.case} ({turn.character}): {turn.message}", "\n".join(output))

    def test_style_review_uses_fresh_paired_prompts_and_reports_format_separately(self):
        self.chat_answer = lambda payload: (
            "Selamat ya! Semoga harimu menyenangkan."
            if "Identitas karakter aktif: Capri." in payload["messages"][0]["content"]
            else "Latihan piano selesai, saatnya rehat."
        )
        output = []
        with patch("satou.core.personality_profiles.personality_path") as saved_style:
            result = main(["--style-review", "--live-local", "--ollama-url", self.url,
                           "--model", "gemma3:4b"], emit=output.append)
        self.assertEqual(result, 0)
        saved_style.assert_not_called()
        self.assertEqual([path for path, _ in self.requests],
                         ["/api/tags", "/api/show"] + ["/api/chat"] * 8)
        for turn, (_, payload) in zip(STYLE_TURNS, self.requests[2:], strict=True):
            self.assertEqual(len(payload["messages"]), 2)
            self.assertIn(f"Identitas karakter aktif: {turn.character.title()}.",
                          payload["messages"][0]["content"])
            self.assertEqual(payload["messages"][1], {"role": "user", "content": turn.message})
        self.assertIn("Format satou: satu_kalimat=4/4, lebih_dari_satu=0", "\n".join(output))
        self.assertIn("Format capri: satu_kalimat=0/4, lebih_dari_satu=4", "\n".join(output))

    def test_one_sentence_format_flags_clear_cases_without_guessing_ambiguities(self):
        cases = {
            "Selamat ya! Semoga latihan pianomu menyenangkan 😊": "lebih_dari_satu",
            "Waktunya rehat setelah latihan piano! 🎹": "satu_kalimat",
            "Hasilnya naik 2.5 poin!": "satu_kalimat",
            "Tanya Dr. Sari besok.": "tinjau_manual",
            "Hmm... coba istirahat dulu.": "tinjau_manual",
            "Istirahat jika lelah": "tinjau_manual",
            "1. Coba istirahat.": "tinjau_manual",
            "Istirahatlah.\nSampai nanti.": "tinjau_manual",
        }
        for response, expected in cases.items():
            with self.subTest(response=response):
                self.assertEqual(one_sentence_status(response), expected)

    def test_missing_model_stops_before_any_dialogue(self):
        self.catalog = []
        output = []
        self.assertEqual(main(["--live-local", "--ollama-url", self.url, "--model", "gemma3:4b"],
                              emit=output.append), 1)
        self.assertEqual(self.requests, [("/api/tags", None)])
        self.assertIn("belum terpasang", output[-1])

    def test_failed_direct_recall_is_reported_even_when_model_returns_text(self):
        output = []
        with patch("satou.memory.character_context.CharacterContext.append", return_value=False):
            result = main(["--live-local", "--ollama-url", self.url, "--model", "gemma3:4b"], emit=output.append)
        self.assertEqual(result, 1)
        for turn in TURNS[-2:]:
            self.assertIn(f"{turn.case} ({turn.character}): perlu ditinjau, backend=chat",
                          "\n".join(output))

    def test_cloud_tags_and_remote_aliases_are_rejected_before_chat(self):
        provider = ReviewOllama(self.url)
        with self.assertRaises(ValueError):
            provider.installed_model("gemma3:4b-cloud")
        self.assertEqual(self.requests, [])

        self.catalog[0]["remote_host"] = "remote.example"
        with self.assertRaises(ProviderError):
            provider.installed_model("gemma3:4b")
        self.assertEqual([path for path, _ in self.requests], ["/api/tags"])

        self.catalog[0].pop("remote_host")
        self.show["remote_model"] = "remote"
        self.requests.clear()
        with self.assertRaises(ProviderError):
            provider.installed_model("gemma3:4b")
        self.assertEqual([path for path, _ in self.requests], ["/api/tags", "/api/show"])

    def test_http_redirect_is_not_followed(self):
        self.redirect = True
        with self.assertRaisesRegex(ProviderError, "HTTP 302"):
            ReviewOllama(self.url).installed_model("gemma3:4b")
        self.assertEqual(self.requests, [("/api/tags", None)])

    def test_legacy_synthetic_evaluator_also_skips_saved_style(self):
        prompts = []

        def answer(scenario, messages):
            prompts.append(messages[0]["content"])
            return "Semoga lancar."

        with patch("satou.core.personality_profiles.personality_path") as saved_style:
            execute_scenario(SCENARIOS[0], url=self.url, model="gemma3:4b", response_provider=answer)
        saved_style.assert_not_called()
        self.assertIn("Hangat, tenang", prompts[0])
        self.assertEqual(self.requests, [])


if __name__ == "__main__":
    unittest.main()
