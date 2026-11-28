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
