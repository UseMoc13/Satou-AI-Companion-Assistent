using System;
namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    private readonly CapriInteractionRuntimeProbe aieProbe = new();

    // Local presentation snapshot. External fullscreen, user activity and CIAE
    // task ownership are not authoritative here. Only direct local Head Pat
    // and the diagnostic may use this; never authorize autonomous or OS actions.
    private CapriInteractionContext AieLocalContext() => new(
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
        aieProbe.Tick(Environment.TickCount64, AieLocalContext());
        if (!aieProbe.Enabled) return "OFF · diagnostik sesi.";
        return aieProbe.Active ? "Lease uji aktif · tanpa efek avatar." : "Tidak ada lease uji aktif.";
    }

    private string AieProbeCommand(string command)
    {
        switch (command)
        {
            case "headpat-status": return headPatEnabled ? "ON" : "OFF";
            case "headpat-on": return SetHeadPatEnabled(true);
            case "headpat-off": return SetHeadPatEnabled(false);
            case "enable": aieProbe.SetEnabled(true); break;
            case "disable": aieProbe.SetEnabled(false); break;
            case "cancel": aieProbe.Cancel(); break;
            case "start":
                if (!aieProbe.Start(Environment.TickCount64, AieLocalContext()))
                    return "Uji ditolak · kondisi sibuk, OFF, atau cooldown 10 detik.";
                return "Lease uji aktif (maks. 10 detik) · tanpa efek avatar.";
            case "status": break;
            default: return "Perintah diagnostik tidak dikenal.";
        }
        return AieProbeStatus();
    }

    private void TickAieProbe(long now)
    {
        if (aieProbe.Active) aieProbe.Tick(now, AieLocalContext());
    }

    private readonly CapriHeadPatPulse headPatPulse = new();
    private bool headPatEnabled;
    private long headPatPressAt = -1;

    private CapriInteractionContext HeadPatContext() => AieLocalContext() with {
        Enabled = headPatEnabled,
        CapriActive = companionEnabled && packId == "capri-desktop" &&
            characterName == "Capri" && Visible && !closing &&
            pendingCharacterSwitch == null && desktopAnimations != null &&
            behaviorPreferences.CapriDesktopPose == CapriPoseFamily.Modern &&
            (scenePose == "idle" || scenePose == "perch" && sceneSeated) &&
            !restOcclusionPaused && settingsPanel?.Visible != true &&
            WindowState != System.Windows.Forms.FormWindowState.Minimized
    };

    private string SetHeadPatEnabled(bool enabled)
    {
        // Disable immediately even if persistence fails; report failure.
        if (!enabled)
        {
            headPatEnabled = false;
            CancelHeadPat();
        }
        if (!CapriHeadPatPreferences.Save(FindProjectRoot(), enabled)) return "SAVE_FAILED";
        headPatEnabled = enabled;
        return enabled ? "ON" : "OFF";
    }

    private void CancelHeadPat()
    {
        headPatPressAt = -1;
        if (!headPatPulse.Active) return;
        headPatPulse.Cancel();
        UpdateAnimationCadence();
        Invalidate();
    }

    private bool HeadPatHit(System.Drawing.Point screen)
    {
        var visual = HoverVisualBounds();
        return visual != Bounds && CapriHeadPatPolicy.InHead(visual, screen);
    }

    private void BeginHeadPatPress(System.Drawing.Point screen, long now)
    {
        CancelHeadPat();
        if (CapriHeadPatPolicy.Eligible(HeadPatContext()) && HeadPatHit(screen))
            headPatPressAt = now;
    }

    private bool FinishHeadPatPress(System.Drawing.Point screen, long now)
    {
        long start = headPatPressAt;
        headPatPressAt = -1;
        if (!CapriHeadPatPolicy.ShortPress(start, now, dragMoved) || dragWasFalling ||
            !HeadPatHit(screen)) return false;
        if (!headPatPulse.TryStart(now, HeadPatContext())) return false;
        UpdateAnimationCadence();
        Invalidate();
        return true;
    }

    private void TickHeadPat(long now)
    {
        if (headPatPulse.Active && !headPatPulse.Tick(now, HeadPatContext()))
            UpdateAnimationCadence();
    }
}
