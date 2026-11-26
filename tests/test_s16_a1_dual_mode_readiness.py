"""S16-A1: offline contract checks; must not change production routing."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from satou.core.dual_mode_readiness_s16 import (
    inspect, safe_report, handle_readiness_command, SATOU_TARGET,
)


def config(**changes):
    data = dict(character_id="capri", chat_model="gemma3:4b",
                satou_chat_model="", groq_chat_enabled=False,
                dual_model_chat_enabled=False, mic_auto_stop_experimental=False)
    data.update(changes)
    return SimpleNamespace(**data)


class S16ReadinessTests(unittest.TestCase):
    def test_legacy_active_model_does_not_switch_by_inspection(self):
        c = config()
        before = dict(vars(c))
        report = inspect(c)
        self.assertFalse(report.ready_for_production_switch)
        self.assertFalse(report.current_model_is_target)
        self.assertEqual(dict(vars(c)), before)
        self.assertIn("belum memakai", " ".join(report.blockers))

    def test_target_model_still_not_production_authorized(self):
        c = config(chat_model=SATOU_TARGET, groq_chat_enabled=True)
        report = inspect(c, groq_key_present=True)
        self.assertTrue(report.current_model_is_target)
        self.assertTrue(report.groq_key_present)
        self.assertFalse(report.ready_for_production_switch)
        self.assertTrue(any("synthetic-only" in x for x in report.blockers))

    def test_old_dual_local_experiment_is_detected(self):
        report = inspect(config(dual_model_chat_enabled=True))
        self.assertTrue(report.dual_local_experiment_enabled)
        self.assertTrue(any("dual-local" in x for x in report.blockers))

    def test_mic_experimental_is_not_silently_accepted(self):
        report = inspect(config(mic_auto_stop_experimental=True))
        self.assertFalse(report.manual_mic_default_safe)

    def test_readiness_cannot_print_secret_or_personal_config(self):
        c = config(unknown_secret="SECRET_VALUE_SHOULD_NEVER_PRINT",
                   chat_model="SECRET_MODEL_TAG_SHOULD_NEVER_PRINT")
        output = "\n".join(safe_report(inspect(c, groq_key_present=True)))
        self.assertNotIn("SECRET_VALUE_SHOULD_NEVER_PRINT", output)
        self.assertNotIn("SECRET_MODEL_TAG_SHOULD_NEVER_PRINT", output)
        self.assertNotIn("gsk_", output)

    def test_command_never_activates_cloud_or_models(self):
        c = config()
        emitted = []
        with patch("satou.providers.ollama.Ollama", side_effect=AssertionError("no network")), \
             patch("satou.providers.groq_preview_h39.GroqPreview", create=True,
                   side_effect=AssertionError("no cloud")):
            self.assertTrue(handle_readiness_command(
                "/s16-readiness", c, emit=emitted.append))
        self.assertTrue(any("BELUM SIAP" in x for x in emitted))
        self.assertFalse(handle_readiness_command(
            "/groq-mode on", c, emit=emitted.append))

    def test_unknown_character_reports_unknown_not_exception(self):
        self.assertEqual(inspect(config(character_id="other")).active_character,
                         "unknown")


if __name__ == "__main__":
    unittest.main()
