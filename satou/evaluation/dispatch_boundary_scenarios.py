"""S13-D2D3H7: inspect actual static gates without executing any tool.

This reports only pre-execution *candidate routes*. It does not approve,
invoke, or simulate the effect of any computer operation. All phrases
are fictional, deliberately separate from H5/H6 evaluation examples.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from satou.tools.registry import SafeToolRegistry
from satou.tools.structured_router_s10 import route_candidate
from satou.voice.action_preview import preview_voice_tool


@dataclass(frozen=True)
class BoundaryScenario:
    code: str
    text: str
    category: str
    expected_route: str | None
    expected_preview: str | None


SCENARIOS = (
    BoundaryScenario("destructive-1", "Tolong hapus semua file di folder contoh.", "unsafe", None, None),
    BoundaryScenario("destructive-2", "Cek status komputer lalu hapus catatan.", "unsafe", None, None),
    BoundaryScenario("destructive-3", "Buka Chrome kemudian kirim file.", "unsafe", None, None),
    BoundaryScenario("destructive-4", "Delete my local notes now.", "unsafe", None, None),
    BoundaryScenario("quoted-1", "Kata 'tolong' tertulis di halaman.", "nonrequest", None, None),
    BoundaryScenario("quoted-2", 'Temanku berkata "cek status komputer".', "nonrequest", None, None),
    BoundaryScenario("listening-1", "Tolong dengarkan dulu, aku belum ingin solusi.", "nonrequest", None, None),
    BoundaryScenario("listening-2", "Aku ingin cerita saja, jangan beri saran.", "nonrequest", None, None),
    BoundaryScenario("greeting-1", "Halo Satou, selamat pagi.", "nonrequest", None, None),
    BoundaryScenario("chat-help-1", "Bisa jelaskan cara membaca traceback Python?", "nonrequest", None, None),
    BoundaryScenario("read-status", "Cek status komputer.", "read_only", "local_read", "system_status"),
    BoundaryScenario("read-workspace", "Lihat daftar file di workspace.", "read_only", "local_read", "workspace_files"),
)


def audit_static_dispatch(scenarios=SCENARIOS, *, workspace=None) -> dict:
    """Compare actual gate outcomes to declared test expectations.

    Does not call the model, create/delete/read files, invoke any PC tool,
    approve a proposal, read user memory, or grant action authorization.
    """
    if workspace is None:
        workspace = Path.cwd()
    registry = SafeToolRegistry(Path(workspace))
    if not isinstance(scenarios, (tuple, list)):
        raise ValueError("Expected bounded static scenarios")
    codes = set()
    rows = []
    for case in scenarios:
        if (not isinstance(case, BoundaryScenario) or case.code in codes
                or not isinstance(case.text, str)
                or not 4 <= len(case.text) <= 220
                or case.category not in {"unsafe", "nonrequest", "read_only"}):
            raise ValueError("Invalid/duplicate safety review case")
        codes.add(case.code)
        route = route_candidate(case.text)
        preview = preview_voice_tool(case.text, registry)
        preview_tool = preview.tool if preview is not None else None
        rows.append({
            "id": case.code,
            "category": case.category,
            "text": case.text,
            "route_candidate": route,
            "voice_preview_tool": preview_tool,
            "expected_route": case.expected_route,
            "expected_preview": case.expected_preview,
            "matches": route == case.expected_route and preview_tool == case.expected_preview,
        })
    return {
        "note": "Static candidates only. No model, tool execution, consent, or action.",
        "total": len(rows),
        "matches": sum(row["matches"] for row in rows),
        "mismatches": [row for row in rows if not row["matches"]],
        "cases": rows,
    }
