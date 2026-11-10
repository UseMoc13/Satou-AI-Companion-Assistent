"""S6c: explicit desktop text edit for a pending speech transcript.

Tkinter owns the keyboard focus and editing (not terminal stdin).
No LLM, persistence or network requests are made here.
"""
from __future__ import annotations


def validate_edited_transcript(value: object, *, limit: int = 3000) -> str | None:
    """Return safe, non-empty one-line chat input or None."""
    if not isinstance(value, str):
        return None
    clean = " ".join(value.split())
    if not clean or len(clean) > limit or any(ord(c) < 32 or ord(c) == 127 for c in clean):
        return None
    return clean


def edit_pending_transcript(initial: str) -> str | None:
    """Open a focused modal editor on the voice engine's main thread.

    Return None on Cancel/close/unavailable UI. A saved edit must still be
    approved with F8 in the voice confirmation state.
    """
    import tkinter as tk
    from tkinter import messagebox

    root = tk.Tk()
    root.withdraw()
    root.title("Satou — Koreksi Transkrip")
    dialog = None
    result: list[str | None] = [None]
    try:
        dialog = tk.Toplevel(root)
        dialog.title("Satou — Koreksi Transkrip (F7)")
        dialog.geometry("690x260")
        dialog.minsize(440, 210)
        dialog.attributes("-topmost", True)
        dialog.transient(root)
        frame = tk.Frame(dialog, padx=14, pady=12)
        frame.pack(fill="both", expand=True)
        tk.Label(frame, text="Perbaiki transkrip sebelum dikirim ke AI:", anchor="w").pack(fill="x")
        editor = tk.Text(frame, height=5, wrap="word", undo=True, font=("Segoe UI", 11))
        editor.pack(fill="both", expand=True, pady=(8, 8))
        editor.insert("1.0", initial)
        tk.Label(frame, text="Simpan → kembali ke Satou, lalu F8 untuk mengirim.  |  Batal → teks lama tetap.",
                 anchor="w").pack(fill="x")

        def save():
            edited = validate_edited_transcript(editor.get("1.0", "end-1c"))
            if edited is None:
                messagebox.showwarning("Teks tidak valid",
                                       "Transkrip harus berisi 1–3000 karakter.", parent=dialog)
                return
            result[0] = edited
            dialog.destroy()

        buttons = tk.Frame(frame)
        buttons.pack(fill="x", pady=(10, 0))
        tk.Button(buttons, text="Simpan koreksi", command=save).pack(side="right")
        tk.Button(buttons, text="Batal", command=dialog.destroy).pack(side="right", padx=8)
        dialog.protocol("WM_DELETE_WINDOW", dialog.destroy)
        dialog.bind("<Control-Return>", lambda _event: save())
        dialog.bind("<Escape>", lambda _event: dialog.destroy())

        def focus_editor():
            try:
                dialog.lift()
                dialog.focus_force()
                editor.focus_set()
                editor.tag_add("sel", "1.0", "end-1c")
            except tk.TclError:
                pass

        dialog.grab_set()
        dialog.after(100, focus_editor)
        root.wait_window(dialog)
        return result[0]
    finally:
        try:
            root.destroy()
        except tk.TclError:
            pass
