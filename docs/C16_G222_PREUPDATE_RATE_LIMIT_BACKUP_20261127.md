# C16-G22.2 — PRE-UPDATE BACKUP (2026-11-27 WIB)

**Saved BEFORE any G22.2 code changes.** New branch: `feature/c16-g22-2-responsive-gesture-rate-clarity`, created from `feature/c16-g22-1-bounded-foreground-navigation`, itself based on owner-verified G21.5.

## Owner report / trigger
Owner: "apakah rate limit bisa di kecilkan atau di hapus, karena saya setiap pindah gestur terkena rate limit terus". The latest verified Windows log is still G21.5: focused 18/18 PASS, curated G9 915/915 PASS, desktop smoke 824/0 PASS, .NET build SUCCESS (existing CS0649 warning), Capri Voice F9 ready, owner "sepertinya sudah aman". G22.1 native Windows tests **have not** been reported; focused target 41/41, G9 956/956, desktop smoke 834/0 are NOT PASS claims.

## Root cause found in untouched G22.1 source
- Mapped button and new G22 navigation gate share **MAX_ACTIONS=12 per rolling 30_000ms**, independent from per-pose configurable `CooldownMs` (as low as 20ms). Drag remains 4/30s; scroll remains 100/60s. The old G14 non-mapped mode is a separate path.
- G22.1 mapped gate checks `_button_budget.available()` *on every tick of the same recognized action pose* including AFTER a one-shot Trigger already fired, BEFORE checking `_trigger_fired` for navigation and ordinary button triggers. This can show `mapped_action_rate_limit` and disarm on frames that were **not requesting a new injected action**.
- The preview shows `CLICK RATE OK` / `NAV RATE OK` when unblocked, still carrying the word RATE. It must clearly distinguish READY vs a real WAIT and the independent 150ms Open Palm rearm. Direct action→action switching remains blocked without rearm by design and must not be misdiagnosed as quota.
- Mandatory F12/STOP, active lease, held-button UP-only release, physical takeover, explicit G20.2 popup, 17 poses and fixed 8/6/5/9 cursor landmark choices are essential and must remain.

## G22.2 planned change, pending source edits
1. Add a local Capri Gesture Control selection for the **button/navigation rolling window** with strict presets **10s (new UI default), 15s, 30s**; always 12 actions in the selected window, never unlimited. If old preferences JSON has no field, migrate **in memory only** to 10s without rewriting unrelated user files; explicit user Save + *new* approved session needed to apply. Legacy Python CLI 10–14 fields without the new argument retain 30s for compatibility.
2. Move *quota checks* to the moment a fresh Trigger or Hold action is genuinely due. Never report a limit or disarm merely because an already-fired one-shot pose remains held. Do not weaken the protected 150ms Open Palm arming, 20ms minimum per-pose cooldown/trigger/hold or any physical stop.
3. Preview should say `CLICK READY` / `NAV READY` while under quota; `CLICK RATE ... wait Ns` / `NAV RATE ... wait Ns` only when actually exhausted. Explicit independent `OPEN PALM 150ms` for rearm.
4. Preserve separate Drag quota 4/30s and Scroll quota 100/60s; no keyboard/Mic/cloud modifications.
5. Add strict validator, backward-compatible JSON and positional CLI tests, fake-only gate tests and new C# smoke checks. Update QA docs and tracker with target-only counts, never invent Windows PASS.
6. Do not delete untracked files or backups, reset --hard, clean, force push, or modify local profile JSON.

## Recovery
The prior G22.1 branch remains recoverable and untouched by G22.2 source edits. G21.5 checkpoint remains verified. Do not begin G23 until G22 navigation and G22.2 rate clarity pass native Windows QA.
