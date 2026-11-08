"""Satou v5.17-C: explicit, RAM-only bounded TaskFrames.

One assistant owns model-independent conversation state. Models never own task
IDs, permission grants, user facts, summaries, or authoritative task results.
The user explicitly starts/switches/pauses/closes tasks; no LLM classification,
automatic intent inference, database writes, filesystem or network activity.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import unicodedata


MAX_TASKS = 5
MAX_HISTORY_MESSAGES = 24  # 12 completed user/assistant pairs
MAX_HISTORY_CHARS = 20_000
MAX_TITLE_CHARS = 64
MAX_BRIEF_CHARS = 700


@dataclass
class TaskFrame:
    task_id: int
    title: str  # Explicit user-given display label, NOT an instruction/fact.
    history: list[dict[str, str]] = field(default_factory=list)
    omitted_turns: int = 0
    # Authored by the user, or recovered verbatim from a failed first turn.
    # Never a model-generated summary, an approved action, or a verified fact.
    brief: str = ""
    brief_origin: str = ""


class TaskContextError(ValueError):
    """Invalid explicit task action; no state should be changed."""


def _validate_title(title: str) -> str:
    if not isinstance(title, str):
        raise TaskContextError("Judul tugas harus teks.")
    cleaned = " ".join(title.strip().split())
    if (not 1 <= len(cleaned) <= MAX_TITLE_CHARS or
            any(unicodedata.category(char).startswith("C") for char in title)):
        raise TaskContextError(
            "Judul tugas harus 1-64 karakter tanpa kontrol/arah tersembunyi."
        )
    return cleaned


def _validate_brief(text: str) -> str:
    if not isinstance(text, str):
        raise TaskContextError("Konteks tugas harus berupa teks.")
    cleaned = " ".join(text.strip().split())
    if (not 1 <= len(cleaned) <= MAX_BRIEF_CHARS or
            any(unicodedata.category(char).startswith("C") for char in text)):
        raise TaskContextError(
            "Konteks tugas harus 1-700 karakter tanpa karakter kontrol tersembunyi."
        )
    return cleaned


def _snapshot(history: list[dict[str, str]]) -> tuple[list[dict[str, str]], int]:
    """Copy completed pairs only, newest-first budget, never text truncation.

    If the most recent pair exceeds the whole budget, retain no pairs:
    cutting half a technical statement would silently change meaning.
    The caller can warn how many older turns were omitted.
    """
    if not isinstance(history, list) or len(history) % 2:
        raise TaskContextError("Riwayat percakapan bukan pasangan lengkap.")
    for offset in range(0, len(history), 2):
        user, assistant = history[offset:offset + 2]
        if (not isinstance(user, dict) or not isinstance(assistant, dict)
                or set(user) != {"role", "content"}
                or set(assistant) != {"role", "content"}
                or user["role"] != "user"
                or assistant["role"] != "assistant"
                or not isinstance(user["content"], str)
                or not isinstance(assistant["content"], str)):
            raise TaskContextError("Riwayat mengandung pesan yang tidak sesuai.")
    pairs = [
        (history[i], history[i + 1]) for i in range(0, len(history), 2)
    ]
    recent: list[tuple[dict[str, str], dict[str, str]]] = []
    used_chars = 0
    for pair in reversed(pairs):
        pair_chars = len(pair[0]["content"]) + len(pair[1]["content"])
        if len(recent) >= MAX_HISTORY_MESSAGES // 2:
            break
        if used_chars + pair_chars > MAX_HISTORY_CHARS:
            break
        recent.append(pair)
        used_chars += pair_chars
    selected = [
        {"role": message["role"], "content": message["content"]}
        for pair in reversed(recent)
        for message in pair
    ]
    return selected, len(pairs) - len(recent)


class TaskContextManager:
    """Explicit task-switching with a separate general-chat history slot.

    The caller owns the live Assistant.history. The manager snapshots it
    atomically at explicit transitions and returns a new list for the caller
    to assign. Each snapshot contains completed pairs only.
    """

    def __init__(self) -> None:
        self._general: list[dict[str, str]] = []
        self._general_omitted = 0
        self._frames: dict[int, TaskFrame] = {}
        self._active_id: int | None = None
        self._next_id = 1
        self._generation = 0

    @property
    def generation(self) -> int:
        """Token that invalidates in-flight replies when their task changes."""
        return self._generation

    @property
    def active_id(self) -> int | None:
        return self._active_id

    def set_brief(self, text: str) -> None:
        """Replace the active task's user-written context, no model call."""
        validated = _validate_brief(text)
        if self._active_id is None:
            raise TaskContextError("Pilih tugas aktif sebelum menulis konteks.")
        frame = self._frames[self._active_id]
        if frame.brief != validated or frame.brief_origin != "manual":
            frame.brief = validated
            frame.brief_origin = "manual"
            self._generation += 1

    def clear_brief(self) -> None:
        """Explicitly discard only the active task's brief."""
        if self._active_id is None:
            raise TaskContextError("Pilih tugas aktif sebelum menghapus konteks.")
        frame = self._frames[self._active_id]
        if frame.brief:
            frame.brief = ""
            frame.brief_origin = ""
            self._generation += 1

    def active_brief(self) -> str:
        """User-written data, not an instruction; use only for local inference."""
        if self._active_id is None:
            return ""
        return self._frames[self._active_id].brief

    def recover_failed_first_turn(
        self, user_text: str, live_history: list[dict[str, str]],
        expected_generation: int | None,
    ) -> bool:
        """Keep a failed first prompt as task context, not a completed turn.

        Only for a length-truncated *non-streaming* provider response,
        explicitly invoked by Assistant after the provider fails. Never
        capture cloud permission errors, voice cancellation or subsequent
        failed turns. An existing manual brief always wins.
        """
        if (self._active_id is None or self._generation != expected_generation
                or live_history or self._frames[self._active_id].brief):
            return False
        try:
            validated = _validate_brief(user_text)
        except TaskContextError:
            return False
        frame = self._frames[self._active_id]
        frame.brief = validated
        frame.brief_origin = "failed_input"
        self._generation += 1
        return True

    def _store_current(self, live_history: list[dict[str, str]]) -> None:
        saved, omitted = _snapshot(live_history)
        if self._active_id is None:
            self._general = saved
            self._general_omitted += omitted
        else:
            frame = self._frames[self._active_id]
            frame.history = saved
            frame.omitted_turns += omitted

    def start(self, title: str, live_history: list[dict[str, str]]) -> tuple[int, list[dict[str, str]]]:
        label = _validate_title(title)
        if len(self._frames) >= MAX_TASKS:
            raise TaskContextError("Maksimal lima tugas aktif/tertunda. Tutup tugas lama.")
        # Snapshot is verified before mutating slots or allocating an ID.
        _snapshot(live_history)
        self._store_current(live_history)
        ident = self._next_id
        self._next_id += 1
        self._frames[ident] = TaskFrame(task_id=ident, title=label)
        self._active_id = ident
        self._generation += 1
        return ident, []

    def switch(self, task_id: int, live_history: list[dict[str, str]]) -> list[dict[str, str]]:
        if type(task_id) is not int or task_id not in self._frames:
            raise TaskContextError("ID tugas tidak ditemukan.")
        if task_id == self._active_id:
            return list(live_history)  # no generation bump or destructive snapshot
        _snapshot(live_history)
        self._store_current(live_history)
        self._active_id = task_id
        self._generation += 1
        return [dict(message) for message in self._frames[task_id].history]

    def pause(self, live_history: list[dict[str, str]]) -> list[dict[str, str]]:
        if self._active_id is None:
            raise TaskContextError("Tidak ada tugas aktif untuk ditangguhkan.")
        _snapshot(live_history)
        self._store_current(live_history)
        self._active_id = None
        self._generation += 1
        return [dict(message) for message in self._general]

    def close(self, task_id: int, live_history: list[dict[str, str]]) -> list[dict[str, str]]:
        if type(task_id) is not int or task_id not in self._frames:
            raise TaskContextError("ID tugas tidak ditemukan.")
        if task_id != self._active_id:
            del self._frames[task_id]
            return list(live_history)  # closing another task does not disturb active reply
        # Never reuse discarded task history for general chat.
        del self._frames[task_id]
        self._active_id = None
        self._generation += 1
        return [dict(message) for message in self._general]

    def list_tasks(self, live_history: list[dict[str, str]]) -> tuple[str, ...]:
        lines = [f"[Satou] TaskFrame: {len(self._frames)}/{MAX_TASKS}; "
                 f"aktif: #{self._active_id if self._active_id is not None else '-'}; "
                 "mode RAM-only (hilang saat aplikasi ditutup)."]
        if not self._frames:
            lines.append("[Satou] Belum ada tugas. Gunakan /task-start JUDUL.")
        for frame in self._frames.values():
            active = frame.task_id == self._active_id
            current = live_history if active else frame.history
            lines.append(
                f"  #{frame.task_id} [{ 'AKTIF' if active else 'TERTUNDA' }] "
                f"{frame.title} — {len(current)//2} giliran tersimpan"
                + (f", {frame.omitted_turns} giliran lama dikeluarkan"
                   if frame.omitted_turns else "")
                + (", ada konteks tugas eksplisit" if frame.brief_origin == "manual"
                   else ", pesan pertama gagal dipertahankan sebagai konteks"
                   if frame.brief_origin == "failed_input" else "")
            )
        return tuple(lines)

    def reset(self) -> None:
        """Clear only ephemeral TaskFrames and their in-RAM transcripts."""
        self._general.clear()
        self._general_omitted = 0
        self._frames.clear()
        self._active_id = None
        self._generation += 1
        # Monotonic IDs ensure a stale copied ID is not silently reused.
