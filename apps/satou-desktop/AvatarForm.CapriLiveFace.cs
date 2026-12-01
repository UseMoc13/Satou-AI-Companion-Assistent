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

    private bool CanShowLiveFace(bool running = false)
    {
        if (WindowState == FormWindowState.Minimized) return false;
        var context = AieLocalContext() with {
            Fullscreen = CompanionWindowSurfaces.ForegroundIsFullscreen()
        };
        return running
            ? CapriFaceExpressionPolicy.CanKeepLive(context, voicePhase,
                pendingStudioRequest != null || pendingGroqRequestId != null ||
                pendingPlannerRequestId != null || gestureMicListening)
            : CapriFaceExpressionPolicy.CanShowLive(context);
    }

    private void StopLiveFace()
    {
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
        if (!CapriFaceExpressionPolicy.TryParseLiveSpeech(payload, out int eye, out int mouth,
            out int offset, out bool flip, out bool panel, out int width, out int corner,
            out bool gaze, out bool blink, out string mouthMode))
            return "Pengaturan wajah tidak valid.";
        if (!CanShowLiveFace()) return "Capri sibuk atau mode fullscreen/fokus. Coba saat idle.";
        var work = Screen.FromControl(this).WorkingArea;
        var dockBounds = dock is { Visible: true } ? dock.Bounds : Rectangle.Empty;
        if (!CapriFaceExpressionPolicy.TryLiveBounds(work, width, corner,
            Bounds, dockBounds, out var bounds)) return "Tidak ada ruang aman; kecilkan ukuran.";
        CapriLiveEyeFrames? frames = CapriLiveEyeFrames.TryCreate(FindProjectRoot(),
            eye, mouth, offset, flip, panel, gaze, blink, mouthMode, bounds.Size);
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
                long started = Environment.TickCount64;
                liveFaceUntil = started + CapriFaceExpressionPolicy.LiveDurationMs;
                bool tracking = gaze && CapriFaceExpressionPolicy.CanTrack(eye);
                bool blinking = blink && CapriFaceExpressionPolicy.CanBlink(eye);
                long nextBlink = started + sceneRandom.Next(CapriFaceExpressionPolicy.MinBlinkIntervalMs,
                    CapriFaceExpressionPolicy.MaxBlinkIntervalMs + 1);
                long blinkUntil = -1, nextGuard = started;
                int currentEye = eye, currentMouth = mouth;
                liveFaceTimer = new System.Windows.Forms.Timer {
                    Interval = tracking || blinking || mouthMode != "off" ? 50 : 250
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
                    if (!tracking && !blinking && mouthMode == "off") return;
                    if (blinking && now >= nextBlink)
                    {
                        blinkUntil = now + CapriFaceExpressionPolicy.BlinkDurationMs;
                        nextBlink = blinkUntil + sceneRandom.Next(CapriFaceExpressionPolicy.MinBlinkIntervalMs,
                            CapriFaceExpressionPolicy.MaxBlinkIntervalMs + 1);
                    }
                    int desired = CapriFaceExpressionPolicy.ResolveEye(eye, liveFace.Bounds,
                        tracking ? System.Windows.Forms.Cursor.Position : Point.Empty,
                        flip, tracking, blinking && now < blinkUntil);
                    // Reuse the established playback-start chunk estimator.
                    // No independent audio pipeline or microphone observation.
                    int desiredMouth = CapriFaceExpressionPolicy.ResolveMouth(mouth,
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
