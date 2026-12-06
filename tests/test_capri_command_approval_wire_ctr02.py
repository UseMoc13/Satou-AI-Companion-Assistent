"""CTR-02C3 authenticated desktop approval wire tests."""
import json
import unittest

from satou.desktop_bridge.capri_command_approval_wire_ctr02 import (
    ApprovalPrompt, build_prompt_packet, validate_decision_packet,
    validate_prompt_fields,
)

NONCE = "a" * 64
APPROVAL_ID = "capproval-" + "b" * 32
TOKEN = "c" * 32


def decision(*, nonce=NONCE, token=TOKEN, accepted=True, approval_id=APPROVAL_ID,
             character="capri", extra=None):
    payload = {
        "nonce": nonce, "token": token, "accepted": accepted,
        "character": character,
    }
    if extra:
        payload.update(extra)
    return json.dumps({
        "version": 1, "type": "capri.command.approval.decision",
        "request_id": approval_id, "payload": payload,
    }, separators=(",", ":"))


class CapriCommandApprovalWireCtr02Tests(unittest.TestCase):
    def test_valid_prompt_serializes_exact_bounded_fields(self):
        prompt = ApprovalPrompt(
            APPROVAL_ID, TOKEN, "cmd-123", "agent_desktop_close_app",
            "registered_app", "app:calculator", "one_shot", 30,
        )
        packet = json.loads(build_prompt_packet(prompt))
        self.assertEqual(packet["type"], "capri.command.approval.prompt")
        self.assertEqual(packet["request_id"], APPROVAL_ID)
        self.assertEqual(packet["payload"]["token"], TOKEN)
        self.assertEqual(packet["payload"]["command_request_id"], "cmd-123")
        self.assertEqual(packet["payload"]["scope_key"], "app:calculator")
        self.assertEqual(packet["payload"]["character"], "capri")

    def test_prompt_rejects_wrong_identity_and_unbounded_scope(self):
        base = dict(
            approval_id=APPROVAL_ID, token=TOKEN, request_id="cmd-123",
            tool_id="agent_desktop_close_app", scope_kind="registered_app",
            scope_key="app:calculator", approval_mode="one_shot", expires_in=30,
        )
        for field, value in (
            ("approval_id", "bad"), ("token", "short"),
            ("request_id", "../bad"), ("tool_id", "unknown tool"),
            ("scope_kind", "Bad Kind"), ("scope_key", "app:../calculator"),
            ("approval_mode", "standing_grant"), ("expires_in", 0),
            ("expires_in", 121), ("expires_in", True),
        ):
            values = dict(base)
            values[field] = value
            self.assertIsNone(build_prompt_packet(ApprovalPrompt(**values)), field)

    def test_prompt_rejects_wrong_dataclass_type(self):
        self.assertIsNone(build_prompt_packet(object()))

    def test_valid_decision_is_bound_to_nonce_and_request(self):
        result = validate_decision_packet(decision(), expected_nonce=NONCE)
        self.assertIsNotNone(result)
        self.assertEqual(result.approval_id, APPROVAL_ID)
        self.assertEqual(result.token, TOKEN)
        self.assertIs(result.accepted, True)

    def test_denial_is_valid_but_not_approval(self):
        result = validate_decision_packet(decision(accepted=False), expected_nonce=NONCE)
        self.assertIsNotNone(result)
        self.assertIs(result.accepted, False)

    def test_wrong_nonce_fails_closed(self):
        self.assertIsNone(validate_decision_packet(
            decision(nonce="d" * 64), expected_nonce=NONCE))
        self.assertIsNone(validate_decision_packet(decision(), expected_nonce=None))

    def test_boolean_must_be_literal_bool(self):
        for value in (1, 0, "true", None):
            self.assertIsNone(validate_decision_packet(
                decision(accepted=value), expected_nonce=NONCE))

    def test_extra_or_missing_fields_are_rejected(self):
        self.assertIsNone(validate_decision_packet(
            decision(extra={"command": "run"}), expected_nonce=NONCE))
        body = json.loads(decision())
        del body["payload"]["accepted"]
        self.assertIsNone(validate_decision_packet(
            json.dumps(body), expected_nonce=NONCE))

    def test_wrong_character_or_token_or_id_is_rejected(self):
        for line in (
            decision(character="satou"),
            decision(token="z" * 32),
            decision(approval_id="other-" + "b" * 32),
        ):
            self.assertIsNone(validate_decision_packet(line, expected_nonce=NONCE))

    def test_malformed_and_oversized_packets_are_rejected(self):
        self.assertIsNone(validate_decision_packet("{", expected_nonce=NONCE))
        self.assertIsNone(validate_decision_packet(
            " " * 2049, expected_nonce=NONCE))

    def test_prompt_field_validator_is_strict(self):
        self.assertTrue(validate_prompt_fields(
            approval_id=APPROVAL_ID, command_request_id="cmd-123",
            tool_id="agent_desktop_close_app", scope_kind="registered_app",
            scope_key="app:calculator", approval_mode="one_shot", expires_in=30))
        self.assertFalse(validate_prompt_fields(
            approval_id=APPROVAL_ID, command_request_id="cmd-123",
            tool_id="agent_desktop_close_app", scope_kind="registered_app",
            scope_key="app:calculator", approval_mode=[], expires_in=30))


if __name__ == "__main__":
    unittest.main()
