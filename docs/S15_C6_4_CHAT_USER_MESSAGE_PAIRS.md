# S15-C6.4 — User + Capri message pairs in Chat and All Chat

**Branch:** `feature/s15-c6-4-chat-user-question-pairs`  
**Base:** `feature/s15-c6-3-answer-history-scroll-continuity`  
**Owner request:** 26 November 2026 — "sudah bagus, untuk chat dan all chatnya, tambahkan text saya juga".

## Latest owner test evidence

The owner checked out C6.3 and reported:
- `dotnet build apps/satou-desktop/Satou.Desktop.csproj`: **succeeded**, one known `CS0649` warning concerning unused `SettingsForm.receiveFacts`.
- `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj`: **603 checks, 0 failures**.
- `python main.py --voice --avatar --character capri`: reached F9-ready state and delivered spoken responses via Supertonic, with ordinary local Ollama logs.
- Owner said **"sudah bagus"** and asked for the next presentation refinement. Treat C6.3 as **owner-accepted for this tested flow**, not exhaustive validation of multi-monitor/DPI/50-turn conditions.
- Model selection/provider (including legacy `gemma3:4b`) remains a separate deferred topic. No model edits requested.

## C6.4 presentation contract

| View | Content and controls |
| --- | --- |
| **Chat** | Latest submitted **KAMU question on the right**, followed by the **CAPRI response on the left**; editable input at bottom stays active |
| **All Chat → Single** | One complete **KAMU → CAPRI** turn per page; `<`, `>`, counter. **No input** |
| **All Chat → Semua** | All existing **KAMU → CAPRI** turns, chronological in one scrollable read-only panel, separated by spacing. **No input** |
| **Pending turn** | User prompt appears immediately after submission; Capri displays the existing pending/reveal state while a reply is not yet available |
| **Answer without user prompt** | Show available Capri text without inventing a user message, e.g., system-generated/legacy turn |
| **Empty history** | `Belum ada percakapan untuk ditampilkan.` |

The UI uses small visual role labels (`KAMU`, `CAPRI`), existing Night City Capricorn/Cyberchip accent colors, right-aligned user text, left-aligned assistant text and the accepted dark background. This does not introduce a second transcript store or different submit pipeline.

## Code changes

- `apps/satou-desktop/ChatPanel.cs`: uses a shared `AddCapriConversationTurn` renderer in the three modes. Pages now include existing turns with a nonblank **question OR answer**, so submitted questions remain visible before the first token; the old answer-only paging helper still handles the original turn indexes. One existing RichEdit reader and scroll track continue to own the view.
- `apps/satou-desktop/CapriConversationTurnPolicy.cs` (new): pure visibility/role-label contract; no persistence, credentials, tools or IPC.
- `apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj`, `Program.cs`: new synthetic scenarios cover pending user questions, assistant-only replies, empty content, page navigation and the read-only All Chat distinction.
- `docs/PROJECT_STATUS.md` and S15 stage roadmap index the checkpoint.

**Not modified:** C5.7 accepted speech bubble, C6.2.2 resize repaint fix, C6.3 scroll behavior, avatar pose/physics, Settings JSON, microphone hotkeys, voice backend, Groq/Ollama routing, memory, permissions and Python conversation pipeline.

## Safety and source of truth

The user's text is read from the **existing in-memory `ChatTurn.Question`**, populated by the established typed/voice question request pathway. Capri's response uses `VisibleAnswer(turn)` and its configured reveal timing. Showing a prompt in All Chat is **read-only**; it cannot be edited, submitted again, used for tool approval, or forwarded to new network endpoints. `ChatPanel.turns` retains its 50-turn cap. The UI-only history does **not** automatically import the 12-turn character context restored by the separate Python model; persistent cross-process conversation sync would be another explicit feature.

## Windows acceptance

Run from repository root, keeping all owner untracked local files intact. Avoid `git clean`, forced checkout or modifying `.env`. Settings backup instructions: [S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md](S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md).

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-4-chat-user-question-pairs
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

1. Type **"Halo"** through Chat/Quick Input. Verify **KAMU — Halo** appears immediately and **CAPRI — ...** appears as the reply arrives.
2. Ask via **F9 voice**; confirm the accepted transcription appears as the KAMU question, without showing unconfirmed voice preview as a submitted turn.
3. Open All Chat → Single, step through `<`/`>`; each page shows the corresponding KAMU text and Capri reply, correctly paired. All Chat must not contain any input.
4. Toggle **Semua**, scroll older pairs, receive another answer, and ensure the C6.3 viewport preservation rules still apply. Return to Single without losing the chosen page.
5. Test a long multi-line prompt and answer, a pending question, and an answer-only/empty history scenario. Role labels remain legible and reply streaming does not duplicate the prompt.
6. Resize All Chat repeatedly (C6.2.2 border fix), switch dock themes and review C5.7 bubble appearance; no colored border trails, overlap or changes to speech-bubble font/padding.
7. Confirm old Satou Chat style, tool-consent flow and draft retention are unchanged.

**Status at commit:** source committed and static checks added, but this C6.4 branch has **not yet been compiled or smoke-tested on the owner's Windows installation**. C6.3's 603/0 result applies only to C6.3, not C6.4.
