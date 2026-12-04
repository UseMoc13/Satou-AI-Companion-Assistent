using System;
using System.ComponentModel;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Runtime.InteropServices;
using System.Windows.Forms;

namespace Satou.Desktop;

// RichEdit retains selection, word wrapping and keyboard navigation. Its
// native bright scrollbar is replaced by a narrow, scrollable dark thumb.
internal sealed class DarkChatText : RichTextBox
{
    private const int GetScrollPos = 0x04DD, SetScrollPos = 0x04DE;
    [StructLayout(LayoutKind.Sequential)]
    private struct NativePoint { public int X, Y; }
    [DllImport("user32.dll", EntryPoint = "SendMessageW")]
    private static extern IntPtr SendPoint(IntPtr handle, int msg, IntPtr w, ref NativePoint p);
    [DllImport("user32.dll", EntryPoint = "SendMessageW")]
    private static extern IntPtr SendValue(IntPtr handle, int msg, IntPtr w, IntPtr l);

    public event EventHandler? ViewChanged;
    // Runtime viewport state; never serialized by the WinForms designer.
    [Browsable(false)]
    [DesignerSerializationVisibility(DesignerSerializationVisibility.Hidden)]
    public int ScrollOffset
    {
        get
        {
            if (!IsHandleCreated) return 0;
            var p = new NativePoint();
            SendPoint(Handle, GetScrollPos, IntPtr.Zero, ref p);
            return Math.Max(0, p.Y);
        }
        set
        {
            if (!IsHandleCreated) return;
            var p = new NativePoint { Y = Math.Clamp(value, 0, ScrollLimit) };
            SendPoint(Handle, SetScrollPos, IntPtr.Zero, ref p);
            ViewChanged?.Invoke(this, EventArgs.Empty);
        }
    }
    [Browsable(false)]
    [DesignerSerializationVisibility(DesignerSerializationVisibility.Hidden)]
    public int ContentHeight
    {
        get
        {
            if (!IsHandleCreated || TextLength == 0) return Font.Height + 4;
            // Last caret position includes actual RichEdit wrapping.
            var last = GetPositionFromCharIndex(TextLength - 1);
            int height = last.Y + ScrollOffset + Font.Height + 8;
            // RichEdit can return an empty point if its layout is not ready.
            // Its wrapped-line index still provides a conservative fallback.
            if (last == Point.Empty && TextLength > 1)
                height = Math.Max(height, (GetLineFromCharIndex(TextLength - 1) + 1) * Font.Height + 8);
            return Math.Max(Font.Height + 4, height);
        }
    }
    [Browsable(false)]
    [DesignerSerializationVisibility(DesignerSerializationVisibility.Hidden)]
    public int ScrollLimit => Math.Max(0, ContentHeight - ClientSize.Height);

    public void BeginUpdate()
    {
        if (IsHandleCreated) SendValue(Handle, 0x000B, IntPtr.Zero, IntPtr.Zero);
    }
    public void EndUpdate()
    {
        if (IsHandleCreated) SendValue(Handle, 0x000B, new IntPtr(1), IntPtr.Zero);
        Invalidate();
        ViewChanged?.Invoke(this, EventArgs.Empty);
    }
    protected override void WndProc(ref Message m)
    {
        if (m.Msg == 0x020A && (Control.ModifierKeys & Keys.Control) == 0)
        {
            var delta = unchecked((short)((long)m.WParam >> 16));
            int lines = SystemInformation.MouseWheelScrollLines;
            int pixels = lines < 0 ? ClientSize.Height : Font.Height * Math.Max(1, lines);
            ScrollOffset -= (int)Math.Round(delta / 120.0 * pixels);
            m.Result = IntPtr.Zero;
            return;
        }
        base.WndProc(ref m);
        if (m.Msg is 0x0115 or 0x0100 or 0x0202 or 0x0005)
            ViewChanged?.Invoke(this, EventArgs.Empty);
    }
}

internal sealed class ChatScrollTrack : Control
{
    private readonly DarkChatText editor;
    private Color? nightCityThumb;
    private bool dragging, hover;
    private int grabOffset;
    public ChatScrollTrack(DarkChatText editor)
    {
        this.editor = editor;
        BackColor = editor.BackColor;
        SetStyle(ControlStyles.UserPaint | ControlStyles.OptimizedDoubleBuffer |
            ControlStyles.AllPaintingInWmPaint | ControlStyles.ResizeRedraw, true);
        TabStop = false;
        AccessibleName = "Scroll percakapan";
        editor.ViewChanged += EditorChanged;
    }
    internal void ApplyNightCityTheme(DockVisualStyle? palette)
    {
        nightCityThumb = palette?.RailPrimary;
        BackColor = palette?.ShellShade ?? editor.BackColor;
        RefreshTrack();
    }
    private void EditorChanged(object? sender, EventArgs e) => RefreshTrack();
    public void RefreshTrack() => Invalidate();
    private Rectangle Thumb
    {
        get
        {
            int range = editor.ScrollLimit;
            if (range <= 0 || Height < 12) return Rectangle.Empty;
            int h = Math.Clamp((int)((long)Height * editor.ClientSize.Height /
                Math.Max(1, editor.ContentHeight)), Math.Min(24, Height), Height);
            int y = (int)((long)(Height - h) * Math.Min(range, editor.ScrollOffset) / range);
            return new Rectangle(Math.Max(1, (Width - (hover || dragging ? 6 : 4)) / 2), y,
                hover || dragging ? 6 : 4, h);
        }
    }
    protected override void OnPaint(PaintEventArgs e)
    {
        e.Graphics.Clear(BackColor);
        var thumb = Thumb;
        if (thumb.IsEmpty) return;
        e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
        Color color = nightCityThumb is { } accent
            ? Color.FromArgb(hover || dragging ? 208 : 142,
                accent.R, accent.G, accent.B)
            : Color.FromArgb(hover || dragging ? 125 : 83,
                hover || dragging ? 136 : 93, hover || dragging ? 154 : 111);
        using var brush = new SolidBrush(color);
        using var path = new GraphicsPath();
        int d = Math.Min(thumb.Width, thumb.Height);
        path.AddArc(thumb.X, thumb.Y, d, d, 180, 180);
        path.AddArc(thumb.X, thumb.Bottom - d, d, d, 0, 180);
        path.CloseFigure();
        e.Graphics.FillPath(brush, path);
    }
    protected override void OnMouseEnter(EventArgs e) { base.OnMouseEnter(e); hover = true; Invalidate(); }
    protected override void OnMouseLeave(EventArgs e) { base.OnMouseLeave(e); hover = false; Invalidate(); }
    protected override void OnMouseDown(MouseEventArgs e)
    {
        base.OnMouseDown(e);
        if (e.Button != MouseButtons.Left || Thumb.IsEmpty) return;
        if (!Thumb.Contains(e.Location))
        {
            editor.ScrollOffset += e.Y < Thumb.Top ? -editor.ClientSize.Height : editor.ClientSize.Height;
            return;
        }
        grabOffset = e.Y - Thumb.Y;
        dragging = true; Capture = true; Invalidate();
    }
    protected override void OnMouseMove(MouseEventArgs e)
    {
        base.OnMouseMove(e);
        if (!dragging) return;
        int travel = Height - Thumb.Height;
        if (travel > 0) editor.ScrollOffset = (int)((long)Math.Clamp(e.Y - grabOffset, 0, travel) * editor.ScrollLimit / travel);
    }
    protected override void OnMouseUp(MouseEventArgs e) { base.OnMouseUp(e); dragging = false; Capture = false; Invalidate(); }
    protected override void OnMouseCaptureChanged(EventArgs e) { base.OnMouseCaptureChanged(e); if (!Capture) dragging = false; Invalidate(); }
    protected override void OnMouseWheel(MouseEventArgs e) { editor.ScrollOffset -= e.Delta / 120 * editor.Font.Height * 3; }
    protected override void Dispose(bool disposing)
    {
        if (disposing) editor.ViewChanged -= EditorChanged;
        base.Dispose(disposing);
    }
}
