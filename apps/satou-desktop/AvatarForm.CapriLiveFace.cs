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
        if (direct) liveCaption.Direct(text); else liveCaption.Note(id,text);
    }

    private void ClearLiveCaption()
    {
        liveCaption.Clear();
        measuredCaption = ""; measuredCaptionWidth = measuredCaptionHeight = 0;
        CloseLiveSubtitle();
    }

    private void TickLiveSubtitle()
    {
        if (liveFace == null || voicePhase != "speaking" || !liveCaptionOptions.Enabled ||
            string.IsNullOrWhiteSpace(liveCaption.Text))
        { CloseLiveSubtitle(); return; }
        // Re-evaluate available space even if caption text is unchanged.
        var work = Screen.FromControl(this).WorkingArea;
        int availableWidth = Math.Min(liveCaptionOptions.Width,work.Width-16);
        if (availableWidth < 80) { CloseLiveSubtitle(); return; }
        if (measuredCaption != liveCaption.Text || measuredCaptionWidth != availableWidth)
        {
            try
            {
                measuredCaptionHeight = CapriLiveSubtitleOverlay.MeasureHeight(liveCaption.Text,liveCaptionOptions,availableWidth);
                measuredCaption = liveCaption.Text; measuredCaptionWidth = availableWidth;
            }
            catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or
                System.Runtime.InteropServices.ExternalException or OutOfMemoryException)
            { CloseLiveSubtitle(); return; }
        }
        int height = measuredCaptionHeight;
        if (!CapriFaceCaptionPolicy.TryBounds(work,liveFace.Bounds,liveCaptionOptions,height,
            Bounds,dock is { Visible: true } ? dock.Bounds : Rectangle.Empty,out var target))
        { CloseLiveSubtitle(); return; }
        if (liveSubtitle != null && liveSubtitle.Bounds == target &&
            shownCaption == liveCaption.Text && liveSubtitle.TopMost == TopMost) return;
        CapriLiveSubtitleOverlay? candidate = null;
        try
        {
            if (liveSubtitle != null && liveSubtitle.Bounds == target && liveSubtitle.TopMost == TopMost)
            {
                if (!liveSubtitle.Present(liveCaption.Text,liveCaptionOptions)) CloseLiveSubtitle();
                else shownCaption = liveCaption.Text;
                return;
            }
            candidate = new CapriLiveSubtitleOverlay(target,TopMost);
            if (!candidate.Present(liveCaption.Text,liveCaptionOptions)) { CloseLiveSubtitle(); return; }
            candidate.Show(this);
            CloseLiveSubtitle();
            liveSubtitle = candidate; candidate = null;
            shownCaption = liveCaption.Text;
        }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or
            System.ComponentModel.Win32Exception or System.Runtime.InteropServices.ExternalException or OutOfMemoryException)
        { CloseLiveSubtitle(); }
        finally { candidate?.Dispose(); }
    }

    private bool CanShowLiveFace(bool running = false)
    {
        if (WindowState == FormWindowState.Minimized) return false;
        var context = AieLocalContext() with {
            Fullscreen = CompanionWindowSurfaces.ForegroundIsFullscreen()
        };
        // A verified stationary head tap is not a drag. Preserve the
        // diagnostic only through the existing bounded press window.
        if (running && CapriHeadPatPolicy.PendingTap(headPatPressAt,Environment.TickCount64,dragMoved))
            context = context with { Dragging = false };
        return running
            ? CapriFaceExpressionPolicy.CanKeepLive(context, voicePhase,
                pendingStudioRequest != null || pendingGroqRequestId != null ||
                pendingPlannerRequestId != null || gestureMicListening)
            : CapriFaceExpressionPolicy.CanShowLive(context);
    }

    private void StopLiveFace()
    {
        ClearLiveCaption();
        liveCaptionOptions = default;
        liveHappyPatUntil = -1;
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
        if (liveFace == null || liveFace.IsDisposed) return "OFF · tidak ada wajah digital aktif.";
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
                StopLiveFace();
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
                    long now = Environment.TickCount64;
                    if (liveFace == null || liveFace.IsDisposed || now >= liveFaceUntil)
                    { StopLiveFace(); return; }
                    if (now >= nextGuard)
                    {
                        nextGuard = now + 250;
                        if (!CanShowLiveFace(running: true) ||
                            !Screen.FromControl(this).WorkingArea.Contains(liveFace.Bounds) ||
                            liveFace.Bounds.IntersectsWith(Bounds) ||
                            (dock is { Visible: true } && liveFace.Bounds.IntersectsWith(dock.Bounds)))
                        { StopLiveFace(); return; }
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
                    { StopLiveFace(); return; }
                    currentEye = desired;
                    currentMouth = desiredMouth;
                };
                liveFaceTimer.Start();
                return LiveFaceStatus();
            }
            catch (Exception ex) when (ex is ArgumentException or InvalidOperationException or
                System.ComponentModel.Win32Exception or System.Runtime.InteropServices.ExternalException or
                OutOfMemoryException)
            {
                StopLiveFace();
                return "Wajah digital tidak dapat ditampilkan.";
            }
            finally { next?.Dispose(); frames?.Dispose(); }
        }
    }
}
