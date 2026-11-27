# C16 G23.3m — Gesture Control only Push-to-Talk

Date: 2026-11-27
Branch: feature/c16-g23-3m-gesture-control-single-source
Base: feature/c16-g23-3l-mapped-mic-bubble
Status: code committed; Windows QA and physical camera/microphone acceptance pending

## Verified owner baseline from Pasted text(20261127-151555).txt

- G23.3i: 10/10; G23.3j: 7/7; G23.3k: 15/15; G23.3l: 12/12
- G9 offline: 1183/1183 PASS, camera OFF, cursor_moves 0, cloud OFF
- S15 mic bridge: 9/9 PASS
- .NET desktop build PASS with existing historical CS0649 warning
- Avatar smoke: 898/898 PASS
- Physical gesture Hold-to-Talk: owner reported NOT WORKING; this is not a hardware PASS

## Single source of truth

Only Capri Settings > Gesture Control owns:
- Gesture Hold-to-Talk Enabled (default OFF)
- Exact selected Hold-to-Talk Pose
- Per-start explicit microphone consent (separate from camera consent)

Capri Settings > Gesture Mapping is only for mouse, scroll,
click, drag and desktop navigation. The obsolete `Tahan mic Capri`
action is removed from the dropdown. Mapping actions cannot authorize
a microphone or override the selected mic pose.

## Legacy migration / safety

Old `capri-gesture-mapping-v1.json` files containing
`capri_mic_hold` are safely upgraded IN MEMORY:
the obsolete row becomes `ActionId=none, Enabled=false`,
with safe Trigger/Hold and cursor defaults. The owner's original
file is not overwritten or deleted until explicit Save Mapping.
No old mapping mic pose is transferred into Gesture Control and
no permission is granted. Other valid mapping rows are preserved.

Python G19.3 mapping parser always rejects ACTIVE mic action rows,
regardless of selected pose. It no longer accepts a mic authorization
parameter. Mic permission is exclusively sent from the managed
parent's separate per-session Gesture Control dialog through the
existing bounded lifecycle event.

For a live consented mic session, the trusted CapriGestureProcess
creates a SESSION-ONLY mapping snapshot in which the selected mic
pose has no mouse action, regardless of a stored mapping. This
prevents simultaneous click/scroll/cursor movement and does not
alter other pose mappings or the saved file. The camera child
continues to emit hold/release/cancel using only the selected,
allowlisted mic pose provided by Gesture Control for that session.

VoiceEngine still owns the single existing recorder. The original
Capri answer bubble shows `Sedang Mendengar...` while gesture
recording; NO timer in this bubble. The original three-button
toolbar is the only visible recording timer. Capri answers appear
in the existing response bubble.

## Windows offline QA

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3m-gesture-control-single-source
powershell -ExecutionPolicy Bypass -File .\scripts\g23_3m_windows_acceptance.ps1
git status --short --branch
```

Targets (NOT YET OWNER VERIFIED):
- G23.3i 10/10, G23.3j 7/7, G23.3k 15/15, G23.3l 12/12
- G23.3m 6/6
- G9 offline QA 1189/1189, camera OFF, OS input 0, cloud OFF
- Legacy mic bridge 9/9
- .NET build PASS (existing CS0649 may remain)
- Avatar smoke 900/900 PASS

## Physical Windows acceptance

Use the existing full Capri launcher:
```powershell
.\Start-Capri-Full.cmd
```

1. Open Settings > Gesture Mapping; confirm 'Tahan mic Capri' is NOT
   in the action list. Old saved mic mappings are displayed as disabled
   'Tidak ada aksi'. Save Mapping only if desired.
2. Open Settings > Gesture Control; enable Gesture Hold-to-Talk,
   choose Shaka (or another supported exact pose), Save preferences.
3. Stop any previous camera process before starting. Start Gesture.
   Grant the regular camera control consent AND separate mic consent.
   Check status ACTIVE and `Mic Hold=shaka (izin sesi ini)`.
4. Hold selected pose for at least 300ms. Existing VoiceEngine phase
   should switch to recording, 'Sedang Mendengar...' bubble appears,
   THREE-BUTTON toolbar timer runs, NO extra bubble clock.
5. Speak for over 0.5 seconds then release pose. Existing Whisper
   STT -> Capri -> Supertonic path should answer in Capri bubble.
6. Verify manual F9, ESC, F12, gesture STOP, preview minimized,
   no cursor input on mic pose, no double recording. Test rejected
   mic consent: must not start mic/camera automatically.
7. Do not share raw mic PCM, camera frames, personal conversations,
   local filesystem contents or secrets in logs. Sanitized state,
   pose names and failure labels are sufficient.

A green offline QA cannot prove physical microphone behavior. If
the selected pose still fails to start recording, capture the sanitized
gesture Start status and whether VoiceEngine printed 'Merekam...' to
locate the next boundary, rather than declaring this milestone done.

## Owner Windows QA checkpoint / smoke compile hotfix

Owner uploaded `Pasted text(20261127-152328).txt` from the
G23.3m branch. Confirmed: 10/10 G23.3i, 7/7 G23.3j,
15/15 G23.3k, 12/12 G23.3l, 6/6 G23.3m,
9/9 legacy voice, full G9 offline **1189/1189 PASS**,
and .NET desktop build PASS (one legacy CS0649 warning).
Avatar smoke compilation stopped with CS0128 at Program.cs
line 5526: a new local `legacyMicRaw` duplicated an older
local from line 4383 in the same scope.

Hotfix `d46851f8` renames the *mapping test* local to
`legacyMicMappingRaw`, including its references. No runtime
gesture, mic, consent, or UI behavior changed. The latest
avatar smoke target **900/900 is still pending owner
Windows revalidation**; do not call the entire milestone PASS
until that test is rerun successfully.

Fast recheck:
```powershell
git fetch origin
git pull --ff-only
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```
