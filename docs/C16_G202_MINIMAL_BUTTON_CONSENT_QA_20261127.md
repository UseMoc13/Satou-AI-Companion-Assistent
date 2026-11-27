# C16-G20.2 — Minimal Night City button-only gesture confirmation (QA 2026-11-27)

**Branch:** `feature/c16-g20-2-minimal-button-confirmation`  
**Parent:** `feature/c16-g20-1-shared-consent-popup-slash-start-fix`  
**Native Windows acceptance:** **PENDING** — do not claim the new popup was tested on the user's desktop yet.

## Latest actual owner Windows evidence — parent G20.1 (20261127-091334)

From the owner-provided PowerShell transcript:
- Python G20 versioned protocol test **8/8 PASS**.
- G9 curated offline test **822/822 PASS**, camera OFF, cursor moves 0, cloud OFF.
- .NET main desktop build **SUCCESS** with the pre-existing `CS0649 SettingsForm.receiveFacts` warning.
- C# desktop smoke **784 checks / 0 failures PASS**.
- `.\Start-Capri-Full.cmd` launched Capri Voice and reached F9-ready.
- An owner screenshot shows the actual **Night City gesture confirmation popup with a long description, profile box, input field and two buttons**. The user requests a compact version that keeps the palette, displays only duration/how to stop (plus brief preview and real-mouse warning), removes all required typing and centers the popup on-screen. The owner previously confirmed Settings dropdowns working; leave mapping dropdowns alone.
- This evidence does NOT prove camera F12/STOP/mouse release was tested.

## G20.2 requested behavior / implemented code

1. `CapriGestureConsentDialog.cs`: compact `500 × 264` client-size Night City modal (same themed dark surface and pink accent). `StartPosition = CenterScreen`, `TopMost = true` so it is displayed centrally and above the Capri avatar/dock. One heading **NIGHT CITY // KONFIRMASI GESTURE**, a small detail area with **Durasi**, **Preview**, **Hentikan = F12 atau STOP / RELEASE**, one concise warning `Gesture akan mengontrol mouse Windows selama sesi aktif`; only **BATAL** (outline) and **MULAI** (accent) buttons. No profile table, no `TextBox`, no `TypedConsent`, no required phrase, no implicit Enter auto-start. On opening, focus is on BATAL. ESC closes via `CancelButton`. A real click on MULAI sets DialogResult.OK.
2. Both existing explicitly human-invoked entry points remain on **ONE** dialog: Settings `START GESTURE` uses unsaved editor snapshot and calls local Save only after confirmation. Capri Chat `/` **Start Gesture** uses saved local preferences, no Save, and opens the same modal without Settings navigation or adding any AI tool action. Startup does not auto-open the dialog. The process itself prevents duplicate concurrent runs.
3. `CapriGestureStartFlow.TryApprovedStart` now accepts `(preferences, approvedButton, saveCallback?, startCallback)` **without any string input**. Only a positive modal result and valid preferences allow Save/Start. Cancel/ESC, invalid preferences, missing Start callback and Save failure block launch.
4. **Important defense-in-depth:** Rather than removing the Python permission gate or accepting a public flag that automatically starts native camera/input, the trusted C# flow supplies the existing fixed `CapriGestureProcess.Consent` token to the existing `--capri-gesture-g20` process **only after clicking MULAI**. This is now an *internal one-session C#→Python pipe protocol token*, not a person-entered phrase or a stored preference. Python still checks exact token before native imports, desktop lock, camera access or synthetic mouse input. Legacy direct `--capri-gesture-g15` CLI still uses typed G15 consent and cannot silently borrow G20 authorization. F12, STOP, G19 timer/manual, physical pointer takeover, G19.6 freshest frame and G19.5 middle-click/scroll permissions are unchanged.
5. `gesture_runtime_g14.py`: the G20 startup console line now reads `[C16-G202] Menunggu konfirmasi tombol Mulai dari Capri; camera=OFF; input=OFF.` rather than instructing the owner to type a phrase; it **still consumes and checks one exact line from stdin**. G15 command remains unchanged.
6. `Start-Capri-Full.cmd` and `SettingsForm` user-facing hints now describe button confirmation. Custom Gesture Mapping dropdown is untouched (owner says it works).
7. **Automated targets (not yet verified on G20.2):**
   - G20 focused Python **10/10** (up from 8): fake-only tests for the new button-confirmed prompt and legacy G15 separation.
   - G9 fixed-curated offline **824/824** (up from the parent's verified 822).
   - Desktop C# smoke **786 checks, 0 failures** (15 contract checks replacing 13 typed-G20/G20.1 checks in a parent with 784).
   - .NET main desktop build SUCCESS (historical CS0649 only if it recurs).

## Windows QA — run offline FIRST

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g20-2-minimal-button-confirmation

python -m py_compile satou/control/gesture_runtime_g14.py satou/control/gesture_tuning_g15.py
python -m unittest discover -s tests -p "test_c16_g20_versioned_gesture_consent.py" -v
python -m unittest discover -s tests -p "test_c16_g15_capri_gesture_settings.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```

**If any test fails**, do NOT move to native camera input until fixed on a narrow forward hotfix. Automated tests must not open a webcam, move cursor or touch private notes/files.

## Native UI acceptance, only AFTER automation

1. `.\Start-Capri-Full.cmd`: camera remains OFF on launch. Via Settings → Gesture Control → `START GESTURE`, the compact dialog is at the **center of the current screen**, no input textbox; title, duration, preview, F12/STOP and only BATAL/MULAI. Verify layout at DPI scaling and monitor where avatar is shown.
2. Click BATAL or press ESC: **no new session**, no auto-saved unsaved Settings values, webcam OFF if it was previously OFF. Reopen and verify no accidental start or approval persistence. Clicking inside details does not start.
3. Capri Chat `/` → **Start Gesture** must show the exact same centered compact dialog WITHOUT opening Settings; Cancel leaves chat intact. Confirm using the saved session configuration, not unsaved Settings changes.
4. Only when the owner intentionally presses MULAI, the existing local subprocess starts and validates the internal per-session token. On a disposable desktop (e.g. empty Notepad), test F12, Capri STOP, physical pointer takeover, scroll, middle-click tap and held-button UP-only cleanup. Try calling START twice; duplicate sessions must be prevented. Manual duration still ends on STOP/F12 even with no timer.
5. Verify Capri Night City Chat/All Chat, Mic F9, avatar and custom Gesture Mapping dropdowns are unchanged. If layout is clipped or no popup appears, capture the minimal relevant screenshot/status; do not record hand/camera data, passwords, path lists, or private content.

## Follow-up

After owner accepts native G20.2 popup and STOP/F12/mouse release, proceed to **G21 — Restricted Mouse & Scroll Action Dispatcher**, auditing already implemented G19.3 mouse/middle/hold/scroll actions before adding anything. G22 Forward/Backward, G23 Mic Hold, G24 keyboard shortcuts and G25 integration remain separate gated milestones.

**Never delete owner untracked files**: `.env.backup`, `.env.backup-before-settings-fix`, `benchmarks/`, local JSON tests/audio manifests, virtual environments or avatar assets. Never `git clean`, `git reset --hard`, mass stage or force-push. Preserve historical QA docs and branch checkpoint chain.
