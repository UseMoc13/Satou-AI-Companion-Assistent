"""E5d explicit local timing benchmark: offline mocks, no real Ollama."""
from __future__ import annotations

from contextlib import redirect_stdout, redirect_stderr
import io
import unittest
from unittest.mock import patch

from scripts import e5d_latency_probe as e5d
from satou.core.multimodel_handoff import E5_CHAT_MODEL, E5_FAST_MODEL
from satou.providers.ollama import ProviderError


def good_stats(load_ns=2_000_000_000, *, eval_count=25):
    return {
        "total_duration": 4_000_000_000,
        "load_duration": load_ns,
        "prompt_eval_duration": 500_000_000,
        "eval_duration": 1_500_000_000,
        "eval_count": eval_count,
    }


class FakeClock:
    def __init__(self):
        self.current = 0.0

    def __call__(self):
        self.current += 1.0
        return self.current


class FakeOllama:
    def __init__(self, models=None):
        self.models_available = (
            list(models) if models is not None else [E5_CHAT_MODEL, E5_FAST_MODEL]
        )
        self.models_calls = 0
        self.calls = []
        self.last_stats = {}
        self.last_done_reason = None
        self.failure_at = None
        self.return_reason = "stop"
        self.return_stats = good_stats()

    def models(self):
        self.models_calls += 1
        return list(self.models_available)

    def chat(self, model, messages, **kwargs):
        self.calls.append((model, messages, kwargs))
        if self.failure_at == len(self.calls):
            raise ProviderError("pretend private failure")
        self.last_stats = dict(self.return_stats)
        self.last_done_reason = self.return_reason
        return "PRIVATE_SENTINEL_MUST_NOT_BE_PRINTED"


class PlanTests(unittest.TestCase):
    def test_dry_run_does_not_construct_client_or_touch_network(self):
        out = io.StringIO()
        with patch.object(e5d, "Ollama") as client, redirect_stdout(out):
            self.assertEqual(e5d.main([]), 0)
        client.assert_not_called()
        self.assertIn("DRY-RUN", out.getvalue())
        self.assertIn("0 panggilan", out.getvalue())
        self.assertNotIn(e5d.PUBLIC_PROMPT, out.getvalue())

    def test_two_balanced_blocks_and_no_implicit_history(self):
        calls = e5d.planned_calls(rounds=3)
        self.assertEqual(len(calls), 12)
        self.assertEqual(
            calls[:6], (("grouped", E5_CHAT_MODEL),) * 3 +
            (("grouped", E5_FAST_MODEL),) * 3,
        )
        self.assertEqual(
            calls[6:], (
                ("alternating", E5_FAST_MODEL),
                ("alternating", E5_CHAT_MODEL),
            ) * 3,
        )
        self.assertEqual(sum(x[1] == E5_CHAT_MODEL for x in calls), 6)
        self.assertEqual(sum(x[1] == E5_FAST_MODEL for x in calls), 6)

    def test_alternating_first_reverses_blocks_without_changing_counts(self):
        calls = e5d.planned_calls(rounds=2, order="alternating-first")
        self.assertEqual(len(calls), 8)
        self.assertEqual(calls[0], ("alternating", E5_FAST_MODEL))
        self.assertEqual(calls[-1], ("grouped", E5_FAST_MODEL))
        self.assertEqual(sum(x[0] == "grouped" for x in calls), 4)

    def test_bounds_reject_bool_unknown_order_and_invalid_rounds(self):
        for rounds in (True, 0, 1, 4, 500, "3", None):
            with self.subTest(rounds=rounds), self.assertRaises(ValueError):
                e5d.planned_calls(rounds=rounds)
        for order in ("", "random", None, True):
            with self.subTest(order=order), self.assertRaises(ValueError):
                e5d.planned_calls(order=order)

    def test_bad_cli_args_are_rejected_before_client(self):
        for args in (["--rounds", "8"], ["--keep-alive", "infinity"],
                     ["--run", "--order", "auto"]):
            with self.subTest(args=args), patch.object(e5d, "Ollama") as client:
                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit):
                        e5d.main(args)
                client.assert_not_called()

    def test_public_prompt_is_fixed_and_no_task_data(self):
        self.assertIn("primary key", e5d.PUBLIC_PROMPT)
        self.assertEqual(len(e5d.FIXED_MESSAGES), 1)
        self.assertEqual(e5d.FIXED_MESSAGES[0]["role"], "user")
        self.assertNotIn("Hollow Knight", e5d.PUBLIC_PROMPT)
        self.assertNotIn("http", e5d.PUBLIC_PROMPT)


class ProbeTests(unittest.TestCase):
    def test_preflight_missing_model_aborts_without_generation_or_pull(self):
        client = FakeOllama([E5_CHAT_MODEL])
        with self.assertRaises(ValueError):
            e5d.run_probe(client, rounds=2, clock=FakeClock(), emit=lambda x: None)
        self.assertEqual(client.models_calls, 1)
        self.assertEqual(client.calls, [])

    def test_fixed_payload_and_12_successes_are_reported_without_answers(self):
        client = FakeOllama()
        printed = []
        observations = e5d.run_probe(
            client, rounds=3, clock=FakeClock(), emit=printed.append,
        )
        self.assertEqual(len(observations), 12)
        self.assertEqual(len(client.calls), 12)
        self.assertEqual(client.models_calls, 1)
        self.assertEqual({x.block for x in observations}, {"grouped", "alternating"})
        for model, messages, options in client.calls:
            self.assertIn(model, (E5_CHAT_MODEL, E5_FAST_MODEL))
            self.assertEqual(messages, [{"role": "user", "content": e5d.PUBLIC_PROMPT}])
            self.assertEqual(options, {
                "num_ctx": 4096, "max_tokens": 96, "keep_alive": "15s"
            })
            self.assertNotIn("system", messages[0]["role"])
        self.assertIsNot(client.calls[0][1], client.calls[1][1])
        report = "\n".join(printed + list(
            e5d.summarize(observations, rounds=3, order="grouped-first")
        ))
        self.assertNotIn("PRIVATE_SENTINEL", report)
        self.assertNotIn(e5d.PUBLIC_PROMPT, report)
        self.assertIn("grouped: completed=6, switches=1", report)
        self.assertIn("alternating: completed=6, switches=5", report)
        self.assertIn("median load=2.00s", report)
        self.assertIn("peringkat kualitas", report)
        self.assertEqual(set(x.generated_tokens for x in observations), {25})

    def test_explicit_keep_alive_zero_is_allowed_but_not_autoselected(self):
        client = FakeOllama()
        e5d.run_probe(
            client, rounds=2, keep_alive="0",
            clock=FakeClock(), emit=lambda x: None,
        )
        self.assertTrue(all(
            options["keep_alive"] == "0" for _, _, options in client.calls
        ))
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(e5d.main(["--keep-alive", "0"]), 0)
        self.assertIn("keep_alive=0", out.getvalue())

    def test_bad_keepalive_rejects_before_preflight(self):
        client = FakeOllama()
        with self.assertRaises(ValueError):
            e5d.run_probe(client, rounds=2, keep_alive="900m")
        self.assertEqual(client.models_calls, 0)
        self.assertEqual(client.calls, [])

    def test_first_provider_failure_has_no_retry_or_second_model(self):
        client = FakeOllama()
        client.failure_at = 1
        with self.assertRaises(ProviderError):
            e5d.run_probe(
                client, rounds=3, clock=FakeClock(), emit=lambda x: None
            )
        self.assertEqual(len(client.calls), 1)

    def test_failed_midway_aborts_no_remaining_automatic_calls(self):
        client = FakeOllama()
        client.failure_at = 3
        with self.assertRaises(ProviderError):
            e5d.run_probe(
                client, rounds=2, clock=FakeClock(), emit=lambda x: None
            )
        self.assertEqual(len(client.calls), 3)

    def test_missing_done_stop_or_metrics_fails_closed(self):
        for reason, stats in (
            ("length", good_stats()),
            (None, good_stats()),
            ("stop", {"load_duration": 2}),
            ("stop", {**good_stats(), "load_duration": -1}),
            ("stop", {**good_stats(), "total_duration": False}),
        ):
            client = FakeOllama()
            client.return_reason = reason
            client.return_stats = stats
            with self.subTest(reason=reason, stats=stats), self.assertRaises(ProviderError):
                e5d.run_probe(
                    client, rounds=2, clock=FakeClock(), emit=lambda x: None
                )
            self.assertEqual(len(client.calls), 1)

    def test_no_echo_of_provider_exception_details_in_cli(self):
        client = FakeOllama()
        client.failure_at = 1
        printed, errors = io.StringIO(), io.StringIO()
        with patch.object(e5d, "Ollama", return_value=client), redirect_stdout(printed), redirect_stderr(errors):
            self.assertEqual(e5d.main(["--run", "--rounds", "2"]), 2)
        self.assertNotIn("pretend private failure", printed.getvalue() + errors.getvalue())
        self.assertIn("dihentikan", errors.getvalue())

    def test_cli_run_requires_explicit_run_and_stays_loopback(self):
        client = FakeOllama()
        created = []
        def factory(url, timeout):
            created.append((url, timeout))
            return client
        with patch.object(e5d, "Ollama", side_effect=factory), redirect_stdout(io.StringIO()):
            self.assertEqual(e5d.main(["--run", "--rounds", "2"]), 0)
        self.assertEqual(created, [(e5d.LOCAL_URL, e5d.TIMEOUT_S)])
        self.assertEqual(len(client.calls), 8)

    def test_report_has_no_winner_automatic_accuracy_or_claimed_vram_proof(self):
        client = FakeOllama()
        observations = e5d.run_probe(
            client, rounds=2, clock=FakeClock(), emit=lambda x: None
        )
        report = "\n".join(
            e5d.summarize(observations, rounds=2, order="grouped-first")
        )
        self.assertNotIn("winner:", report)
        self.assertNotIn("akurasi 100%", report)
        self.assertIn("bukan bukti performa stabil", report)
        self.assertIn("bukan eksperimen acak", report)


if __name__ == "__main__":
    unittest.main()
