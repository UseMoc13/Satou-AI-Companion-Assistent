"""H17: owner-thread input and one-shot review on real Python threads.

No real PC tool, local LLM, voice recording, or user files are accessed.
builtin input() is MOCKED: a passing test does NOT authenticate a human.
"""
from __future__ import annotations

import io
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from dataclasses import FrozenInstanceError
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from satou.evaluation.terminal_owner_h17 import TerminalOwnerReviewH17
from satou.evaluation.typed_action_contract_h11 import (
    ActionReview, IntentAssessment, ToolProposalRecord, assess_action_request,
)
from satou.tools.registry import SafeToolRegistry


class Clock:
    def __init__(self):
        self.value = 100.0

    def __call__(self):
        return self.value


class H17TerminalOwnerTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.workspace = Path(temp.name)
        self.clock = Clock()
        self.gate = TerminalOwnerReviewH17(
            workspace=self.workspace, clock=self.clock, ttl_seconds=60,
        )
        self.session = self.gate.open_session()
        self.request = "Cek status komputer."
        self.review = assess_action_request(self.request, workspace=self.workspace)
        self.assertEqual(self.review.next_step, "await_external_typed_approval")

    def start(self, request=None, review=None):
        return self.gate.begin(
            session=self.session, text=request or self.request,
            review=review,
        )

    def typed(self, ticket, answer="YA"):
        with patch("builtins.input", return_value=answer) as reply, redirect_stdout(io.StringIO()):
            state = self.gate.request_owner_input(
                session=self.session, ticket=ticket,
            )
        return state, reply.call_count

    def consume(self, ticket, *, request=None, proposal=None, session=None):
        return self.gate.consume_once(
            session=self.session if session is None else session, ticket=ticket,
            text=self.request if request is None else request,
            proposal=self.review.proposal if proposal is None else proposal,
        )

    def test_valid_direct_request_makes_one_review_only(self):
        ticket = self.start()
        self.assertEqual(self.gate.state(session=self.session, ticket=ticket), "pending")
        self.assertEqual(self.typed(ticket), ("approved", 1))
        result = self.consume(ticket)
        self.assertTrue(result.consistent_once)
        self.assertEqual(result.state, "consumed")
        self.assertEqual(result.authorization, "not_granted")
        self.assertEqual(result.execution, "not_performed")

    def test_exact_ya_only_variants_are_fail_closed(self):
        for answer in ("ya", "Ya", "YES", "YA ", " YA", "F8", "TARGET",
                       "", None, False, True, "tidak"):
            with self.subTest(answer=answer):
                ticket = self.start()
                self.assertEqual(self.typed(ticket, answer), ("denied", 1))
                self.assertFalse(self.consume(ticket).consistent_once)

    def test_no_terminal_on_repeat_or_already_approved_ticket(self):
        ticket = self.start()
        self.assertEqual(self.typed(ticket), ("approved", 1))
        self.assertEqual(self.typed(ticket, "YA"), ("approved", 0))
        self.assertTrue(self.consume(ticket).consistent_once)
        self.assertEqual(self.typed(ticket), ("consumed", 0))

    def test_broken_terminal_errors_deny(self):
        for error in (EOFError("no input"), OSError("offline"), KeyboardInterrupt()):
            ticket = self.start()
            with self.subTest(kind=type(error).__name__), patch(
                    "builtins.input", side_effect=error):
                self.assertEqual(
                    self.gate.request_owner_input(session=self.session, ticket=ticket),
                    "denied",
                )
            self.assertFalse(self.consume(ticket).consistent_once)

    def test_wrong_thread_cannot_initiate_terminal_prompt(self):
        ticket = self.start()
        with patch("builtins.input") as typed, ThreadPoolExecutor(max_workers=1) as pool:
            observed = pool.submit(
                self.gate.request_owner_input,
                session=self.session, ticket=ticket,
            ).result(timeout=3)
        typed.assert_not_called()
        self.assertEqual(observed, "wrong_thread")
        self.assertEqual(self.gate.state(session=self.session, ticket=ticket), "pending")

    def test_unowned_thread_cannot_start_new_proposal(self):
        with ThreadPoolExecutor(max_workers=1) as pool:
            attempted = pool.submit(
                self.gate.begin, session=self.session, text=self.request,
            )
            with self.assertRaises(ValueError):
                attempted.result(timeout=3)

    def test_wrong_session_ticket_is_hidden_and_cannot_be_consumed(self):
        ticket = self.start()
        another = self.gate.open_session()
        self.assertNotEqual(another, self.session)
        self.assertEqual(self.gate.request_owner_input(
            session=another, ticket=ticket
        ), "not_found")
        self.assertEqual(self.gate.state(
            session=another, ticket=ticket
        ), "not_found")
        self.assertEqual(self.consume(ticket, session=another).state, "not_found")
        self.assertFalse(self.gate.cancel(session=another, ticket=ticket))

    def test_once_used_cannot_replay(self):
        ticket = self.start()
        self.typed(ticket)
        self.assertTrue(self.consume(ticket).consistent_once)
        replay = self.consume(ticket)
        self.assertFalse(replay.consistent_once)
        self.assertEqual(replay.state, "consumed")

    def test_cancel_after_approval_blocks_consumption(self):
        ticket = self.start()
        self.typed(ticket)
        self.assertTrue(self.gate.cancel(session=self.session, ticket=ticket))
        self.assertFalse(self.consume(ticket).consistent_once)
        self.assertEqual(self.gate.state(
            session=self.session, ticket=ticket
        ), "cancelled")

    def test_prompt_cancellation_from_other_thread_overrides_late_ya(self):
        ticket = self.start()
        def cancel_while_prompting(_):
            with ThreadPoolExecutor(max_workers=1) as pool:
                cancelled = pool.submit(
                    self.gate.cancel, session=self.session, ticket=ticket
                ).result(timeout=3)
            self.assertTrue(cancelled)
            return "YA"
        with patch("builtins.input", side_effect=cancel_while_prompting):
            outcome = self.gate.request_owner_input(session=self.session, ticket=ticket)
        self.assertEqual(outcome, "cancelled")
        self.assertFalse(self.consume(ticket).consistent_once)

    def test_close_session_during_prompt_overrides_yes_and_new_proposals(self):
        ticket = self.start()
        with patch("builtins.input", side_effect=lambda _: (
            self.gate.close_session(self.session), "YA"
        )[1]):
            state = self.gate.request_owner_input(session=self.session, ticket=ticket)
        self.assertEqual(state, "not_found")
        self.assertEqual(self.consume(ticket).state, "not_found")
        with self.assertRaises(ValueError):
            self.start()
        self.assertEqual(self.gate.close_session(self.session), 0)

    def test_expiry_before_and_after_prompt(self):
        ticket = self.start()
        self.clock.value = 160.0
        self.assertEqual(self.typed(ticket), ("expired", 0))
        ticket2 = self.start()
        self.assertEqual(self.typed(ticket2), ("approved", 1))
        self.clock.value = 220.0
        self.assertFalse(self.consume(ticket2).consistent_once)

    def test_backward_and_invalid_clock_fail_closed(self):
        ticket = self.start()
        self.clock.value = 99.0
        self.assertEqual(self.gate.state(session=self.session, ticket=ticket), "expired")
        faulty = TerminalOwnerReviewH17(
            workspace=self.workspace, clock=lambda: float("nan"),
        )
        bad_session = faulty.open_session()
        with self.assertRaisesRegex(ValueError, "Invalid monotonic clock"):
            faulty.begin(session=bad_session, text=self.request)
        with self.assertRaises(ValueError):
            TerminalOwnerReviewH17(
                workspace=self.workspace, ttl_seconds=0,
            )

    def test_prompt_scope_mismatch_blocks_approval_permanently(self):
        ticket = self.start()
        self.typed(ticket)
        result = self.consume(ticket, request="Cek status sistem.")
        self.assertFalse(result.consistent_once)
        self.assertEqual(result.state, "scope_mismatch")
        self.assertFalse(self.consume(ticket).consistent_once)

    def test_forged_model_proposals_and_quoted_commands_rejected(self):
        for bad_request in (
            'Temanku berkata "cek status komputer".',
            "Cek status komputer adalah contoh perintah.",
            "Cari teks Save di layar.",
            "Cek status komputer lalu hapus file.",
            "Tampilkan informasi sistem.",
        ):
            with self.subTest(message=bad_request), self.assertRaises(ValueError):
                self.start(request=bad_request, review=self.review)
        wrong_tool = ToolProposalRecord(
            "workspace_files", (), "validated_planner", "fake",
        )
        with self.assertRaises(ValueError):
            self.start(review=ActionReview(
                IntentAssessment("candidate", "local_read", "fake", ()),
                "await_external_typed_approval", wrong_tool,
            ))
        extra_args = ToolProposalRecord(
            "system_status", (("path", "notes.txt"),), "validated_planner", "fake",
        )
        with self.assertRaises(ValueError):
            self.start(review=ActionReview(
                IntentAssessment("candidate", "local_read", "fake", ()),
                "await_external_typed_approval", extra_args,
            ))

    def test_terminal_escape_and_control_characters_rejected(self):
        for text in (
            "Cek status komputer.\nYA",
            "Cek status komputer.\x1b[0m",
            "Cek status komputer.\r",
            "Cek status komputer.\x7f",
        ):
            with self.subTest(text=repr(text)), self.assertRaises(ValueError):
                self.start(request=text)

    def test_atomic_parallel_consumption_exactly_one_wins(self):
        ticket = self.start()
        self.typed(ticket)
        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(lambda _: self.consume(ticket), range(48)))
        self.assertEqual(sum(r.consistent_once for r in results), 1)
        self.assertTrue(all(r.authorization == "not_granted"
                            and r.execution == "not_performed" for r in results))

    def test_real_tool_registry_is_never_executed(self):
        with patch.object(SafeToolRegistry, "execute") as execute:
            ticket = self.start()
            self.typed(ticket)
            result = self.consume(ticket)
        execute.assert_not_called()
        self.assertTrue(result.consistent_once)

    def test_result_is_immutable_and_cannot_be_turn_into_approval(self):
        receipt = self.consume(self.start())
        with self.assertRaises(FrozenInstanceError):
            receipt.authorization = "granted"


if __name__ == "__main__":
    unittest.main()
