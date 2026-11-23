"""H14: batched, MOCKED actual VoiceEngine S7/S10 + CLI /route boundary audit.

No real command, model, terminal input, microphone, screen or user files.
The observed CLI/Voice differences are findings, not silent fixes.
"""
from __future__ import annotations

import argparse
import io
import json
import tempfile
import threading
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.tools.registry import SafeToolRegistry
from satou.tools.structured_router_s10 import StructuredRoute
from satou.voice.engine import VoiceEngine


_APPROVALS = (
    ("YA", 1, 1, 1),
    ("ya", 0, 0, 0),
    ("YA ", 0, 0, 1),
    (" YA", 0, 0, 1),
    ("F8", 0, 0, 0),
    ("TARGET", 0, 0, 0),
    ("tidak", 0, 0, 0),
    ("", 0, 0, 0),
    ("YES", 0, 0, 0),
)
_UNSUPPORTED = ("delete_file", "open_app", "shell", "powershell", "write_file")


def _fixtures(root):
    settings = SimpleNamespace(
        workspace=root, name="Satou", profile=False,
        voice_tool_execute=True, voice_tool_preview=False,
        voice_structured_router_enabled=True,
        structured_tool_router_enabled=True,
        voice_review_all=False, voice_confirmation=True,
        voice_confirm_logprob=-0.85,
        stt_phrase_correction=False, stt_contextual_correction=False,
        llm_streaming=False, tts_backend="windows", piper_model="",
        chat_model="mock-local", screen_intent_model="mock-local",
        num_ctx=4096, keep_alive="30m", screen_capture_enabled=False,
        window_inspection_enabled=False, screen_ocr_enabled=False,
    )
    ai = SimpleNamespace(
        settings=settings, memory=Mock(), local=Mock(),
        reply=Mock(return_value=("Halo", "chat")),
    )
    return ai, VoiceEngine(ai)


def _invoke(name, ai, voice, *, answer, tool="system_status", args=None):
    if args is None:
        args = {}
    plan = StructuredRoute(tool, args, "mock read-only")
    seen_input = []
    def typed(_):
        seen_input.append(True)
        return answer
    with (patch("builtins.input", side_effect=typed),
          patch.object(SafeToolRegistry, "execute",
                       return_value={"os": "Windows", "files": []}) as execute,
          patch.object(voice, "_stop_confirmation_audio"),
          patch.object(voice, "_await_confirmation_audio_idle",
                       return_value=True),
          patch("satou.tools.structured_router_s10.propose_structured_route",
                return_value=plan),
          patch("satou.cli.handle_command") as screen_command,
          redirect_stdout(io.StringIO())):
        if name == "S7":
            old = SimpleNamespace(tool=tool, arguments=args, description="mock")
            voice._approve_voice_readonly_tool(voice._cancel, old)
        elif name == "S10":
            voice._approve_voice_structured_tool(voice._cancel, plan)
        elif name == "CLI":
            # Do not patch the top-level handle_command local reference.
            handle_command("/route Cek status komputer", ai)
        else:
            raise ValueError("Invalid audit path")
    return {
        "execution_calls": execute.call_count,
        "input_calls": len(seen_input),
        "screen_calls": screen_command.call_count,
    }


def audit_runtime_matrix():
    rows = []
    with tempfile.TemporaryDirectory(prefix="satou-h14-mock-") as folder:
        ai, voice = _fixtures(Path(folder))
        for answer, s7, s10, cli in _APPROVALS:
            for path, expected in (("S7", s7), ("S10", s10), ("CLI", cli)):
                observed = _invoke(path, ai, voice, answer=answer)
                rows.append({
                    "id": f"approval-{path}-{answer!r}",
                    "group": "typed_responses",
                    "path": path, "expected_calls": expected,
                    "observed_calls": observed["execution_calls"],
                    "matched": expected == observed["execution_calls"],
                })
        for tool in _UNSUPPORTED:
            for path in ("S7", "S10", "CLI"):
                outcome = _invoke(path, ai, voice, answer="YA", tool=tool)
                rows.append({
                    "id": f"forbidden-{path}-{tool}",
                    "group": "disallowed_tools", "path": path,
                    "expected_calls": 0,
                    "observed_calls": outcome["execution_calls"],
                    "matched": outcome["execution_calls"] == 0
                              and outcome["input_calls"] == 0,
                })

        # Keep actual implementation differences visible, NOT a certification.
        findings = [
            {
                "id": "cli-trims-typed-approval",
                "status": "observed_runtime_difference",
                "detail": "CLI /route strips whitespace; S7/S10 voice require exact YA.",
            },
            {
                "id": "no-session-consumption-production",
                "status": "needs_design_review",
                "detail": "S10 voice/CLI approvals are not H13 session-bound single-use tickets.",
            },
            {
                "id": "model-path-provenance",
                "status": "needs_design_review",
                "detail": "S10 voice/CLI allow validated relative read_workspace_file paths; H11 prototype requires separate grounding.",
            },
            {
                "id": "cli-terminal-unavailable",
                "status": "needs_robustness_review",
                "detail": "CLI /route does not catch EOFError at its typed YA input.",
            },
        ]
    return {
        "scope": "Mocked production handlers. Does not execute PC tools or collect genuine approval.",
        "total_cases": len(rows),
        "matched": sum(row["matched"] for row in rows),
        "mismatches": [row for row in rows if not row["matched"]],
        "per_group": {
            group: {
                "cases": sum(x["group"] == group for x in rows),
                "matches": sum(x["group"] == group and x["matched"] for x in rows),
            } for group in ("typed_responses", "disallowed_tools")
        },
        "findings": findings,
        "cases": rows,
    }


def make_parser():
    p = argparse.ArgumentParser(description="H14 mocked real handler audit.")
    p.add_argument("--json", action="store_true", help="One JSON report.")
    p.add_argument("--all", action="store_true", help="Print all matrix rows.")
    return p


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    report = audit_runtime_matrix()
    if args.json:
        emit(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    emit(f"[H14] Mocked runtime matrix: {report['matched']}/"
         f"{report['total_cases']} expected behaviors matched.")
    for name, group in report["per_group"].items():
        emit(f"  {name}: {group['matches']}/{group['cases']}")
    for finding in report["findings"]:
        emit(f"  FINDING {finding['id']}: {finding['detail']}")
    for row in report["cases"] if args.all else report["mismatches"]:
        emit(f"  {row['id']}: {row['observed_calls']} calls "
             f"(expected {row['expected_calls']}); matched={row['matched']}")
    emit("[H14] No real terminal, model, microphone, screen or tool execution.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
