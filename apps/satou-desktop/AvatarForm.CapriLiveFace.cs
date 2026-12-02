using System;
using System.Drawing;
using System.Windows.Forms;

namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    private CapriLiveFaceOverlay? liveFace;
    private System.Windows.Forms.Timer? liveFaceTimer;
    private long liveFaceUntil;
    private CapriLiveEyeFrames? liveEyeFrames;
    private CapriLiveSubtitleOverlay? liveSubtitle;
    private CapriFaceCaptionOptions liveCaptionOptions;
    private readonly CapriFaceCaptionPolicy liveCaption = new();
    private string shownCaption = "";
    private string measuredCaption = "";
    private int measuredCaptionWidth, measuredCaptionHeight;
    private long liveHappyPatUntil = -1;
    private long livePatPressAt = -1, livePatEscapeUntil = -1;
    private readonly CapriPatCaptionLease livePatCaption = new();
    private string lastLiveFaceStop = "";
    private bool liveCaptionBlocked;

    private void NoteLivePatCaptionRequest(string id,string text,long now)
    {
        if(liveFace != null && liveCaptionOptions.Enabled) livePatCaption.Request(id,text,now);
    }

    private void NoteLivePatCaptionAck(string id,string state,long now)
    {
        if(liveFace == null || !livePatCaption.Ack(id,state,now)) return;
        if(state is "done" or "cancelled")
        {
            liveCaption.Clear();
            CloseLiveSubtitle();
        }
    }

    private void NoteLiveHappyPat(long now)
    {
        if (liveFace != null && liveCaptionOptions.AutoExpression)
            liveHappyPatUntil = now + CapriFaceExpressionPolicy.PatHappyHoldMs;
    }

    private void CloseLiveSubtitle()
    {
        liveSubtitle?.Dispose(); liveSubtitle = null; shownCaption = "";
    }

    private void NoteLiveCaption(string id, string text, bool direct = false)
    {
        if (liveFace == null || !liveCaptionOptions.Enabled ||
            voicePhase is not ("processing" or "speaking")) return;
        if (direct && livePatCaption.Owned(Environment.TickCount64)) return;
        if (direct) liveCaption.Direct(text); else liveCaption.Note(id,text);
    }

    private void ClearLiveCaption()
    {
        liveCaption.Clear();
        livePatCaption.Clear();
        liveCaptionBlocked=false;
        measuredCaption = ""; measuredCaptionWidth = measuredCaptionHeight = 0;
        CloseLiveSubtitle();
    }

    private void TickLiveSubtitle()
    {
        string captionText=livePatCaption.VisibleText(Environment.TickCount64,voicePhase);
        if (captionText.Length==0) captionText=liveCaption.Text;
        if (liveFace == null || voicePhase != "speaking" || !liveCaptionOptions.Enabled ||
            string.IsNullOrWhiteSpace(captionText))
        { liveCaptionBlocked=false; CloseLiveSubtitle(); return; }
        // Re-evaluate available space even if caption text is unchanged.
        var work = Screen.FromControl(this).WorkingArea;
        int availableWidth = Math.Min(liveCaptionOptions.Width,work.Width-16);
        if (availableWidth < 80) { CloseLiveSubtitle(); return; }
        if (measuredCaption != captionText || measuredCaptionWidth != availableWidth)
        {
            try
            {
                measuredCaptionHeight = CapriLiveSubtitleOverlay.MeasureHeight(captionText,liveCaptionOptions,availableWidth);
                measuredCaption = captionText; measuredCaptionWidth = availableWidth;
            }
            catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or
                System.Runtime.InteropServices.ExternalException or OutOfMemoryException)
            { CloseLiveSubtitle(); return; }
        }
        int height = measuredCaptionHeight;
        if (!CapriFaceCaptionPolicy.TryBounds(work,liveFace.Bounds,liveCaptionOptions,height,
            Bounds,dock is { Visible: true } ? dock.Bounds : Rectangle.Empty,out var target))
        {
            if(!liveCaptionBlocked) Program.LogDesktopLifecycle("aie-face-subtitle-no-space");
            liveCaptionBlocked=true; CloseLiveSubtitle(); return;
        }
        liveCaptionBlocked=false;
        if (liveSubtitle != null && liveSubtitle.Bounds == target &&
            shownCaption == captionText && liveSubtitle.TopMost == TopMost) return;
        CapriLiveSubtitleOverlay? candidate = null;
        try
        {
            if (liveSubtitle != null && liveSubtitle.Bounds == target && liveSubtitle.TopMost == TopMost)
            {
                if (!liveSubtitle.Present(captionText,liveCaptionOptions)) CloseLiveSubtitle();
                else shownCaption = captionText;
                return;
            }
            candidate = new CapriLiveSubtitleOverlay(target,TopMost);
            if (!candidate.Present(captionText,liveCaptionOptions)) { CloseLiveSubtitle(); return; }
            candidate.Show(this);
            CloseLiveSubtitle();
            liveSubtitle = candidate; candidate = null;
            shownCaption = captionText;
        }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or
            System.ComponentModel.Win32Exception or System.Runtime.InteropServices.ExternalException or OutOfMemoryException)
        { CloseLiveSubtitle(); }
        finally { candidate?.Dispose(); }
    }

    private CapriInteractionContext LiveFaceContext(bool running)
    {
        var context=AieLocalContext() with {Fullscreen=CompanionWindowSurfaces.ForegroundIsFullscreen()};
        if (!running) return context;
        long now=Environment.TickCount64;
        // Keep only the verified bounded head/recovery press and the
        // owned Head Pat scene teleport. Never exempt walk/dock transit.
        bool ownEscape=patEscape && sceneTeleportStartedAt>=0 &&
            !transit.Active && !dockExit.Active && !walk.Active;
        return CapriFaceExpressionPolicy.KeepOwnedPat(context,now,
            Math.Max(headPatPressAt,livePatPressAt),dragMoved,ownEscape);
    }

    private bool CanShowLiveFace() =>
        WindowState != FormWindowState.Minimized &&
        CapriFaceExpressionPolicy.CanShowLive(LiveFaceContext(false));

    private string RunningLiveFaceGuard() =>
        WindowState == FormWindowState.Minimized ? "minimized" :
        CapriFaceExpressionPolicy.LiveGuardReason(LiveFaceContext(true),voicePhase,
            pendingStudioRequest != null || pendingGroqRequestId != null ||
            pendingPlannerRequestId != null || gestureMicListening);

    private void StopLiveFace(string reason = "manual")
    {
        if(liveFace != null || liveFaceTimer != null)
        {
            lastLiveFaceStop=reason;
            Program.LogDesktopLifecycle("aie-face-stop-"+reason);
        }
        ClearLiveCaption();
        liveCaptionOptions = default;
        liveHappyPatUntil = livePatPressAt = livePatEscapeUntil = -1;
        var timer = liveFaceTimer; liveFaceTimer = null;
        if (timer != null) { timer.Stop(); timer.Dispose(); }
        var overlay = liveFace; liveFace = null;
        liveFaceUntil = 0;
        if (overlay != null) overlay.Dispose();
        liveEyeFrames?.Dispose();
        liveEyeFrames = null;
    }

    private string LiveFaceStatus()
    {
        if (liveFace == null || liveFace.IsDisposed) return "OFF · tidak ada wajah digital aktif." +
            (lastLiveFaceStop.Length==0 ? "" : " Alasan terakhir: "+lastLiveFaceStop);
        return "ON · sisa " + Math.Max(0, (liveFaceUntil - Environment.TickCount64 + 999) / 1000) +
            " detik · klik menembus overlay.";
    }

    private string ShowLiveFace(string payload)
    {
        if (!CapriFaceExpressionPolicy.TryParsePresentation(payload,out var speechPayload,out var gazeMode,out var captionOptions) ||
            !CapriFaceExpressionPolicy.TryParseLiveSpeech(speechPayload, out int eye, out int mouth,
            out int offset, out bool flip, out bool panel, out int width, out int corner,
            out bool gaze, out bool blink, out string mouthMode))
            return "Pengaturan wajah tidak valid.";
        if (!CanShowLiveFace()) return "Capri sibuk atau mode fullscreen/fokus. Coba saat idle.";
        var work = Screen.FromControl(this).WorkingArea;
        var dockBounds = dock is { Visible: true } ? dock.Bounds : Rectangle.Empty;
        if (!CapriFaceExpressionPolicy.TryLiveBounds(work, width, corner,
            Bounds, dockBounds, out var bounds)) return "Tidak ada ruang aman; kecilkan ukuran.";
        CapriLiveEyeFrames? frames = CapriLiveEyeFrames.TryCreate(FindProjectRoot(),
            eye, mouth, offset, flip, panel, gaze, blink, mouthMode, bounds.Size, captionOptions.AutoExpression);
        if (frames == null) return "Aset wajah/animasi tidak tersedia atau tidak valid.";
        {
            var frame = frames.Get(eye);
            var mouthFrame = frames.GetMouth(mouth);
            if (frame == null || mouthFrame == null)
            { frames.Dispose(); return "Frame awal tidak tersedia."; }
            CapriLiveFaceOverlay? next = null;
            try
            {
                next = new CapriLiveFaceOverlay(bounds, TopMost);
                // Initialize alpha surface before showing. Skip rather than
                // flash a blank/opaque surface if native rendering fails.
                if (!next.Present(frame, mouthFrame)) return "Renderer desktop tidak tersedia.";
                next.Show(this);
                StopLiveFace("updated");
                lastLiveFaceStop="";
                liveFace = next;
                next = null;
                liveEyeFrames = frames;
                frames = null;
                liveCaptionOptions = captionOptions;
                long started = Environment.TickCount64;
                liveFaceUntil = started + CapriFaceExpressionPolicy.LiveDurationMs;
                bool tracking = gaze && CapriFaceExpressionPolicy.CanTrack(eye);
                bool blinking = blink && CapriFaceExpressionPolicy.CanBlink(eye);
                long nextBlink = started + sceneRandom.Next(CapriFaceExpressionPolicy.MinBlinkIntervalMs,
                    CapriFaceExpressionPolicy.MaxBlinkIntervalMs + 1);
                long blinkUntil = -1, nextGuard = started;
                long gazeStart = started + sceneRandom.Next(CapriFaceExpressionPolicy.GazeWaitMinMs,
                    CapriFaceExpressionPolicy.GazeWaitMaxMs + 1);
                long gazeEnd = gazeStart + sceneRandom.Next(CapriFaceExpressionPolicy.GazeHoldMinMs,
                    CapriFaceExpressionPolicy.GazeHoldMaxMs + 1);
                int currentEye = eye, currentMouth = mouth;
                string observedPhase = voicePhase;
                long phaseSince = started;
                liveFaceTimer = new System.Windows.Forms.Timer {
                    Interval = tracking || blinking || mouthMode != "off" || captionOptions.AutoExpression ? 50 : 250
                };
                liveFaceTimer.Tick += (_, _) => {
                    try
                    {
                    long now = Environment.TickCount64;
                    if (liveFace == null || liveFace.IsDisposed)
                    { StopLiveFace("surface-lost"); return; }
                    if (now >= liveFaceUntil) { StopLiveFace("timeout"); return; }
                    if (now >= nextGuard)
                    {
                        nextGuard = now + 250;
                        string guard=RunningLiveFaceGuard();
                        if (guard.Length!=0) { StopLiveFace(guard); return; }
                        var currentWork=Screen.FromControl(this).WorkingArea;
                        var currentDock=dock is {Visible:true} ? dock.Bounds : Rectangle.Empty;
                        if (!currentWork.Contains(liveFace.Bounds)) { StopLiveFace("screen-changed"); return; }
                        if (liveFace.Bounds.IntersectsWith(currentDock)) { StopLiveFace("dock-overlap"); return; }
                        if (liveFace.Bounds.IntersectsWith(Bounds))
                        {
                            // During/just after an owned rejection teleport, find
                            // a different safe anchor for the existing face.
                            // Preserve lifetime, options and caption ownership.
                            if (!(patEscape || now<livePatEscapeUntil) ||
                                !CapriFaceExpressionPolicy.TryLiveBounds(currentWork,width,corner,
                                    Bounds,currentDock,out var relocated))
                            { StopLiveFace("avatar-overlap"); return; }
                            var oldEye=liveEyeFrames?.Get(currentEye);
                            var oldMouth=liveEyeFrames?.GetMouth(currentMouth);
                            liveFace.Bounds=relocated;
                            if(oldEye==null || oldMouth==null || !liveFace.Present(oldEye,oldMouth))
                            { StopLiveFace("relocate-render"); return; }
                            Program.LogDesktopLifecycle("aie-face-relocated-headpat");
                        }
                        if (liveFace.TopMost != TopMost) liveFace.TopMost = TopMost;
                    }
                    TickLiveSubtitle();
                    if (!tracking && !blinking && mouthMode == "off" && !captionOptions.AutoExpression) return;
                    if (tracking && gazeMode == "occasional" && now >= gazeEnd)
                    {
                        gazeStart = now + sceneRandom.Next(CapriFaceExpressionPolicy.GazeWaitMinMs,
                            CapriFaceExpressionPolicy.GazeWaitMaxMs + 1);
                        gazeEnd = gazeStart + sceneRandom.Next(CapriFaceExpressionPolicy.GazeHoldMinMs,
                            CapriFaceExpressionPolicy.GazeHoldMaxMs + 1);
                    }
                    bool trackingNow = tracking && CapriFaceExpressionPolicy.TrackNow(gazeMode,now,gazeStart,gazeEnd);
                    if (blinking && now >= nextBlink)
                    {
                        blinkUntil = now + CapriFaceExpressionPolicy.BlinkDurationMs;
                        nextBlink = blinkUntil + sceneRandom.Next(CapriFaceExpressionPolicy.MinBlinkIntervalMs,
                            CapriFaceExpressionPolicy.MaxBlinkIntervalMs + 1);
                    }
                    if (observedPhase != voicePhase)
                    {
                        observedPhase = voicePhase;
                        phaseSince = now;
                    }
                    if (voicePhase != "idle") liveHappyPatUntil = -1;
                    string hint = patHintUntil > now ? lastPatKind ?? "" : "";
                    string cue = CapriFaceExpressionPolicy.PresentationCue(captionOptions.AutoExpression,
                        voicePhase,now-phaseSince,hint,PatOwnVoice,
                        CapriFaceExpressionPolicy.HappyPatActive(now,liveHappyPatUntil));
                    var active = CapriFaceExpressionPolicy.PresentationFace(eye,mouth,cue);
                    bool activityOverride = cue != "base";
                    int desired = CapriFaceExpressionPolicy.ResolveEye(active.Eye, liveFace.Bounds,
                        trackingNow && !activityOverride ? System.Windows.Forms.Cursor.Position : Point.Empty,
                        flip, trackingNow && !activityOverride, !activityOverride && blinking && now < blinkUntil);
                    // Reuse the established playback-start chunk estimator.
                    // No independent audio pipeline or microphone observation.
                    int desiredMouth = CapriFaceExpressionPolicy.ResolveMouth(active.Mouth,
                        mouthMode, voicePhase, lipSync.MouthFrame(mouthMode, now));
                    if (desired == currentEye && desiredMouth == currentMouth) return;
                    var image = liveEyeFrames?.Get(desired);
                    var lips = liveEyeFrames?.GetMouth(desiredMouth);
                    if (image == null || lips == null || !liveFace.Present(image, lips))
                    { StopLiveFace("frame-render"); return; }
                    currentEye = desired;
                    currentMouth = desiredMouth;
                    }
                    catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or
                        System.ComponentModel.Win32Exception or System.Runtime.InteropServices.ExternalException or OutOfMemoryException)
                    { StopLiveFace("render-exception"); }
                };
                liveFaceTimer.Start();
                return LiveFaceStatus();
            }
            catch (Exception ex) when (ex is ArgumentException or InvalidOperationException or
                System.ComponentModel.Win32Exception or System.Runtime.InteropServices.ExternalException or
                OutOfMemoryException)
            {
                StopLiveFace("start-render");
                return "Wajah digital tidak dapat ditampilkan.";
            }
            finally { next?.Dispose(); frames?.Dispose(); }
        }
    }
}
