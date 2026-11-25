# S15-C6.2 — Capri Night City Chat and All Chat visual split

**Implementation branch:** `feature/s15-c6-2-nightcity-chat-answer-history-split`  
**Base:** `feature/s15-c6-1-overlay-lifecycle-draft-stability` (C6.1 still requires owner Windows QA)  
**Accepted visual baseline to preserve:** S15-C5.7, see [S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md](S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md).

## Owner request (26 November 2026)

The existing Chat and All Chat buttons still opened the old combined gray ChatPanel. Redesign *Capri only* in the same **minimal Night City / desktop dock / speech bubble** style.

1. **Chat:** show the input field and the current assistant answer, with ordinary Enter/quick slash/tool flows still available.
2. **All Chat:** **read-only assistant ANSWERS ONLY**, one answer at a time, navigated by **`<`** and **`>`**. Do not show a text input, send button, user questions, or all-transcript concatenation.
3. Match dark plum/magenta Capricorn or dark teal/cyan Cyberchip dock theme, small chamfered chrome, thin neon rail, minimal header and close action.
4. Do not alter the trusted existing chat/voice/tool runtime or the accepted C5.7 speech-bubble geometry.

## Implemented

- `ChatPanel.cs` remains **the single authoritative owner** of turns, pending requests, history, path input, choices, and tool confirmation. No additional message store or network/backend process.
- Capri-only `capriHistoryView` determines whether the panel is the **active Chat (answer + input)** or the **All Chat answer viewer (one assistant answer + previous/next buttons)**. The legacy toolbar and concatenated Show All history remain available for Satou, but are hidden in Capri mode. The separate Capri navigation bar displays `current / total` for existing answer-bearing turns, with disabled buttons at the boundaries. An empty history shows `Belum ada jawaban untuk ditampilkan.`.
- `CapriAnswerHistoryPolicy` computes answer-only page indexes from existing turns; it skips unanswered user prompts and clamps navigation. It uses references to original turn positions, not a copied transcript. On the 50-turn ring eviction, the viewer cursor is decremented so the selected answer does not unexpectedly jump to a different turn.
- `CapriChatPanelModePolicy` makes the visibility contract smoke-testable: Satou (legacy toolbar + input), Capri Chat (Night City header + input), Capri All Chat (Night City header + answer-only `< >` navigation and **no input**).
- Compact Capri text uses a small Segoe UI answer font; `RoundedPanel` paints chamfered Night City body/composer shapes with thin dock-colored outlines/rails. The main borderless form gets a matching chamfered region. A small header has the current view label and a close control; history navigation is a 36px strip under the answer. Existing Chat preferences for width, height, adaptive mode and reopen remain intact. Read-only history is fixed height to avoid reflow/scroll jumps when browsing.
- `ApplyCapriNightCityTheme(dockTheme)` uses `DockVisualStyle.ForTheme` (Capricorn or Cyberchip) and updates upon dock-theme change and managed-character switch. `DarkChatText.ChatScrollTrack` gains optional colored scrollbar thumb. Satou's original palette and controls remain untouched.
- Opening **All Chat** from Capri hover activates only the answer viewer; opening **Chat** switches a visible viewer back to input rather than closing it. Short right-click when the viewer is open also returns to input mode. Slash/catalog/calendar routes force active Chat mode so tool path entry and previews remain available. An incoming tool-permission preview automatically forces the trusted Chat mode; the viewer is never an approval surface.
- Closing a read-only history panel does not erase a draft or GUI history even if Chat's `ReopenMode=clear` option is configured; closing Chat itself retains the prior preference semantics. Normal voice reveal can still update a selected streamed answer in the viewer. No changes to model routing, recorder, sound, permission gateway or Capri bubble.

## Code and test inventory

- Updated `apps/satou-desktop/ChatPanel.cs`, `AvatarForm.cs`, `DarkChatText.cs`
- New `apps/satou-desktop/CapriAnswerHistoryPolicy.cs`, `CapriChatPanelModePolicy.cs`
- Smoke project includes both new pure policies and assertions for skip-empty navigation, boundaries, empty state, Chat/All Chat input exclusion, and unchanged Satou layout.
- `CapriAnswerBox.cs`, `CapriAnswerBubblePolicy.cs`, `CapriChatPlacement.cs` and C5.7 constants are **unchanged**.

## Windows QA (mandatory before marking accepted)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-2-nightcity-chat-answer-history-split
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

### Visual and behavior checks

1. **Chat hover:** opens a small Night City header, current answer body, input at bottom; Enter works. No old `Show All` button, old navigation bar or gray chrome is visible. No full previous Q/A transcript is displayed.
2. **All Chat hover:** opens a viewer showing **only** one assistant answer. `<` moves to the previous answer, `>` to the next. Counter is correct. The input field and all send, slash, suggestions, user questions and legacy concatenated history are absent. On an empty history the buttons are disabled.
3. **Switching views:** with history open click Chat; the same panel switches to Chat/input. Click All Chat again; return to latest answer. If a draft was typed in Chat, opening/closing All Chat does not submit, erase or duplicate the draft.
4. **Toolbar vs dock:** Chat from dock opens Chat. Short right-click while answer viewer is active returns to Chat mode; context menu slash/tool access remains through the existing trusted editor. All Chat remains read-only during playback/streaming.
5. **Safety:** tool preview still asks for consent in Chat mode; user can approve/deny it only via original buttons. All Chat does not surface extra permission controls or permit hidden sending. Voice F9/F8/F7/ESC stays unchanged.
6. **Theme:** Capricorn ↔ Cyberchip changes header/rail, body, input and scrollbar colors; Satou keeps dark minimalist legacy chat (when available). Resize, Settings Chat preferences, auto-hide, DPI/multi-monitor, windows/taskbar and screen boundary behavior remain intact.
7. **C5.7 bubble:** compact/expanded, latest justified paragraph, small attached tab, all four directional tails and their spacing are **visually unchanged**.
8. **Special cases:** no answers, mixed unanswered turns, >50 turns, reopen blank/clear, ongoing answer and selected history page, and managed character switch. Viewer remains non-destructive.

**Validation status:** GitHub source edits / static structural checks and new smoke source assertions only. No native Windows build, smoke run or real screenshot QA has been received for C6.2. C6.1 is also owner-QA-pending. The last numeric owner smoke result remains C5.5's 586 checks / 0 failures; the owner later visually accepted C5.7. Do not claim C6.2 is accepted before its Windows evidence.

**Next:** Finish C6.2 acceptance then continue C6.3 tool/voice integration as a separately authorized stage. Microphone hover is still F9 guidance only; any real bridge requires an explicit secure design. Groq/Ollama model changes remain postponed.
