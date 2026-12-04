"""H39-B3.12: observe game dialogue state without deciding model output."""
import unittest
from unittest.mock import patch

from satou.evaluation.dialogue_state_h39 import (
    GameChoiceState, known_game_titles, observe_game_choice,
    review_game_followup, review_game_choice_question_count,
)
from scripts.evaluate_companion_quality_h39 import main


class DialogueStateDiagnosticsTests(unittest.TestCase):
    def test_owner_previous_clarification_has_no_game_selection(self):
        previous = observe_game_choice(
            "Wah, bosan ya? Gimana kalau kita coba cari game yang asik? "
            "Kira-kira kamu lebih suka genre apa nih?"
        )
        self.assertEqual(previous.kind, "clarification")
        self.assertEqual(previous.title, "")
        result = review_game_followup(
            previous, "Hmm, aku pilih Stardew Valley karena seru."
        )
        self.assertIn("possible_invented_prior_choice", result)

    def test_owner_actual_game_reference_stays_consistent(self):
        previous = observe_game_choice(
            "Gimana kalau coba Stardew Valley? Bisa berkebun."
        )
        self.assertEqual(previous, GameChoiceState("named_choice", "Stardew Valley"))
        self.assertEqual(
            review_game_followup(
                previous, "Aku suka konsep bertaninya dan suasana santai."
            ), (),
        )
        changed = review_game_followup(
            previous, "Aku memilih Hades karena pertarungannya."
        )
        self.assertIn("possible_changed_game_reference", changed)

    def test_unknown_title_is_not_assumed_to_mean_clarification(self):
        previous = observe_game_choice(
            "Kalau petualangan yang lebih unik, coba game misteri ini."
        )
        self.assertEqual(previous.kind, "unknown")
        self.assertEqual(
            review_game_followup(previous, "Aku pilih Hades karena aksinya."),
            (),
        )
        self.assertEqual(known_game_titles("Night City"), ())
        self.assertEqual(known_game_titles("Blade Runner: Black Lotus"), ())

    def test_repeated_questions_are_reviewable_not_blocked(self):
        response = "Mau game santai? Genre apa? Ada yang pernah kamu coba?"
        self.assertEqual(
            review_game_choice_question_count(response),
            ("multiple_questions_in_game_choice",),
        )
        self.assertEqual(
            review_game_choice_question_count("Mau yang santai atau action?"),
            (),
        )
        self.assertIn(
            "multiple_questions_in_followup",
            review_game_followup(
                GameChoiceState("clarification"), "Mau game aksi? Atau santai?"
            ),
        )

    def test_diagnostic_does_not_call_model_or_write_data_in_preview(self):
        output = []
        with patch("scripts.evaluate_companion_quality_h39.ReviewOllama") as provider:
            result = main(
                ["--dialogue-followup", "--compare-runtime"],
                emit=output.append,
            )
        self.assertEqual(result, 0)
        provider.assert_not_called()
        self.assertIn("Mode preview offline", "\n".join(output))

    def test_invalid_inputs_do_not_forge_state(self):
        with self.assertRaises(TypeError):
            observe_game_choice(None)
        with self.assertRaises(TypeError):
            review_game_followup("named_choice", "Aku suka Hades.")
        with self.assertRaises(TypeError):
            review_game_followup(GameChoiceState(), None)


if __name__ == "__main__":
    unittest.main()
