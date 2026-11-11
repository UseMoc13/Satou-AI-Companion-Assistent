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
