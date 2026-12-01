using System;
namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    private readonly CapriInteractionRuntimeProbe aieProbe = new();

    // Diagnostic snapshot ONLY. External fullscreen, user activity and CIAE
    // task ownership are not authoritative here. Never use this to authorize
    // any real presentation, autonomous event or OS action.
    private CapriInteractionContext AieProbeContext() => new(
        Enabled: true,
        CapriActive: companionEnabled && packId == "capri-desktop" &&
            characterName == "Capri" && Visible && !closing && pendingCharacterSwitch == null,
        Dragging: dragging,
        Falling: capriGravity.Falling,
        Transitioning: transit.Active || dockExit.Active || sceneTeleportStartedAt >= 0 || walk.Active,
        VoiceBusy: voicePhase != "idle" || pendingMicRequestId != null ||
            pendingStudioRequest != null || pendingGroqRequestId != null ||
            pendingPlannerRequestId != null || guiMicCaptureActive || gestureMicListening,
        GestureActive: gestureProcess.IsRunning,
        DesktopTaskActive: pcControl.HasSession || pcActionRequestId != null ||
            pcPendingAckId != null || pcActionConsentDialogOpen,
        FocusMode: motionMode == "static");

    private string AieProbeStatus()
    {
        aieProbe.Tick(Environment.TickCount64, AieProbeContext());
        if (!aieProbe.Enabled) return "OFF · diagnostik sesi.";
        return aieProbe.Active ? "Lease uji aktif · tanpa efek avatar." : "Tidak ada lease uji aktif.";
    }

    private string AieProbeCommand(string command)
    {
        switch (command)
        {
            case "enable": aieProbe.SetEnabled(true); break;
            case "disable": aieProbe.SetEnabled(false); break;
            case "cancel": aieProbe.Cancel(); break;
            case "start":
                if (!aieProbe.Start(Environment.TickCount64, AieProbeContext()))
                    return "Uji ditolak · kondisi sibuk, OFF, atau cooldown 10 detik.";
                return "Lease uji aktif (maks. 10 detik) · tanpa efek avatar.";
            case "status": break;
            default: return "Perintah diagnostik tidak dikenal.";
        }
        return AieProbeStatus();
    }

    private void TickAieProbe(long now)
    {
        if (aieProbe.Active) aieProbe.Tick(now, AieProbeContext());
    }
}
