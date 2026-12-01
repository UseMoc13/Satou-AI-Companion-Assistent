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

    private CapriInteractionContext HeadPatContext(long now) => AieLocalContext() with {
        Enabled = headPatEnabled,
        // This exception is for a presentation already running, not drag ownership.
        // The actual drag/capture state stays unchanged.
        Dragging = dragging && !(headPatPulse.Active &&
            CapriHeadPatPolicy.PendingTap(headPatPressAt, now, dragMoved)),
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

    private bool HeadPatHit(System.Drawing.Point screen, long now)
    {
        var visual = HoverVisualBounds();
        if (visual == Bounds || visual.IsEmpty) return false;
        // Hit-test the displayed standing body, not its unswayed window anchor.
        if (CapriIdleMotionPolicy.ShouldBobAndSway(
                CapriPhysicsActive, scenePose == "idle", dragging,
                walk.Active, capriGravity.Falling,
                transit.Active || dockExit.Active, sceneTeleportStartedAt >= 0,
                motionMode == "static"))
            visual.Offset((int)Math.Round(CapriGravityMotion.SwayX(now)),
                (int)Math.Round(CapriGravityMotion.BobY(now, capriGravity.Hovering(now))));
        var compressed = CapriHeadPatPolicy.SquashedBounds(visual,
            headPatPulse.ScaleY(now, HeadPatContext(now)));
        return CapriHeadPatPolicy.InHead(compressed, screen);
    }

    private void BeginHeadPatPress(System.Drawing.Point screen, long now)
    {
        headPatPressAt = -1;
        if (CapriHeadPatPolicy.Eligible(HeadPatContext(now)) && HeadPatHit(screen, now))
            headPatPressAt = now;
        else CancelHeadPat();
    }

    private bool FinishHeadPatPress(System.Drawing.Point screen, long now)
    {
        long start = headPatPressAt;
        headPatPressAt = -1;
        // The down-hit was checked against the painted sprite. Do not re-hit
        // against a different bob/frame after the legacy press suspended gravity.
        if (!CapriHeadPatPolicy.ShortPress(start, now, dragMoved) || dragWasFalling ||
            !CapriHeadPatPolicy.WithinTapSlop(mouseStart, screen) ||
            !CapriHeadPatPolicy.Eligible(HeadPatContext(now))) return false;
        // A legitimate rapid repeat within cooldown is consumed, not routed
        // into the generic click lift and not allowed to cancel the prior pulse.
        if (headPatPulse.TryStart(now, HeadPatContext(now)))
        {
            UpdateAnimationCadence();
            Invalidate();
        }
        return true;
    }

    private void TickHeadPat(long now)
    {
        if (headPatPressAt >= 0 &&
            !CapriHeadPatPolicy.PendingTap(headPatPressAt, now, dragMoved))
            CancelHeadPat();
        if (headPatPulse.Active && !headPatPulse.Tick(now, HeadPatContext(now)))
            UpdateAnimationCadence();
    }
}
