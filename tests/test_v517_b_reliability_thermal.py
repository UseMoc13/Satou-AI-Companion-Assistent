"""v5.17-B: fully offline generation-completion and thermal admission tests.

No real GPU / NVIDIA command, Ollama model, cloud, user memory, file write
or network connection is needed for these tests.
"""
from __future__ import annotations

import io
import subprocess
import threading
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.providers.ollama import Ollama, ProviderError
from satou.core.thermal_guard import (
    GpuSnapshot, ThermalGuard, ThermalGuardError, read_gpu_snapshot,
)
from satou.core.assistant import Assistant
from scripts.thermal_check import main as thermal_check_main
from satou.cli import handle_command


def gpu(temp: int) -> GpuSnapshot:
    return GpuSnapshot(temp, 2300, 41.5)


def fake_ai() -> Assistant:
    ai = Assistant.__new__(Assistant)
    ai.settings = SimpleNamespace(
        enable_cloud=False, conversation_log=False, name="Satou",
        chat_model="qwen3.5:2b", fast_model="qwen3.5:0.8b",
        num_ctx=4096, max_tokens=128, voice_max_tokens=256,
        keep_alive="30m", profile=False,
        companion_memory=False, memory_response_mode="model",
        thermal_guard_enabled=True,
    )
    ai.local = Mock()
    ai.local.chat.return_value = "Jawaban lengkap."
    ai.local.chat_stream.side_effect = lambda *a, **kw: iter(["Jawaban ", "lengkap."])
    ai.memory = Mock()
    ai.memory.search.return_value = []
    ai.memory.relevant_facts.return_value = []
    ai.cloud = Mock()
    ai.history = []
    ai._thermal_guard = ThermalGuard(reader=lambda: gpu(55))
    return ai


class GenerationCompletionTests(unittest.TestCase):
    def test_nonstream_length_raises_and_never_returns_partial_text(self):
        client = Ollama("http://127.0.0.1:11434")
        with patch.object(client, "_post", return_value={
            "done": True, "done_reason": "length",
            "message": {"content": "Paragraf terpotong dengan password rahasia"},
            "eval_count": 128,
        }):
            with self.assertRaises(ProviderError) as ctx:
                client.chat("qwen3.5:2b", [], max_tokens=128)
        self.assertIn("batas token", str(ctx.exception))
        self.assertNotIn("password", str(ctx.exception))
        self.assertEqual(client.last_done_reason, "length")
        self.assertEqual(client.last_stats["eval_count"], 128)

    def test_nonstream_stop_returns_completed_answer_with_same_options(self):
        client = Ollama("http://127.0.0.1:11434")
        with patch.object(client, "_post", return_value={
            "done": True, "done_reason": "stop",
            "message": {"content": "Selesai."},
        }) as post:
            self.assertEqual(client.chat("qwen3.5:2b", [], max_tokens=256), "Selesai.")
        self.assertEqual(post.call_args.args[1]["options"],
                         {"num_ctx": 4096, "num_predict": 256})
        self.assertEqual(client.last_done_reason, "stop")

    def test_nonstream_unknown_reason_and_done_false_fail_closed(self):
        client = Ollama("http://127.0.0.1:11434")
        for result in (
            {"done_reason": "error", "message": {"content": "partial"}},
            {"done_reason": "stop", "done": False, "message": {"content": "partial"}},
            {"done_reason": "length", "message": {"content": ""}},
        ):
            with self.subTest(result=result), patch.object(client, "_post", return_value=result):
                with self.assertRaises(ProviderError):
                    client.chat("qwen3.5:2b", [])

    def test_nonstream_missing_done_reason_legacy_is_unconfirmed(self):
        client = Ollama("http://127.0.0.1:11434")
        with patch.object(client, "_post", return_value={
            "message": {"content": "legacy mock output"}
        }):
            self.assertEqual(client.chat("qwen3.5:2b", []), "legacy mock output")
        self.assertIsNone(client.last_done_reason)

    def test_nonstream_empty_or_bad_message_fails_closed(self):
        client = Ollama("http://127.0.0.1:11434")
        for message in (None, [], {}, {"content": ""}, {"content": "  "}):
            with self.subTest(message=message), patch.object(client, "_post", return_value={
                "done_reason": "stop", "message": message,
            }):
                with self.assertRaises(ProviderError):
                    client.chat("qwen3.5:2b", [])

    def test_failed_generation_never_commits_to_history_or_memory(self):
        ai = fake_ai()
        ai.local.chat.side_effect = ProviderError("Jawaban mencapai batas token")
        with self.assertRaises(ProviderError):
            ai.reply("Tolong jelaskan normalisasi database")
        self.assertEqual(ai.history, [])
        ai.memory.log.assert_not_called()
        ai.memory.remember.assert_not_called()

    def test_success_still_commits_normal_history(self):
        ai = fake_ai()
        answer, backend = ai.reply("Jelaskan database secara singkat")
        self.assertEqual((answer, backend), ("Jawaban lengkap.", "chat"))
        self.assertEqual(ai.history[-1]["content"], "Jawaban lengkap.")


class ThermalReadTests(unittest.TestCase):
    def test_sensor_reads_csv_without_shell_or_provider(self):
        finished = subprocess.CompletedProcess([], 0, "52, 2384, 14.2\n", "")
        with patch("satou.core.thermal_guard.subprocess.run", return_value=finished) as run:
            result = read_gpu_snapshot()
        self.assertEqual(result, GpuSnapshot(52, 2384, 14.2))
        args, kwargs = run.call_args
        self.assertEqual(args[0][0], "nvidia-smi")
        self.assertIn("--format=csv,noheader,nounits", args[0])
        self.assertNotIn("shell", kwargs)
        self.assertEqual(kwargs["timeout"], 2)

    def test_hottest_gpu_selected_across_multiple_devices(self):
        finished = subprocess.CompletedProcess([], 0, "45, 100, 15.5\n78, 2000, 71\n", "")
        with patch("satou.core.thermal_guard.subprocess.run", return_value=finished):
            self.assertEqual(read_gpu_snapshot(), GpuSnapshot(78, 2000, 71.0))

    def test_missing_sensor_timeout_malformed_or_nans_fail_closed(self):
        responses = [
            OSError("not installed"), subprocess.TimeoutExpired("nvidia-smi", 2),
            subprocess.CompletedProcess([], 1, "", "error"),
            subprocess.CompletedProcess([], 0, "[Unknown Error], 10, 4\n", ""),
            subprocess.CompletedProcess([], 0, "nan, 10, 4\n", ""),
            subprocess.CompletedProcess([], 0, "85, 10, bad\n", ""),
            subprocess.CompletedProcess([], 0, "90, 10, 10, extra\n", ""),
            subprocess.CompletedProcess([], 0, "85, 10, 12\n" * 9, ""),
        ]
        for item in responses:
            with self.subTest(item=str(item)[:60]):
                with patch("satou.core.thermal_guard.subprocess.run") as run:
                    if isinstance(item, Exception):
                        run.side_effect = item
                    else:
                        run.return_value = item
                    self.assertIsNone(read_gpu_snapshot())

    def test_thermal_policy_bounds(self):
        for params in (
            {"stop_c": 75, "warn_c": 80},
            {"stop_c": 101},
            {"stop_c": 85, "resume_c": 80, "warn_c": 80},
            {"stop_c": True},
        ):
            with self.subTest(params=params), self.assertRaises(ValueError):
                ThermalGuard(**params)

    def test_hot_latch_requires_cooling_hysteresis(self):
        readings = iter([gpu(84), gpu(85), gpu(80), gpu(75)])
        guard = ThermalGuard(reader=lambda: next(readings))
        with guard.admission():
            pass
        with self.assertRaises(ThermalGuardError):
            with guard.admission():
                pass
        with self.assertRaises(ThermalGuardError):
            with guard.admission():
                pass
        with guard.admission() as decision:
            self.assertTrue(decision.allowed)
            self.assertEqual(decision.temperature_c, 75)

    def test_checkpoint_interrupts_hot_active_stream_and_latches(self):
        readings = iter([gpu(52), gpu(85), gpu(80), gpu(74), gpu(74)])
        guard = ThermalGuard(reader=lambda: next(readings))
        with guard.admission():
            with self.assertRaisesRegex(ThermalGuardError, "streaming dihentikan"):
                guard.checkpoint()
        with self.assertRaises(ThermalGuardError):
            with guard.admission():
                pass
        with guard.admission():
            self.assertEqual(guard.checkpoint().state, "READY")

    def test_checkpoint_without_admission_fails_closed(self):
        guard = ThermalGuard(reader=lambda: gpu(55))
        with self.assertRaises(ThermalGuardError):
            guard.checkpoint()

    def test_missing_sensor_blocks_explicitly_enabled_guard(self):
        guard = ThermalGuard(reader=lambda: None)
        with self.assertRaisesRegex(ThermalGuardError, "Sensor GPU"):
            with guard.admission():
                pass

    def test_one_inference_at_a_time_and_release_after_exception(self):
        guard = ThermalGuard(reader=lambda: gpu(50))
        with guard.admission():
            with self.assertRaisesRegex(ThermalGuardError, "masih dipakai"):
                with guard.admission():
                    pass
        with self.assertRaisesRegex(RuntimeError, "intentional"):
            with guard.admission():
                raise RuntimeError("intentional")
        with guard.admission():
            pass

    def test_status_does_not_reserve_gpu(self):
        guard = ThermalGuard(reader=lambda: gpu(81))
        self.assertEqual(guard.status().state, "WARM")
        self.assertTrue(guard.status().allowed)
        with guard.admission():
            self.assertEqual(guard.status().state, "WARM")


class ThermalIntegrationTests(unittest.TestCase):
    def test_guard_blocks_local_reply_before_provider(self):
        ai = fake_ai()
        ai._thermal_guard = ThermalGuard(reader=lambda: gpu(86))
        with self.assertRaises(ThermalGuardError):
            ai.reply("Jelaskan 3NF dengan singkat")
        ai.local.chat.assert_not_called()
        self.assertEqual(ai.history, [])

    def test_guard_blocks_local_stream_before_provider(self):
        ai = fake_ai()
        ai._thermal_guard = ThermalGuard(reader=lambda: gpu(86))
        with self.assertRaises(ThermalGuardError):
            list(ai.reply_stream("Jelaskan 3NF dengan singkat", threading.Event()))
        ai.local.chat_stream.assert_not_called()
        self.assertEqual(ai.history, [])

    def test_guard_does_not_block_deterministic_shortcut(self):
        ai = fake_ai()
        ai._thermal_guard = ThermalGuard(reader=lambda: gpu(86))
        answer, backend = ai.reply("Berapa 2 ditambah 3?")
        self.assertIn("5", answer)
        self.assertEqual(backend, "arithmetic")
        ai.local.chat.assert_not_called()

    def test_live_stream_periodic_checkpoint_prevents_history_commit(self):
        ai = fake_ai()
        # First read admits stream at 70C; next read is already 86C.
        readings = iter([gpu(70), gpu(86)])
        guard = ThermalGuard(reader=lambda: next(readings))
        ai._thermal_guard = guard
        times = iter([0.0, 0.0, 6.0])
        with patch("time.perf_counter", side_effect=lambda: next(times, 6.0)):
            with self.assertRaises(ThermalGuardError):
                list(ai.reply_stream("Jelaskan database dalam paragraf panjang"))
        self.assertEqual(ai.history, [])
        ai.memory.log.assert_not_called()
        # Stream context manager must release lock even on thermal abort.
        self.assertFalse(guard._active)
        self.assertTrue(guard._latched)

    def test_guard_releases_after_stream_closes_early(self):
        ai = fake_ai()
        guard = ThermalGuard(reader=lambda: gpu(60))
        ai._thermal_guard = guard
        iterator = ai.reply_stream("Jelaskan 3NF dengan singkat")
        self.assertEqual(next(iterator), "Jawaban ")
        iterator.close()
        with guard.admission():
            pass
        self.assertEqual(ai.history, [])

    def test_default_off_preserves_provider_calls_without_sensor(self):
        ai = fake_ai()
        ai._thermal_guard = None
        with patch("satou.core.thermal_guard.subprocess.run") as sensor:
            answer, _ = ai.reply("Jelaskan normalisasi database")
        self.assertEqual(answer, "Jawaban lengkap.")
        sensor.assert_not_called()

    def test_thermal_status_command_is_readonly(self):
        ai = fake_ai()
        with patch("satou.core.thermal_guard.subprocess.run", return_value=
                   subprocess.CompletedProcess([], 0, "45, 0, 13.5\n", "")):
            with redirect_stdout(io.StringIO()) as output:
                self.assertTrue(handle_command("/thermal-status", ai))
        self.assertIn("45°C", output.getvalue())
        ai.local.chat.assert_not_called()

    def test_bounded_monitor_does_not_call_provider_or_write_file(self):
        with patch("scripts.thermal_check.read_gpu_snapshot", return_value=gpu(53)), \
             patch("scripts.thermal_check.time.sleep") as sleep, \
             redirect_stdout(io.StringIO()) as output:
            self.assertEqual(thermal_check_main(["--samples", "3", "--interval", "2"]), 0)
        self.assertEqual(sleep.call_count, 2)
        self.assertEqual(output.getvalue().count("status=NORMAL"), 3)

    def test_monitor_rejects_invalid_duration(self):
        with redirect_stdout(io.StringIO()), \
             patch("scripts.thermal_check.read_gpu_snapshot") as sensor:
            with self.assertRaises(SystemExit):
                thermal_check_main(["--samples", "500"])
        sensor.assert_not_called()


if __name__ == "__main__":
    unittest.main()
