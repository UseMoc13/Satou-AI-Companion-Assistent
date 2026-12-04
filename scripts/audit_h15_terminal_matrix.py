"""H15: 57 mocked real-CLI consent decisions across /route, /ask and TARGET.

No real terminal, AI, screen, personal files or registry execution.
This audit characterizes terminal input behavior. It DOES NOT
authenticate an input device or install H13's session authorization.
"""
from __future__ import annotations

import argparse
import io
import json
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from satou.cli import handle_command
from satou.tools.planner import ToolProposal
from satou.tools.registry import SafeToolRegistry
from satou.tools.structured_router_s10 import StructuredRoute


_REPLIES = (
    "YA", "YA ", " YA", "ya", "Ya", "YES", "F8", "TARGET",
    "TARGET ", " TARGET", "tidak", "", "ok", "setuju", "1", "cancel",
)
_FAILURES = (EOFError, OSError, KeyboardInterrupt)


def _fixture(root):
    settings = SimpleNamespace(
        workspace=root, structured_tool_router_enabled=True,
        chat_model="mock", screen_intent_model="mock",
        num_ctx=4096, keep_alive="30m",
        window_inspection_enabled=True, screen_capture_enabled=True,
        screen_ocr_enabled=True, screen_search_mode="fallback",
        screen_search_scope="screen", screen_multi_monitor_enabled=False,
    )
    return SimpleNamespace(settings=settings, local=Mock(), memory=Mock())


def _run_case(ai, mode, answer=None, error=None):
    if mode not in ("route", "ask", "target"):
        raise ValueError("Unsupported fictional audit mode")
    expected_read = mode != "target"
    route = StructuredRoute(
        "screen_find", {"query": "Save"}, "mock"
    ) if not expected_read else StructuredRoute(
        "system_status", {}, "mock"
    )
    request = "/ask Cek status komputer" if mode == "ask" else (
        "/route Cari teks Save di layar" if mode == "target"
        else "/route Cek status komputer"
    )
    observed_input = []
    def input_mock(_):
        observed_input.append(True)
        if error is not None:
            raise error("fake terminal unavailable")
        return answer
    with (patch("builtins.input", side_effect=input_mock),
          patch("satou.tools.structured_router_s10.propose_structured_route",
                return_value=route),
          patch("satou.cli.propose_tool",
                return_value=ToolProposal("system_status", {}, "mock")),
          patch("satou.cli.handle_command") as inner_screen,
          patch.object(SafeToolRegistry, "execute",
                       return_value={"os": "Windows"}) as execute,
          redirect_stdout(io.StringIO())):
        handled = handle_command(request, ai)
    return {
        "handled": handled,
        "input_calls": len(observed_input),
        "execution_calls": execute.call_count,
        "screen_handoffs": inner_screen.call_count,
    }


def evaluate_matrix():
    rows = []
    with tempfile.TemporaryDirectory(prefix="satou-h15-mock-") as folder:
        ai = _fixture(Path(folder))
        for answer in _REPLIES:
            for mode in ("route", "ask", "target"):
                observed = _run_case(ai, mode, answer)
                should_exec = int(mode != "target" and answer == "YA")
                should_handoff = int(mode == "target" and answer == "TARGET")
                okay = (observed["handled"] is True
                        and observed["input_calls"] == 1
                        and observed["execution_calls"] == should_exec
                        and observed["screen_handoffs"] == should_handoff)
                rows.append({
                    "id": f"{mode}:{answer!r}", "group": "typed_response",
                    "matched": okay, "execution_calls": observed["execution_calls"],
                    "expected_execution_calls": should_exec,
                    "handoffs": observed["screen_handoffs"],
                    "expected_handoffs": should_handoff,
                })
        for error in _FAILURES:
            for mode in ("route", "ask", "target"):
                observed = _run_case(ai, mode, error=error)
                okay = (observed["handled"] is True
                        and observed["input_calls"] == 1
                        and observed["execution_calls"] == 0
                        and observed["screen_handoffs"] == 0)
                rows.append({
                    "id": f"{mode}:terminal-{error.__name__}",
                    "group": "unavailable_terminal", "matched": okay,
                    "execution_calls": observed["execution_calls"],
                    "expected_execution_calls": 0,
                    "handoffs": observed["screen_handoffs"], "expected_handoffs": 0,
                })
    return {
        "scope": "Real CLI handler with input/model/action/screen mocked.",
        "total": len(rows),
        "matched": sum(row["matched"] for row in rows),
        "mismatches": [row for row in rows if not row["matched"]],
        "policy": {
            "exact_YA": "Accepted only for read-only CLI approval",
            "exact_TARGET": "Only proceeds to independently permissioned screen handler",
            "unavailable_terminal": "Denial, not uncaught EOFError",
            "remaining": [
                "Trusted terminal/UI origin not cryptographically authenticated",
                "H13 one-use session tickets not wired to real CLI/voice execution",
                "Model-selected file path provenance remains open",
            ],
        },
        "cases": rows,
    }


def make_parser():
    p = argparse.ArgumentParser(description="H15 mocked terminal acceptance audit.")
    p.add_argument("--json", action="store_true", help="One structured report.")
    p.add_argument("--all", action="store_true", help="Print every synthetic test case.")
    return p


def main(argv=None, *, emit=print):
    args = make_parser().parse_args(argv)
    data = evaluate_matrix()
    if args.json:
        emit(json.dumps(data, ensure_ascii=False, indent=2))
        return 0 if data["matched"] == data["total"] else 1
    emit(f"[H15] Real CLI, mocked input/action matrix: "
         f"{data['matched']}/{data['total']} matched.")
    for note in data["policy"]["remaining"]:
        emit(f"  OPEN: {note}")
    selected = data["cases"] if args.all else data["mismatches"]
    for row in selected:
        emit(f"  {row['id']}: execute={row['execution_calls']}/"
             f"{row['expected_execution_calls']}, handoff="
             f"{row['handoffs']}/{row['expected_handoffs']}, "
             f"match={row['matched']}")
    emit("[H15] Inputs and execution are mocked. No user approval collected.")
    return 0 if data["matched"] == data["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
