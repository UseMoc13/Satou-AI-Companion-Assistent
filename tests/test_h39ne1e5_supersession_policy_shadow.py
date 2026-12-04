"""H39-NE1E.5: deterministic synthetic supersession and rollback contracts.

No live memory, network, tool permissions or production reply mutation.
"""
from dataclasses import asdict, replace
import unittest

from satou.memory.supersession_policy_shadow_h39ne1e5 import (
    MemoryClaimFixture, SyntheticCorrectionApproval, SupersessionPreview,
    preview_supersession,
)

OLD_TIME = "2026-01-10T09:00:00+07:00"
NEW_TIME = "2026-02-12T12:00:00+07:00"
APPROVED = "2026-02-12T13:00:00+07:00"
ACTIVE = "2026-02-12T14:00:00+07:00"
LATE = "2026-03-01T10:00:00+07:00"
NOW = "2026-04-01T00:00:00+07:00"


def atlas_pair():
    old = MemoryClaimFixture(
        ref="legacy-0001", version="rev-old-1",
        source="legacy_fact", owner="user", scope="shared",
        character="", category="project", subject="Atlas",
        content="Proyek Atlas masih dikerjakan.", updated_at=OLD_TIME,
    )
    new = MemoryClaimFixture(
        ref="curated-0001", version="rev-new-1",
        source="curated", owner="user", scope="shared",
        character="", category="project", subject="Atlas",
        title="Atlas", content="Proyek Atlas sudah selesai.",
        updated_at=NEW_TIME,
    )
    return old, new


def atlas_approval():
    return SyntheticCorrectionApproval(
        old_ref="legacy-0001", old_version="rev-old-1",
        new_ref="curated-0001", new_version="rev-new-1",
        category="project", subject="Atlas",
        actor="user", origin="synthetic_trusted_ui_fixture",
        confirmed=True, confirmed_at=APPROVED, effective_at=NEW_TIME,
    )


class SupersessionPolicyShadowTests(unittest.TestCase):
    def setUp(self):
        self.old, self.new = atlas_pair()
        self.approval = atlas_approval()

    def preview(self, claims=None, approvals=None, as_of=NOW):
        return preview_supersession(
            [self.old, self.new] if claims is None else claims,
            [] if approvals is None else approvals,
            as_of=as_of,
        )

    def test_mixed_case_subject_is_valid_even_when_evidence_casefolds(self):
        old = replace(self.old, subject="ATLAS")
        new = replace(self.new, subject="atlas", title="atlas")
        approval = replace(self.approval, subject="AtLaS")
        self.assertEqual(
            self.preview(claims=[old, new], approvals=[approval]).status,
            "confirmed_supersession_preview",
        )

    def test_casefold_phrase_still_rejects_prefix_collision(self):
        old = replace(self.old, content="Proyek AtlasII masih dikerjakan.")
        with self.assertRaises(ValueError):
            self.preview(claims=[old, self.new])

    def test_unconfirmed_contradiction_cannot_choose_newer_edit(self):
        self.assertEqual(self.preview().status, "needs_explicit_confirmation")
        self.assertEqual(
            self.preview(claims=[
                replace(self.old, updated_at=NEW_TIME),
                replace(self.new, updated_at=OLD_TIME),
            ]).status, "needs_explicit_confirmation",
        )

    def test_explicit_synthetic_user_confirmation_is_preview_only(self):
        report = self.preview(approvals=[self.approval])
        self.assertEqual(report.status, "confirmed_supersession_preview")
        self.assertFalse(report.can_change_reply)
        self.assertFalse(report.can_write_memory)
        self.assertIsInstance(report, SupersessionPreview)

    def test_original_input_fixtures_are_not_modified(self):
        old_before, new_before, approval_before = (
            self.old, self.new, self.approval
        )
        self.preview(approvals=[self.approval])
        self.assertEqual((self.old, self.new, self.approval),
                         (old_before, new_before, approval_before))

    def test_confirmation_cannot_take_effect_in_future(self):
        result = self.preview(approvals=[self.approval], as_of=OLD_TIME)
        self.assertEqual(result.status, "confirmation_not_yet_effective")

    def test_explicit_future_effective_date_blocks(self):
        later = replace(self.approval, effective_at=LATE)
        self.assertEqual(
            self.preview(approvals=[later], as_of=ACTIVE).status,
            "confirmation_not_yet_effective",
        )
        self.assertEqual(
            self.preview(approvals=[later], as_of=NOW).status,
            "confirmed_supersession_preview",
        )

    def test_approval_confirmed_at_future_cannot_time_travel(self):
        approval = replace(self.approval, confirmed_at=LATE)
        self.assertEqual(
            self.preview(approvals=[approval], as_of=ACTIVE).status,
            "confirmation_not_yet_effective",
        )

    def test_revocation_restores_unresolved_state_without_writes(self):
        revoked = replace(self.approval, revoked_at=LATE)
        old_status = self.preview(
            approvals=[revoked], as_of="2026-02-20T00:00:00+07:00")
        self.assertEqual(old_status.status, "confirmed_supersession_preview")
        new_status = self.preview(approvals=[revoked], as_of=NOW)
        self.assertEqual(new_status.status, "confirmation_revoked")
        self.assertFalse(new_status.can_change_reply)
        self.assertFalse(new_status.can_write_memory)

    def test_rollback_cannot_precede_approval(self):
        revoked = replace(self.approval, revoked_at=OLD_TIME)
        with self.assertRaises(ValueError):
            self.preview(approvals=[revoked])

    def test_reversed_source_record_order_has_no_approval(self):
        self.assertEqual(
            self.preview(claims=[self.new, self.old],
                         approvals=[self.approval]).status,
            "stale_or_wrong_confirmation",
        )

    def test_stale_old_version_refuses_confirmation(self):
        old = replace(self.old, version="rev-old-2")
        self.assertEqual(
            self.preview(claims=[old, self.new],
                         approvals=[self.approval]).status,
            "stale_or_wrong_confirmation",
        )

    def test_stale_new_version_refuses_confirmation(self):
        new = replace(self.new, version="rev-new-2")
        self.assertEqual(
            self.preview(claims=[self.old, new],
                         approvals=[self.approval]).status,
            "stale_or_wrong_confirmation",
        )

    def test_wrong_user_subject_in_approval_refuses(self):
        wrong = replace(self.approval, subject="Orion")
        self.assertEqual(
            self.preview(approvals=[wrong]).status,
            "stale_or_wrong_confirmation",
        )

    def test_category_mismatch_in_approval_refuses(self):
        wrong = replace(self.approval, category="preference")
        self.assertEqual(
            self.preview(approvals=[wrong]).status,
            "stale_or_wrong_confirmation",
        )

    def test_fake_voice_model_or_untrusted_origin_is_not_authorized(self):
        for origin in ("voice", "model", "chat", "api", "trusted_ui", ""):
            with self.subTest(origin=origin), self.assertRaises(ValueError):
                self.preview(approvals=[replace(self.approval, origin=origin)])

    def test_false_or_string_confirmation_rejected(self):
        for value in (False, "true", 1, None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.preview(approvals=[replace(self.approval, confirmed=value)])

    def test_actor_must_be_explicit_synthetic_user(self):
        for actor in ("assistant", "capri", "satou", "", "system"):
            with self.subTest(actor=actor), self.assertRaises(ValueError):
                self.preview(approvals=[replace(self.approval, actor=actor)])

    def test_character_scoped_records_are_rejected(self):
        for item in (replace(self.old, scope="character", character="capri"),
                     replace(self.old, character="satou"),
                     replace(self.old, owner="assistant")):
            with self.subTest(item=item.scope+item.character), self.assertRaises(ValueError):
                self.preview(claims=[item, self.new])

    def test_raw_legacy_personal_memory_not_bypassing_scope(self):
        bad = replace(self.old, scope="private")
        with self.assertRaises(ValueError):
            self.preview(claims=[bad, self.new])

    def test_different_names_not_assumed_related(self):
        old = replace(self.old, subject="Orion",
                      content="Proyek Orion East masih aktif.")
        new = replace(self.new, subject="Orion",
                      title="Orion West",
                      content="Proyek Orion West sudah selesai.")
        result = self.preview(claims=[old, new])
        self.assertEqual(result.status, "unrelated_or_uncertain_scope")

    def test_different_subjects_do_not_collapse(self):
        second = replace(self.new, subject="Orion", title="Orion",
                         content="Proyek Orion sudah selesai.")
        self.assertEqual(
            self.preview(claims=[self.old, second]).status,
            "unrelated_or_uncertain_scope",
        )

    def test_different_project_phases_are_not_superseded(self):
        old = replace(self.old, content="Proyek Atlas tahap satu sudah selesai.")
        new = replace(self.new, content="Proyek Atlas tahap dua masih aktif.")
        self.assertEqual(
            self.preview(claims=[old, new],
                         approvals=[self.approval]).status,
            "unrelated_or_uncertain_scope",
        )

    def test_historical_then_current_not_flagged_as_current_conflict(self):
        old = replace(self.old, content="Dulu Proyek Atlas masih dikerjakan.")
        new = replace(self.new, content="Sekarang Proyek Atlas sudah selesai.")
        self.assertEqual(
            self.preview(claims=[old, new],
                         approvals=[self.approval]).status,
            "no_current_conflict",
        )

    def test_duplicate_records_have_no_current_conflict(self):
        new = replace(self.new, content=self.old.content)
        self.assertEqual(
            self.preview(claims=[self.old, new],
                         approvals=[self.approval]).status,
            "no_current_conflict",
        )

    def test_preference_change_requires_approval_too(self):
        old = replace(self.old, category="preference", subject="Arknights",
                      content="Aku suka Arknights.")
        new = replace(self.new, category="preference", subject="Arknights",
                      title="Arknights", content="Aku tidak suka Arknights.")
        self.assertEqual(
            self.preview(claims=[old, new]).status,
            "needs_explicit_confirmation",
        )
        a = replace(self.approval, category="preference", subject="Arknights")
        self.assertEqual(
            self.preview(claims=[old, new], approvals=[a]).status,
            "confirmed_supersession_preview",
        )

    def test_unknown_status_cannot_be_resolved_automatically(self):
        old = replace(self.old, content="Proyek Atlas diumumkan.")
        self.assertEqual(
            self.preview(claims=[old, self.new],
                         approvals=[self.approval]).status,
            "no_current_conflict",
        )

    def test_three_candidates_abstain_not_pairwise_pick(self):
        third = replace(self.old, ref="legacy-0002")
        report = self.preview(claims=[self.old, self.new, third],
                              approvals=[self.approval])
        self.assertEqual(report.status, "insufficient_or_ambiguous_evidence")

    def test_multiple_approvals_abstain(self):
        dup = replace(self.approval, new_version="rev-new-2")
        self.assertEqual(
            self.preview(approvals=[self.approval, dup]).status,
            "ambiguous_confirmations",
        )

    def test_no_candidates_and_one_candidate_are_not_comparable(self):
        self.assertEqual(
            self.preview(claims=[]).status,
            "insufficient_or_ambiguous_evidence",
        )
        self.assertEqual(
            self.preview(claims=[self.old]).status,
            "insufficient_or_ambiguous_evidence",
        )

    def test_claim_and_approval_limits_are_hard(self):
        claims = [
            replace(self.old, ref=f"record-{i}") for i in range(9)
        ]
        with self.assertRaises(ValueError):
            self.preview(claims=claims)
        with self.assertRaises(ValueError):
            self.preview(approvals=[self.approval] * 5)

    def test_duplicate_record_identity_rejected(self):
        wrong = replace(self.new, ref=self.old.ref)
        with self.assertRaises(ValueError):
            self.preview(claims=[self.old, wrong])

    def test_invalid_unaware_or_missing_as_of_time_rejected(self):
        for invalid in ("", "2026-02-12T13:00:00", "tomorrow", None):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.preview(as_of=invalid)

    def test_timezone_aware_effective_instant_compares_offsets(self):
        approval = replace(
            self.approval, confirmed_at="2026-02-12T06:00:00+00:00",
            effective_at="2026-02-12T05:00:00+00:00",
        )
        self.assertEqual(
            self.preview(approvals=[approval], as_of=ACTIVE).status,
            "confirmed_supersession_preview",
        )

    def test_updated_at_is_not_a_authority_or_truth_source(self):
        new = replace(self.new, updated_at="2030-12-31T00:00:00+00:00")
        self.assertEqual(
            self.preview(claims=[self.old, new]).status,
            "needs_explicit_confirmation",
        )

    def test_malformed_record_reference_types_fail_closed(self):
        for ref in (None, 5, [], {}):
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                self.preview(claims=[replace(self.old, ref=ref), self.new])

    def test_malformed_confirmation_reference_types_fail_closed(self):
        for ref in (None, 5, [], {}):
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                self.preview(approvals=[replace(self.approval, old_ref=ref)])

    def test_invalid_category_type_rejected_before_lookup(self):
        with self.assertRaises(ValueError):
            self.preview(claims=[replace(self.old, category=[]), self.new])
        with self.assertRaises(ValueError):
            self.preview(approvals=[replace(self.approval, category=[])])

    def test_bare_text_cannot_be_used_as_a_confirmation(self):
        with self.assertRaises(ValueError):
            self.preview(approvals=["Aku setuju ganti memori."])

    def test_no_private_text_in_safe_log_or_public_report(self):
        report = self.preview(approvals=[self.approval])
        log = report.safe_log()
        for text in ("Atlas", "legacy-0001", "curated-0001",
                     "Proyek", "2026", "rev-old-1", "rev-new-1"):
            self.assertNotIn(text, log)
            self.assertNotIn(text, repr(report))
        self.assertEqual(set(asdict(report)),
                         {"status", "category", "candidate_count",
                          "approvals_considered", "can_change_reply",
                          "can_write_memory"})
        self.assertFalse(report.can_write_memory)
        self.assertFalse(report.can_change_reply)

    def test_mismatched_source_category_is_not_authorized(self):
        new = replace(self.new, category="preference",
                      subject="Atlas", content="Aku tidak suka Atlas.")
        self.assertEqual(
            self.preview(claims=[self.old, new]).status,
            "unrelated_or_uncertain_scope",
        )


if __name__ == "__main__":
    unittest.main()
