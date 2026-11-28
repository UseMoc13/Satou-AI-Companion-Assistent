"""H39-NE1E.7J.2: local terminal consent state machine safety tests."""
import contextlib
import inspect
import io
import json
import unittest
from unittest.mock import patch

from satou.memory.groq_memory_shadow_h39ne1e7i import (
    GroqMemoryShadowVerdict, validate_synthetic_reply,
)
from satou.memory.local_consent_prototype_h39ne1e7j2 import (
    LocalSyntheticConsentController,
)
from scripts.demo_local_memory_confirmation_h39ne1e7j2 import main


def proposal(ident="n01", kind="project", subject="Rainfall"):
    return validate_synthetic_reply(
        ident, json.dumps({"kind": kind, "subject": subject})
    )


class LocalConsentPrototypeTests(unittest.TestCase):
    def setUp(self):
        self.owner = LocalSyntheticConsentController()

    def open(self):
        return self.owner.open_review("n01", proposal())

    def confirmed(self):
        card = self.open()
        return self.owner.save_local(
            card.token, card.preview_digest, confirmation="SIMPAN",
        )

    def test_open_review_only_synthetic_review_required(self):
        card = self.open()
        self.assertEqual(card.case_id, "n01")
        self.assertEqual(card.kind, "project")
        self.assertEqual(card.subject, "Rainfall")
        self.assertEqual(len(card.preview_digest), 64)
        self.assertGreaterEqual(len(card.token), 20)
        self.assertEqual(self.owner.counts()["local_confirmed"], 0)
        self.assertNotIn("Rainfall", repr(card))
        self.assertNotIn(card.token, repr(card))

    def test_reject_unrecognized_source_or_error(self):
        with self.assertRaises(PermissionError):
            self.owner.open_review("unknown", proposal())
        with self.assertRaises(PermissionError):
            self.owner.open_review(
                "n01", GroqMemoryShadowVerdict("provider_unavailable"),
            )
        with self.assertRaises(PermissionError):
            self.owner.open_review("b01", GroqMemoryShadowVerdict(
                "untrusted_proposal", "preference", "game Ember",
            ))

    def test_duplicate_pending_review_is_blocked(self):
        self.open()
        with self.assertRaises(PermissionError):
            self.open()
        self.assertEqual(self.owner.counts()["pending"], 1)

    def test_invalid_digest_or_token_fails_without_changes(self):
        card = self.open()
        for token, digest in (
            ("fake", card.preview_digest),
            (card.token, "0" * 64),
            (card.token, 10),
            (None, card.preview_digest),
        ):
            with self.subTest(token_type=type(token).__name__), self.assertRaises(
                PermissionError
            ):
                self.owner.save_local(token, digest, confirmation="SIMPAN")
        self.assertEqual(self.owner.counts()["pending"], 1)

    def test_rejected_confirmation_cannot_approve(self):
        card = self.open()
        for invalid in ("ya", "IYA", "SAVE", "BAGIKAN KE GROQ", "", None):
            with self.subTest(invalid=invalid), self.assertRaises(PermissionError):
                self.owner.save_local(
                    card.token, card.preview_digest, confirmation=invalid
                )
        self.assertEqual(self.owner.counts()["local_confirmed"], 0)

    def test_save_local_does_not_grant_cloud(self):
        record = self.confirmed()
        self.assertFalse(record.share_with_groq)
        self.assertEqual(record.status, "locally_confirmed")
        self.assertEqual(self.owner.counts()["local_confirmed"], 1)
        self.assertEqual(self.owner.counts()["groq_share_opted_in"], 0)
        self.assertEqual(self.owner.counts()["database_writes"], 0)
        self.assertEqual(self.owner.counts()["cloud_requests"], 0)
        self.assertNotIn("Rainfall", repr(record))
        self.assertNotIn(record.record_id, repr(record))

    def test_replay_save_token_rejected(self):
        card = self.open()
        self.owner.save_local(
            card.token, card.preview_digest, confirmation="SIMPAN"
        )
        with self.assertRaises(PermissionError):
            self.owner.save_local(
                card.token, card.preview_digest, confirmation="SIMPAN"
            )
        with self.assertRaises(PermissionError):
            self.owner.open_review("n01", proposal())

    def test_amend_requires_user_action_and_source_bound_text(self):
        card = self.open()
        for candidate in ("INJECTED SECRET", "Other", "Rain", 23, ""):
            with self.subTest(candidate=str(candidate)), self.assertRaises(
                ValueError
            ):
                self.owner.amend(
                    card.token, card.preview_digest, candidate,
                    confirmation="UBAH",
                )
        with self.assertRaises(PermissionError):
            self.owner.amend(
                card.token, card.preview_digest, "proyek Rainfall",
                confirmation="SIMPAN",
            )

    def test_amend_rotates_preview_digest_and_token(self):
        card = self.owner.open_review(
            "n01", proposal(subject="proyek Rainfall")
        )
        amended = self.owner.amend(
            card.token, card.preview_digest, "Rainfall",
            confirmation="UBAH",
        )
        self.assertNotEqual(card.token, amended.token)
        self.assertNotEqual(card.preview_digest, amended.preview_digest)
        with self.assertRaises(PermissionError):
            self.owner.save_local(
                card.token, card.preview_digest, confirmation="SIMPAN"
            )
        record = self.owner.save_local(
            amended.token, amended.preview_digest, confirmation="SIMPAN"
        )
        self.assertEqual(record.subject, "Rainfall")

    def test_reject_requires_explicit_action_and_tombstones(self):
        card = self.open()
        with self.assertRaises(PermissionError):
            self.owner.reject(card.token, card.preview_digest, confirmation="")
        self.owner.reject(card.token, card.preview_digest, confirmation="TOLAK")
        self.assertEqual(self.owner.counts()["tombstones"], 1)
        with self.assertRaises(PermissionError):
            self.owner.open_review("n01", proposal())
        self.assertEqual(self.owner.counts()["local_confirmed"], 0)

    def test_cloud_permission_is_a_separate_action(self):
        record = self.confirmed()
        for invalid in ("SIMPAN", "YA", "", None):
            with self.subTest(invalid=invalid), self.assertRaises(PermissionError):
                self.owner.grant_cloud(
                    record.record_id, confirmation=invalid,
                    expected_source_fingerprint=record.source_fingerprint,
                )
        with self.assertRaises(PermissionError):
            self.owner.grant_cloud(
                record.record_id, confirmation="BAGIKAN KE GROQ",
                expected_source_fingerprint="tampered",
            )
        approved = self.owner.grant_cloud(
            record.record_id, confirmation="BAGIKAN KE GROQ",
            expected_source_fingerprint=record.source_fingerprint,
        )
        self.assertTrue(approved.share_with_groq)
        self.assertEqual(self.owner.counts()["groq_share_opted_in"], 1)
        self.assertEqual(self.owner.counts()["cloud_requests"], 0)

    def test_cloud_revocation_updates_flag_without_network(self):
        record = self.confirmed()
        self.owner.grant_cloud(
            record.record_id, confirmation="BAGIKAN KE GROQ",
            expected_source_fingerprint=record.source_fingerprint,
        )
        with self.assertRaises(PermissionError):
            self.owner.revoke_cloud(record.record_id, confirmation="SIMPAN")
        revoked = self.owner.revoke_cloud(
            record.record_id, confirmation="CABUT IZIN"
        )
        self.assertFalse(revoked.share_with_groq)
        self.assertEqual(self.owner.counts()["cloud_requests"], 0)

    def test_deletion_erases_record_and_prevents_reuse(self):
        record = self.confirmed()
        with self.assertRaises(PermissionError):
            self.owner.delete_local(record.record_id, confirmation="TOLAK")
        self.owner.delete_local(record.record_id, confirmation="HAPUS")
        self.assertEqual(self.owner.counts()["local_confirmed"], 0)
        self.assertEqual(self.owner.counts()["tombstones"], 1)
        with self.assertRaises(PermissionError):
            self.owner.status(record.record_id)
        with self.assertRaises(PermissionError):
            self.owner.open_review("n01", proposal())

    def test_session_invalidates_pending_and_saved_tokens(self):
        pending = self.open()
        self.owner.invalidate_session()
        with self.assertRaises(PermissionError):
            self.owner.save_local(
                pending.token, pending.preview_digest, confirmation="SIMPAN"
            )
        other = LocalSyntheticConsentController()
        card = other.open_review("n01", proposal())
        saved = other.save_local(
            card.token, card.preview_digest, confirmation="SIMPAN"
        )
        other.invalidate_session()
        with self.assertRaises(PermissionError):
            other.status(saved.record_id)

    def test_no_foreign_controller_session_token_reuse(self):
        card = self.open()
        foreign = LocalSyntheticConsentController()
        with self.assertRaises(PermissionError):
            foreign.save_local(
                card.token, card.preview_digest, confirmation="SIMPAN"
            )

    def test_cli_does_not_prompt_without_interactive_optin(self):
        with patch(
            "builtins.input", side_effect=AssertionError("no keyboard access"),
        ):
            out = []
            self.assertEqual(main(["--case", "n01"], emit=out.append), 0)
        self.assertTrue(any("no cloud" in s for s in out))

    def test_cli_synthetic_local_save_no_cloud_by_default(self):
        responses = iter(["SIMPAN", "", ""])
        out = []
        self.assertEqual(
            main(["--case", "n01", "--interactive"],
                 input_fn=lambda _: next(responses), emit=out.append),
            0,
        )
        result = "\n".join(out)
        self.assertIn("SIMULATED_LOCAL_CONFIRMATION", result)
        self.assertIn("SIMULATED_GROQ_PERMISSION=false", result)
        self.assertIn("groq_share_opted_in=0", result)
        self.assertIn("database_writes=0", result)
        self.assertIn("cloud_requests=0", result)

    def test_cli_synthetic_cloud_optin_requires_distinct_step(self):
        responses = iter(["SIMPAN", "BAGIKAN KE GROQ", ""])
        out = []
        self.assertEqual(
            main(["--case", "n01", "--interactive"],
                 input_fn=lambda _: next(responses), emit=out.append),
            0,
        )
        result = "\n".join(out)
        self.assertIn("SIMULATED_GROQ_PERMISSION=true", result)
        self.assertIn("groq_share_opted_in=1", result)
        self.assertIn("cloud_requests=0", result)

    def test_cli_revoke_after_share(self):
        responses = iter(["SIMPAN", "BAGIKAN KE GROQ", "CABUT IZIN"])
        out = []
        self.assertEqual(
            main(["--case", "n01", "--interactive"],
                 input_fn=lambda _: next(responses), emit=out.append),
            0,
        )
        self.assertIn("groq_share_opted_in=0", "\n".join(out))

    def test_cli_reject_synthetic_negative_roleplay(self):
        out = []
        self.assertEqual(
            main(["--case", "a01", "--interactive"],
                 input_fn=lambda _: "TOLAK", emit=out.append),
            0,
        )
        self.assertIn("SIMULATED_REJECTED", "\n".join(out))

    def test_cli_edit_requires_second_save(self):
        responses = iter(["UBAH", "Rainfall", "SIMPAN", "", ""])
        out = []
        self.assertEqual(
            main(["--case", "n01", "--interactive"],
                 input_fn=lambda _: next(responses), emit=out.append),
            0,
        )
        text = "\n".join(out)
        self.assertIn("NEW_PREVIEW_SUBJECT_SYNTHETIC: Rainfall", text)
        self.assertIn("local_confirmed=1", text)

    def test_cli_invalid_edit_fail_closed(self):
        responses = iter(["UBAH", "Different User Secret"])
        out = []
        self.assertEqual(
            main(["--case", "n01", "--interactive"],
                 input_fn=lambda _: next(responses), emit=out.append),
            2,
        )
        self.assertIn("EDIT_REJECTED", "\n".join(out))

    def test_cli_delete_hard_removes_ephemeral_state(self):
        responses = iter(["SIMPAN", "", "HAPUS"])
        out = []
        self.assertEqual(
            main(["--case", "n01", "--interactive"],
                 input_fn=lambda _: next(responses), emit=out.append),
            0,
        )
        text = "\n".join(out)
        self.assertIn("SIMULATED_LOCAL_DELETED", text)
        self.assertIn("local_confirmed=0", text)

    def test_no_actual_memory_or_cloud_functions_in_new_modules(self):
        import satou.memory.local_consent_prototype_h39ne1e7j2 as module
        import scripts.demo_local_memory_confirmation_h39ne1e7j2 as cli
        source = inspect.getsource(module) + inspect.getsource(cli)
        for name in ("sqlite3", "MemorySuggestions", "StructuredMemory",
                     "MemoryStore", "urlopen", "groq_chat(",
                     "subprocess", "read_file", "screen_capture"):
            self.assertNotIn(name, source)


if __name__ == "__main__":
    unittest.main()
