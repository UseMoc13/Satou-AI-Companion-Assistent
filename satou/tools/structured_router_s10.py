"""S10.3: one validated, read-only route proposal; NEVER executes anything.

Deliberately separate from the legacy /ask and S10.2 paths. Explicit /route
is opt-in and terminal-only. The model cannot choose actions outside the
existing SafeToolRegistry and consent-gated screen-find command.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

from satou.tools.registry import SafeToolRegistry, ToolValidationError
from satou.tools.planner import propose_tool
from satou.tools.local_screen_intent import (
    may_request_screen_search, propose_screen_intent,
)
from satou.tools.natural_screen_intent import natural_screen_query
from satou.tools.screen_followup_s10 import is_screen_followup


@dataclass(frozen=True)
class StructuredRoute:
    tool: str
    arguments: dict
    reason: str
    inferred: bool = False


# Reject multiple actions and modifications BEFORE asking a model.
_UNSAFE = re.compile(
    r"\b(?:lalu|kemudian|setelah\s+itu|dan\s+(?:klik|hapus|kirim|"
    r"buka|jalankan|simpan|ubah)|klik|click|hapus|delete|"
    r"kirim|send|upload|jalankan|execute|ketik|type|"
    r"edit|ubah|pindahkan|paste|salin|copy|"
    r"buka\s+(?:chrome|aplikasi|browser))\b", re.I
)
# Multiple independent requests are never silently reduced to one action.
# A conjunction of actions is different from a literal multiword UI label.
_MULTI_ACTION = re.compile(
    r"\b(?:dan|serta|and)\s+(?:cek|periksa|cari|carikan|temukan|"
    r"lihat|tampilkan|find|show|check|read|baca|buka|klik|"
    r"hapus|kirim|jalankan|ubah)\b", re.I
)
# Questions about a feature should not become system inspection requests.
_EXPLANATION = re.compile(
    r"^\s*(?:(?:satou|tolong)\s*[,!:]?\s*)?"
    r"(?:apa\s+itu|jelaskan|mengapa|kenapa|bagaimana|tutorial|"
    r"apa\s+fungsi|cara\s+kerja)\b", re.I
)
# A reference without an exact literal search target cannot go to Qwen.
# The recognized S10.5 followups are handled independently first.
_UNGROUNDED_SCREEN = re.compile(
    r"^\s*(?:(?:satou|tolong|coba)\s*[,!:]?\s*)?"
    r"(?:cari|carikan|temukan|find|locate|cek|periksa)\s+"
    r"(?:(?:teks|text|kata|tulisan|tombol|button|label|menu)\s+)?"
    r"(?:ini|itu|yang\s+ini|yang\s+itu|tersebut)?\s*"
    r"(?:di|pada|on|in)\s+(?:layar|screen|jendela|window)"
    r"(?:\s+ini)?\s*[.!?]*$", re.I
)

_LOCAL_READ = re.compile(
    r"\b(?:status\s+(?:komputer|pc|sistem)|"
    r"(?:cek|periksa|lihat|tampilkan)\s+(?:status|sistem|os|"
    r"file|berkas|daftar|isi)|"
    r"(?:file|berkas|workspace)\s+(?:apa|yang|di)|"
    r"python\s+version|system\s+status|list\s+files|"
    r"read\s+file|operating\s+system)\b", re.I
)
_WEB = re.compile(
    r"\b(?:internet|web|online|berita|cuaca|harga\s+terbaru|"
    r"google|search\s+the\s+web)\b", re.I
)


# Explicit, narrowly bounded read-only requests do not need Qwen to choose
# between known tools. Do not guess a path for read_workspace_file.
_EXACT_READONLY = (
    (re.compile(r"^(?:(?:satou|tolong|coba)\s*[,!]?\s*)?"
                r"(?:lihat|tampilkan|cek|periksa|list|show)\s+"
                r"(?:daftar\s+)?(?:file|files|berkas)\s+"
                r"(?:di|dalam|pada|in)\s+workspace\s*[.!?]*$", re.I),
     "workspace_files"),
    (re.compile(r"^(?:(?:satou|tolong|coba)\s*[,!]?\s*)?"
                r"(?:cek|periksa|lihat|tampilkan|check|show)\s+"
                r"(?:status\s+(?:komputer|pc|sistem)|system\s+status)"
                r"\s*[.!?]*$", re.I),
     "system_status"),
    # S10.5-B: only tightly grounded, standalone requests; never
    # let Qwen's 'none' override a clear safe read-only command.
    (re.compile(r"^(?:(?:satou|tolong|coba)\s*[,!]?\s*)?"
                r"(?:python\s+version|"
                r"(?:cek|periksa|lihat|tampilkan|check|show)\s+"
                r"(?:versi\s+python|python\s+version))"
                r"\s*[.!?]*$", re.I),
     "system_status"),
    (re.compile(r"^(?:(?:satou|tolong|coba)\s*[,!]?\s*)?"
                r"(?:cek|periksa|lihat|tampilkan)\s+"
                r"(?:daftar\s+)?(?:file|berkas)\s+yang\s+ada\s+"
                r"(?:di|dalam)\s+workspace\s*[.!?]*$", re.I),
     "workspace_files"),
)


def explicit_readonly_route(text: str) -> StructuredRoute | None:
    """High-confidence literal command, no file contents, no model call."""
    for pattern, name in _EXACT_READONLY:
        if pattern.fullmatch(text.strip()):
            return StructuredRoute(name, {}, "Permintaan baca-saja eksplisit")
    return None


def route_candidate(text: str, *, allow_followup: bool = False) -> str | None:
    """Conservative domain decision; no model, tools, I/O or permissions."""
    if not isinstance(text, str) or not 4 <= len(text) <= 220:
        return None
    if text.lstrip().startswith(("/", "!")) or "\n" in text or "\r" in text:
        return None
    if (_UNSAFE.search(text) or _WEB.search(text)
            or _MULTI_ACTION.search(text) or _EXPLANATION.search(text)):
        return None
    if is_screen_followup(text):
        # Deictic phrases must never fall through to the local LLM as
        # a guessed screen target when contextual memory is disabled.
        return "screen_followup" if allow_followup else None
    if _UNGROUNDED_SCREEN.fullmatch(text.strip()):
        return None
    if may_request_screen_search(text) or natural_screen_query(text) is not None:
        return "screen"
    if explicit_readonly_route(text) is not None or _LOCAL_READ.search(text):
        return "local_read"
    return None


def propose_structured_route(
    local, model: str, request: str, registry: SafeToolRegistry,
    *, num_ctx: int = 4096, keep_alive: str = "30m",
    screen_context=None,
) -> StructuredRoute | None:
    """Return at most one typed proposal. Never call a tool or authorize it."""
    category = route_candidate(request, allow_followup=screen_context is not None)
    if category == "screen_followup":
        # Never infer a referent from chat history/model output.
        # A prior approved scan with a real match is mandatory.
        target = screen_context.current_target() if screen_context is not None else None
        if target is None:
            return None
        return StructuredRoute(
            "screen_find", {"query": target},
            "Target dari pencarian sebelumnya (referensi sementara)",
            False,
        )
    if category == "screen":
        literal = natural_screen_query(request)
        if literal is not None:
            return StructuredRoute("screen_find", {"query": literal},
                                   "Label layar eksplisit", False)
        proposal = propose_screen_intent(
            local, model, request, num_ctx=num_ctx, keep_alive=keep_alive
        )
        if proposal is None:
            return None
        return StructuredRoute("screen_find", {"query": proposal.target},
                               proposal.reason, proposal.inferred)
    if category == "local_read":
        direct = explicit_readonly_route(request)
        if direct is not None:
            registry.validate(direct.tool, direct.arguments)
            return direct
        plan = propose_tool(
            local, model, request, registry,
            num_ctx=num_ctx, keep_alive=keep_alive,
        )
        if plan is None:
            return None
        # Validate again, independent of the model's JSON parsing.
        registry.validate(plan.name, plan.arguments)
        if plan.name not in {
            "system_status", "workspace_files", "read_workspace_file"
        }:
            raise ToolValidationError("Tool di luar allowlist S10.3.")
        return StructuredRoute(
            plan.name, dict(plan.arguments), plan.reason, False
        )
    return None
