# Satou Screen UI Accessibility v1 — S9

This is a read-only local Windows UI Automation experiment. It complements (not
replaces) Screen Search OCR. It can find **named** buttons, menu items, text
labels, hyperlinks and common Windows UIA controls. Some apps (games, custom
canvas UIs, browser internals) will expose few/no useful labels.

## Install

From the existing Satou virtual environment on Windows:

```powershell
pip install -r requirements-ui.txt
```

Enable `SATOU_WINDOW_INSPECTION_ENABLED=true` in your local `.env`.
This is the existing window metadata opt-in; screenshot flags are not needed.

## Use

```powershell
python -m unittest tests.test_ui_accessibility_s9 -v
python -m unittest discover -s tests -v
python main.py
```

Inside Satou type `/screen ui-find "Save"` (or `/screen ui-find "File"`).
When the prompt requests uppercase `YA`, put your mouse **over the
application you want to inspect**, without clicking, and use the keyboard
to confirm in the terminal. The API reads the top-level window *under the
cursor at the moment permission is granted*, not the terminal/foreground
window. The cursor must remain over that app; if it is over the terminal, the
terminal is scanned. Position the mouse before pressing Enter on the approval.
You may instead test in Notepad with a recognizable text/control label.

Output contains matching UIA role, accessible label and screen coordinates.
Labels may include private content. No data is stored, logged to personal
memory, sent to Ollama, or uploaded. Do not paste private UI labels elsewhere.

## Safety boundary and limitations

- Separate per-operation terminal `YA`; lowercase input/denial does nothing.
- No screenshot, no mouse/keyboard automation, no focus, no edit, no click.
- Reads the UIA Name, ControlType and bounding rectangle; deliberately does
  NOT read editable field values and excludes Edit names.
- Search only: traversal bounded at 180 nodes, depth 5, at most 15 results.
  Some controls can block or be inaccessible; this is an initial Windows
  experiment, not a guaranteed real-time API with a hard timeout.
- The window under the pointer may be a different app than intended: check
  your cursor carefully. Sensitive apps can reveal accessible names.
- No accessible labels? Use `/screen find-crop` for visible text instead.
- Future actions (click/typing) are not implemented or implicitly authorized.

## Test targets

Open Windows Notepad, Calculator, File Explorer, or a browser toolbar. Try
`/screen ui-find "File"` and `/screen ui-find "Save"` for controls with
accessible labels. Verify denial first; then approved detection. Test an
unsupported app to check clean no-match behavior. Report terminal results
after reviewing them for private information.

## v1.1 — Explorer label diagnosis

Previous testing scanned 27 or 99 UIA nodes and returned no matches for
`/screen ui-find "File"`. This is expected if the app contains no accessible
label with the literal substring `File`. Pointing at a **folder icon** does
not search the folder automatically: the query must match its accessible name.

For Windows File Explorer:
1. Open a folder with known, non-sensitive item names.
2. In Satou, run `/screen ui-inspect`. Place the pointer above Explorer before
   typing uppercase `YA` and pressing Enter. This prints at most 15 accessible
   labels and their roles/positions; inspect before sharing.
3. If e.g. `Satou-AI-Companion-Assistent` appears, try
   `/screen ui-find "Satou-AI"` under the same cursor position.
4. If UI Inspect shows labels but your desired icon is not among the first 15,
   search its exact visible name with ui-find. If it shows few/no labels, use
   `/screen find-crop` as OCR fallback.

Explorer roles `treeitem`, `dataitem`, and `listitem` are now supported,
and the bounded search explores up to 240 nodes and depth 7. This still does
not guarantee that Explorer exposes every folder name. Output is **terminal
text only**, not a highlight; no image, mouse or UI operations are performed.
