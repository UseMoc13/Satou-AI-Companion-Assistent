"""H39-B3.3 synthetic-only context isolation regression tests."""
import unittest
from dataclasses import dataclass
from types import SimpleNamespace
from unittest.mock import patch

from scripts.evaluate_h39b33_context import main, run_mode, seed_history


@dataclass(frozen=True)
class FakeSettings:
    personality_runtime_mode: str = 'legacy'


class ContextIsolationTests(unittest.TestCase):
    def test_seed_lengths_and_roles(self):
        self.assertEqual(len(seed_history("fresh")), 0)
        self.assertEqual(len(seed_history("recent")), 4)
        self.assertEqual(len(seed_history("stale")), 12)
        for mode in ("recent", "stale"):
            roles = [turn["role"] for turn in seed_history(mode)]
            self.assertEqual(roles, ["user", "assistant"] * (len(roles) // 2))
        with self.assertRaises(ValueError):
            seed_history("private")

    def test_preview_never_calls_ollama_or_assistant(self):
        lines = []
        with patch("scripts.evaluate_h39b33_context.ReviewOllama") as provider, patch(
            "scripts.evaluate_h39b33_context.create_synthetic_assistant"
        ) as synthetic:
            self.assertEqual(main([], emit=lines.append), 0)
        provider.assert_not_called()
        synthetic.assert_not_called()
        self.assertIn("Preview offline", "\n".join(lines))

    def test_live_modes_are_isolated_and_stream_matches_saved(self):
        created = []
        class FakeAssistant:
            def __init__(self):
                self.settings = FakeSettings()
                self.history = []
                self.local = None

            def reply_stream(self, user):
                answer = "Jawaban untuk " + user
                self.history.extend((
                    {"role": "user", "content": user},
                    {"role": "assistant", "content": answer},
                ))
                yield answer[:8]
                yield answer[8:]

        def factory(*args, **kwargs):
            ai = FakeAssistant()
            created.append(ai)
            return ai

        provider = SimpleNamespace(base_url="http://127.0.0.1:11434")
        with patch("scripts.evaluate_h39b33_context.create_synthetic_assistant",
                   side_effect=factory):
            rows = [
                run_mode(provider=provider, model="gemma3:4b", mode=mode, emit=lambda _: None)
                for mode in ("fresh", "recent", "stale")
            ]
        self.assertEqual([len(ai.history) for ai in created], [8, 12, 20])
        self.assertTrue(all(row["parity_ok"] for row in rows))
        self.assertEqual([row["turns"] for row in rows], [4, 4, 4])
        self.assertEqual(created[0].settings.personality_runtime_mode, "experiment")

    def test_stream_parity_mismatch_is_detected(self):
        class FakeAssistant:
            settings = FakeSettings()
            local = None
            def __init__(self):
                self.history = []
            def reply_stream(self, message):
                self.history.extend((
                    {"role": "user", "content": message},
                    {"role": "assistant", "content": "Modified response"},
                ))
                yield "Raw stream"
        provider = SimpleNamespace(base_url="http://127.0.0.1:11434")
        with patch("scripts.evaluate_h39b33_context.create_synthetic_assistant",
                   return_value=FakeAssistant()):
            report = run_mode(provider=provider, model="gemma3:4b",
                              mode="fresh", emit=lambda _: None)
        self.assertFalse(report["parity_ok"])


if __name__ == "__main__":
    unittest.main()
