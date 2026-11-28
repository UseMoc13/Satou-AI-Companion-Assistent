# H39-NE1B2 — Provider Settings, Masked API Keys and Capri Local/Cloud/Auto

**2026-11-28 WIB · branch:** `feature/h39-ne1b2-provider-settings-masked-keys-auto-route`

**Based on:** owner Windows automated-QA green `feature/h39-ne1b-capri-desktop-groq-optin` (focused 39/39; H39 584 with one skip; H21 deep 5037 with six skips; G9 1587/1587; .NET build PASS old CS0649; desktop smoke 989/989). These are **previous-branch evidence**, not execution of this new branch.

**Status:** Feature source committed. Python regression, .NET build/smoke, Windows UI/manual key acceptance and real cloud tests on **NE1B2 are PENDING**. No keys have been read from the owner machine, created in GitHub, transmitted to cloud, or displayed by the development assistant. No merge/release/tag.

## Request and implementation

- A new **Providers & Keys** Settings page, grouped under Models & Runtime, includes separate password-masked input boxes for `GROQ_API_KEY`, `GEMINI_API_KEY`, `SERPAPI_KEY`, `TAVILY_API_KEY` and `SUPERAPI_API_KEY`. The original key is **never populated in any textbox**; only presence is checked from the owner's local `.env` and shown as `•••••••• Tersimpan`. Inputs use WinForms `UseSystemPasswordChar=true`, clear automatically after Save. Each provider has a separate explicit **Hapus** button with No-default confirmation.
- **SerpAPI** is the existing live web-search provider (`SERPAPI_KEY`); **SuperAPI** is a **separate optional future-provider slot only** (`SUPERAPI_API_KEY`), not a substitute or live integration. Gemini's key goes to the existing explicit legacy Gemini flow, not automatically to Capri typed chat. Tavily and SerpAPI are for explicit per-query search; a provider dropdown also allows Tavily, SerpAPI, Google Legacy and Brave.
- Capri typed chat route has four choices in Settings: **Legacy** (preserves pre-existing behavior); **Local** (Qwen/Ollama only, rejects Groq GUI ON); **Cloud** (Groq preferred after explicit human confirmation, fails safely to local Qwen); **Auto** (Groq after human consent, automatic Qwen fallback for privacy/401/429/network errors, and Groq reattempt after bounded cooldown). Cloud/Auto **never** silently enable Groq: they only persist `SATOU_GROQ_CHAT_ENABLED=true` as a gate, and the existing separate **Capri Chat LOCAL -> Yes/No** dialog still makes the final permission decision every new managed session. Without consent, typed Capri Chat is local.
- Local model can be configured separately through Settings > Models using `SATOU_MODEL_CHAT_CAPRI`; in an explicit Local/Cloud/Auto route this validated Ollama model now drives local chat and fallback (default Qwen3.5 4B). The first local chat works **without any prior Groq ON/OFF**, while legacy CLI Qwen-only retains its earlier manual-state guard. Cloud model is the existing approved fixed Groq `openai/gpt-oss-20b`; this milestone does **not** add arbitrary model IDs or redirect memory to Gemini/SuperAPI. Satou assistant, voice F9, camera, Gesture, productivity tools, screen and memory remain local or subject to their independent permissions.
- `ProviderSettingsStore.cs` uses an exact key allowlist and validates lengths/formats. It edits only selected key lines and mode/search settings in the owner's existing `.env`, preserving unknown lines, and refuses a reparse-point/oversize `.env`. It writes to a temporary UTF-8-no-BOM file, then replaces the original. It never logs, returns, or echoes key values to UI. Unchanged credentials are never overwritten. The Settings page explicitly warns that **`.env` itself is still plaintext, not encrypted**; password masking only protects on-screen display. Keep `.env` gitignored, out of attachments/commits/logs. Keys apply after restart of the Python owner.
- `satou/desktop_bridge/voice_feed.py` now strips all seven known cloud/search key variables from the managed WinForms child's environment, not just Groq. The owner Python process retains access after restart for the separately authorized providers. The local Settings form is responsible for its own user-authorized `.env` file I/O; this is not cryptographic separation from the Windows user's process account.
- When saving **Local** or deleting the Groq key, Settings also requests **Groq OFF** through its revocation-only callback to existing owner IPC (never ON). The user must still restart for configuration and credential changes to take effect; in-flight requests cannot be unsent. Capri Chat does not show the ON confirmation when the persisted setting is Local.
- No automatic cloud route for voice, memory, tool, screen or web research was added. Auto applies only to **ordinary text typed by the owner in Capri Chat/Quick Input**; the prior Workspace Terminal `chat-ws-` exclusion still applies.

## Safety limits and cost

Enabling a setting does not check vendor quotas or paid billing and does not grant Gemini/SerpAPI/Tavily/SuperAPI automatic network permissions. Gemini Free Tier billing confirmation remains independent. The privacy filter is heuristic and **not a guarantee of anonymization**; use public/synthetic conversation text for manual Groq testing. A Groq request already sent cannot be recalled.

The feature writes credentials to local **plaintext** `.env`, as requested. This is intentional for compatibility with existing Python `load_dotenv` and provider code, and should not be represented as encryption. For stronger protection later, design a distinct Windows Credential Manager/DPAPI owner-only store with migration and explicit user consent.

## Files

- NEW `apps/satou-desktop/ProviderSettingsStore.cs` (masked key presence/read-only status, safe writes/removal, legacy/local/cloud/auto and search provider)
- UPDATED `apps/satou-desktop/SettingsForm.cs`, `SettingsVisualTheme.cs`, `AvatarForm.cs`
- UPDATED `satou/settings.py`, `satou/voice/engine.py`, `satou/desktop_bridge/voice_feed.py`, `.env.example`
- UPDATED `tests/test_h39ne1b_groq_desktop_control.py`; NEW `tests/test_h39ne1b2_provider_settings.py`
- UPDATED `apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj` and `Program.cs`: synthetic-only native `.env` roundtrip, preserved unknown entries, mode and key removal, newline-injection rejection.

## Windows QA commands

~~~powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/h39-ne1b2-provider-settings-masked-keys-auto-route

python -m unittest discover -s tests -p "test_h39ne1b2*.py" -v
python -m unittest discover -s tests -p "test_h39ne1b*.py" -v
python -m unittest discover -s tests -p "test_h39*.py" -v
python -m unittest discover -s tests -p "test_ui_r*.py" -v
python -m scripts.run_h21_validation --mode full --deep
python -m satou.control.gesture_qa_bundle_g9 --offline

dotnet build --no-restore apps/satou-desktop/Satou.Desktop.csproj
dotnet run --no-restore --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
~~~

If branch already exists locally use `git switch feature/h39-ne1b2-provider-settings-masked-keys-auto-route` then `git pull --ff-only`. Preserve all untracked files, backup `.env` artifacts, recordings and user-generated local files. Do NOT use `git clean`, hard reset or force push.

## Owner manual acceptance (no real keys needed for first phase)

1. Open Settings > Models & Runtime > **Providers & Keys**; check that all five distinct fields, mode route and search provider dropdown are present. Existing key should display **presence only**, never any raw characters.
2. Type an **obviously synthetic dummy key**; confirm each character is masked immediately. Save; verify that the textbox is cleared and becomes `******** (tersimpan)`. Close and reopen Settings: no key must appear. `Hapus` must ask confirmation and remove only that key.
3. Verify Local mode saved persists to the next session; trying LOCAL Chat toggle must explain that Local-only cannot enable Groq. Settings to Auto/Cloud requires Save + **restart**, then Chat toggle still prompts Yes/No (default No) before any cloud request.
4. Synthetic/controlled failure: Groq 401/429/timeout should display Qwen fallback; after cooldown Auto may retry Groq on a **new explicitly typed turn**. OFF remains available. Do not paste keys or personal messages into logs.
5. Confirm that Tavily/SerpAPI selection does **not** run searches by itself; explicit search still asks per-query approval.
6. Run native mic/Gesture regression separately if the automated checks pass. Manual real Groq test is voluntary and should use public synthetic chat only.

**Acceptance gate:** Automated Windows QA + owner native GUI review are required before NE1B2 is considered complete. Then continue H39-NE1C Natural Dialogue QA, not earlier.
