"""v5.17-D2: offline model residency / keep-alive tests.

No Ollama, GPU, cloud or filesystem calls. Local HTTP response, system GPU
snapshot and assistant's preexisting local provider are all mocked.
"""
from __future__ import annotations

import io
import json
import threading
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

from satou.core.assistant import Assistant
from satou.core.model_residency import (
    MAX_RESPONSE_BYTES, ModelLifetimePolicy, ResidencyError, ResidencyMonitor,
    ResidentModel, ResidencySnapshot, _NoRedirect, _local_ollama_ps_url,
    format_residency_lines, parse_residency_payload,
)
from satou.core.thermal_guard import GpuSnapshot
from satou.cli import handle_command


def entry(name="qwen3.5:2b", size_vram=2_700_000_000, size=3_000_000_000):
    return {"name": name, "size": size, "size_vram": size_vram,
            "expires_at": "2026-11-08T22:55:00+07:00"}


def sample_ai(*, enabled=False):
    ai = Assistant.__new__(Assistant)
    ai.settings = SimpleNamespace(
        name="Satou", enable_cloud=False, gemini_key="",
        ollama_url="http://127.0.0.1:11434",
        chat_model="qwen3.5:2b", fast_model="qwen3.5:0.8b",
        num_ctx=4096, max_tokens=128, voice_max_tokens=256,
        keep_alive="30m", profile=False,
        companion_memory=False, memory_response_mode="model",
        conversation_log=False,
    )
    ai.local = Mock()
    ai.local.chat.return_value = "Jawaban lokal selesai."
    ai.local.chat_stream.side_effect = lambda *_a, **_k: iter(["Jawaban ", "stream."])
    ai.cloud = Mock()
    ai.memory = Mock()
    ai.memory.search.return_value = []
    ai.memory.relevant_facts.return_value = []
    ai.history = []
    ai._thermal_guard = None
    ai._task_context = None
    ai._model_router = None
    ai._model_lifetime = (
        ModelLifetimePolicy() if enabled else None
    )
    return ai


def cmd(ai: Assistant, text: str) -> str:
    with redirect_stdout(io.StringIO()) as out:
        result = handle_command(text, ai)
    assert result is True
    return out.getvalue()


class SnapshotParseTests(unittest.TestCase):
    def test_real_api_fields_and_size_units_are_parsed(self):
        p = parse_residency_payload({"models": [entry()]})
        self.assertEqual(len(p.models), 1)
        self.assertEqual(p.models[0].name, "qwen3.5:2b")
        self.assertEqual(p.models[0].size_vram_mib, 2_700_000_000 // 1048576)
        self.assertEqual(p.known_model_vram_mib, p.models[0].size_vram_mib)

    def test_empty_api_ps_is_valid_not_an_error(self):
        p = parse_residency_payload({"models": []})
        self.assertEqual(p.models, ())
        self.assertEqual(p.known_model_vram_mib, 0)

    def test_more_than_one_model_sums_only_ollama_report(self):
        p = parse_residency_payload({
            "models": [entry(), entry("qwen3.5:0.8b", 500_000_000, 700_000_000)]
        })
        self.assertEqual(len(p.models), 2)
        self.assertGreater(p.known_model_vram_mib, 3000)

    def test_invalid_shapes_fail_without_raw_response(self):
        for bad in (None, "", {}, {"models": None},
                    {"models": "oops"}, {"models": [123]},
                    {"models": [entry(), entry()]},
                    {"models": [entry(name="!cloud hacked")]},
                    {"models": [entry(name="../unsafe")]},
                    {"models": [entry(size_vram=-1)]},
                    {"models": [entry(size_vram=True)]},
                    {"models": [entry(size="large")]},
                    {"models": [entry(size=2 ** 50)]},
                    {"models": [entry()] * 17}):
            with self.subTest(bad=str(bad)[:40]), self.assertRaises(ResidencyError):
                parse_residency_payload(bad)

    def test_invalid_input_does_not_change_other_registry(self):
        with self.assertRaises(ResidencyError):
            parse_residency_payload({"models": [{"name": "qwen3.5:2b"}]})
        self.assertEqual(len(parse_residency_payload({"models": []}).models), 0)

    def test_safe_output_never_claims_vram_used_equals_ollama(self):
        snap = parse_residency_payload({"models": [entry()]})
        out = "\n".join(format_residency_lines(
            snap, gpu_snapshot=GpuSnapshot(68, 3827, 88.08)
        ))
        self.assertIn("68°C", out)
        self.assertIn("3827 MiB", out)
        self.assertIn("size_vram", out)
        self.assertIn("SEMUA proses", out)
        self.assertIn("PERHATIAN", out)
        self.assertIn("Tidak ada model dihentikan", out)

    def test_empty_sensor_does_not_invent_thermal_safety(self):
        snap = parse_residency_payload({"models": []})
        out = " ".join(format_residency_lines(snap))
        self.assertIn("sensor tidak tersedia", out)
        self.assertIn("Tidak ada model", out)


class LoopbackAndReadTests(unittest.TestCase):
    def test_strict_loopback_http_only(self):
        self.assertEqual(
            _local_ollama_ps_url("http://127.0.0.1:11434"),
            "http://127.0.0.1:11434/api/ps"
        )
        self.assertEqual(
            _local_ollama_ps_url("http://localhost:11434/"),
            "http://localhost:11434/api/ps"
        )
        for bad in (
            "https://localhost:11434", "http://localhost.evil.com:11434",
            "http://localhost:11434@evil.com:443",
            "http://example.com:11434",
            "http://127.0.0.1:11434/api/ps",
            "http://localhost:11434?token=secret",
            "http://localhost:11434#fragment",
            "http://user:pass@localhost:11434",
            "http://localhost", "http://localhost:999999",
            "file:///etc/passwd", None
        ):
            with self.subTest(bad=repr(bad)), self.assertRaises(ResidencyError):
                _local_ollama_ps_url(bad)

    def test_get_uses_fixed_local_endpoint_and_two_second_timeout(self):
        response = Mock()
        response.geturl.return_value = "http://127.0.0.1:11434/api/ps"
        response.read.return_value = json.dumps(
            {"models": [entry()]}
        ).encode()
        cm = MagicMock()
        cm.__enter__ = Mock(return_value=response)
        cm.__exit__ = Mock(return_value=False)
        opener = Mock()
        opener.open.return_value = cm
        with patch("satou.core.model_residency.build_opener", return_value=opener) as builder:
            result = ResidencyMonitor("http://127.0.0.1:11434").snapshot()
        self.assertEqual(len(result.models), 1)
        args, kwargs = opener.open.call_args
        self.assertEqual(args[0].get_method(), "GET")
        self.assertEqual(args[0].full_url, "http://127.0.0.1:11434/api/ps")
        self.assertEqual(kwargs["timeout"], 2)
        self.assertIsInstance(builder.call_args.args[0], _NoRedirect)

    def test_redirect_response_is_rejected_without_disclosing_url(self):
        response = Mock()
        response.geturl.return_value = "http://malicious.invalid"
        opener = Mock()
        cm = MagicMock()
        cm.__enter__ = Mock(return_value=response)
        cm.__exit__ = Mock(return_value=False)
        opener.open.return_value = cm
        with patch("satou.core.model_residency.build_opener", return_value=opener):
            with self.assertRaisesRegex(ResidencyError, "Pengalihan"):
                ResidencyMonitor("http://localhost:11434").snapshot()
        response.read.assert_not_called()

    def test_large_response_rejected(self):
        response = Mock()
        response.geturl.return_value = "http://localhost:11434/api/ps"
        response.read.return_value = b"x" * (MAX_RESPONSE_BYTES + 1)
        cm = MagicMock()
        cm.__enter__ = Mock(return_value=response)
        cm.__exit__ = Mock(return_value=False)
        opener = Mock(open=Mock(return_value=cm))
        with patch("satou.core.model_residency.build_opener", return_value=opener):
            with self.assertRaisesRegex(ResidencyError, "terlalu besar"):
                ResidencyMonitor("http://localhost:11434").snapshot()

    def test_invalid_json_is_diagnostic_only(self):
        response = Mock()
        response.geturl.return_value = "http://localhost:11434/api/ps"
        response.read.return_value = b"{invalid"
        cm = MagicMock()
        cm.__enter__ = Mock(return_value=response)
        cm.__exit__ = Mock(return_value=False)
        with patch("satou.core.model_residency.build_opener") as builder:
            builder.return_value.open.return_value = cm
            with self.assertRaisesRegex(ResidencyError, "bukan JSON"):
                ResidencyMonitor("http://localhost:11434").snapshot()

    def test_network_error_is_sanitized(self):
        with patch("satou.core.model_residency.build_opener") as builder:
            builder.return_value.open.side_effect = TimeoutError("secret token")
            with self.assertRaises(ResidencyError) as raised:
                ResidencyMonitor("http://localhost:11434").snapshot()
        self.assertNotIn("secret", str(raised.exception))
        self.assertIn("tidak dapat dibaca", str(raised.exception))


class LifetimePolicyTests(unittest.TestCase):
    def test_default_policy_bounds_fast_and_chat(self):
        policy = ModelLifetimePolicy()
        self.assertEqual(policy.for_backend("fast", "30m"), "0")
        self.assertEqual(policy.for_backend("chat", "30m"), "30s")
        self.assertIn("Bukan bukti VRAM kosong", " ".join(policy.lines()))

    def test_explicit_allowed_ttl_profiles(self):
        for ttl in ("0", "15s", "30s", "60s", "120s", "300s"):
            with self.subTest(ttl=ttl):
                self.assertEqual(
                    ModelLifetimePolicy(
                        fast_keep_alive=ttl, chat_keep_alive=ttl,
                    ).for_backend("chat", "30m"),
                    ttl,
                )

    def test_unbounded_or_invalid_keep_alive_rejected_before_llm(self):
        for value in ("", "-1", "30m", "5h", "999s", "1m",
                      "0s", 0, None, "0;ollama stop all"):
            with self.subTest(ttl=value), self.assertRaises(ResidencyError):
                ModelLifetimePolicy(fast_keep_alive=value)

    def test_unknown_backend_cannot_set_ttl(self):
        policy = ModelLifetimePolicy()
        for backend in ("cloud", "vision", "", "auto"):
            with self.subTest(backend=backend), self.assertRaises(ResidencyError):
                policy.for_backend(backend, "30m")

    def test_disabled_keeps_exact_legacy_text_keep_alive(self):
        ai = sample_ai(enabled=False)
        ai.reply("Jelaskan normalisasi database")
        self.assertEqual(ai.local.chat.call_args.kwargs["keep_alive"], "30m")

    def test_enabled_sets_chat_bounded_ttl_and_saves_history(self):
        ai = sample_ai(enabled=True)
        answer, backend = ai.reply("Jelaskan normalisasi database")
        self.assertEqual(backend, "chat")
        self.assertEqual(answer, "Jawaban lokal selesai.")
        self.assertEqual(ai.local.chat.call_args.kwargs["keep_alive"], "30s")
        self.assertEqual(len(ai.history), 2)

    def test_fast_direct_request_uses_zero_keep_alive(self):
        ai = sample_ai(enabled=True)
        answer, backend = ai.reply("!fast Berikan salam")
        self.assertEqual(backend, "fast")
        self.assertEqual(ai.local.chat.call_args.kwargs["keep_alive"], "0")

    def test_streaming_chat_uses_same_ttl_and_completion_contract(self):
        ai = sample_ai(enabled=True)
        tokens = list(ai.reply_stream("Berikan tips Python", threading.Event()))
        self.assertEqual("".join(tokens), "Jawaban stream.")
        self.assertEqual(ai.local.chat_stream.call_args.kwargs["keep_alive"], "30s")
        self.assertEqual(len(ai.history), 2)

    def test_streaming_fast_uses_zero_ttl(self):
        ai = sample_ai(enabled=True)
        list(ai.reply_stream("!fast Berikan salam", threading.Event()))
        self.assertEqual(ai.local.chat_stream.call_args.kwargs["keep_alive"], "0")

    def test_new_diagnostic_commands_are_read_only_for_llm(self):
        ai = sample_ai(enabled=True)
        report = cmd(ai, "/residency-policy")
        self.assertIn("fast: 0; chat: 30s", report)
        ai.local.chat.assert_not_called()
        ai.local.preload.assert_not_called()
        ai.cloud.chat.assert_not_called()

    def test_disabled_policy_command_reports_legacy_without_ollama(self):
        ai = sample_ai(enabled=False)
        result = cmd(ai, "/residency-policy")
        self.assertIn("OFF (default)", result)
        ai.local.chat.assert_not_called()

    def test_status_reads_local_snapshot_without_stopping_models(self):
        ai = sample_ai(enabled=True)
        snap = ResidencySnapshot(
            (ResidentModel("qwen3.5:2b", 2600, 3000),), 2600
        )
        with patch("satou.core.model_residency.ResidencyMonitor.snapshot",
                   return_value=snap) as get_ps, patch(
                   "satou.core.thermal_guard.read_gpu_snapshot",
                   return_value=GpuSnapshot(53, 3290, 25.4)):
            output = cmd(ai, "/residency-status")
        get_ps.assert_called_once()
        self.assertIn("qwen3.5:2b", output)
        self.assertIn("3290 MiB", output)
        self.assertIn("Tidak ada model dihentikan", output)
        ai.local.chat.assert_not_called()
        ai.local.models.assert_not_called()
        ai.local.preload.assert_not_called()

    def test_status_failure_is_safe_and_no_llm_call(self):
        ai = sample_ai(enabled=False)
        with patch("satou.core.model_residency.ResidencyMonitor.snapshot",
                   side_effect=ResidencyError("Ollama lokal tidak dapat dibaca.")):
            output = cmd(ai, "/residency-status")
        self.assertIn("Snapshot Ollama gagal", output)
        self.assertIn("Tidak ada model dihentikan", output)
        ai.local.chat.assert_not_called()


if __name__ == "__main__":
    unittest.main()
