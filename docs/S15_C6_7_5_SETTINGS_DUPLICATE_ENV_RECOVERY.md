# S15 C6.7.5 — Repair duplicate allowlisted .env keys during Settings save

**Branch:** `feature/s15-c6-7-5-env-duplicate-safe-save` (based on C6.7.4)  
**Owner screenshot:** Settings error `Ada kunci konfigurasi duplikat: SATOU_TTS_CHUNK_CHARS` when saving certain settings.  
**Status:** Source fix and smoke regression committed; Windows build/UI verification pending.

## Root cause

`SafeEnvSettings.TrySave` iterated the existing project `.env` lines, recognized every updated/allowlisted key, and returned false on encountering that key twice, aborting the entire Settings save. An older or hand-edited `.env` with repeated `SATOU_TTS_CHUNK_CHARS` can therefore block unrelated Voice/Runtime edits because `SettingsForm.BuildFields` saves the page's allowlisted editors together.

`SafeEnvSettings.Read` already accepts valid values and uses the last valid occurrence; the writer previously could not repair this existing data condition.

## Narrow, safe implementation

When **saving a validated key**:
- Keep its first existing occurrence, replacing its value with the **explicit validated value** selected in Settings.
- Remove subsequent duplicates **of that same updated key**; keep the remaining line order.
- Leave all unrelated keys alone, including secret values, unknown keys and other duplicates for keys not being edited. Never print or return secret-bearing .env contents.
- Keep current input validation, allowlist restrictions, reparse-point/size checks, temporary-file atomic replacement and error handling.
- Settings remain restart-required; no runtime hot reload or model/voice/permission changes.

Regression smoke now injects duplicated `SATOU_TTS_CHUNK_CHARS` values into a temporary .env; verifies a single chosen value after save, secret and unknown line preservation, independent Mic experimental OFF persistence, and invalid input rejection.

No real owner `.env` or backup is committed, uploaded or modified. Manual testing remains required; a safe private backup of the existing .env is recommended before first save.

## Owner Windows validation

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-7-5-env-duplicate-safe-save
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python -m unittest discover -s tests -p "test_s15_c6_7_4_manual_safe_mode.py" -v
python main.py --voice --avatar --character capri
```

Before editing settings, optionally back up the private root `.env` without pasting its contents to chat:

```powershell
Copy-Item .env (".env.before-c6-7-5-" + (Get-Date -Format "yyyyMMdd-HHmmss") + ".bak")
```

Open **Settings → Voice** and save with the duplicated TTS key; no duplicate warning should appear. Restart and confirm the chosen value remains and the duplicate for `SATOU_TTS_CHUNK_CHARS` is gone. Also verify Settings → Voice → Experimental Mic auto-stop can remain **OFF**, and check Capri Chat/All Chat, Mic manual behavior and avatar smoke. Do not share .env contents or private keys.

**Rollback:** return to C6.7.4 code after confirming local Git status; do not roll back or replace the owner's `.env` without a separate explicit choice.
