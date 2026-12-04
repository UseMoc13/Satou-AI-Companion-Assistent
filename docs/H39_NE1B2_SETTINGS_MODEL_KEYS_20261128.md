# H39-NE1B2 — Capri Settings: Masked Provider Keys & Actual Local / Groq Mode

**Date:** 2026-11-28 (WIB). **Branch:** `feature/h39-ne1b2-settings-provider-keys-route`, based on owner Windows-tested `feature/h39-ne1b-capri-desktop-groq-optin`.

**Status:** Implementation, synthetic regression tests, native smoke assertions and documentation **committed**. **New branch Windows native build, focused/full Python tests, smoke and owner GUI/live-provider acceptance PENDING**. Do **not** merge/tag/release from source review alone.

## Feedback addressed

Owner showed a screenshot of a Groq warning opened by the `LOCAL` button inside the Capri Chat header. It did not visibly change mode. Root cause: that shortcut initiated `groq.control on` even when the currently running Python owner had `groq_chat_enabled=false` and/or no valid owner-side `GROQ_API_KEY`, so the existing fail-closed preflight rejected the activation. The prior UI offered no convenient credential editor and no distinct setting-page status, making this look like a nonworking button.

The new design removes the chat-header `LOCAL / GROQ ON` button **entirely** (the passive `CAPRI // CHAT`, `CAPRI // GROQ`, and `CAPRI // QWEN` header label may remain). All user-driven switches live in **Settings → AI Models**:

- `Model Chat Capri`: `Local · Qwen (Ollama)` or `Cloud · Groq (opt-in)`; selecting the dropdown never sends a request. **Click `Terapkan model yang dipilih`** to initiate a real backend switch.
- `Local` explicitly uses the existing H39 Qwen-only runtime even before any cloud session has been created. Existing terminal `/groq-mode off` without prior ON retains its original legacy semantics; only this desktop Settings route forces Qwen.
- `Cloud` requires a saved Groq key, idle managed Capri Companion session, explicit No-default warning, backend preflight and versioned owner-bound IPC. The GUI writes the non-secret feature flag to local `.env`; the authoritative Python process rereads the owner-local `GROQ_API_KEY` and `SATOU_GROQ_CHAT_ENABLED` immediately before cloud opt-in, **not via IPC**. Both key and feature flag alone are insufficient: cloud remains OFF until this individual human-approved switch is acknowledged by Python. In-flight revocation, tool/mic/gesture restrictions and per-text privacy guard from NE1B remain active.
- The Settings status follows `groq.control.result` ACK. No successful status is reported before the ACK. If the ACK is lost, typed chat remains locked and the UI requests OFF; it does not silently assume a route.
- By default, an older managed Capri session still uses its existing local model until the first explicit `Terapkan Local`, after which it uses Qwen. This protects the legacy startup route from being silently changed during migration.

## Masked API keys

A separate `API KEYS // TERSENSOR` panel on **AI Models** supports **four** exact keys:

| Display | Local .env entry | What it enables |
| --- | --- | --- |
| Groq Cloud Chat | `GROQ_API_KEY` | Candidate Groq typed chat, **only with additional mode ON consent** |
| Tavily Web Search | `TAVILY_API_KEY` | Existing separately approved search provider |
| SerpApi Web Search | `SERPAPI_KEY` | Existing separately approved search provider (interpreting owner's “superspi” as SerpApi) |
| Gemini Cloud | `GEMINI_API_KEY` | Existing separately gated Gemini provider; **not** an implicit Capri cloud route |

- Each `TextBox` has `UseSystemPasswordChar=true`, initial text **blank**, `MaxLength=512`. The GUI only reports `tersimpan` / `Belum disetel` based on a boolean allowlisted presence check; it never fetches saved key text to prefill or reveal it.
- `Simpan API Keys` writes **only** changed key fields, preserving other `.env` values and comments. Empty input keeps the existing value. Explicit **Hapus key ini** sets the selected key to empty. Values are validated against a narrow ASCII-token allowlist; multiline, control characters and foreign variable keys are rejected. Textboxes are cleared after the save attempt.
- Keys are stored in **plaintext in the owner's gitignored local `.env`**, not encrypted at rest. Do not upload `.env`, screenshots containing pasted key material, or error logs containing secrets. Editor temp files are likewise gitignored via `.env.satou-*.tmp`.
- The managed desktop child environment drops `GROQ_API_KEY`, `TAVILY_API_KEY`, `SERPAPI_KEY`, `GEMINI_API_KEY`, and inherited Google/Brave search keys. The child GUI still receives new key text entered manually to save it, but **does not send those values via UI/voice IPC**, log them, or return them in status packets.
- Groq key/flag changes can be applied within the current managed session by clicking `Terapkan Cloud` in Settings. **Tavily, SerpApi, and Gemini credentials require restart of the Python owner** to reload existing provider Settings. These providers retain their separate consent/budget controls. Gemini is NOT automatically enabled for Capri typed chat.

## Technical changes

1. `apps/satou-desktop/ApiKeyEnvStore.cs` — strictly allowlisted presence/edit/clear; bounded symlink-safe atomic local .env save; unchanged unrelated keys; no secret echo. Main WinForms project auto-includes this new C# file.
2. `apps/satou-desktop/SettingsForm.cs` — masks four keys, shows configured state, adds Local/Groq mode selector, explicit apply button and backend status feedback. Existing local-model field editors and separate Voice/Modes/Tools pages remain available.
3. `apps/satou-desktop/AvatarForm.cs` — no Chat toggle; settings-only model change with No-default cloud consent dialog, Groq credential readiness check, allowlisted local flag persistence, strict owner IPC, ACK-driven status and safe failure. Still blocks chat while the provider switch is unresolved. Dialog now opens with the Settings window as owner.
4. `apps/satou-desktop/ChatPanel.cs` — removes button/click handler, preserves read-only backend label from final responses.
5. `satou/core/desktop_cloud_config_h39ne1b2.py` — reloads just two relevant `.env` entries on owner-side ON and updates the frozen Settings by `dataclasses.replace`. No network or secret-bearing IPC. Real owner Settings type required; synthetic mocks never consult personal .env.
6. `satou/core/groq_chat_gateway_h39.py` — `select_desktop_local(ai)` always sets local Qwen and clears cloud history; old terminal `stop` remains backward compatible.
7. `satou/voice/engine.py` — uses actual owner-local reread on ON and dedicated Qwen-only route on OFF.
8. `satou/desktop_bridge/voice_feed.py` — removes other provider secrets from inherited GUI environment as well.
9. `apps/satou-desktop-smoke/Program.cs` and smoke csproj — compile/link the new key store, run six **synthetic local temp-directory** checks for key presence/save/invalid/clear, preservation of unrelated settings and saved non-secret route preference; no actual `.env`, network or credential is touched.
10. `tests/test_h39ne1b2_settings_provider_route.py` — offline Python runtime and C# source-contract tests for owner refresh, no implicit consent, local Qwen routing, masks and IPC; previously committed NE1B source tests updated for the removal of the Chat button and expanded secret isolation.
11. `.env.example`, `.gitignore` — document default-off cloud keys, ignore atomic `.env` temp files.

## Windows test instructions

From the repository root after fetching the new branch:

~~~powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/h39-ne1b2-settings-provider-keys-route

python -m unittest discover -s tests -p "test_h39ne1b2*.py" -v
python -m unittest discover -s tests -p "test_h39ne1b*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -p "test_ui_r*.py" -v
python -m scripts.run_h21_validation --mode full --deep
python -m satou.control.gesture_qa_bundle_g9 --offline

dotnet build --no-restore apps/satou-desktop/Satou.Desktop.csproj
dotnet run --no-restore --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
~~~

If the new branch already exists locally, use `git switch feature/h39-ne1b2-settings-provider-keys-route` then `git pull --ff-only`. **Do not run git clean/reset**; preserve untracked owner files and previous backups.

### Manual verification (no real key content in logs)

1. Open managed Capri > Settings > AI Models. Confirm Local/Groq dropdown, four **blank masked** credential entries with `tersimpan`/not-set status, and explicit Save.
2. Save a **synthetic invalid** key and confirm rejection; then save a **valid personal key locally** without sharing its contents. Close/reopen Settings; key input must remain blank and show `tersimpan`.
3. Open Capri Chat. Confirm the **LOCAL button no longer exists** (only passive header text); normal short right-click Quick Input, Chat, All Chat, Mic and tool menu still work.
4. In Settings select Local, click Apply. Confirm backend **LOCAL / Qwen** status; typed synthetic question uses Qwen locally and no Groq HTTP.
5. Select Cloud/Groq, click Apply, choose **No** in warning; no mode change or HTTP. Choose **Yes** only if a real test is desired. Confirm `GROQ cloud` is displayed **only after ACK**, submit a public synthetic test phrase, then switch back to Local and confirm Qwen result. Missing key/flag, wrong character and active Mic/Gesture must fail closed.
6. Save Tavily/SerpApi/Gemini keys only when needed; restart the Python owner for those providers; verify research consent and free-tier restrictions as usual, without posting keys or response bodies containing personal data.
7. Switch Capri → Satou → Capri; cloud must not silently reactivate. Cancellation/OFF must not resurrect previous remote-only dialogue, and tool/voice/screen data must never enter the Groq payload.

**Acceptance boundary:** This branch is ready for owner Windows automated QA, not yet verified by a native Windows compile or live managed API/GUI trial. Keep the previous NE1B automated green checkpoint intact.
