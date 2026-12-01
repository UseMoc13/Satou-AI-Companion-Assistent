using System;
using System.Drawing;
using System.Windows.Forms;

namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    private CapriLiveFaceOverlay? liveFace;
    private System.Windows.Forms.Timer? liveFaceTimer;
    private long liveFaceUntil;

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
    }

    private string LiveFaceStatus()
    {
        if (liveFace == null || liveFace.IsDisposed) return "OFF · tidak ada wajah digital aktif.";
        return "ON · sisa " + Math.Max(0, (liveFaceUntil - Environment.TickCount64 + 999) / 1000) +
            " detik · klik menembus overlay.";
    }

    private string ShowLiveFace(string payload)
    {
        if (!CapriFaceExpressionPolicy.TryParseLive(payload, out int eye, out int mouth,
            out int offset, out bool flip, out bool panel, out int width, out int corner))
            return "Pengaturan wajah tidak valid.";
        if (!CanShowLiveFace()) return "Capri sibuk atau mode fullscreen/fokus. Coba saat idle.";
        var work = Screen.FromControl(this).WorkingArea;
        var dockBounds = dock is { Visible: true } ? dock.Bounds : Rectangle.Empty;
        if (!CapriFaceExpressionPolicy.TryLiveBounds(work, width, corner,
            Bounds, dockBounds, out var bounds)) return "Tidak ada ruang aman; kecilkan ukuran.";
        if (!CapriFacePreviewAssets.TryLoadPair(FindProjectRoot(), eye, mouth,
            out var eyes, out var lips)) return "Aset wajah tidak tersedia atau tidak valid.";
        using (eyes)
        using (lips)
        {
            if (eyes == null || lips == null) return "Aset wajah tidak tersedia.";
            using var frame = CapriFacePreviewAssets.Compose(eyes, lips, offset, flip, panel);
            if (frame == null) return "Komposisi wajah gagal.";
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
                liveFaceUntil = Environment.TickCount64 + CapriFaceExpressionPolicy.LiveDurationMs;
                liveFaceTimer = new System.Windows.Forms.Timer { Interval = 250 };
                liveFaceTimer.Tick += (_, _) => {
                    if (liveFace == null || liveFace.IsDisposed || !CanShowLiveFace() ||
                        Environment.TickCount64 >= liveFaceUntil ||
                        !Screen.FromControl(this).WorkingArea.Contains(liveFace.Bounds) ||
                        liveFace.Bounds.IntersectsWith(Bounds) ||
                        (dock is { Visible: true } && liveFace.Bounds.IntersectsWith(dock.Bounds)))
                    { StopLiveFace(); return; }
                    if (liveFace.TopMost != TopMost) liveFace.TopMost = TopMost;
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
            finally { next?.Dispose(); }
        }
    }
}
