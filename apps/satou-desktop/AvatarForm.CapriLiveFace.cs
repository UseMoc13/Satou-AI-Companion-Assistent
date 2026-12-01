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

    private bool CanShowLiveFace()
    {
        var context = AieLocalContext();
        return WindowState != FormWindowState.Minimized &&
            CapriFaceExpressionPolicy.CanShowLive(context with {
                Fullscreen = CompanionWindowSurfaces.ForegroundIsFullscreen()
            });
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
        if (!CapriFaceExpressionPolicy.TryParseLiveAnimation(payload, out int eye, out int mouth,
            out int offset, out bool flip, out bool panel, out int width, out int corner,
            out bool gaze, out bool blink))
            return "Pengaturan wajah tidak valid.";
        if (!CanShowLiveFace()) return "Capri sibuk atau mode fullscreen/fokus. Coba saat idle.";
        var work = Screen.FromControl(this).WorkingArea;
        var dockBounds = dock is { Visible: true } ? dock.Bounds : Rectangle.Empty;
        if (!CapriFaceExpressionPolicy.TryLiveBounds(work, width, corner,
            Bounds, dockBounds, out var bounds)) return "Tidak ada ruang aman; kecilkan ukuran.";
        CapriLiveEyeFrames? frames = CapriLiveEyeFrames.TryCreate(FindProjectRoot(),
            eye, mouth, offset, flip, panel, gaze, blink, bounds.Size);
        if (frames == null) return "Aset wajah/animasi tidak tersedia atau tidak valid.";
        {
            var frame = frames.Get(eye);
            if (frame == null) { frames.Dispose(); return "Frame awal tidak tersedia."; }
            CapriLiveFaceOverlay? next = null;
            try
            {
                next = new CapriLiveFaceOverlay(bounds, TopMost);
                // Initialize alpha surface before showing. Skip rather than
                // flash a blank/opaque surface if native rendering fails.
                if (!next.Present(frame)) return "Renderer desktop tidak tersedia.";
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
                int currentEye = eye;
                liveFaceTimer = new System.Windows.Forms.Timer { Interval = tracking || blinking ? 50 : 250 };
                liveFaceTimer.Tick += (_, _) => {
                    long now = Environment.TickCount64;
                    if (liveFace == null || liveFace.IsDisposed || now >= liveFaceUntil)
                    { StopLiveFace(); return; }
                    if (now >= nextGuard)
                    {
                        nextGuard = now + 250;
                        if (!CanShowLiveFace() ||
                            !Screen.FromControl(this).WorkingArea.Contains(liveFace.Bounds) ||
                            liveFace.Bounds.IntersectsWith(Bounds) ||
                            (dock is { Visible: true } && liveFace.Bounds.IntersectsWith(dock.Bounds)))
                        { StopLiveFace(); return; }
                        if (liveFace.TopMost != TopMost) liveFace.TopMost = TopMost;
                    }
                    if (!tracking && !blinking) return;
                    if (blinking && now >= nextBlink)
                    {
                        blinkUntil = now + CapriFaceExpressionPolicy.BlinkDurationMs;
                        nextBlink = blinkUntil + sceneRandom.Next(CapriFaceExpressionPolicy.MinBlinkIntervalMs,
                            CapriFaceExpressionPolicy.MaxBlinkIntervalMs + 1);
                    }
                    int desired = CapriFaceExpressionPolicy.ResolveEye(eye, liveFace.Bounds,
                        tracking ? System.Windows.Forms.Cursor.Position : Point.Empty,
                        flip, tracking, blinking && now < blinkUntil);
                    if (desired == currentEye) return;
                    var image = liveEyeFrames?.Get(desired);
                    if (image == null || !liveFace.Present(image)) { StopLiveFace(); return; }
                    currentEye = desired;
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
