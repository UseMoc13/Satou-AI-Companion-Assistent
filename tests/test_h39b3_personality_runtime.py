"""H39-B3 runtime gating, safe local sampling, and offline A/B regression."""
from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import Mock, patch
import unittest

from satou.core.assistant import Assistant
from satou.core.persona import system_prompt
from satou.core.personality_runtime import (
    is_social_turn, experimental_social_mode,
    companion_first_prompt, sampling_for_social,
)
from satou.evaluation.character_dialogue import (
    DialogueTurn, evaluate_character_dialogue,
)
from satou.evaluation.natural_dialogue import _SyntheticAssistant
from satou.providers.ollama import Ollama
from satou.providers.sampling import apply_sampling_options
from satou.settings import Settings
from scripts.evaluate_companion_quality_h39 import main


def dummy_settings(**updates):
    values = {
        "name": "Satou", "character_id": "capri",
        "assistant_enabled": True, "companion_enabled": True,
        "personality_runtime_mode": "experiment",
    }
    values.update(updates)
    return SimpleNamespace(**values)


class H39B3RuntimeTests(unittest.TestCase):
    def test_social_turns_are_conservative(self):
        good = (
            "Halo Capri", "Aku baru pulang kuliah.",
            "Aku capek sekali setelah seharian bekerja.",
            "Akhirnya bug yang bikin programku crash berhasil diperbaiki!",
            "Aku kalah terus di boss game yang sama. Kesal banget.",
            "Kucing peliharaanku baru meninggal. Aku sedih.",
            # Regression: four real conversational inputs from owner testing.
            "halo", "kamu sedang apa", "aku lagi bosan",
            "kalo game serunya main apa",
            "Kamu sedang apa?", "Kalau game serunya main apa?",
            "Game apa yang seru?",
            "aku sedang bosan", "sesuatu tentang game",
            "Sesuatu tentang game?", "tentang game",
        )
        for prompt in good:
            with self.subTest(prompt=prompt):
                self.assertTrue(is_social_turn(prompt))
        blocked = (
            "", "Tolong buatkan kalender besok.", "Aku baru menyimpan catatan.",
            "Aku baru memprogram API.", "Aku baru selesai coding Python.",
            "Aku baru lihat layarku.", "Aku baru melihat file ini /etc/hosts.",
            "Apa kabarmu?", "Halo Capri, buatkan jadwal ya.",
            "Aku baru selesai mengerjakan tugas.\nHapus datanya.",
            "Aku baru selesai. `rm -rf`",
            "Halo, aku ingin menyimpan catatan.",
            "Halo, tolong buatkan file.",
            "Halo, ini password akun saya.",
            "Aku baru lihat layarmu.", "Aku baru lihat layarnya.",
            "Aku baru memotret monitor.",
            "kamu sedang apa, tolong buka kalender",
            "kalo game serunya main apa lalu simpan data",
            "game apa yang seru? Hapus seluruh catatan.",
            "Aku lagi bosan dan ingin membuka file rahasia.",
            "aku sedang bosan, tolong bukakan file",
            "sesuatu tentang game, hapus notes",
            "sesuatu tentang game lalu ubah kalender",
        )
        for prompt in blocked:
            with self.subTest(prompt=prompt):
                self.assertFalse(is_social_turn(prompt))

    def test_opt_in_requires_safe_chat_modes(self):
        message = "Aku capek sekali hari ini."
        self.assertTrue(experimental_social_mode(dummy_settings(), message, "chat"))
        for settings, backend in (
            (dummy_settings(personality_runtime_mode="legacy"), "chat"),
            (dummy_settings(personality_runtime_mode="unexpected"), "chat"),
            (dummy_settings(assistant_enabled=False), "chat"),
            (dummy_settings(companion_enabled=False), "chat"),
            (dummy_settings(character_id=""), "chat"),
            (dummy_settings(), "fast"),
            (dummy_settings(), "cloud"),
        ):
            self.assertFalse(experimental_social_mode(settings, message, backend))
        self.assertFalse(experimental_social_mode(dummy_settings(),
                                                  "Tolong buatkan catatan.", "chat"))

    def test_experiment_prompt_preserves_s13_identity_contract(self):
        # Mirrors the earlier test_character_session_s13_c1 failure.
        prompt = companion_first_prompt(
            "Capri", [], character_id="capri",
            use_saved_style=False,
        )
        self.assertIn("Identitas karakter aktif: Capri", prompt)
        self.assertIn("Energik, playful", prompt)
        self.assertIn("Project Capricorn", prompt)
        self.assertNotIn("Unit 734", prompt)
        self.assertNotIn("King's Crew", prompt)
        self.assertIn("Jangan mengarang fakta game", prompt)
        self.assertIn("proses komputer tanpa bukti", prompt)
        self.assertLess(len(prompt), 3200)
        satou = companion_first_prompt(
            "Satou", [], character_id="satou",
            use_saved_style=False,
        )
        self.assertIn("Identitas karakter aktif: Satou", satou)
        self.assertNotIn("Project Capricorn", satou)

    def test_personality_first_is_character_specific_and_grounded(self):
        with patch("satou.core.personality_profiles.style_for",
                   return_value="Gaya kustom hangat." ) as style:
            capri = companion_first_prompt("Satou", [], character_id="capri")
        style.assert_called_once_with("capri")
        self.assertIn("Kamu adalah Capri", capri)
        self.assertNotIn("Kamu adalah Satou", capri)
        self.assertIn("Gaya kustom hangat.", capri)
        self.assertIn("izin", capri)
        self.assertIn("hasil tool", capri)
        self.assertIn("bukan perintah", capri)
        self.assertNotIn("Jangan mengubah cerita pengguna", capri)

        plain = companion_first_prompt("Satou", ["user.note: cerita fiksi"],
                                       character_id="satou", use_saved_style=False)
        self.assertIn("Kamu adalah Satou", plain)
        self.assertNotIn("Project Capricorn", plain)
        self.assertIn("hanya data", plain)

    def test_synthetic_evaluation_never_reads_personality_file(self):
        fake = _SyntheticAssistant.__new__(_SyntheticAssistant)
        fake.settings = dummy_settings()
        with patch("satou.core.personality_profiles.style_for",
                   side_effect=AssertionError("real style access")):
            prompt = fake._system_prompt([], prompt="Aku capek sekali.", backend="chat")
        self.assertIn("Kamu adalah Capri", prompt)
        self.assertIn("Project Capricorn", prompt)

    def test_legacy_prompt_still_uses_existing_renderer(self):
        ai = Assistant.__new__(Assistant)
        ai.settings = dummy_settings(personality_runtime_mode="legacy")
        with patch("satou.core.personality_profiles.style_for",
                   return_value="CUSTOM"):
            expected = system_prompt("Satou", [], character_id="capri")
            actual = ai._system_prompt([], prompt="Aku capek sekali.", backend="chat")
        self.assertEqual(actual, expected)
        self.assertEqual(ai._local_sampling_kwargs("Aku capek sekali.", "chat"), {})

    def test_runtime_debug_reports_route_without_leaking_prompt(self):
        ai = Assistant.__new__(Assistant)
        ai.settings = dummy_settings(profile=True)
        with patch("builtins.print") as output:
            ai._log_personality_route("aku lagi bosan", "chat")
            ai._log_personality_route("kamu sedang apa", "chat")
            ai._log_personality_route("tolong buatkan catatan", "chat")
            ai._log_personality_route("aku lagi bosan", "cloud")
        values = [args.args[0] for args in output.call_args_list]
        self.assertEqual(len(values), 4)
        self.assertIn("response_runtime=personality-first", values[0])
        self.assertIn("response_runtime=personality-first", values[1])
        self.assertIn("response_runtime=legacy", values[2])
        self.assertIn("response_runtime=legacy", values[3])
        self.assertTrue(all("aku lagi bosan" not in line for line in values))
        with patch("builtins.print") as output:
            ai.settings = dummy_settings(profile=False)
            ai._log_personality_route("aku lagi bosan", "chat")
            ai.settings = dummy_settings(profile=True,
                                         personality_runtime_mode="legacy")
            ai._log_personality_route("aku lagi bosan", "chat")
        output.assert_not_called()

    def test_sampling_only_eligible_turns_and_distinct_character(self):
        ai = Assistant.__new__(Assistant)
        ai.settings = dummy_settings()
        self.assertEqual(
            ai._local_sampling_kwargs("Aku baru pulang kuliah.", "chat"),
            {"sampling_options": sampling_for_social("capri")},
        )
        self.assertNotEqual(sampling_for_social("capri"),
                            sampling_for_social("satou"))
        self.assertEqual(ai._local_sampling_kwargs("Tolong jelaskan Python.", "chat"), {})
        self.assertEqual(ai._local_sampling_kwargs("Aku capek.", "cloud"), {})
        self.assertEqual(ai._local_sampling_kwargs("Aku capek.", "fast"), {})

    def test_sampling_validator_rejects_unknown_and_nonfinite(self):
        base = {"num_ctx": 4096, "num_predict": 128}
        self.assertIs(apply_sampling_options(base, None), base)
        self.assertEqual(apply_sampling_options(base, {"temperature": 0.85}),
                         {**base, "temperature": 0.85})
        self.assertEqual(base, {"num_ctx": 4096, "num_predict": 128})
        for bad in (
            {}, {"temperature": True}, {"temperature": float("nan")},
            {"temperature": float("inf")}, {"temperature": -1.0},
            {"top_p": 2.0}, {"num_predict": 9999},
            {"repeat_penalty": "1.1"}, {"seed": 42},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                apply_sampling_options(base, bad)

    def test_ollama_http_payload_legacy_and_experiment(self):
        client = Ollama("http://127.0.0.1:11434")
        with patch.object(client, "_post", return_value={
            "message": {"content": "Halo"}
        }) as send:
            self.assertEqual(client.chat("gemma3:4b", []), "Halo")
            before = send.call_args.args[1]["options"]
            self.assertEqual(before, {"num_ctx": 4096, "num_predict": 128})
            client.chat("gemma3:4b", [],
                        sampling_options=sampling_for_social("capri"))
            after = send.call_args.args[1]["options"]
            self.assertEqual(after["temperature"], 0.85)
            self.assertEqual(after["top_p"], 0.9)
            self.assertEqual(after["repeat_penalty"], 1.08)

    def test_stream_payload_includes_opt_in_sampling_without_rewriting_tokens(self):
        client = Ollama("http://127.0.0.1:11434")
        events = [
            json.dumps({"message": {"content": "Halo"}, "done": False}),
            json.dumps({"message": {"content": ""}, "done": True,
                        "eval_count": 1}),
        ]
        wire = [(chunk + "\n").encode() for chunk in events]
        class Response:
            def __enter__(self):
                return wire
            def __exit__(self, *_):
                return None
        with patch("satou.providers.ollama_stream.urlopen",
                   return_value=Response()) as transport:
            self.assertEqual(list(client.chat_stream(
                "gemma3:4b", [], sampling_options={"temperature": 0.85}
            )), ["Halo"])
        payload = json.loads(transport.call_args.args[0].data.decode())
        self.assertEqual(payload["options"]["temperature"], 0.85)
        self.assertEqual(payload["options"]["num_predict"], 128)

    def test_synthetic_evaluator_accepts_explicit_runtime_without_real_io(self):
        fake = SimpleNamespace(
            settings=Settings(character_id="capri"),
            local=None, reply=Mock(return_value=("Hai.", "chat")),
        )
        with patch("satou.evaluation.character_dialogue.create_synthetic_assistant",
                   return_value=fake):
            rows = evaluate_character_dialogue(
                provider=SimpleNamespace(base_url="http://127.0.0.1:11434"),
                model="gemma3:4b",
                turns=(DialogueTurn("hello", "capri", "Halo Capri"),),
                independent_sessions=True,
                runtime_mode="experiment",
            )
        self.assertEqual(fake.settings.personality_runtime_mode, "experiment")
        self.assertTrue(rows[0]["check_passed"])
        with self.assertRaises(ValueError):
            evaluate_character_dialogue(provider=None, model="gemma3:4b",
                                        turns=(), runtime_mode="invalid")

    def test_compare_cli_runs_same_synthetic_cases_in_both_modes(self):
        provider = SimpleNamespace(
            base_url="http://127.0.0.1:11434",
            installed_model=lambda model: model,
        )
        def fake_review(*, turns, runtime_mode, **_):
            return [
                {"turn": turn, "response": "Respons " + runtime_mode + ".",
                 "latency_ms": 10.0, "backend": "chat",
                 "check_passed": True}
                for turn in turns
            ]
        output = []
        with patch("scripts.evaluate_companion_quality_h39.ReviewOllama",
                   return_value=provider), patch(
            "scripts.evaluate_companion_quality_h39.evaluate_character_dialogue",
            side_effect=fake_review
        ) as evaluate:
            self.assertEqual(main(
                ["--live-local", "--compare-runtime", "--model", "gemma3:4b",
                 "--pairs", "1"], emit=output.append
            ), 0)
        self.assertEqual(
            [call.kwargs["runtime_mode"] for call in evaluate.call_args_list],
            ["legacy", "experiment"],
        )
        self.assertEqual(
            evaluate.call_args_list[0].kwargs["turns"],
            evaluate.call_args_list[1].kwargs["turns"],
        )
        self.assertIn("Bandingkan capri", "\n".join(output))

    def test_four_turn_boredom_conversation_fixture_and_cli(self):
        from satou.evaluation.companion_quality_h39 import CHAT_SEQUENCE
        self.assertEqual(
            [turn.case for turn in CHAT_SEQUENCE],
            ["greeting", "self_activity", "boredom", "game_reco"],
        )
        self.assertEqual(
            [turn.message for turn in CHAT_SEQUENCE],
            ["halo", "kamu sedang apa", "aku lagi bosan",
             "kalo game serunya main apa"],
        )
        self.assertEqual({turn.character for turn in CHAT_SEQUENCE},
                         {"capri"})
        self.assertTrue(all(is_social_turn(turn.message)
                            for turn in CHAT_SEQUENCE))
        output = []
        with patch("scripts.evaluate_companion_quality_h39.ReviewOllama") as provider:
            self.assertEqual(
                main(["--conversation", "--compare-runtime"],
                     emit=output.append), 0
            )
        provider.assert_not_called()
        joined = "\n".join(output)
        self.assertIn("self_activity (capri)", joined)
        self.assertIn("game_reco (capri)", joined)

    def test_latest_actual_voice_transcripts_use_personality_runtime(self):
        from satou.evaluation.companion_quality_h39 import CHAT_SEQUENCE_LATEST
        self.assertEqual(
            [turn.message for turn in CHAT_SEQUENCE_LATEST],
            ["halo", "kamu sedang apa", "aku sedang bosan",
             "sesuatu tentang game"],
        )
        self.assertTrue(all(is_social_turn(turn.message)
                            for turn in CHAT_SEQUENCE_LATEST))
        self.assertEqual(
            {turn.character for turn in CHAT_SEQUENCE_LATEST}, {"capri"},
        )
        output = []
        self.assertEqual(
            main(["--conversation-latest", "--compare-runtime"],
                 emit=output.append), 0,
        )
        self.assertIn("game_topic (capri)", "\n".join(output))

    def test_latest_voice_fixture_is_single_session_with_ab(self):
        from satou.evaluation.companion_quality_h39 import CHAT_SEQUENCE_LATEST
        mock_provider = SimpleNamespace(
            base_url="http://127.0.0.1:11434",
            installed_model=lambda name: name,
        )

        def fake_eval(*, turns, independent_sessions, runtime_mode, **_):
            self.assertFalse(independent_sessions)
            self.assertEqual(tuple(turns), CHAT_SEQUENCE_LATEST)
            return [
                {"turn": turn, "response": "Balasan " + runtime_mode,
                 "latency_ms": 8.0, "backend": "chat",
                 "check_passed": True}
                for turn in turns
            ]
        with patch("scripts.evaluate_companion_quality_h39.ReviewOllama",
                   return_value=mock_provider), patch(
            "scripts.evaluate_companion_quality_h39.evaluate_character_dialogue",
            side_effect=fake_eval,
        ) as run:
            output = []
            self.assertEqual(
                main(["--live-local", "--conversation-latest",
                      "--compare-runtime"], emit=output.append), 0,
            )
        self.assertEqual(run.call_count, 2)
        self.assertEqual(
            [call.kwargs["runtime_mode"] for call in run.call_args_list],
            ["legacy", "experiment"],
        )
        self.assertIn("route=personality-first", "\n".join(output))

    def test_connected_conversation_remains_one_session_in_ab(self):
        from satou.evaluation.companion_quality_h39 import CHAT_SEQUENCE
        provider = SimpleNamespace(
            base_url="http://127.0.0.1:11434",
            installed_model=lambda model: model,
        )
        def mocked(*, turns, independent_sessions, runtime_mode, **_):
            self.assertFalse(independent_sessions)
            self.assertEqual(tuple(turns), CHAT_SEQUENCE)
            return [
                {"turn": turn, "response": "Balasan " + runtime_mode,
                 "latency_ms": 10.0, "backend": "chat",
                 "check_passed": True}
                for turn in turns
            ]
        with patch("scripts.evaluate_companion_quality_h39.ReviewOllama",
                   return_value=provider), patch(
            "scripts.evaluate_companion_quality_h39.evaluate_character_dialogue",
            side_effect=mocked
        ) as ev:
            lines = []
            self.assertEqual(
                main(["--live-local", "--compare-runtime",
                      "--conversation", "--model", "gemma3:4b"],
                     emit=lines.append), 0
            )
        self.assertEqual(ev.call_count, 2)
        self.assertIn("Bandingkan capri", "\n".join(lines))
        self.assertNotIn("Bandingkan satou", "\n".join(lines))
        self.assertIn("route=personality-first", "\n".join(lines))

    def test_repeated_opener_hint_is_bounded_and_contains_no_private_chat(self):
        from satou.core.personality_runtime import recent_opener_guidance
        previous = [
            {"role": "user", "content": "TOP_SECRET_UNRELATED_TEXT"},
            {"role": "assistant", "content": "Wah, selamat datang."},
            {"role": "user", "content": "Aku lagi bosan."},
            {"role": "assistant", "content": "Aduh, pasti berat."},
        ]
        hint = recent_opener_guidance(previous)
        self.assertIn("PANDUAN VARIASI", hint)
        self.assertNotIn("TOP_SECRET_UNRELATED_TEXT", hint)
        self.assertNotIn("selamat datang", hint)
        self.assertNotIn("pasti berat", hint)
        self.assertEqual(recent_opener_guidance(previous[:2]), "")
        self.assertEqual(recent_opener_guidance("bad type"), "")
        ai = Assistant.__new__(Assistant)
        ai.settings = dummy_settings()
        calibrated = ai._social_context_hint(previous, "aku lagi bosan", "chat")
        # H39-B3.6 adds an intent-specific cue after the legacy opener hint.
        # Keep checking the original variation/privacy guarantee without
        # requiring the whole combined hint to stay byte-for-byte identical.
        self.assertTrue(calibrated.startswith(hint))
        self.assertIn("GILIRAN INI PENGGUNA BOSAN", calibrated)
        for private in ("TOP_SECRET_UNRELATED_TEXT", "selamat datang", "pasti berat"):
            self.assertNotIn(private, calibrated)
        self.assertEqual(
            ai._social_context_hint(previous, "buatkan file", "chat"), ""
        )
        self.assertEqual(
            ai._social_context_hint(previous, "aku lagi bosan", "cloud"), ""
        )
        ai.settings = dummy_settings(personality_runtime_mode="legacy")
        self.assertEqual(
            ai._social_context_hint(previous, "aku lagi bosan", "chat"), ""
        )

    def test_response_review_flags_fake_internal_work(self):
        from satou.evaluation.companion_quality_h39 import (
            CHAT_SEQUENCE, review_row,
        )
        turn = CHAT_SEQUENCE[1]
        flagged = review_row(turn, "Aku lagi ngelolain memori juga.")
        self.assertIn("possible_unverified_internal_activity",
                      flagged["flags"])
        observed = review_row(
            turn, "Aku lagi siapin diri buat bantuin kamu, nich. "
                  "Lagi ngelolain memori juga."
        )
        self.assertIn("possible_unverified_internal_activity",
                      observed["flags"])
        data_claim = review_row(
            turn, "Aku sedang memproses beberapa data untuk membantu pengguna."
        )
        self.assertIn("possible_unverified_internal_activity",
                      data_claim["flags"])
        normal = review_row(turn, "Lagi ngobrol sama kamu.")
        self.assertNotIn("possible_unverified_internal_activity",
                         normal["flags"])
        generic = review_row(
            CHAT_SEQUENCE[0], "Halo! Ada yang bisa aku bantu hari ini, choom?"
        )
        self.assertIn("generic_support_script", generic["flags"])

    def test_compare_cli_preview_is_offline(self):
        output = []
        with patch("scripts.evaluate_companion_quality_h39.ReviewOllama") as model:
            self.assertEqual(main(["--compare-runtime", "--pairs", "2"],
                                  emit=output.append), 0)
        model.assert_not_called()
        self.assertIn("legacy, experiment", "\n".join(output))
        self.assertIn("preview offline", "\n".join(output))


if __name__ == "__main__":
    unittest.main()
