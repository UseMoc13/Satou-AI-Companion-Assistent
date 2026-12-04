using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Windows.Forms;

namespace Satou.Desktop;

/// <summary>
/// Premultiplied ARGB DIB for a small, click-through WinForms overlay.
/// Same UpdateLayeredWindow path as DockTransitOverlay: TransparencyKey
/// only supports binary transparency and cannot independently fade
/// ring/center fills. The native bitmap is bounded and always cleaned up.
/// </summary>
internal sealed class RadialLayeredSurface : IDisposable
{
    private const uint UlwAlpha = 2;
    private const byte AcSrcAlpha = 1;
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
        public NativeSize(int width, int height) { Width = width; Height = height; }
    }
    [StructLayout(LayoutKind.Sequential)]
    private struct BlendFunction
    {
        public byte BlendOp, BlendFlags, SourceConstantAlpha, AlphaFormat;
    }
    [StructLayout(LayoutKind.Sequential)]
    private struct BitmapInfoHeader
    {
        public uint Size;
        public int Width, Height;
        public ushort Planes, BitCount;
        public uint Compression, ImageSize;
        public int XPixelsPerMeter, YPixelsPerMeter;
        public uint ColorsUsed, ColorsImportant;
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
        ref BitmapInfo info, uint usage, out IntPtr pixels, IntPtr section, uint offset);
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

    private IntPtr memoryDc, dib, oldBitmap;
    private Bitmap? surface;
    private Graphics? painter;
    private Size size;
    private bool failed;

    private bool Initialize(Size requested)
    {
        if (failed || requested.Width < 1 || requested.Height < 1 ||
            (long)requested.Width * requested.Height > 6_000_000) return false;
        if (painter != null) return requested == size;
        var info = new BitmapInfo {
            Header = new BitmapInfoHeader {
                Size = (uint)Marshal.SizeOf<BitmapInfoHeader>(),
                Width = requested.Width, Height = -requested.Height,
                Planes = 1, BitCount = 32, Compression = 0,
                ImageSize = checked((uint)((long)requested.Width * requested.Height * 4))
            }
        };
        try
        {
            memoryDc = CreateCompatibleDC(IntPtr.Zero);
            if (memoryDc == IntPtr.Zero) return Fail();
            dib = CreateDIBSection(memoryDc, ref info, 0,
                out var pixels, IntPtr.Zero, 0);
            if (dib == IntPtr.Zero || pixels == IntPtr.Zero) return Fail();
            oldBitmap = SelectObject(memoryDc, dib);
            if (oldBitmap == IntPtr.Zero || oldBitmap == new IntPtr(-1))
                return Fail();
            surface = new Bitmap(requested.Width, requested.Height,
                checked(requested.Width * 4), PixelFormat.Format32bppPArgb, pixels);
            painter = Graphics.FromImage(surface);
            size = requested;
            return true;
        }
        catch (Exception e) when (e is ArgumentException or ExternalException
            or OutOfMemoryException or OverflowException)
        {
            return Fail();
        }
    }

    private bool Fail()
    {
        failed = true;
        return false;
    }

    /// <summary>Call on the UI thread *before Show* and again after hover changes.</summary>
    internal bool Render(Form owner, Action<Graphics> draw, byte opacity = 255)
    {
        if (!Initialize(owner.Size) || painter == null || failed) return false;
        try
        {
            painter.CompositingMode = CompositingMode.SourceCopy;
            painter.Clear(Color.Transparent);
            painter.CompositingMode = CompositingMode.SourceOver;
            painter.SmoothingMode = SmoothingMode.AntiAlias;
            painter.TextRenderingHint = System.Drawing.Text.TextRenderingHint.AntiAliasGridFit;
            draw(painter);
            painter.Flush(FlushIntention.Sync);

            var position = new NativePoint(owner.Left, owner.Top);
            var dimensions = new NativeSize(owner.Width, owner.Height);
            var origin = new NativePoint(0, 0);
            var blend = new BlendFunction {
                BlendOp = 0, BlendFlags = 0, SourceConstantAlpha = opacity,
                AlphaFormat = AcSrcAlpha
            };
            bool result = UpdateLayeredWindow(owner.Handle, IntPtr.Zero,
                ref position, ref dimensions, memoryDc, ref origin, 0,
                ref blend, UlwAlpha);
            if (!result) failed = true;
            return result;
        }
        catch (Exception e) when (e is ArgumentException or ExternalException
            or OutOfMemoryException or InvalidOperationException
            or System.ComponentModel.Win32Exception or DllNotFoundException
            or EntryPointNotFoundException)
        {
            return Fail();
        }
    }

    public void Dispose()
    {
        painter?.Dispose(); painter = null;
        surface?.Dispose(); surface = null;
        if (memoryDc != IntPtr.Zero && oldBitmap != IntPtr.Zero &&
            oldBitmap != new IntPtr(-1))
            SelectObject(memoryDc, oldBitmap);
        oldBitmap = IntPtr.Zero;
        if (dib != IntPtr.Zero) { DeleteObject(dib); dib = IntPtr.Zero; }
        if (memoryDc != IntPtr.Zero) { DeleteDC(memoryDc); memoryDc = IntPtr.Zero; }
    }
}
