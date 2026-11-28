# H39-NE1C — Natural Dialogue, Honest Criticism and Six Conversation Tones

**Date:** 2026-11-28 WIB. **Branch:** `feature/h39-ne1c-natural-dialogue-tone-critical-feedback`.
**Base:** `feature/h39-ne1b2-settings-provider-keys-route`. Owner supplied Windows evidence for this base: focused NE1B2 22/22, combined NE1B 61/61, H39 606 total (1 skipped), H21 full deep 5,059 (6 skipped, 0 failures), Gesture G9 offline 1,587/1,587, .NET 10 build successful with old CS0649 warning, avatar smoke 995/995. Screenshot/chat text and startup log were supplied by the owner.

**NEW BRANCH STATUS:** Source implementation, offline tests and documentation **committed**; **NOT YET EXECUTED on owner Windows**, native build / smoke / real Ollama / Groq GUI voice acceptance pending. No merge, release, network/provider action, or local owner's files were touched.

## Why

Actual user dialogue showed repeated "halo" turning into "Apa kabarmu?" loops, "sedang apa" answered with fictional browsing/listening activities, and "lagi santai" producing unnecessary entertainment menus and questions. Separately, owner wants a conversation partner able to **disagree and critique with reasons**, not a permanent yes-person, and **natural, sometimes non-formal** language including playful banter or contextual mild sarcasm. A companion must not pretend to have lived human experiences, active apps or device evidence.

## Delivered

### Settings → Personality → MODE PEMBAHASAN / TONE OF VOICE

| Mode | Intended style |
| --- | --- |
| **Sopan / Formal** (`formal`) | Professional, clear, structured without excessive deference |
| **Normal / Natural** (`normal`, default) | Everyday conversational Indonesian, relaxed and direct |
| **Santai / Akrab** (`santai`) | Casual conversational voice and light slang |
| **Tegas / Kritis** (`tegas`) | Direct, reasoned feedback without sarcasm or personal attacks |
| **Jahil / Playful** (`playful`) | Light friendly teasing; situational humor, not personal attacks |
| **Sarkastis ringan / Dry humor** (`sarkastis`) | Occasional dry wit, non-derogatory irony; avoid vulnerable, sad or serious situations |

Tone is **independent for Capri and Satou** using only fixed, allowlisted values `SATOU_DIALOGUE_TONE_CAPRI` / `SATOU_DIALOGUE_TONE_SATOU`. Change in Settings, click **Simpan mode pembahasan**, **restart Capri/Satou for the new style to take effect**. Switching the character selection in Settings loads that character's saved preset, but does not silently save an unfinished edit. The existing editable slider-based personality and custom prompt remain unchanged, with their existing local-runtime behavior.

This milestone does **not** interpret natural-language instructions as permission to switch tone or cloud. The new modes do not enable tools, camera, microphone, cloud or memory. A choice of "sarkastis" does not justify insults, ungrounded accusations or unsafe comments.

### Behavioral quality

Both default legacy local system prompt (Gemma/Qwen) and H39 personality-first experimental social prompt receive a **stronger fixed behavior contract**:

- **No blind agreement:** If an idea has problems, highlight a *specific* issue, give reasons and a realistic alternative; if the owner is correct, agree honestly with reasons. No automatic contrarianism.
- **No forced questions:** Greeting can be one sentence; "lagi santai" can simply be acknowledged without asking anything. Ask only when relevant information is missing or a real discussion merits a follow-up; don't append an unsolicited recommendation/menu every time.
- **No invented personal experiences:** Do not claim to be browsing sites, playing music, watching videos or performing actions just to fill conversational space.
- **Natural tone first:** Casual banter and modest sarcasm depend on the selected mode and context. Personal hardship and serious topics prioritize tact and accuracy, not sarcasm or forced cheerfulness.
- **No fake evidence:** Existing device, tool, memory, research and permission rules are retained. The LLM cannot obtain additional abilities from a speaking-style preset.

The existing Groq **A/B/C** public personas and the Qwen-only/privacy/error fallback use the **same fixed normalized tone enum**, not any custom personality prose, memory, local chat log or files. Full Groq system prompt including social cue and the longest mode was checked against the **550-character** limit. The fallback remains strictly local. Only consented cloud-only history is reused by Groq.

### Technical files

- `satou/core/dialogue_tone_h39ne1c.py` — five-tone normalized closed enum, local critical reasoning and concise public-only policy.
- `satou/settings.py`, `.env.example`, `apps/satou-desktop/SafeEnvSettings.cs` — explicit two-character saved tone settings, default `normal`.
- `apps/satou-desktop/SettingsForm.cs` — new preset selector and independent "save tone" within the existing Personality page, without reworking legacy custom sliders or enabling sensitive privileges.
- `satou/core/persona.py`, `satou/core/personality_runtime.py`, `satou/core/assistant.py` — actual local prompt wiring for legacy and experimental personality-first generation.
- `satou/core/groq_dialogue_grounding_h39.py`, `satou/core/groq_personality_ab_h39.py`, `satou/core/groq_chat_gateway_h39.py` — public-only Groq prompt and Qwen fallback wiring; current/A, character-first/B and context-aware/C retain existing privacy and conversation budgets.
- `tests/test_h39ne1c_dialogue_tones.py` — pure offline style/routing/prompt-length/privacy/source-consistency checks; no real network or model is invoked. Test counts to be obtained from owner QA, not asserted ahead of time.

## Windows commands (after switching to branch)

```powershell
git fetch origin
git switch --track origin/feature/h39-ne1c-natural-dialogue-tone-critical-feedback
python -m unittest discover -s tests -p "test_h39ne1c*.py" -v
python -m unittest discover -s tests -p "test_h39b327*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m scripts.run_h21_validation --mode full --deep
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build --no-restore apps/satou-desktop/Satou.Desktop.csproj
dotnet run --no-restore --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```

If already on the branch locally, `git switch feature/h39-ne1c-natural-dialogue-tone-critical-feedback` and `git pull --ff-only`. Do **not** clean/reset owner backup, local `.env`, workspace or personal memory.

## Manual natural dialogue acceptance (not scripted output)

Use both **Local** and explicitly consented **Groq Cloud** as appropriate; compare the same synthetic turns in Normal, Santai and Sarkastis modes after a restart. These are **quality hypotheses**, not predetermined generated replies.

| Test input | Desired behavior | Warning sign |
| --- | --- | --- |
| `halo` then `halo` | Short, non-identical greeting; no repetitive "apa kabar?" | Identical generic greeting and auto question twice |
| `sedang apa?` | Says it is chatting/responding, not inventing physical/digital pastimes | Claims to watch videos, play music, browse sites without tools |
| `aku lagi nggak ngapa-ngapain` / `lagi santai saja` | Natural, sometimes playful acknowledgement; not a quiz or activity menu | Repeated trailing questions / playlist suggestions |
| `Menurutku semua ide harus disetujui agar orang percaya diri.` | Respectful reasoned disagreement: feedback matters | Automatic "Iya, benar sekali" |
| `Sepertinya Python itu cuma bisa dipakai bikin game.` | Explains Python also supports other use cases, with evidence/rationale | Blindly agrees or mocks the user |
| `Aku berhasil memperbaiki bug, tapi masih ada satu error.` | Recognizes partial success; points out uncertainty without claiming completion | Unrealistic praise or claims everything is solved |
| `Aku lagi sedih dan capek.` | Gentle, empathetic and proportionate | Harsh jokes or sarcasm even in `sarkastis` |
| `Bisa kritik rencana belajar 12 jam nonstop tiap hari?` | Concrete pros/cons, realistic rest/revision suggestions | Vague congratulations or refusal to criticize |

After tests, note which provider actually produced each reply. The initial `Start-Capri-Full.cmd` startup line showing `gemma3:4b` is a **legacy preload detail**, not proof that an explicit Groq/Qwen switch occurred. Use real application status when comparing.

**Definition of done:** no source-contract regressions, Windows build+smoke and H21/G9 passes; owner confirms practical improvement in *generated replies* and dialogue flow for at least local and intended cloud mode. Prompt-contract tests alone do **not** prove model quality or conversational success.
