"""Focused F7 editor, run on a dedicated GUI thread, not on voice event loop."""
from __future__ import annotations

import threading


def validate_edited_transcript(value: object, *, limit: int = 3000) -> str | None:
    if not isinstance(value, str):
        return None
    clean = " ".join(value.split())
    if not clean or len(clean) > limit or any(ord(c) < 32 or ord(c) == 127 for c in clean):
        return None
    return clean


def edit_pending_transcript(initial: str, cancel: threading.Event | None = None) -> str | None:
    """Own all Tk operations on the caller's GUI worker thread.

    Close promptly when `cancel` is set. None means cancelled/closed.
    No LLM or vocabulary mutation occurs here.
    """
    import tkinter as tk
    from tkinter import messagebox

    root = tk.Tk()
    result: list[str | None] = [None]
    try:
        root.title("Satou — Koreksi Transkrip (F7)")
        root.geometry("690x260")
        root.minsize(440, 210)
        root.attributes("-topmost", True)
        frame = tk.Frame(root, padx=14, pady=12)
        frame.pack(fill="both", expand=True)
        tk.Label(frame, text="Perbaiki transkrip sebelum dikirim ke AI:", anchor="w").pack(fill="x")
        editor = tk.Text(frame, height=5, wrap="word", undo=True, font=("Segoe UI", 11))
        editor.pack(fill="both", expand=True, pady=(8, 8))
        editor.insert("1.0", initial)
        tk.Label(frame, text="Simpan, lalu F8 di Satou untuk mengirim. Batal menjaga teks lama.",
                 anchor="w").pack(fill="x")

        def save():
            edited = validate_edited_transcript(editor.get("1.0", "end-1c"))
            if edited is None:
                messagebox.showwarning("Teks tidak valid",
                                       "Transkrip harus berisi 1–3000 karakter.", parent=root)
                return
            result[0] = edited
            root.destroy()

        buttons = tk.Frame(frame)
        buttons.pack(fill="x", pady=(10, 0))
        tk.Button(buttons, text="Simpan koreksi", command=save).pack(side="right")
        tk.Button(buttons, text="Batal", command=root.destroy).pack(side="right", padx=8)
        root.protocol("WM_DELETE_WINDOW", root.destroy)
        root.bind("<Control-Return>", lambda _event: save())
        root.bind("<Escape>", lambda _event: root.destroy())

        def check_cancel():
            if cancel is not None and cancel.is_set():
                root.destroy()
            else:
                root.after(75, check_cancel)

        def focus_editor():
            try:
                root.lift()
                root.focus_force()
                editor.focus_set()
                editor.tag_add("sel", "1.0", "end-1c")
            except tk.TclError:
                pass

        root.after(75, check_cancel)
        root.after(100, focus_editor)
        root.mainloop()
        return None if cancel is not None and cancel.is_set() else result[0]
    finally:
        try:
            root.destroy()
        except tk.TclError:
            pass
