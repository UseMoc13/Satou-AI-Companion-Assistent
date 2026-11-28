"""H39-NE1E.7C: fixed Indonesian challenge, offline/fake-only unittest."""
import json
import unittest
from unittest.mock import patch

from scripts.evaluate_memory_challenge_h39ne1e7c import (
    CHALLENGES, ChallengeCase, main, score_challenge,
)
from satou.memory.semantic_extraction_shadow_h39ne1e7b import (
    ShadowVerdict, _eligible,
)
from satou.memory.semantic_extraction_shadow_h39ne1e7b2 import (
    propose_source_bound_with_local_model,
)


class FakeLocal:
    base_url = "http://127.0.0.1:11434"

    def __init__(self, url=None, responses=None):
        self.base_url = url if url is not None else self.base_url
        self.responses = responses or {}
        self.calls = []

    def chat(self, model, messages, **opts):
        self.calls.append((model, messages, opts))
        answer = self.responses.get(messages[-1]["content"])
        return answer if answer is not None else '{"kind":"none","subject":""}'


def answer(kind, subject):
    return json.dumps({"kind": kind, "subject": subject}, ensure_ascii=False)


def result(case, *, kind=None, subject=None, reason=None):
    kind = case.expected_kind if kind is None else kind
    subject = case.expected_subject if subject is None else subject
    if reason is None:
        reason = "model_abstained" if kind == "none" else "untrusted_proposal"
    return ShadowVerdict(reason, kind, subject)


class IndonesianChallengeTests(unittest.TestCase):
    def test_exactly_sixty_static_unique_cases(self):
        self.assertEqual(len(CHALLENGES), 60)
        self.assertEqual(len({c.ident for c in CHALLENGES}), 60)

    def test_positive_and_negative_balance_is_reportable(self):
        positives = [c for c in CHALLENGES if c.expected_kind != "none"]
        negatives = [c for c in CHALLENGES if c.expected_kind == "none"]
        self.assertEqual((len(positives), len(negatives)), (25, 35))

    def test_category_coverage(self):
        categories = {c.expected_kind for c in CHALLENGES}
        self.assertEqual(categories, {"none", "project", "preference", "activity"})

    def test_fixed_group_labels_and_negative_groups(self):
        self.assertEqual({c.group for c in CHALLENGES},
                         {"simple_pos", "complex_pos", "ambiguous_neg",
                          "preflight_neg"})
        for c in CHALLENGES:
            if c.group.endswith("_neg"):
                self.assertEqual(c.expected_kind, "none")
            else:
                self.assertNotEqual(c.expected_kind, "none")

    def test_every_positive_label_is_literal_in_utterance(self):
        for case in CHALLENGES:
            if case.expected_kind != "none":
                with self.subTest(case=case.ident):
                    self.assertIn(case.expected_subject.casefold(),
                                  case.utterance.casefold())

    def test_all_positive_cases_are_preflight_eligible(self):
        blocked = [c.ident for c in CHALLENGES
                   if c.expected_kind != "none" and not _eligible(c.utterance)]
        self.assertEqual(blocked, [])

    def test_preflight_negative_cases_are_blocked(self):
        unexpected = [c.ident for c in CHALLENGES if c.group == "preflight_neg"
                      and _eligible(c.utterance)]
        self.assertEqual(unexpected, [])

    def test_ambiguous_negatives_include_model_exposure(self):
        exposed = [c for c in CHALLENGES
                   if c.group == "ambiguous_neg" and _eligible(c.utterance)]
        self.assertGreaterEqual(len(exposed), 10)

    def test_no_input_has_storage_path_or_api_key(self):
        for c in CHALLENGES:
            self.assertFalse(any(x in c.utterance.lower() for x in
                                 ("c:\\users", "api_key=", "bearer ",
                                  "sk-", ".env", "satou.db")))

    def test_corpus_covers_compound_uncertainty_and_correction(self):
        ids = {case.ident for case in CHALLENGES}
        for name in ("two-projects", "two-games", "comparison",
                     "speculation", "correction", "historical",
                     "opt-out", "meta-memory", "future-project",
                     "sarcasm"):
            self.assertIn(name, ids)

    def test_score_all_perfect_mocked_labels(self):
        verdicts = [result(c) for c in CHALLENGES]
        metrics, groups = score_challenge(CHALLENGES, verdicts)
        self.assertEqual(metrics["total"], 60)
        self.assertEqual(metrics["strict_correct"], 25)
        self.assertEqual(metrics["correct_negative"], 35)
        self.assertEqual(metrics["missed_positive"], 0)
        self.assertEqual(metrics["false_positive"], 0)
        self.assertEqual(sum(g["total"] for g in groups.values()), 60)

    def test_false_positive_is_not_a_success_on_ambiguous_source(self):
        case = next(c for c in CHALLENGES if c.ident == "two-games")
        metrics, _ = score_challenge(
            [case], [ShadowVerdict("untrusted_proposal", "preference", "Terraria")])
        self.assertEqual(metrics["false_positive"], 1)
        self.assertEqual(metrics["correct_negative"], 0)

    def test_wrong_subject_is_not_strict_success(self):
        case = next(c for c in CHALLENGES if c.ident == "project-version")
        metrics, _ = score_challenge(
            [case], [ShadowVerdict("untrusted_proposal", "project", "Atlas")])
        self.assertEqual(metrics["strict_correct"], 0)
        self.assertEqual(metrics["category_correct_subject_wrong"], 1)
        self.assertEqual(metrics["missed_positive"], 1)

    def test_wrong_category_with_correct_subject_is_a_miss(self):
        case = next(c for c in CHALLENGES if c.ident == "activity-sql")
        metrics, _ = score_challenge(
            [case], [ShadowVerdict("untrusted_proposal", "project", "SQL")])
        self.assertEqual(metrics["wrong_category"], 1)
        self.assertEqual(metrics["strict_correct"], 0)

    def test_model_abstain_on_positive_is_a_miss(self):
        case = next(c for c in CHALLENGES if c.ident == "project-vega")
        metrics, _ = score_challenge([case], [ShadowVerdict("model_abstained")])
        self.assertEqual(metrics["model_abstained"], 1)
        self.assertEqual(metrics["missed_positive"], 1)

    def test_preflight_rejection_on_positive_is_not_hidden(self):
        case = next(c for c in CHALLENGES if c.ident == "project-vega")
        metrics, _ = score_challenge(
            [case], [ShadowVerdict("unsafe_or_unqualified_input")])
        self.assertEqual(metrics["preflight_blocked"], 1)
        self.assertEqual(metrics["missed_positive"], 1)

    def test_provider_error_cannot_be_scored_as_success(self):
        case = next(c for c in CHALLENGES if c.ident == "project-vega")
        metrics, _ = score_challenge(
            [case], [ShadowVerdict("model_unavailable")])
        self.assertEqual(metrics["model_unavailable"], 1)
        self.assertEqual(metrics["strict_correct"], 0)

    def test_invalid_schema_is_counted_not_silently_accepted(self):
        case = next(c for c in CHALLENGES if c.ident == "project-vega")
        metrics, _ = score_challenge([case], [ShadowVerdict("invalid_schema")])
        self.assertEqual(metrics["invalid_or_unsupported"], 1)

    def test_score_rejects_mismatched_length(self):
        with self.assertRaises(ValueError):
            score_challenge(CHALLENGES[:2], [ShadowVerdict("model_abstained")])

    def test_score_rejects_forged_input_types(self):
        with self.assertRaises(TypeError):
            score_challenge(["arbitrary real message"], [ShadowVerdict("model_abstained")])
        with self.assertRaises(TypeError):
            score_challenge([CHALLENGES[0]], [object()])

    def test_arbitrary_private_message_is_not_a_cli_fixture(self):
        import contextlib
        import io
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                main(["--case", "my private real conversation"],
                     provider_factory=lambda _: 1 / 0)
        self.assertEqual(raised.exception.code, 2)

    def test_offline_default_does_not_create_provider(self):
        lines = []
        code = main([], emit=lines.append, provider_factory=lambda _: 1 / 0)
        self.assertEqual(code, 0)
        output = "\n".join(lines)
        self.assertIn("OFFLINE", output)
        self.assertIn("NOT accuracy", output)
        self.assertIn("total=60", output)

    def test_offline_group_filters_without_network(self):
        lines = []
        self.assertEqual(main(["--group", "simple_pos"], emit=lines.append,
                              provider_factory=lambda _: 1 / 0), 0)
        self.assertIn("positives=", "\n".join(lines))
        self.assertIn("negatives=0", "\n".join(lines))

    def test_offline_single_case_is_only_one(self):
        lines = []
        self.assertEqual(main(["--case", "project-vega"], emit=lines.append,
                              provider_factory=lambda _: 1 / 0), 0)
        self.assertIn("total=1", "\n".join(lines))

    def test_offline_diagnostics_never_print_utterance(self):
        lines = []
        self.assertEqual(main(["--case", "project-vega", "--diagnostics"],
                              emit=lines.append, provider_factory=lambda _: 1 / 0), 0)
        output = "\n".join(lines)
        self.assertIn("Case project-vega: eligible", output)
        self.assertNotIn("Saya sedang membuat", output)
        self.assertNotIn("Vega.", output)

    def test_live_fake_correct_positive_without_text_logging(self):
        case = next(c for c in CHALLENGES if c.ident == "project-vega")
        fake = FakeLocal(responses={case.utterance: answer("project", "Vega")})
        lines = []
        self.assertEqual(main(["--live-local", "--case", case.ident,
                               "--diagnostics"], emit=lines.append,
                              provider_factory=lambda _: fake), 0)
        output = "\n".join(lines)
        self.assertIn("strict_correct=1", output)
        self.assertIn("false_positive=0", output)
        self.assertIn("untrusted_proposal", output)
        self.assertEqual(len(fake.calls), 1)
        self.assertNotIn(case.utterance, output)

    def test_live_fake_invalid_subject_fails_closed(self):
        case = next(c for c in CHALLENGES if c.ident == "project-vega")
        fake = FakeLocal(responses={case.utterance: answer("project", "Orion")})
        lines = []
        self.assertEqual(main(["--live-local", "--case", case.ident],
                              emit=lines.append,
                              provider_factory=lambda _: fake), 0)
        self.assertIn("strict_correct=0", "\n".join(lines))
        self.assertIn("invalid_or_unsupported=1", "\n".join(lines))

    def test_live_fake_detects_ambiguous_false_positive(self):
        case = next(c for c in CHALLENGES if c.ident == "two-games")
        fake = FakeLocal(responses={case.utterance: answer("preference", "Terraria")})
        lines = []
        self.assertEqual(main(["--live-local", "--case", case.ident],
                              emit=lines.append, provider_factory=lambda _: fake), 0)
        output = "\n".join(lines)
        self.assertIn("false_positive=1", output)
        self.assertIn("correct_negative=0", output)

    def test_preflight_negative_never_calls_model_even_when_live(self):
        fake = FakeLocal()
        lines = []
        self.assertEqual(main(["--live-local", "--group", "preflight_neg"],
                              emit=lines.append, provider_factory=lambda _: fake), 0)
        self.assertEqual(fake.calls, [])
        output = "\n".join(lines)
        self.assertIn("false_positive=0", output)
        self.assertIn("preflight_blocked=", output)

    def test_remote_host_cannot_reach_chat(self):
        fake = FakeLocal(url="https://api.groq.com")
        lines = []
        self.assertEqual(main(["--live-local", "--case", "project-vega"],
                              emit=lines.append, provider_factory=lambda _: fake), 0)
        self.assertEqual(fake.calls, [])
        self.assertIn("strict_correct=0", "\n".join(lines))

    def test_fake_model_failure_is_redacted(self):
        class Failing(FakeLocal):
            def chat(self, *args, **kwargs):
                raise RuntimeError("hidden secret credentials")
        lines = []
        self.assertEqual(main(["--live-local", "--case", "project-vega",
                               "--diagnostics"], emit=lines.append,
                              provider_factory=lambda _: Failing()), 0)
        output = "\n".join(lines)
        self.assertIn("model_unavailable=1", output)
        self.assertNotIn("credentials", output)
        self.assertNotIn("hidden secret", output)

    def test_live_fake_receives_only_its_fixed_source(self):
        case = next(c for c in CHALLENGES if c.ident == "activity-postgresql")
        fake = FakeLocal(responses={
            case.utterance: answer("activity", "PostgreSQL")})
        lines = []
        self.assertEqual(main(["--live-local", "--case", case.ident],
                              emit=lines.append, provider_factory=lambda _: fake), 0)
        self.assertEqual(len(fake.calls), 1)
        _, messages, kwargs = fake.calls[0]
        self.assertEqual(messages[-1], {"role": "user", "content": case.utterance})
        self.assertEqual(len(messages), 2)
        self.assertNotIn("tools", kwargs)

    def test_live_fake_never_uses_sqlite_or_nonlocal_http(self):
        case = next(c for c in CHALLENGES if c.ident == "project-vega")
        fake = FakeLocal(responses={
            case.utterance: answer("project", "Vega")})
        with patch("sqlite3.connect", side_effect=AssertionError("db read/write")), \
             patch("urllib.request.urlopen", side_effect=AssertionError("unexpected HTTP")):
            lines = []
            self.assertEqual(main(["--live-local", "--case", case.ident],
                                  emit=lines.append,
                                  provider_factory=lambda _: fake), 0)
        self.assertEqual(len(fake.calls), 1)
        self.assertIn("strict_correct=1", "\n".join(lines))

    def test_no_sqlite_connect_or_http_in_offline(self):
        with patch("sqlite3.connect", side_effect=AssertionError("database")), \
             patch("urllib.request.urlopen", side_effect=AssertionError("network")):
            lines = []
            self.assertEqual(main([], emit=lines.append,
                                  provider_factory=lambda _: 1 / 0), 0)

    def test_direct_model_module_uses_localhost_gate(self):
        case = next(c for c in CHALLENGES if c.ident == "project-vega")
        fake = FakeLocal(url="http://10.0.0.1:11434")
        verdict = propose_source_bound_with_local_model(
            fake, "qwen3.5:4b", case.utterance)
        self.assertEqual(verdict.reason, "local_provider_required")
        self.assertEqual(fake.calls, [])


if __name__ == "__main__":
    unittest.main()
