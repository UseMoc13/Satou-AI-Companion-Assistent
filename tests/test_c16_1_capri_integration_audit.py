"""C16-1 Capri route inspection: source-only, no device/provider side effects."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from satou.core.capri_integration_audit_c16 import (
    SourceGate, GATES, GateResult, audit_source, audit_lines, current_audit_lines,
)


class CapriIntegrationAuditTests(unittest.TestCase):
    def test_checked_in_sources_have_reviewed_routing_markers(self):
        result = audit_source(Path(__file__).resolve().parents[1])
        missing = [r.name for r in result if not r.passed]
        self.assertFalse(missing, "Review changed Capri source gates: " + ", ".join(missing))

    def test_gate_registry_is_unique_and_covers_all_surfaces(self):
        names = [gate.key for gate in GATES]
        self.assertEqual(len(names), len(set(names)))
        for name in ("chat-ui-owner", "capri-bubble-review", "capri-all-chat",
                     "gui-chat-submit", "capri-mic-control", "mic-authority",
                     "voice-answer-owner", "provider-privacy-gate",
                     "desktop-smoke", "confirmation-audio"):
            self.assertIn(name, names)

    def test_report_contains_only_bounded_gate_names_not_source_content(self):
        results = (GateResult("chat-ui-owner", True),
                   GateResult("capri-bubble-review", False, 2))
        output = "\n".join(audit_lines(results))
        self.assertIn("1/2", output)
        self.assertIn("capri-bubble-review", output)
        self.assertNotIn("private screenshot", output)

    def test_mock_missing_file_fails_closed_without_raising(self):
        with tempfile.TemporaryDirectory() as folder:
            gates = (SourceGate("missing", "foo/missing.py", ("secret",)),)
            result = audit_source(Path(folder), gates)
            self.assertEqual(result, (GateResult("missing", False, 1),))

    def test_mock_changed_marker_is_visible_in_audit_not_raw_source(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "mod.py")
            path.write_text("secret local token\nknown()", encoding="utf-8")
            results = audit_source(Path(folder), (
                SourceGate("mock-source", "mod.py", ("known()", "removed()")),
            ))
            self.assertEqual(results[0].missing_markers, 1)
            self.assertNotIn("secret local token", "\n".join(audit_lines(results)))

    def test_no_traversal_or_non_source_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("../.env", "/tmp/secret.py", "C:\\private.py", "C:secret.py", "\\\\server\\share\\evil.py", "..\\secret.py", "\\private.py", "workspace/private.json"):
                with self.subTest(path=name):
                    with self.assertRaises(ValueError):
                        audit_source(Path(folder), (
                            SourceGate("unsafe", name, ("password",)),
                        ))

    def test_symlinked_source_not_read(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            target = root / "outside.py"
            target.write_text("secret", encoding="utf-8")
            link = root / "in.py"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks unavailable")
            result = audit_source(root, (SourceGate("link", "in.py", ("secret",)),))
            self.assertFalse(result[0].passed)

    def test_read_only_audit_does_not_contact_http_or_voice(self):
        with patch("urllib.request.urlopen",
                   side_effect=AssertionError("network blocked")):
            lines = current_audit_lines()
        self.assertIn("Audit source Capri", lines[0])
        self.assertIn("Groq", lines[-1])

    def test_provider_boundary_still_synthetic_only(self):
        from satou.core.provider_privacy_contract_s16 import (
            RoutingRequest, Source, Destination, decide,
        )
        for source in (Source.MICROPHONE, Source.TYPED_DESKTOP,
                       Source.SCREEN, Source.FILE, Source.MEMORY,
                       Source.TOOL_OUTPUT):
            with self.subTest(source=source):
                route = decide(RoutingRequest("capri", "teks nyata", source, True),
                               synthetic_preview=True)
                self.assertEqual(route.destination, Destination.LOCAL_QWEN)
                self.assertIsNone(route.cloud_payload)


if __name__ == "__main__":
    unittest.main()
