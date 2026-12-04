# S15 C6.8.1 — Capri Night City voice confirmation refinement

**Date:** 2026-11-26  
**Branch:** `feature/s15-c6-8-1-nightcity-confirmation-refinement`  
**Base:** C6.8 avatar voice popup  
**Status:** code and regression fixtures committed; native Python/.NET, Windows visual, and physical microphone acceptance **not yet executed**.

## Requested changes and implemented behavior

- Popup now has **exactly four vertically arranged actions** in this order: **Bicara Lagi**, **Ketik Ulang**, **Benar**, **Batal**.
- **Batal** sends a nonce-bound `cancel` through the existing typed Python↔desktop channel. VoiceEngine validates character, active CONFIRMING phase, pending nonce and feed, then uses the original ESC cancel path. This never sends text to a model or grants a tool permission.
- Removed the **visible transcript preview box** from the normal presentation. A borderless dialogue region presents a natural, variable review message and the **complete** captured transcript inline for safe review; no truncated text is eligible for confirmation. A textbox appears **only after Ketik Ulang**. In editing mode the same button becomes **Simpan Teks**; typed edits are echoed by authoritative Python validation before **Benar** becomes enabled.
- Popup styling now draws from the already accepted `DockVisualStyle` palette (Capricorn pink or Cyberchip aqua), has neon edge/rail details and smaller controlled typography. It retains left/right avatar positioning, and tries below an existing bubble on collision. No changes to the bubble renderer, Chat/All Chat, dock, or sprite assets.
- New **local** `confirmation_style.py` chooses from multiple concise messages based on `workspace/characters/personality.json` slider settings: formality, humor and mischief. Varies wording by review reason (**empty**, **uncertain**, **correction**) and sequence. No extra LLM calls, cloud transfer, personal memory injection, or automatic permissions. If personality configuration is invalid/unavailable, safe defaults apply.
- For managed Capri avatar sessions, the verbose terminal `Aku menangkap ... Tekan F7/F8/F9 ...` narration is replaced with one short status notice, and old confirmation **TTS is not played**. F7/F8/F9/ESC remain keyboard fallbacks; the verbose terminal-only experience remains for clients without the avatar feed.
- Existing `voice.confirm.prompt` carries **text** plus a bounded, display-only **message** field. Invalid payload/actions are rejected. Transcripts over 500 characters are not offered a popup Benar because users might miss trailing text; terminal fallback remains available.
- The GUI ignores stale prompts after the voice leaves review phases. VoiceEngine still exclusively owns mic, STT, confirmation and tool authorization.

## No-regression scope

Preserve S15 C6.7.4 **Mic manual safe default**, C6.7.5 **safe .env deduplication**, C6.8 strict nonce validation, existing single recorder, Whisper and Supertonic, current **unchanged Ollama model routing**, all avatar/teleport, C5.7 bubble, Chat/All Chat and tools/privacy. No upgrade to Groq/Qwen yet.

## Windows validation (owner required)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-8-1-nightcity-confirmation-refinement

python -m unittest discover -s tests -p "test_s15_c6_8_1_confirmation_style.py" -v
python -m unittest discover -s tests -p "test_s15_c6_8_voice_confirmation_popup.py" -v
python -m unittest discover -s tests -p "test_s15_c6_7_4_manual_safe_mode.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Check actual popup: buttons appear in requested order without a preview textbox; Batal returns to idle without LLM response; Bicara Lagi retains same recording path; Ketik Ulang displays text editor only while editing and requires separate Benar; unknown/empty speech does not allow Benar; natural messages vary across sessions and with Personality enabled; no long terminal prompt is voiced. Check edge/bubble collision, optional theme switching, focus/TopMost, settings persistence and keyboard fallback.

**Important:** Tests have not been executed in the owner's Windows runtime. Do not treat code commits as evidence of acceptance. Preserve local `.env` and untracked files and do not use destructive git commands. Rollback to the intact C6.8 branch after reviewing local changes, if this UI regresses.
