using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace Satou.Desktop;

// Short, non-interactive presentation surface. Never captures the desktop,
// changes the real pointer, or moves the authoritative avatar.
internal sealed class CapriMischiefCursorCue : Form
{
    private readonly CapriMischiefMode mode;
    private readonly CapriMischiefEvent kind;
    private readonly Func<bool> allowed;
    private readonly CapriMischiefEffectProfile profile;
    private readonly System.Windows.Forms.Timer timer = new() { Interval = 33 };
    private readonly long started = Environment.TickCount64;
    private bool timerDisposed;
    private readonly Rectangle area;
    private Point anchor;
    private const int Side = 144;
    internal int PaintCount {get;private set;}
    internal string EndReason {get;private set;}="stopped";
    internal CapriMischiefCursorCue(CapriMischiefMode mode, CapriMischiefEvent kind, Func<bool> allowed, CapriMischiefEffectProfile profile)
    {
        this.mode = mode; this.kind = kind; this.allowed = allowed; this.profile=profile;
        anchor = Cursor.Position;
        area = Screen.FromPoint(anchor).WorkingArea;
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        TopMost = true;
        AutoScaleMode = AutoScaleMode.None;
        BackColor = TransparencyKey = Color.Magenta;
        DoubleBuffered = true;
        ClientSize = new Size(Side, Side);
        Place(0);
        timer.Tick += (_, _) => {
            long elapsed = Environment.TickCount64 - started;
            if (!CapriMischiefCursorPolicy.WithinLease(profile.Elapsed(elapsed)))
            { EndReason="completed"; Dispose(); return; }
            if (!allowed())
            { EndReason="guard-blocked"; Dispose(); return; }
            if (kind == CapriMischiefEvent.CursorChase) anchor = Cursor.Position;
            if (!area.Contains(anchor)) { EndReason="monitor-boundary"; Dispose(); return; }
            Place(elapsed);
            Invalidate();
        };
        Shown += (_, _) => timer.Start();
    }
    protected override bool ShowWithoutActivation => true;
    protected override CreateParams CreateParams
    {
        get {
            var cp = base.CreateParams;
            cp.ExStyle |= 0x08000000 | 0x00000020 | 0x00000080 | 0x00080000;
            return cp;
        }
    }
    protected override void WndProc(ref Message m)
    {
        if (m.Msg == 0x0084) { m.Result = new IntPtr(-1); return; }
        if (m.Msg == 0x0021) { m.Result = new IntPtr(3); return; }
        base.WndProc(ref m);
    }
    private void Place(long elapsed)
    {
        double t = Math.Clamp(profile.Elapsed(elapsed) / (double)CapriMischiefCursorPolicy.DurationMs, 0, 1);
        int offset = kind == CapriMischiefEvent.CursorChase ? (int)(80 - 48 * t) : 42;
        int x = anchor.X + offset - Side / 2;
        int y = anchor.Y - 50 - Side / 2;
        Location = new Point(CapriMischiefCursorPolicy.ClampOrigin(x, area.Left, area.Right, Side),
            CapriMischiefCursorPolicy.ClampOrigin(y, area.Top, area.Bottom, Side));
    }
    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        if(PaintCount<int.MaxValue) PaintCount++;
        var g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        double t = Math.Clamp(profile.Elapsed(Environment.TickCount64 - started) / (double)CapriMischiefCursorPolicy.DurationMs, 0, 1);
        float radius = (float)(18 + profile.Scale(30) * Math.Sin(Math.PI * t));
        Color accent = mode == CapriMischiefMode.Face ? Color.MediumSpringGreen : Color.DeepPink;
        using var pen = new Pen(accent, 3);
        using var thin = new Pen(Color.FromArgb(220, 240, 255), 1);
        float cx = Side / 2f, cy = Side / 2f;
        g.DrawEllipse(pen, cx-radius, cy-radius, 2*radius, 2*radius);
        g.DrawArc(thin, cx-radius-7, cy-radius-7, 2*radius+14, 2*radius+14, (float)(t*360), 110);
        g.DrawArc(pen, cx-radius-7, cy-radius-7, 2*radius+14, 2*radius+14, (float)(t*360+180), 65);
        using var brush = new SolidBrush(accent);
        if (mode == CapriMischiefMode.Face) {
            g.FillEllipse(brush, cx-14, cy-8, 9, 9);
            g.FillEllipse(brush, cx+5, cy-8, 9, 9);
            g.DrawArc(pen, cx-7, cy, 14, 10, 0, 180);
        } else {
            g.DrawLine(pen, cx-11, cy, cx, cy-12);
            g.DrawLine(pen, cx, cy-12, cx+11, cy);
            g.DrawLine(pen, cx-11, cy, cx, cy+12);
            g.DrawLine(pen, cx, cy+12, cx+11, cy);
        }
    }
    protected override void Dispose(bool disposing)
    {
        if (disposing && !timerDisposed) { timerDisposed=true; timer.Stop(); timer.Dispose(); }
        base.Dispose(disposing);
    }
}
