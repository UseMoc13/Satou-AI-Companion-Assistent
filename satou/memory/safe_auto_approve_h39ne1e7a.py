"""H39-NE1E.7A: narrowly scoped LOCAL automatic approval of new suggestions.

Only a newly enqueued candidate created from the user's current, completed
local turn can be promoted. The existing MemorySuggestions store enforces
source restrictions, duplicate checks, capacity and tombstones. No LLM,
network, tools, prior conversation or assistant answer is used as evidence.

This module cannot batch-approve old suggestions, edit legacy facts, delete
memories, approve corrective decisions or write SQL. It does one bounded
read-only legacy subject check to preserve current recall precedence.
"""
from __future__ import annotations

import re

from satou.memory.suggestions import MemorySuggestions, extract_suggestion



def _has_existing_legacy_subject(
    store: MemorySuggestions, category: str, content: str,
) -> bool:
    """Review-only whenever an older USER fact mentions the same subject.

    The existing approval rules already check exact duplicates. This extra
    guard prevents automatic promotion from accidentally affecting recall
    precedence when a DIFFERENT old statement refers to the same subject.
    Fail closed for unrecognized formats and oversized legacy collections.
    """
    key = "project" if category == "project" else "likes"
    prefix = (
        "Sedang mengembangkan proyek " if category == "project"
        else "Suka bermain " if content.startswith("Suka bermain ")
        else "Suka "
    )
    if not content.startswith(prefix) or not content.endswith("."):
        return True
    subject = " ".join(content[len(prefix):-1].split())
    if len(subject) < 3:
        return True
    exact_subject = re.compile(r"(?<!\\w)" + re.escape(subject) + r"(?!\\w)", re.I)
    with store.connect() as db:
        exists = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' "
            "AND name='companion_facts'"
        ).fetchone()
        if not exists:
            return False
        values = db.execute(
            "SELECT value FROM companion_facts WHERE owner='user' AND key=? "
            "LIMIT 257", (key,)
        ).fetchall()
    if len(values) > 256:
        return True
    for (value,) in values:
        if type(value) is not str:
            return True
        if exact_subject.search(" ".join(value.split())):
            return True
    return False


def approve_fresh_explicit_user_fact(
    store: MemorySuggestions,
    character: str,
    utterance: str,
    new_suggestion_id: int | None,
) -> bool:
    """Promote only the exact NEW user-derived pending suggestion.

    Return False when the current user turn did not create a candidate.
    Any conflict/capacity/race is rejected by the existing transactional
    store, leaving an item for human review; the caller handles failures.
    """
    if (type(store) is not MemorySuggestions
            or character not in ("satou", "capri")
            or type(new_suggestion_id) is not int
            or new_suggestion_id < 1):
        return False
    candidate = extract_suggestion(utterance)
    if candidate is None:
        return False
    item = next(
        (entry for entry in store.pending(character)
         if entry["id"] == new_suggestion_id),
        None,
    )
    if (item is None
            or item["source_character"] != character
            or item["category"] != candidate.category
            or item["content"] != candidate.content):
        return False
    if _has_existing_legacy_subject(store, candidate.category, candidate.content):
        return False  # Leave the new candidate in the human review queue.
    # Snapshot-checked approval. Other existing memories cannot be silently
    # overwritten, and approved/dismissed fingerprints cannot be re-enqueued.
    store.approve(character, new_suggestion_id, expected_content=item["content"])
    return True
