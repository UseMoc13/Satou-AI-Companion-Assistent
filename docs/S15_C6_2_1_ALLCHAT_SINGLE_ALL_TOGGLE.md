# S15-C6.2.1 — All Chat: Single / Semua toggle

**Branch:** `feature/s15-c6-2-1-allchat-single-all-toggle`  
**Parent:** `feature/s15-c6-2-nightcity-chat-answer-history-split`  
**Scope:** Capri's Night City All Chat **viewer only**. The owner requested a button to choose between viewing an individual chat answer and all answers together.

## User-visible behavior

- All Chat remains a **read-only answer viewer**. The header now has a compact **Semua / Single** toggle to the left of the close button, sharing the existing Capricorn/Cyberchip dock palette.
- **Single** (default on opening All Chat): one assistant answer at a time; the `<`, `current / total`, `>` navigation row remains visible.
- Click **Semua**: list **every answer-bearing assistant turn** in chronological order in the existing scrollable answer area, separated by whitespace. The paging row is hidden. No questions, editable input, submit, slash tool palette or new approval surface is shown.
- In Semua mode, the same header button reads **Single**. Click it to restore paging on **the previously selected answer**, without clearing history or any unsent draft.
- Empty histories still show `Belum ada jawaban untuk ditampilkan.`. The list uses existing `ChatPanel.turns`; no copied history, new settings file or network call is involved.
- A streamed answer updates the all-answers view. When the user is scrolled to the bottom of the list, it continues to follow new lines; otherwise the user's reading position is preserved.
- Closing or switching away from All Chat returns to Single by default on the next opening. Satou's original ChatPanel and the active Capri Chat panel are unchanged.

## Changed files

- `apps/satou-desktop/ChatPanel.cs`: small header toggle, read-only list renderer, page/show-all state, scroll-follow and live stream updates.
- `apps/satou-desktop/CapriChatPanelModePolicy.cs`: pure label and navigation visibility rules.
- `apps/satou-desktop-smoke/Program.cs`: smoke source assertions for the toggle and answer-only listing.

**Preserved baseline:** S15-C5.7 accepted speech-bubble geometry, C6.1 overlay policy, C6.2 Night City palette, ChatPanel's single trusted request/permission pipeline and its draft/history handling. No Groq/Ollama, voice, model, memory, tool permissions or private user settings changes.

## Windows acceptance checklist

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-2-1-allchat-single-all-toggle
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

1. Open **All Chat**. Verify the top-right **Semua** button appears, and `<`, page counter, `>` appear under the answer.
2. Click **Semua**. Verify every available **answer** is displayed from oldest to newest; no question text or text-input controls are shown. The button changes to **Single**, and the bottom pagination bar hides.
3. Scroll the combined list; use the existing dark Night City scroll track. Click **Single**; previous selected answer returns, and `<`/`>` work.
4. Repeat with no replies, one reply, multiple replies, a currently streaming reply, and history reaching the 50-turn rolling cap.
5. Verify Chat still accepts text and All Chat never transmits it. Opening/closing All Chat must not submit or delete a draft or bypass confirmation.
6. Verify dock theme Capricorn/Cyberchip and Satou minimal-dark mode remain unchanged. Bubble C5.7 must retain its accepted spacing, tail direction and expand behavior.

**Validation state:** Code saved to GitHub and source/contract checks added. Native WinForms build, smoke results and visual interaction for C6.2.1 **have not yet been reported** by the owner. Parent C6.2 and C6.1 were also pending Windows QA in their latest docs. Use their recovery notes if needed; never delete local untracked files or commit `.env`.
