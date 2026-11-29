using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace Satou.Desktop;

// Capri-only, non-activating actions. The chrome intentionally reuses the
// active Capri dock's palette rather than inventing a second blue UI theme.
// Chat, All and Mic remain routed through AvatarForm's trusted handlers.
internal sealed class CapriHoverBar : Form
{
    private readonly DockVisualStyle palette;
    private readonly ToolTip hints = new() { InitialDelay = 450, AutoPopDelay = 3000 };
    private readonly TableLayoutPanel row;
    private readonly NightActionButton micButton;
    private readonly Label elapsedLabel;
    private readonly Font elapsedFont = new("Segoe UI", 8f, FontStyle.Bold);
    private readonly System.Windows.Forms.Timer clock = new() { Interval = 200 };
    private bool recording;
    private long recordingStartedAt;
    protected override bool ShowWithoutActivation => true;

    internal CapriHoverBar(Action openChat, Action openAllChat,
        Action microphone, string dockTheme = "capricorn")
    {
        palette = DockVisualStyle.ForTheme(
            dockTheme is "capricorn" or "cyberchip" ? dockTheme : "capricorn");
        Text = "Capri Night City Quick Actions";
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        TopMost = true;
        AutoScaleMode = AutoScaleMode.Dpi;
        ClientSize = new Size(CapriMicTimerPolicy.IdleWidth, 38);
        BackColor = palette.ShellBase;
        Padding = new Padding(9, 7, 9, 6);
        SetStyle(ControlStyles.AllPaintingInWmPaint |
            ControlStyles.UserPaint | ControlStyles.OptimizedDoubleBuffer |
            ControlStyles.ResizeRedraw, true);

        row = new TableLayoutPanel {
            Dock = DockStyle.Fill, ColumnCount = 4, RowCount = 1,
            BackColor = palette.ShellBase, Margin = Padding.Empty,
            Padding = Padding.Empty
        };
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 35));
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 32));
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 33));
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 0));
        row.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        Controls.Add(row);
        Add(row, 0, "chat", openChat, "Buka chat");
        Add(row, 1, "history", openAllChat, "Tampilkan semua chat");
        micButton = Add(row, 2, "mic", microphone,
            "Mulai / hentikan perekaman suara");
        elapsedLabel = new Label {
            Text = "00:00", Font = elapsedFont,
            Dock = DockStyle.Fill, Visible = false,
            BackColor = palette.ButtonFill, ForeColor = palette.RailPrimary,
            TextAlign = ContentAlignment.MiddleCenter,
            Margin = new Padding(0, 1, 3, 1),
            AccessibleName = "Durasi perekaman Capri"
        };
        elapsedLabel.Click += (_, _) => micButton.PerformClick();
        hints.SetToolTip(elapsedLabel, "Durasi perekaman yang dikonfirmasi Python");
        row.Controls.Add(elapsedLabel, 3, 0);
        clock.Tick += (_, _) => UpdateClock();
        Resize += (_, _) => SetChromeRegion();
        SetChromeRegion();
    }

    private NightActionButton Add(TableLayoutPanel row, int column, string icon,
        Action action, string hint)
    {
        var button = new NightActionButton(palette, icon) {
            Dock = DockStyle.Fill, Cursor = Cursors.Hand, TabStop = false,
            Margin = new Padding(2, 0, 2, 0),
            AccessibleName = hint,
        };
        button.Click += (_, _) => action();
        hints.SetToolTip(button, hint);
        row.Controls.Add(button, column, 0);
        return button;
    }

    internal void SetVoicePhase(string phase, long phaseStartedMilliseconds)
    {
        bool active = CapriMicTimerPolicy.IsRecording(phase);
        if (active == recording)
        {
            if (active && recordingStartedAt != phaseStartedMilliseconds)
            {
                recordingStartedAt = phaseStartedMilliseconds;
                UpdateClock();
            }
            return;
        }
        recording = active;
        recordingStartedAt = phaseStartedMilliseconds;
        micButton.SetRecording(active);
        hints.SetToolTip(micButton, active
            ? "Klik untuk mengakhiri rekaman" : "Klik untuk mulai merekam");
        row.SuspendLayout();
        row.ColumnStyles[3].Width = active ? CapriMicTimerPolicy.TimerWidth : 0;
        elapsedLabel.Visible = active;
        ClientSize = new Size(active
            ? CapriMicTimerPolicy.RecordingWidth
            : CapriMicTimerPolicy.IdleWidth, 38);
        row.ResumeLayout(true);
        if (active)
        {
            UpdateClock();
            clock.Start();
        }
        else
        {
            clock.Stop();
            elapsedLabel.Text = "00:00";
        }
        Invalidate();
    }

    private void UpdateClock()
    {
        if (recording)
            elapsedLabel.Text = CapriMicTimerPolicy.Elapsed(
                Environment.TickCount64, recordingStartedAt);
    }

    private static GraphicsPath Chamfer(Rectangle rect, int cut)
    {
        int left = rect.Left, top = rect.Top, right = rect.Right, bottom = rect.Bottom;
        cut = Math.Min(cut, Math.Min(rect.Width, rect.Height) / 3);
        var path = new GraphicsPath();
        path.AddPolygon(new[] {
            new Point(left + cut, top), new Point(right - cut, top),
            new Point(right, top + cut), new Point(right, bottom - cut),
            new Point(right - cut, bottom), new Point(left + cut, bottom),
            new Point(left, bottom - cut), new Point(left, top + cut),
        });
        return path;
    }

    private void SetChromeRegion()
    {
        if (Width < 4 || Height < 4) return;
        using var path = Chamfer(new Rectangle(0, 0, Width, Height), 10);
        var old = Region;
        Region = new Region(path);
        old?.Dispose();
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
        var full = new Rectangle(0, 0, Width - 1, Height - 1);
        using (var shell = Chamfer(full, 10))
        using (var fill = new LinearGradientBrush(full,
            palette.ShellShade, palette.ShellBase, LinearGradientMode.Vertical))
        using (var outline = new Pen(palette.Border, 1f))
        {
            e.Graphics.FillPath(fill, shell);
            e.Graphics.DrawPath(outline, shell);
        }
        // The narrow chromatic rails and contact marks match the Capri dock.
        using var rail = new Pen(palette.RailPrimary, 2);
        using var secondary = new Pen(palette.RailSecondary, 1);
        e.Graphics.DrawLine(rail, 12, 3, Width - 13, 3);
        e.Graphics.DrawLine(secondary, 10, Height - 4, Width - 11, Height - 4);
        using var contact = new SolidBrush(palette.ContactMetal);
        e.Graphics.FillRectangle(contact, 6, 17, 2, 3);
        e.Graphics.FillRectangle(contact, 6, 23, 2, 3);
        e.Graphics.FillRectangle(contact, Width - 8, 17, 2, 3);
    }

    public void Follow(Rectangle avatar, Rectangle workingArea,
        Rectangle dockObstacle = default)
    {
        var next = CapriChatPlacement.Hover(
            avatar, Size, workingArea, dockObstacle: dockObstacle);
        if (Location != next) Location = next;
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing)
        {
            clock.Stop();
            clock.Dispose();
            elapsedFont.Dispose();
            hints.Dispose();
        }
        base.Dispose(disposing);
    }

    private sealed class NightActionButton : Button
    {
        private readonly DockVisualStyle palette;
        private readonly string icon;
        private bool hovered;
        private bool recording;

        internal void SetRecording(bool active)
        {
            recording = active;
            Invalidate();
        }

        internal NightActionButton(DockVisualStyle style, string iconKind)
        {
            palette = style;
            icon = iconKind;
            FlatStyle = FlatStyle.Flat;
            FlatAppearance.BorderSize = 0;
            UseVisualStyleBackColor = false;
            BackColor = style.ButtonFill;
            ForeColor = style.Text;
            SetStyle(ControlStyles.AllPaintingInWmPaint |
                ControlStyles.UserPaint | ControlStyles.OptimizedDoubleBuffer, true);
        }

        protected override void OnMouseEnter(EventArgs e)
        {
            hovered = true;
            Invalidate();
            base.OnMouseEnter(e);
        }

        protected override void OnMouseLeave(EventArgs e)
        {
            hovered = false;
            Invalidate();
            base.OnMouseLeave(e);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            var area = new Rectangle(0, 0, Math.Max(1, Width - 1),
                Math.Max(1, Height - 1));
            using var path = Chamfer(area, 5);
            using var brush = new SolidBrush(hovered || recording
                ? palette.ButtonHover : palette.ButtonFill);
            using var border = new Pen(palette.ButtonBorder, 1);
            e.Graphics.FillPath(brush, path);
            e.Graphics.DrawPath(border, path);
            using var pen = new Pen(hovered || recording ? palette.RailPrimary : palette.Text,
                1.6f) { StartCap = LineCap.Round, EndCap = LineCap.Round,
                LineJoin = LineJoin.Round };
            using var accent = new SolidBrush(palette.RailPrimary);
            e.Graphics.FillRectangle(accent, 5, 3, Math.Max(4, Width - 10), 1);
            float cx = Width / 2f, cy = Height / 2f + 1;
            if (icon == "chat")
            {
                using var bubble = new GraphicsPath();
                bubble.AddArc(cx - 8, cy - 7, 6, 6, 180, 90);
                bubble.AddArc(cx + 2, cy - 7, 6, 6, 270, 90);
                bubble.AddArc(cx + 2, cy - 1, 6, 6, 0, 90);
                bubble.AddArc(cx - 8, cy - 1, 6, 6, 90, 90);
                bubble.CloseFigure();
                e.Graphics.DrawPath(pen, bubble);
                e.Graphics.DrawLines(pen, new[] {
                    new PointF(cx - 3, cy + 5), new PointF(cx - 4, cy + 8),
                    new PointF(cx + 1, cy + 5) });
                e.Graphics.DrawLine(pen, cx - 4, cy - 2, cx + 4, cy - 2);
                e.Graphics.DrawLine(pen, cx - 4, cy + 1, cx + 2, cy + 1);
            }
            else if (icon == "history")
            {
                e.Graphics.DrawRectangle(pen, cx - 8, cy - 8, 16, 16);
                for (int i = -4; i <= 4; i += 4)
                    e.Graphics.DrawLine(pen, cx - 4, cy + i, cx + 5, cy + i);
                e.Graphics.DrawLine(pen, cx - 10, cy - 5, cx - 10, cy + 5);
            }
            else
            {
                e.Graphics.DrawArc(pen, cx - 4, cy - 9, 8, 13, 0, 180);
                e.Graphics.DrawArc(pen, cx - 4, cy - 9, 8, 13, 180, 180);
                e.Graphics.DrawArc(pen, cx - 7, cy - 4, 14, 14, 0, 180);
                e.Graphics.DrawLine(pen, cx, cy + 10, cx, cy + 13);
                e.Graphics.DrawLine(pen, cx - 4, cy + 13, cx + 4, cy + 13);
            }
        }

        protected override void Dispose(bool disposing) => base.Dispose(disposing);
    }
}
