"""S13-D2D3H16: conservative, optional model-selected file-path provenance guard.

This is an *eligibility check*, not proof of human intent or an
authorization token. Enforce the registry's path containment and
fresh typed YA independently. Only accept an explicit user-mentioned
path paired with a read-content request; abstain on ambiguity.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
import re


_READ_CONTENT = re.compile(
    r"\b(?:baca(?:kan)?|membaca(?:kan)?|read|"
    r"lihat\s+isi|melihat\s+isi|tampilkan\s+isi|"
    r"tunjukkan\s+isi|show\s+(?:the\s+)?(?:contents?\s+of|file\s+contents?)|"
    r"periksa\s+isi|cek\s+isi)\b", re.I,
)
_META_NEGATION = re.compile(
    r"\b(?:jangan|tidak|bukan|nggak|gak|tak\s+usah|"
    r"contoh|misal(?:nya)?|kutipan|dikutip|berkata|"
    r"bilang|menyebut|ditulis|hanya\s+kalimat|judul|"
    r"don't|do\s+not|not\s+requesting|example|quotation|"
    r"quoted|says|said|mentions|not\s+a\s+request)\b", re.I,
)
_PATH_NEIGHBOUR = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_./\\-~")


@dataclass(frozen=True)
class GroundingDecision:
    accepted: bool
    reason: str


def check_explicit_read_path(request: str, proposed_path: str) -> GroundingDecision:
    """Check path is an exact word-bounded original user mention.

    Conservative on purpose; many natural-language requests will be
    rejected and must be handled manually until better provenance exists.
    Does not read the filesystem or prove that a human spoke the text.
    """
    if (type(request) is not str or type(proposed_path) is not str
            or not 4 <= len(request) <= 1000 or not 1 <= len(proposed_path) <= 300):
        return GroundingDecision(False, "invalid_input")
    if any(ord(c) < 32 for c in request + proposed_path):
        return GroundingDecision(False, "control_character")
    if (not proposed_path.strip() or proposed_path != proposed_path.strip()
            or any(c in proposed_path for c in ('"', "'", "`", "\x00"))):
        return GroundingDecision(False, "invalid_path_text")
    path = Path(proposed_path)
    win = PureWindowsPath(proposed_path)
    if (path.is_absolute() or win.drive or win.root
            or ".." in path.parts or ".." in win.parts):
        return GroundingDecision(False, "non_relative_path")
    if _META_NEGATION.search(request):
        return GroundingDecision(False, "mentioned_negated_or_example")
    verb = _READ_CONTENT.search(request)
    if verb is None:
        return GroundingDecision(False, "no_explicit_content_read")
    # Regex spans refer to the ORIGINAL string. Using casefold() indices
    # would be unsafe for Unicode characters that expand in casefolding.
    for candidate in re.finditer(re.escape(proposed_path), request, re.I):
        if candidate.group().casefold() != proposed_path.casefold():
            continue
        index, end = candidate.span()
        before = request[index-1] if index else ""
        after = request[end] if end < len(request) else ""
        # A period at end of a sentence is okay. A period joining
        # another filename suffix is not a full exact path mention.
        trailing_sentence_period = (
            after == "." and (end+1 == len(request)
                              or request[end+1].isspace())
        )
        before_ok = not before or before not in _PATH_NEIGHBOUR
        after_ok = (not after or after not in _PATH_NEIGHBOUR
                    or trailing_sentence_period)
        if before_ok and after_ok and verb.end() <= index and index - verb.end() <= 220:
            return GroundingDecision(True, "explicit_path_after_read_verb")
    return GroundingDecision(False, "path_not_grounded_to_request")


def allow_file_proposal(request: str, tool: str, args: dict) -> GroundingDecision:
    """Keep unrelated read-only plans untouched; narrow path-reading only."""
    if tool != "read_workspace_file":
        return GroundingDecision(True, "not_a_file_content_read")
    if type(args) is not dict or set(args) != {"path"}:
        return GroundingDecision(False, "invalid_file_arguments")
    return check_explicit_read_path(request, args["path"])
