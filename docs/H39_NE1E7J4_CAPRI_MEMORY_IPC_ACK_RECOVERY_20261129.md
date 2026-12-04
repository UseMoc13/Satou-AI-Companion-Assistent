# H39-NE1E.7J.4 — Capri Memory Native IPC Acknowledgement Recovery

Date: 2026-11-29
Branch: `feature/h39-ne1e7-roadmap-closure-qa`
Status: CODE CHANGES + OFFLINE TESTS COMMITTED; OWNER WINDOWS UI RETEST PENDING.

## User-reported symptom

The owner successfully switched to the closure branch and reported:
- `python -m scripts.run_h39_memory_roadmap_qa --mode quick`: **444/444 PASS**, `cloud_calls=0`.
- `dotnet build apps/satou-desktop/Satou.Desktop.csproj`: PASS with one pre-existing unrelated CS0649 warning about `SettingsForm.receiveFacts`.
- `python main.py --voice --avatar --character capri` started a managed Capri session, Whisper/Supertonic initialized, and UI Settings opened.
- On Capri Settings → Capri Memory, after clicking **Tinjau & simpan lokal** for harmless `Rainfall`, UI stayed on `Memeriksa izin melalui proses Python lokal...` and buttons remained disabled. **No native review dialog appeared.**
- The terminal ended after the owner's startup cancellation. There was **no observed Python exception** identifying the missing ACK; do not infer an actual completed save or cloud share.
- Global Groq memory context remains **OFF** by default; do not enable cloud permission for this diagnostic.

## Launcher comparison

`Start-Capri-Full.cmd` ultimately executes the SAME Python runtime:

```powershell
python main.py --voice --avatar --character capri
```

It additionally checks PATH availability of Python and .NET, builds `Satou.Desktop.csproj`, then launches from the repo root. It doesn't automatically enable camera, gesture control or cloud memory permission. The owner can keep using `.\Start-Capri-Full.cmd`.

## Code-path audit

The path is:

`SettingsForm.CapriMemory.cs` →
`AvatarForm.RequestProfile("caprimem")` →
`AvatarForm.WriteGuiPacket(type="caprimem.request")` →
`VisualVoiceFeed._read_gui_loop / validate_capri_memory_request` →
`VoiceEngine._handle_capri_manual_memory` →
`CapriMemoryConsent.handle` →
`VisualVoiceFeed.publish_capri_memory_result` →
`AvatarForm.ReadVoicePhaseLoopAsync` →
`SettingsForm.ApplyCapriMemoryResult` →
native confirmation popup.

The visible pending state proves that the UI accepted a request identifier and disabled controls. It does **not** identify whether the outgoing packet was dropped, the backend rejected it, the ACK could not be queued, or the GUI failed to process the ACK.

The original code had **no bounded timeout/recovery for Capri memory replies**; a lost acknowledgement could leave the Settings controls disabled indefinitely.

## Targeted safety improvement

1. Python owner handler emits **redacted** stage-only diagnostics:
   - `[H39-CAPRI-MEM] action=prepare_add stage=review result=accepted ack=queued`
   - `... ack=unavailable` or `result=ack_failed`
   - `[H39-CAPRI-MEM] request_rejected=invalid_schema_or_character`.
   No fact subject, token/challenge, personal text, API key, request JSON or database contents are printed.
2. The managed WinForms Capri page now has a **12-second ACK timeout** via the existing Capri timer. If still pending, it releases controls, displays a clear failure message, and asks the user to **reload authoritative local list before retrying**. It does not automatically resend a `confirm` command or grant consent.
3. New `tests/test_h39ne1e7k_managed_capri_memory_ipc.py` verifies the Python owner can issue review, confirm, list and cancellation ACKs, reject busy or non-Capri contexts, avoid leaking fact text in diagnostic output, and handle an unavailable output queue.
4. The test also feeds the **actual managed JSON packet** through the real `VisualVoiceFeed._read_gui_loop` validator/dispatch path, into the VoiceEngine owner and back into the outbound ACK queue. This closes a gap in earlier pure ledger tests.
5. This is not a proof of native WinForms click behavior or a confirmed root cause for the user's specific laptop. The new diagnostics determine which part of the path is failing on the next single Windows run. All model/cloud permissions remain unchanged.

## Single owner Windows retest

After GitHub focused CI + .NET build pass, owner runs:

```powershell
git fetch origin
git pull --ff-only
.\Start-Capri-Full.cmd
```

Then open **Settings → Capri Memory** with Groq memory context **OFF**, enter only harmless synthetic `Rainfall` as `project`, click **Tinjau & simpan lokal**.

Expected successful path: the **native confirmation dialog appears** and a terminal line shows `action=prepare_add stage=review result=accepted ack=queued`.

If dialog does not appear:
- `ack=queued` proves the Python owner queued an ACK, so inspect WinForms response handling.
- `ack=unavailable` / `ack_failed` points to managed GUI pipe delivery.
- `request_rejected=invalid_schema_or_character` points to validation/character binding.
- **No `H39-CAPRI-MEM` line** after the click points to a request that did not reach the owner; verify the GUI reader/callback and stdout pipe.
- In all cases the 12-second watchdog must release controls and display an explicit error instead of hanging forever.

Do not paste an API key, private fact, or production database content into a diagnostic message. An error/timeout after a confirmation action leaves the outcome uncertain: **reload the list before attempting another action**, never retry a nonce blindly.

Owner's prior runtime `[Satou] Startup dibatalkan. Menutup voice mode...` records session cancellation only, not proof that Startup-Capri-Full.cmd and direct Python differ.

## Follow-up: owner recording confirms repeated UI-initiated cancellations (2026-11-29)

The owner pulled a5619651 and started through Start-Capri-Full.cmd. The provided
42.77-second window capture and PowerShell output repeatedly show:

    action=list stage=list result=accepted ack=queued
    action=prepare_add stage=review result=accepted ack=queued
    action=cancel stage=cancelled result=accepted ack=queued

The backend accepted the review, queued the response, and later received a
separate cancellation from the UI. This is not the previously suspected
missing ACK. There is no confirmation, database write, or memory-sharing
evidence. The Settings page remains open in the recording and the native
challenge popup does not appear to the owner.

### Native dialog correction

- Use selected Settings page visibility (!page.Visible) instead of the
  nested scroll-panel visibility (!panel.Visible) as the cancellation gate.
- Make the explicit native approval popup TopMost while active, bring it
  to the front on Shown, and focus challenge text entry, not Cancel.
- Fail closed: confirmation only when dialog actually Shown, result OK, and
  the user typed the exact challenge. Automatic review approval is forbidden.
- Record redacted constant event markers caprimem_review_hidden,
  caprimem_review_modal_open, caprimem_review_modal_shown,
  caprimem_review_modal_confirmed, caprimem_review_modal_cancelled.
- Add tests/test_h39ne1e7k_native_modal_source_regression.py to enforce
  these source-level expectations; not a substitute for native UI QA.

The recording alone cannot establish whether the earlier cancellation
came from the scroll-visibility gate or the dialog visibility/focus.
Both potential UI causes are addressed, with markers for diagnosis.

### Owner final UI retest

Close Capri, git pull --ff-only, then run .\Start-Capri-Full.cmd.
Open Settings -> Capri Memory and keep global Groq memory context OFF.
Review only a harmless synthetic project named Rainfall.
Expected: foreground native challenge popup titled Capri - Konfirmasi
Memori Lokal. A successful popup does not constitute storage consent until
the user manually enters the matching challenge and clicks Konfirmasi.
If the popup remains missing, inspect redacted desktop lifecycle markers
and H39-CAPRI-MEM console lines without sharing challenge text or API keys.

Current status: code and tests committed; native Windows click retest pending.

## Owner UI acceptance and simpler confirmation UX (2026-11-29)

- Owner Windows screenshot confirms the native Capri Memory review popup
  is now visible with the exact synthetic project subject Rainfall.
- On owner request, the confirmation interaction was simplified to
  **Konfirmasi / Batal** only: no random code to copy or type.
- The direct button is a deliberate Windows-native click; the Python
  one-shot token/challenge, expiry, owner identity, revision and separate
  cloud-sharing approval contract remain unchanged and are sent internally
  only after the user explicitly confirms the displayed preview.
- Popup defaults keyboard focus to Batal; no AcceptButton is registered.
  Closing, ESC, or Batal sends a cancel, not consent. The foreground modal
  must have actually been shown and the Konfirmasi Click handler triggered
  before internal server confirmation is sent.
- The same review applies to local save, per-fact Groq opt-in, revoke
  and deletion; cloud permission still requires a separate review and
  global Groq memory sharing defaults OFF.
- Source regression tests updated to assert click-only UX and preserve
  backend nonce. CI/unit tests do NOT replace owner final Windows UI retest.

Single UI check: `git pull --ff-only`, `Start-Capri-Full.cmd`, then
Settings > Capri Memory > project `Rainfall` > Tinjau & simpan lokal.
Ensure the popup offers only Konfirmasi and Batal and that clicking Batal
does not save. If intentionally confirming the synthetic entry, clicking
Konfirmasi should save it locally with cloud share OFF. Do not enter real
sensitive information in the unencrypted local store.
