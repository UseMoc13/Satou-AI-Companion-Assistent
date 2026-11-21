using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Windows.Forms;

namespace Satou.Desktop;

// S11 teleport FX: non-activating, click-through, per-pixel alpha overlay.
//
// Do NOT use TransparencyKey, Opacity, Region or Form background painting here.
// The previous TransparencyKey + Opaque + corridor Region approach could show
// an uninitialized *white corridor* for one or two DWM frames on recall.
// A premultiplied-ARGB DIB is submitted before Show() via UpdateLayeredWindow.
// If native allocation/composition fails, the caller skips FX entirely.
internal sealed class DockTransitOverlay : Form
{
    private const int WsExLayered = 0x00080000;
    private const int WsExTransparent = 0x00000020;
    private const int WsExNoActivate = 0x08000000;
    private const int WsExToolWindow = 0x00000080;
    private const uint UlwAlpha = 0x00000002;
    private const byte AcSrcAlpha = 0x01;

    [StructLayout(LayoutKind.Sequential)]
    private struct NativePoint
    {
        public int X, Y;
        public NativePoint(int x, int y) { X = x; Y = y; }
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct NativeSize
    {
        public int Width, Height;
        public NativeSize(int width, int height)
        {
            Width = width;
            Height = height;
        }
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct BlendFunction
    {
        public byte BlendOp;
        public byte BlendFlags;
        public byte SourceConstantAlpha;
        public byte AlphaFormat;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct BitmapInfoHeader
    {
        public uint Size;
        public int Width;
        public int Height;
        public ushort Planes;
        public ushort BitCount;
        public uint Compression;
        public uint ImageSize;
        public int XPixelsPerMeter;
        public int YPixelsPerMeter;
        public uint ColorsUsed;
        public uint ColorsImportant;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct BitmapInfo
    {
        public BitmapInfoHeader Header;
        public uint ColorTableEntry;
    }

    [DllImport("gdi32.dll", SetLastError = true)]
    private static extern IntPtr CreateCompatibleDC(IntPtr hdc);

    [DllImport("gdi32.dll", SetLastError = true)]
    private static extern IntPtr CreateDIBSection(IntPtr hdc,
        ref BitmapInfo info, uint usage, out IntPtr pixels,
        IntPtr section, uint offset);

    [DllImport("gdi32.dll", SetLastError = true)]
    private static extern IntPtr SelectObject(IntPtr hdc, IntPtr obj);

    [DllImport("gdi32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool DeleteObject(IntPtr obj);

    [DllImport("gdi32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool DeleteDC(IntPtr hdc);

    [DllImport("user32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool UpdateLayeredWindow(IntPtr hwnd, IntPtr dstDc,
        ref NativePoint destination, ref NativeSize size, IntPtr srcDc,
        ref NativePoint source, uint colorKey, ref BlendFunction blend, uint flags);

    private readonly Point start, end;
    private readonly string style;
    private readonly BehaviorPreferences preferences;
    private readonly Color primary, secondary;

    private IntPtr memoryDc;
    private IntPtr dib;
    private IntPtr previousBitmap;
    private Bitmap? surface;
    private Graphics? painter;
    private bool failed;
    private bool initialized;

    internal DockTransitOverlay(Point from, Point to, Rectangle virtualScreen,
        string characterId, string effectStyle, BehaviorPreferences effectPreferences,
        bool topMost)
    {
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        AutoScaleMode = AutoScaleMode.None;
        TopMost = topMost;

        // A large offscreen/remote multi-monitor path must not allocate a
        // huge GDI surface. Invalid bounds cause the optional FX to be skipped.
        var bounds = DockTransitPolicy.BoundsFor(from, to, virtualScreen,
            effectStyle == "capri-glitch" ? 118 : 70);
        if (bounds.IsEmpty)
            throw new ArgumentException("FX path is outside virtual screen");
        Bounds = bounds;
        start = new Point(from.X - bounds.X, from.Y - bounds.Y);
        end = new Point(to.X - bounds.X, to.Y - bounds.Y);
        style = effectStyle;
        preferences = effectPreferences;
        var packPalette = DockTransitPolicy.Palette(characterId);
        if (effectStyle == "capri-glitch")
        {
            // Artistically distinct Capri Glitch auto palette: bold neon pink
            // and acid green. Explicit user RGB overrides remain respected.
            primary = DockTransitPolicy.ResolveColor(preferences.TransitPrimaryColor,
                Color.FromArgb(255, 35, 106));
            secondary = DockTransitPolicy.ResolveColor(preferences.TransitSecondaryColor,
                Color.FromArgb(48, 250, 153));
        }
        else
            (primary, secondary) = DockTransitPolicy.Palette(characterId, preferences);

        SetStyle(ControlStyles.Opaque | ControlStyles.AllPaintingInWmPaint |
            ControlStyles.UserPaint, true);
    }

    protected override bool ShowWithoutActivation => true;

    protected override CreateParams CreateParams
    {
        get
        {
            var parameters = base.CreateParams;
            parameters.ExStyle |= WsExLayered | WsExTransparent |
                WsExNoActivate | WsExToolWindow;
            return parameters;
        }
    }

    private bool InitializeSurface()
    {
        if (initialized) return true;
        if (failed || Width < 1 || Height < 1 ||
            (long)Width * Height > 6_000_000)
            return false;

        // Negative biHeight gives a top-down pixel buffer. With
        // Format32bppPArgb, GDI+ writes premultiplied BGRA directly to it.
        var info = new BitmapInfo {
            Header = new BitmapInfoHeader {
                Size = (uint)Marshal.SizeOf<BitmapInfoHeader>(),
                Width = Width,
                Height = -Height,
                Planes = 1,
                BitCount = 32,
                Compression = 0, // BI_RGB
                ImageSize = checked((uint)((long)Width * Height * 4))
            }
        };

        try
        {
            memoryDc = CreateCompatibleDC(IntPtr.Zero);
            if (memoryDc == IntPtr.Zero) return Fail();
            dib = CreateDIBSection(memoryDc, ref info, 0,
                out var pixels, IntPtr.Zero, 0);
            if (dib == IntPtr.Zero || pixels == IntPtr.Zero) return Fail();
            previousBitmap = SelectObject(memoryDc, dib);
            if (previousBitmap == IntPtr.Zero ||
                previousBitmap == new IntPtr(-1)) return Fail();

            surface = new Bitmap(Width, Height, checked(Width * 4),
                PixelFormat.Format32bppPArgb, pixels);
            painter = Graphics.FromImage(surface);
            initialized = true;
            return true;
        }
        catch (Exception ex) when (ex is ArgumentException or
            ExternalException or OutOfMemoryException or OverflowException)
        {
            return Fail();
        }
    }

    private bool Fail()
    {
        failed = true;
        return false;
    }

    // Called on the GUI thread BEFORE Form.Show() to guarantee an initialized,
    // fully transparent window, then by the existing animation timer.
    // A false result means fail closed; never display an uninitialized window.
    internal bool SetProgress(float value)
    {
        if (!InitializeSurface() || painter == null || failed) return false;
        try
        {
            painter.CompositingMode = CompositingMode.SourceCopy;
            painter.Clear(Color.Transparent);
            painter.CompositingMode = CompositingMode.SourceOver;
            DockTransitFx.Draw(painter, start, end, Math.Clamp(value, 0f, 1f),
                style, preferences, primary, secondary);
            painter.Flush(FlushIntention.Sync);

            var position = new NativePoint(Left, Top);
            var size = new NativeSize(Width, Height);
            var origin = new NativePoint(0, 0);
            var blend = new BlendFunction {
                BlendOp = 0, BlendFlags = 0,
                SourceConstantAlpha = 255, AlphaFormat = AcSrcAlpha
            };
            bool ok = UpdateLayeredWindow(Handle, IntPtr.Zero,
                ref position, ref size, memoryDc, ref origin,
                0, ref blend, UlwAlpha);
            if (!ok) failed = true;
            return ok;
        }
        catch (Exception ex) when (ex is ArgumentException or
            ExternalException or OutOfMemoryException or
            InvalidOperationException or System.ComponentModel.Win32Exception)
        {
            return Fail();
        }
    }

    // All visible pixels are supplied via UpdateLayeredWindow, never WM_PAINT.
    protected override void OnPaintBackground(PaintEventArgs e) { }
    protected override void OnPaint(PaintEventArgs e) { }

    protected override void Dispose(bool disposing)
    {
        if (disposing)
        {
            painter?.Dispose();
            painter = null;
            surface?.Dispose();
            surface = null;
        }

        // Restore selected GDI object BEFORE deleting the DIB and the DC.
        if (memoryDc != IntPtr.Zero)
        {
            if (previousBitmap != IntPtr.Zero &&
                previousBitmap != new IntPtr(-1))
                SelectObject(memoryDc, previousBitmap);
            previousBitmap = IntPtr.Zero;
        }
        if (dib != IntPtr.Zero)
        {
            DeleteObject(dib);
            dib = IntPtr.Zero;
        }
        if (memoryDc != IntPtr.Zero)
        {
            DeleteDC(memoryDc);
            memoryDc = IntPtr.Zero;
        }
        base.Dispose(disposing);
    }
}
