using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace Satou.Desktop;

// C4.1: compact, bounded speech bubble, not a scrollable chat window.
// ChatPanel still owns every question, answer, preview and tool decision.
internal sealed class CapriAnswerBox : Form
{
    private readonly DockVisualStyle theme;
    private readonly Font messageFont = new("Segoe UI", 9f);
    private readonly Font expandFont = new("Segoe UI Symbol", 10f, FontStyle.Bold);
    private readonly Button expand;
    private readonly System.Windows.Forms.Timer expiry = new() { Interval = 400 };
    private readonly Action openHistory;
    private long finalAt = -1;
    private bool final;
    private int hideSeconds;
    private bool tailUp;
    private int tailCenterX;
    private string shownText = "";
    protected override bool ShowWithoutActivation => true;

    internal CapriAnswerBox(string dockTheme, int answerHideSeconds,
        Action showAllChat)
    {
        hideSeconds = answerHideSeconds;
        openHistory = showAllChat;
        theme = DockVisualStyle.ForTheme(
            dockTheme is "capricorn" or "cyberchip" ? dockTheme : "capricorn");
        Text = "Capri Speech Bubble";
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        TopMost = true;
        AutoScaleMode = AutoScaleMode.Dpi;
        ClientSize = new Size(CapriAnswerBubblePolicy.MinWidth,
            CapriAnswerBubblePolicy.MinHeight);
        BackColor = theme.ShellBase;
        ForeColor = theme.Text;
        SetStyle(ControlStyles.AllPaintingInWmPaint |
            ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint |
            ControlStyles.ResizeRedraw, true);

        expand = new Button {
            Text = "↗", AccessibleName = "Perluas jawaban di semua chat",
            FlatStyle = FlatStyle.Flat, UseVisualStyleBackColor = false,
            BackColor = theme.ButtonFill, ForeColor = theme.Text,
            Font = expandFont, Cursor = Cursors.Hand,
            Size = new Size(24, 21), TabStop = false, Visible = false
        };
        expand.FlatAppearance.BorderSize = 0;
        expand.FlatAppearance.MouseOverBackColor = theme.ButtonHover;
        expand.Click += (_, _) => openHistory();
        Controls.Add(expand);

        expiry.Tick += (_, _) => {
            if (CapriAnswerVisibilityPolicy.ShouldHide(
                Visible, final, finalAt, Environment.TickCount64,
                hideSeconds, Bounds.Contains(Control.MousePosition)))
                Hide();
        };
        expiry.Start();
        Resize += (_, _) => UpdateShape();
        UpdateShape();
    }

    internal void ApplyAnswer(string text, bool completed, bool isError,
        int autoHideSeconds)
    {
        hideSeconds = Math.Clamp(autoHideSeconds, 0, 300);
        // During streaming, the latest incoming words replace earlier ones
        // once the bubble reaches its cap. After completion, show the start
        // with an ellipsis and offer the full history via expand.
        var fit = CapriAnswerBubblePolicy.Measure(
            text, (value, width) => TextRenderer.MeasureText(
                value, messageFont, new Size(Math.Max(1, width), 10000),
                TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix |
                TextFormatFlags.NoPadding).Height, !completed);
        shownText = fit.Text;
        if (Size != fit.Size) ClientSize = fit.Size;
        expand.Visible = fit.Overflow;
        expand.AccessibleDescription = isError
            ? "Perluas pemberitahuan Capri" : "Lihat teks lengkap";
        PositionExpand();
        Invalidate();

        if (!completed)
        {
            final = false;
            finalAt = -1;
        }
        else if (!final)
        {
            final = true;
            finalAt = Environment.TickCount64;
        }
    }

    private void PositionExpand()
    {
        expand.Location = new Point(Width - expand.Width - 10,
            Height - CapriAnswerBubblePolicy.TailHeight - expand.Height - 5 +
            (tailUp ? CapriAnswerBubblePolicy.TailHeight : 0));
    }

    internal void UpdateHideSeconds(int seconds)
    {
        hideSeconds = Math.Clamp(seconds, 0, 300);
        // A user-adjusted timeout takes effect immediately for an already
        // visible final bubble, without changing its text or history.
        if (final) finalAt = Environment.TickCount64;
    }

    internal void RestartDisplay()
    {
        // Re-entering Capri reveals the most recent answer without changing
        // its canonical text, request ID or stream/completion status.
        if (final) finalAt = Environment.TickCount64;
    }

    internal void Follow(Rectangle visibleSprite, Rectangle workArea,
        Rectangle reservedHover = default)
    {
        var location = CapriChatPlacement.Answer(visibleSprite, Size,
            workArea, reservedHover);
        bool shouldPointUp = location.Y >= visibleSprite.Bottom;
        // Keep the tail aimed at Capri even when the bubble is clamped
        // against a left or right monitor edge.
        int targetCenter = Math.Clamp(
            visibleSprite.Left + visibleSprite.Width / 2 - location.X,
            22, Math.Max(22, Width - 22));
        if (tailUp != shouldPointUp || tailCenterX != targetCenter)
        {
            tailUp = shouldPointUp;
            tailCenterX = targetCenter;
            UpdateShape();
        }
        if (Location != location) Location = location;
    }

    internal void ShowAnswerNear(Rectangle visibleSprite, Rectangle workArea,
        Form owner, Rectangle reservedHover = default)
    {
        Follow(visibleSprite, workArea, reservedHover);
        if (!Visible) Show(owner);
    }

    private GraphicsPath BubbleShape()
    {
        // Square with small chamfered corners and one integrated 14px
        // pointer. The tail always faces the Capri visual silhouette.
        int w = Math.Max(2, Width - 1), h = Math.Max(2, Height - 1);
        const int cut = 8, tailHalf = 10;
        int center = tailCenterX > 0 ? tailCenterX : w / 2;
        int top = tailUp ? CapriAnswerBubblePolicy.TailHeight : 0;
        int bottom = tailUp ? h : h - CapriAnswerBubblePolicy.TailHeight;
        var points = new System.Collections.Generic.List<Point> {
            new(cut, top),
        };
        if (tailUp)
        {
            points.Add(new(center - tailHalf, top));
            points.Add(new(center, 0));
            points.Add(new(center + tailHalf, top));
        }
        points.Add(new(w - cut, top));
        points.Add(new(w, top + cut));
        points.Add(new(w, bottom - cut));
        points.Add(new(w - cut, bottom));
        if (!tailUp)
        {
            points.Add(new(center + tailHalf, bottom));
            points.Add(new(center, h));
            points.Add(new(center - tailHalf, bottom));
        }
        points.Add(new(cut, bottom));
        points.Add(new(0, bottom - cut));
        points.Add(new(0, top + cut));
        var shape = new GraphicsPath();
        shape.AddPolygon(points.ToArray());
        return shape;
    }

    private void UpdateShape()
    {
        if (Width < 2 || Height < 2) return;
        using var shape = BubbleShape();
        var old = Region;
        Region = new Region(shape);
        old?.Dispose();
        PositionExpand();
        Invalidate();
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
        using var shape = BubbleShape();
        using var fill = new SolidBrush(theme.ShellBase);
        using var border = new Pen(theme.Border, 1f);
        using var rail = new Pen(theme.RailPrimary, 1.6f);
        e.Graphics.FillPath(fill, shape);
        e.Graphics.DrawPath(border, shape);
        int top = tailUp ? CapriAnswerBubblePolicy.TailHeight : 0;
        e.Graphics.DrawLine(rail, 12, top + 3, Width - 13, top + 3);

        var textArea = new Rectangle(12, top + 10,
            Math.Max(1, Width - CapriAnswerBubblePolicy.HorizontalPadding),
            Math.Max(1, Height - CapriAnswerBubblePolicy.TailHeight -
                CapriAnswerBubblePolicy.VerticalPadding -
                (expand.Visible ? CapriAnswerBubblePolicy.ExpandRowHeight : 0)));
        TextRenderer.DrawText(e.Graphics, shownText, messageFont,
            textArea, theme.Text, TextFormatFlags.Top |
            TextFormatFlags.Left | TextFormatFlags.WordBreak |
            TextFormatFlags.NoPrefix | TextFormatFlags.NoPadding |
            TextFormatFlags.EndEllipsis);
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing)
        {
            expiry.Stop();
            expiry.Dispose();
            messageFont.Dispose();
            expandFont.Dispose();
        }
        base.Dispose(disposing);
    }
}
