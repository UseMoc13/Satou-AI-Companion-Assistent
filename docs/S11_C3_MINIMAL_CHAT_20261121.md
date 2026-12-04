# S11-C3 — Minimal desktop chat

Right click the avatar to open the compact chat. The only toolbar controls are
previous/next, a small page indicator, Show All/Single, Settings, and Close.
The question is right-aligned and the answer is left-aligned without repeated
role labels or text separators. Enter sends from the text field. The response
area uses the remaining space. Closing hides the chat and keeps the current
in-memory history (up to 50 turns). Avatar sizing, mode, positioning, sprites,
reset size and exit are available in Settings > Appearance.

The voice-feed reader uses explicit UTF-8 on redirected stdin, matching Python's
UTF-8 JSONL writer rather than relying on the Windows console code page.
This prevents OEM-code-page mojibake for newly received valid Unicode text.
It does not rewrite old memory or already-corrupted model output.
The local chat validation, request IDs, watchdog, and Python tool permission
boundaries remain unchanged.

## Windows manual check

- Build the desktop project and run `python main.py --voice --avatar`.
- Right click; verify no title bar, slider, separate status row, legacy menu,
  repeated role labels or separate send button.
- Send two prompts with Enter. Navigate backward/forward and toggle Show All,
  then Single. Check long answers scroll and the latest question appears after send.
- Request an emoji such as 😊 and Indonesian text; confirm literal Unicode
  instead of OEM mojibake. Check F9/F8 voice still works.
- Close with × and reopen; same current-session history should remain.
- During pending chat, close/reopen and check result still arrives. On invalid
  input or disconnected backend, check the temporary tooltip; on timeout, check
  error in the answer area and input re-enabled.
- Check Settings > Appearance size/mode/reset and avatar exit.
