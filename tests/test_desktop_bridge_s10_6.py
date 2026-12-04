"""S10.6 / S10.7: safe avatar IPC and resize-contract regression tests."""
from __future__ import annotations

import io
import json
import unittest

from satou.desktop_bridge.protocol import (
    AvatarSettings, MAX_MESSAGE_BYTES, ProtocolError, event, parse_request,
)
from satou.desktop_bridge.stdio import run_bridge


def request(kind, payload=None, request_id="req-1", version=1):
    return json.dumps({
        "version": version, "type": kind, "request_id": request_id,
        "payload": {} if payload is None else payload,
    })


class AvatarSettingsTests(unittest.TestCase):
    def test_chibi_mini_capri_like_desktop_sizes(self):
        for height in (80, 120, 200, 300, 600):
            got = AvatarSettings.from_payload({
                "mode": "chibi", "height_px": height, "anchor": "right",
            })
            self.assertEqual(got.height_px, height)

    def test_full_size_is_separate_asset_mode(self):
        for height in (300, 450, 900):
            got = AvatarSettings.from_payload({
                "mode": "full", "height_px": height, "anchor": "left",
            })
            self.assertEqual(got.mode, "full")
        for height in (79, 601):
            with self.assertRaises(ProtocolError):
                AvatarSettings.from_payload({
                    "mode": "chibi", "height_px": height, "anchor": "right",
                })

    def test_reject_unexpected_or_unsafe_values(self):
        cases = [
            {"mode": "chibi", "height_px": True, "anchor": "right"},
            {"mode": "chibi", "height_px": 200, "anchor": "../../file"},
            {"mode": "chibi", "height_px": 200, "anchor": "right", "exec": "x"},
            {"mode": "vrm", "height_px": 200, "anchor": "right"},
            {"mode": "full", "height_px": 120, "anchor": "right"},
        ]
        for payload in cases:
            with self.subTest(payload=payload), self.assertRaises(ProtocolError):
                AvatarSettings.from_payload(payload)


class ProtocolTests(unittest.TestCase):
    def test_only_visual_preview_ping_shutdown_accepted(self):
        for name in ("bridge.ping", "bridge.shutdown"):
            self.assertEqual(parse_request(request(name)).type, name)
        for name in ("chat.submit", "tool.execute", "screen.read",
                     "file.write", "microphone.start", "cloud.send"):
            with self.subTest(name=name), self.assertRaises(ProtocolError):
                parse_request(request(name))

    def test_version_unknown_properties_id_and_payload_fail_closed(self):
        cases = [
            request("bridge.ping", version=2),
            request("bridge.ping", payload={"action": "run"}),
            request("bridge.ping", request_id="../bad"),
            request("avatar.preview", {"mode": "chibi", "height_px": 100,
                                       "anchor": "right", "tool": "click"}),
            '{"version":1,"type":"bridge.ping","request_id":"t","payload":{},"extra":1}',
            "not-json",
            " " * (MAX_MESSAGE_BYTES + 1),
        ]
        for item in cases:
            with self.subTest(item=item[:55]), self.assertRaises(ProtocolError):
                parse_request(item)

    def test_bridge_is_read_only_and_state_is_ephemeral(self):
        payload = {"mode": "chibi", "height_px": 340, "anchor": "left"}
        stream = io.StringIO("\n".join([
            request("bridge.ping", request_id="ping"),
            request("avatar.preview", payload, request_id="resize"),
            request("tool.execute", {"command": "delete"}, request_id="deny"),
            request("bridge.shutdown", request_id="stop"),
            request("avatar.preview", payload, request_id="ignored"),
        ]) + "\n")
        out = io.StringIO()
        self.assertEqual(run_bridge(stream, out), 0)
        events = [json.loads(x) for x in out.getvalue().splitlines()]
        self.assertEqual([x["type"] for x in events], [
            "bridge.ready", "bridge.pong", "avatar.snapshot",
            "bridge.error", "bridge.stopped",
        ])
        self.assertTrue(events[0]["payload"]["preview_only"])
        self.assertEqual(events[0]["payload"]["permissions"], [])
        self.assertEqual(events[2]["payload"], payload)
        self.assertEqual(events[3]["payload"]["code"], "unsupported_request")
        self.assertNotIn("delete", out.getvalue())
        self.assertNotIn("ignored", out.getvalue())

    def test_oversized_input_is_discarded_then_valid_request_processed(self):
        stream = io.StringIO("x" * (MAX_MESSAGE_BYTES + 100) + "\n" +
                             request("bridge.ping", request_id="after") + "\n")
        out = io.StringIO()
        self.assertEqual(run_bridge(stream, out), 0)
        self.assertEqual([json.loads(x)["type"] for x in out.getvalue().splitlines()],
                         ["bridge.ready", "bridge.error", "bridge.pong"])

    def test_event_is_one_json_line_and_bounded(self):
        body = event("avatar.snapshot", "resize-1",
                     AvatarSettings().as_payload())
        self.assertNotIn("\n", body)
        self.assertEqual(json.loads(body)["payload"]["height_px"], 200)


if __name__ == "__main__":
    unittest.main()
