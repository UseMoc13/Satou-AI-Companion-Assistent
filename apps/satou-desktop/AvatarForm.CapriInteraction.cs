using System;
namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    private readonly CapriInteractionRuntimeProbe aieProbe = new();
    private readonly CapriMoodEngine moodEngine = new();

    private bool MoodSessionActive => CapriMoodEngine.SessionActive(companionEnabled,
        packId=="capri-desktop",characterName=="Capri",closing);

    private string MoodPreviewCommand(string command)
    {
        long now=Environment.TickCount64;
        bool active=MoodSessionActive;
        moodEngine.ReconcileSession(active,now);
        if(command=="mood-tuning") return moodEngine.Tuning.Format();
        if(command=="mood-health") return moodEngine.HealthSnapshot(active);
        if(!active) return "OFF · Capri tidak aktif.";
        if(command.StartsWith("mood-tuning-save:",StringComparison.Ordinal))
        {
            if(pendingCharacterSwitch!=null) return "BUSY";
            if(!CapriMoodTuning.TryParse(command["mood-tuning-save:".Length..],out var tuning)) return "INVALID";
            return moodEngine.SaveConfiguration(FindProjectRoot(),tuning,now);
        }
        // Read/disable remains available during a pending switch. A rejected
        // switch must not discard an otherwise active Capri session.
        if(pendingCharacterSwitch!=null && command is not ("mood-status" or "mood-disable"))
            return "Tunggu pergantian karakter selesai.\r\n"+moodEngine.Snapshot();
        switch(command)
        {
            case "mood-enable": moodEngine.SetEnabled(true,now); break;
            case "mood-disable": moodEngine.SetEnabled(false,now); break;
            case "mood-reset": moodEngine.Reset(now); break;
            case "mood-status": break;
            default:
                CapriMood mood=command switch
                {
                    "mood-happy"=>CapriMood.Happy,
                    "mood-playful"=>CapriMood.Playful,
                    "mood-curious"=>CapriMood.Curious,
                    "mood-focused"=>CapriMood.Focused,
                    "mood-sleepy"=>CapriMood.Sleepy,
                    _=>CapriMood.Calm
                };
                if(!moodEngine.Preview(mood,now)) return "Uji ditolak · OFF atau cooldown aktif.\r\n"+moodEngine.Snapshot();
                break;
        }
        moodEngine.Tick(now);
        return moodEngine.Snapshot();
    }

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
        if(command.StartsWith("sfx-",StringComparison.Ordinal)) return SfxCommand(command);
        if(command.StartsWith("living-",StringComparison.Ordinal)) return LivingCommand(command);
        if(command.StartsWith("ace-",StringComparison.Ordinal)) return AceSettingsCommand(command);
        if(command.StartsWith("mood-",StringComparison.Ordinal)) return MoodPreviewCommand(command);
        if(command.StartsWith("mischief-",StringComparison.Ordinal)) return MischiefCommand(command);
        switch (command)
        {
            case "face-live-status": return LiveFaceStatus();
            case "face-live-stop": return RequestBodyMode();
            case "face-possession-select": return BeginPossessionSelection();
            case "face-possession-release": return ReleasePossession();
            case "face-possession-diagnostics": return PossessionDiagnostics();
            case "headpat-status": return headPatEnabled ? "ON" : "OFF";
            case "headpat-tuning": return CapriHeadPatPreferences.FormatTuning(headPatTuning);
            case "headpat-tolerance": return CapriHeadPatPreferences.FormatTolerance(headPatToleranceSettings);
            case "headpat-voice": return headPatVoiceMode;
            case "headpat-tolerance-reset": ResetHeadPatTolerance(); return "RESET";
            case "headpat-gif-status": return !headPatTuning.HandGif ? "OFF" :
                headPatHand == null ? "GIF tidak tersedia; animasi tubuh tetap aktif." :
                $"GIF siap ({headPatHand.Count} frame).";
            case "headpat-gif-reload":
                ReloadHeadPatHand();
                return AieProbeCommand("headpat-gif-status");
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
            default:
                if (command.StartsWith("face-live-show:", StringComparison.Ordinal))
                    return ShowLiveFace(command["face-live-show:".Length..]);
                if (command.StartsWith("headpat-voice:", StringComparison.Ordinal))
                {
                    string next = command["headpat-voice:".Length..];
                    if (!CapriHeadPatPreferences.SaveVoiceMode(FindProjectRoot(), next)) return "SAVE_FAILED";
                    headPatVoiceMode = next;
                    ClearPatHint();
                    return "SAVED";
                }
                if (command.StartsWith("headpat-tolerance:", StringComparison.Ordinal))
                {
                    string payload = command["headpat-tolerance:".Length..];
                    var next = CapriHeadPatPreferences.ParseTolerance(payload);
                    if (CapriHeadPatPreferences.FormatTolerance(next) != payload ||
                        !CapriHeadPatPreferences.SaveTolerance(FindProjectRoot(), next)) return "SAVE_FAILED";
                    headPatToleranceSettings = next;
                    ResetHeadPatTolerance();
                    return "SAVED";
                }
                if (command.StartsWith("headpat-tuning:", StringComparison.Ordinal))
                {
                    string payload = command["headpat-tuning:".Length..];
                    var next = CapriHeadPatPreferences.ParseTuning(payload);
                    if (CapriHeadPatPreferences.FormatTuning(next) != payload ||
                        !CapriHeadPatPreferences.SaveTuning(FindProjectRoot(), next))
                        return "SAVE_FAILED";
                    CancelHeadPat();
                    bool changedGif = headPatTuning.HandGif != next.HandGif;
                    headPatTuning = next;
                    if (changedGif) ReloadHeadPatHand();
                    return "SAVED";
                }
                return "Perintah diagnostik tidak dikenal.";
        }
        return AieProbeStatus();
    }

    private void TickAieProbe(long now)
    {
        if (aieProbe.Active) aieProbe.Tick(now, AieLocalContext());
        TickMood(now);
        TickMischief(now);
    }

    private void NoteLocalMood(CapriMoodEvent kind,long now)
    {
        // Only existing local admitted interactions/validated voice phase edges.
        // This never participates in permission, consent, or execution policy.
        if(moodEngine.Enabled && MoodSessionActive && pendingCharacterSwitch==null)
            moodEngine.ApplyLocal(kind,now);
    }

    private void TickMood(long now)
    {
        if(moodEngine.Enabled) moodEngine.ReconcileSession(MoodSessionActive,now);
    }

    private readonly CapriHeadPatPulse headPatPulse = new();
    private bool headPatEnabled;
    private CapriHeadPatTuning headPatTuning = CapriHeadPatTuning.Default;
    private CapriHeadPatHandFrames? headPatHand;
    private readonly CapriHeadRub headRub = new();
    private bool rubPulse;
    private readonly CapriHeadPatTolerance headPatTolerance = new();
    private CapriHeadPatToleranceSettings headPatToleranceSettings = CapriHeadPatToleranceSettings.Default;
    private CapriHeadPatReaction pendingPatReaction;
    private long pendingPatAt = -1;
    private long patHintUntil = -1;
    private bool patEscape;
    private bool patEscapeRepeat;
    private long patEscapePressAt = -1;
    private CapriAnswerBox? patBubble;
    private string? patVoiceId;
    private bool patVoiceOwned;
    private bool patVoiceEnding;
    private long patOwnPressAt = -1;
    private bool PatOwnVoice => CapriHeadPatEscapePolicy.VoiceOwned(patVoiceOwned, voicePhase);
    private string headPatVoiceMode = "off";
    private int lastPatLine = -1;
    private string lastPatKind = "";
    private void SendPatReactionVoice(string kind, int index, string phrase)
    {
        if (managedPack != "capri-desktop" || !voiceReady || !CanPresentPatReaction() ||
            !CapriHeadPatVoicePolicy.Allowed(headPatVoiceMode, kind, index)) return;
        // Fixed enum only; no chat text, prompt, tool or arbitrary speech.
        string id = "pat-" + Guid.NewGuid().ToString("N");
        if (WriteGuiPacket(System.Text.Json.JsonSerializer.Serialize(new {
            version = 1, type = "avatar.headpat.voice",
            request_id = id,
            payload = new { cue = kind + "-" + index }
        }), 512))
        {
            patVoiceId = id;
            NoteLivePatCaptionRequest(id,phrase,Environment.TickCount64);
        }
    }
    private void ClearPatHint()
    {
        patHintUntil = -1;
        patVoiceId = null;
        patVoiceOwned = patVoiceEnding = false;
        patOwnPressAt = -1;
        patBubble?.Hide();
    }

    private void ApplyPatVoiceState(string id, string state)
    {
        long now = Environment.TickCount64;
        NoteLivePatCaptionAck(id,state,now);
        if (id != patVoiceId || patHintUntil < 0) return;
        if (state is "started" or "speaking")
        {
            if (!CanPresentPatReaction(allowOwnVoice: true, acceptingVoice: true, allowBriefPress: true))
            { ClearPatHint(); return; }
            patVoiceOwned = true;
            patVoiceEnding = false;
            patHintUntil = now + 12000;
        }
        else
        {
            patVoiceId = null;
            if (state == "cancelled")
            {
                // Audio cancellation must not remove an already displayed cooldown notice.
                patVoiceOwned=patVoiceEnding=false;
                patHintUntil=Math.Max(patHintUntil,now+1000);
            }
            else
            {
                // The done ACK precedes the authoritative idle phase.
                // Do not accidentally cancel a repeat escape between packets.
                patVoiceEnding = patVoiceOwned;
                patHintUntil = now + 1000;
            }
        }
    }

    private void ClearPatReaction()
    {
        pendingPatReaction = CapriHeadPatReaction.None;
        pendingPatAt = -1;
        patEscapePressAt = -1;
        ClearPatHint();
        if (patEscape) { patEscape = patEscapeRepeat = false; CancelSceneTeleport(); }
    }

    private void ResetHeadPatTolerance()
    {
        ClearPatReaction();
        headPatTolerance.Reset();
        CancelHeadPat();
    }

    private bool TryStartHeadPat(long now,bool rub=false)
    {
        if (headPatTolerance.Blocked(now, headPatToleranceSettings)) return false;
        if (!headPatPulse.TryStart(now, HeadPatContext(now), headPatTuning)) return false;
        var reaction = headPatTolerance.Admit(now, headPatToleranceSettings);
        if (reaction == CapriHeadPatReaction.None)
        {
            NoteLiveHappyPat(now);
            NoteLocalMood(rub ? CapriMoodEvent.AcceptedRub : CapriMoodEvent.AcceptedPat,now);
            // One optional cue per admitted pat, not per rub sample.
            if(!rub && !PlayCapriSfx("headpat-accept").StartsWith("Requested · ",StringComparison.Ordinal))
                PlayCapriSfx("headpat-start");
        }
        else liveHappyPatUntil = -1;
        if (reaction != CapriHeadPatReaction.None)
        {
            pendingPatReaction = reaction;
            pendingPatAt = now;
            if (reaction == CapriHeadPatReaction.Reject) CancelHeadPat();
        }
        return reaction != CapriHeadPatReaction.Reject;
    }

    private bool PatBriefPress(long now) =>
        CapriHeadPatEscapePolicy.BriefReactionPress(patOwnPressAt, now, dragging, dragMoved) ||
        CapriHeadPatEscapePolicy.BriefReactionPress(patEscapePressAt, now, dragging, dragMoved);

    private bool CanPresentPatReaction(bool allowOwnVoice = false, bool acceptingVoice = false,
        bool allowBriefPress = false)
    {
        var c = AieLocalContext();
        return headPatEnabled && headPatToleranceSettings.Enabled && c.CapriActive &&
            (!c.Dragging || allowBriefPress && PatBriefPress(Environment.TickCount64)) &&
            (!c.VoiceBusy || allowOwnVoice && (PatOwnVoice || acceptingVoice &&
                (voicePhase is "processing" or "speaking"))) &&
            pendingMicRequestId == null && pendingStudioRequest == null &&
            pendingGroqRequestId == null && pendingPlannerRequestId == null &&
            !guiMicCaptureActive && !gestureMicListening &&
            !c.GestureActive && !c.DesktopTaskActive && !c.FocusMode &&
            settingsPanel?.Visible != true && chatPanel?.Visible != true &&
            capriAnswerBox?.Visible != true && capriComposer?.Visible != true &&
            capriVoiceConfirmation?.Visible != true && capriGuidedChoices?.Visible != true &&
            !rightPending && radialMenu?.Visible != true && cascadeMenu?.Visible != true &&
            categoryMenu?.Visible != true && emoteMenu?.Visible != true &&
            WindowState != System.Windows.Forms.FormWindowState.Minimized;
    }

    private void TickPatReaction(long now)
    {
        headPatTolerance.Blocked(now, headPatToleranceSettings);
        if (patVoiceEnding && voicePhase == "idle") patVoiceOwned = patVoiceEnding = false;
        if (!CanPresentPatReaction(allowOwnVoice: true, allowBriefPress: true))
        {
            ClearPatReaction();
            return;
        }
        if (patHintUntil >= 0 && now >= patHintUntil) ClearPatHint();
        if (patEscape)
        {
            if (sceneTeleportStartedAt < 0)
            {
                bool repeat = patEscapeRepeat;
                patEscape = patEscapeRepeat = false;
                if (!repeat) ShowPatHint("reject", now);
            }
        }
        if (patHintUntil >= 0 && patBubble is { IsDisposed: false } bubble)
        {
            if (CanShowPassiveCapriAnswer() || patEscape || PatBriefPress(now))
            {
                if (bubble.Visible) bubble.Follow(HoverVisualBounds(),
                    System.Windows.Forms.Screen.FromControl(this).WorkingArea, ActiveCapriOverlayReservation());
                else bubble.ShowAnswerNear(HoverVisualBounds(),
                    System.Windows.Forms.Screen.FromControl(this).WorkingArea, this, ActiveCapriOverlayReservation());
            }
            else bubble.Hide();
        }
        if (patEscape || dragging || pendingPatReaction == CapriHeadPatReaction.None) return;
        if (now < pendingPatAt || now - pendingPatAt > 1500)
        { pendingPatReaction = CapriHeadPatReaction.None; pendingPatAt = -1; return; }
        if (Capture || AieLocalContext().Transitioning) return;
        var reaction = pendingPatReaction;
        pendingPatReaction = CapriHeadPatReaction.None;
        pendingPatAt = -1;
        if (reaction == CapriHeadPatReaction.Reject && TryPatEscape(repeat: false)) return;
        ShowPatHint(reaction == CapriHeadPatReaction.Warning ? "warning" : "reject", now);
    }

    private bool TryPatEscape(bool repeat)
    {
        if (!headPatToleranceSettings.Teleport || stayTeleport || patEscape ||
            !CanPresentPatReaction(allowOwnVoice: repeat) || Capture ||
            AieLocalContext().Transitioning) return false;
        var screen = System.Windows.Forms.Screen.FromControl(this);
        System.Drawing.Point target = Location;
        IntPtr window = IntPtr.Zero;
        bool seated = false;
        // Prefer a real perch half the time, including while speaking. Reuse
        // the existing window/taskbar consent settings and geometry.
        if (desktopAnimations?.HasClip("perch") == true && sceneRandom.Next(2) == 0)
        {
            for (int i = 0; i < 3; i++)
            {
                if (TryRandomRestTarget(screen, "perch", out window, out target) &&
                    CompanionWindowSurfaces.EscapePerchAllowed(window, screen,
                        Math.Max(48, PoseHeight("perch") / 3)) &&
                    CapriHeadPatEscapePolicy.FarEnough(Location, target, Size))
                { seated = true; break; }
            }
        }
        if (!seated)
        {
            window = IntPtr.Zero;
            if (!CapriHeadPatEscapePolicy.TryRandomDestination(screen.WorkingArea,
                Size, Location, sceneRandom, out target)) return false;
        }
        if (!repeat) ClearPatHint();
        BeginRandomSceneTeleport(fixedDestination: target,
            fixedPose: seated ? "perch" : "floating",
            fixedWindow: window, fixedTaskbar: seated && window == IntPtr.Zero,
            headPatEscape: repeat);
        if (sceneTeleportStartedAt < 0) return false;
        patEscape = true;
        patEscapeRepeat = repeat;
        if (liveFace != null)
            livePatEscapeUntil=Environment.TickCount64+Math.Clamp(sceneTeleportDurationMs,1,10000)+1000;
        return true;
    }

    private void ShowPatHint(string kind, long now)
    {
        string[] lines = kind == "warning"
            ? new[] { "Hei! Pelan-pelan, dong.", "Sudah hampir cukup.", "Hah, belum bosan juga?" }
            : new[] { "Tidak, nanti lagi!", "Sudah cukup!", "Hei, berhenti dulu!", "Aku istirahat dulu." };
        for(int i=0;i<lines.Length;i++)
            lines[i]=CapriDialogueBank.Phrase("headpat."+kind+"-"+i,lines[i]);
        int index = sceneRandom.Next(lines.Length);
        if (kind == lastPatKind && index == lastPatLine) index = (index + 1) % lines.Length;
        lastPatLine = index;
        lastPatKind = kind;
        ClearPatHint();
        // Same visual class as the ordinary bubble, separate instance and
        // lifecycle. No ChatPanel answer/history/voice-review mutation.
        if (chatPanel == null || !CanShowPassiveCapriAnswer()) return;
        if (patBubble == null || patBubble.IsDisposed)
            patBubble = new CapriAnswerBox(dockPrefs.Theme, 0, () => {}, chatPanel.Preferences);
        capriAnswerBox?.Hide(); // Head Pat owns the passive bubble until its deadline.
        patBubble.ApplyAppearance(chatPanel.Preferences);
        patBubble.ApplyAnswer(lines[index], false, false, 0);
        patBubble.ShowAnswerNear(HoverVisualBounds(),
            System.Windows.Forms.Screen.FromControl(this).WorkingArea, this, ActiveCapriOverlayReservation());
        patHintUntil = now + 3000;
        if(kind=="reject")PlayCapriSfx("headpat-reject");
        SendPatReactionVoice(kind, index, lines[index]);
    }

    private bool RubModifier => System.Windows.Forms.Control.ModifierKeys == System.Windows.Forms.Keys.Shift &&
        System.Windows.Forms.Control.MouseButtons == System.Windows.Forms.MouseButtons.None;

    private void TrackHeadRub(System.Drawing.Point screen, long now)
    {
        bool allowed = headPatTuning.Rub && RubModifier && !dragging && !rightPending &&
            CapriHeadPatPolicy.Eligible(HeadPatContext(now)) && HeadPatHit(screen, now);
        if (!allowed) { StopHeadRub(); return; }
        if (headRub.Move(now, screen, true) && TryStartHeadPat(now,rub:true))
        {
            rubPulse = true;
            UpdateAnimationCadence();
            Invalidate();
        }
    }

    private void StopHeadRub()
    {
        headRub.Reset();
        if (!rubPulse) return;
        rubPulse = false;
        CancelHeadPat();
    }

    private void ReloadHeadPatHand()
    {
        CancelHeadPat();
        headPatHand?.Dispose();
        headPatHand = headPatTuning.HandGif
            ? CapriHeadPatHandFrames.TryLoad(FindProjectRoot()) : null;
    }

    // Draw within the existing avatar canvas. No extra HWND, timer or hit region.
    private void DrawHeadPatHand(System.Drawing.Graphics g, long now)
    {
        if (headPatHand == null || headPatHand.Count == 0) return;
        var context = HeadPatContext(now);
        int index = headPatPulse.HandFrame(now, context, headPatHand.Count);
        if (index < 0) return;
        var visual = HoverVisualBounds();
        if (visual == Bounds || visual.IsEmpty) return;
        if (CapriIdleMotionPolicy.ShouldBobAndSway(
                CapriPhysicsActive, scenePose == "idle", dragging,
                walk.Active, capriGravity.Falling, transit.Active || dockExit.Active,
                sceneTeleportStartedAt >= 0, motionMode == "static"))
            visual.Offset((int)Math.Round(CapriGravityMotion.SwayX(now)),
                (int)Math.Round(CapriGravityMotion.BobY(now, capriGravity.Hovering(now))));
        visual = CapriHeadPatPolicy.SquashedBounds(visual, headPatPulse.ScaleY(now, context));
        var frame = headPatHand[index];
        visual.Offset(-Left, -Top);
        var target = CapriHeadPatPolicy.HandBounds(visual, Size, frame.Size, headPatTuning);
        if (target.IsEmpty) return;
        if (!headPatTuning.GifFlip) g.DrawImage(frame, target);
        else
        {
            var state = g.Save();
            try
            {
                g.TranslateTransform(target.Left + target.Right, 0);
                g.ScaleTransform(-1, 1);
                g.DrawImage(frame, target);
            }
            finally { g.Restore(state); }
        }
    }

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
            ResetHeadPatTolerance();
        }
        if (!CapriHeadPatPreferences.Save(FindProjectRoot(), enabled)) return "SAVE_FAILED";
        headPatEnabled = enabled;
        return enabled ? "ON" : "OFF";
    }

    private void CancelHeadPat()
    {
        headPatPressAt = -1;
        headRub.Reset();
        rubPulse = false;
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
        if (TryStartHeadPat(now))
        {
            UpdateAnimationCadence();
            Invalidate();
        }
        return true;
    }

    private void TickHeadPat(long now)
    {
        TickPatReaction(now);
        if (!headPatTuning.Rub || !RubModifier || !CapriHeadPatPolicy.Eligible(HeadPatContext(now)))
            StopHeadRub();
        if (rubPulse && !HeadPatHit(System.Windows.Forms.Control.MousePosition, now)) StopHeadRub();
        if (headPatPressAt >= 0 &&
            !CapriHeadPatPolicy.PendingTap(headPatPressAt, now, dragMoved))
            CancelHeadPat();
        if (headPatPulse.Active && !headPatPulse.Tick(now, HeadPatContext(now)))
        {
            rubPulse = false;
            UpdateAnimationCadence();
        }
    }
}
