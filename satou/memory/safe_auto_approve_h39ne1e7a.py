"""H39-NE1E.7A: narrowly scoped LOCAL automatic approval of new suggestions.

Only a newly enqueued candidate created from the user's current, completed
local turn can be promoted. The existing MemorySuggestions store enforces
source restrictions, duplicate checks, capacity and tombstones. No LLM,
network, tools, prior conversation or assistant answer is used as evidence.

This module cannot enumerate past suggestions for batch approval, edit
legacy facts, delete memories, approve corrective decisions, or call SQL.
"""
from __future__ import annotations

from satou.memory.suggestions import MemorySuggestions, extract_suggestion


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
    # Snapshot-checked approval. Other existing memories cannot be silently
    # overwritten, and approved/dismissed fingerprints cannot be re-enqueued.
    store.approve(character, new_suggestion_id, expected_content=item["content"])
    return True
