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
    private Font messageFont = new("Segoe UI", 9f);
    private ChatPreferences appearance = ChatPreferences.Default;
    private string fullText = "";
    private bool contentCompleted;
    private bool contentError;
    private readonly Font expandFont = new("Segoe UI Symbol", 10f, FontStyle.Bold);
    private readonly Button expand;
    private readonly System.Windows.Forms.Timer expiry = new() { Interval = 400 };
    private readonly Action openHistory;
    private long finalAt = -1;
    private bool final;
    private int hideSeconds;
    private CapriBubbleTail tail = CapriBubbleTail.Down;
    private int tailCenterX;
    private int tailCenterY;
    private string shownText = "";
    protected override bool ShowWithoutActivation => true;

    internal CapriAnswerBox(string dockTheme, int answerHideSeconds,
        Action showAllChat, ChatPreferences? settings = null)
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
        if (settings != null) ApplyAppearance(settings);
    }

    // C5.1: appearance changes are presentation-only. Never modify
    // completion timestamps, stored chat messages, or tool permission state.
    internal void ApplyAppearance(ChatPreferences settings)
    {
        if (appearance.BubbleFontTenths != settings.BubbleFontTenths)
        {
            var old = messageFont;
            messageFont = new Font("Segoe UI", settings.BubbleFontTenths / 10f);
            old.Dispose();
        }
        bool dimensionsChanged =
            appearance.BubbleMinWidth != settings.BubbleMinWidth ||
            appearance.BubbleMaxWidth != settings.BubbleMaxWidth ||
            appearance.BubbleMinHeight != settings.BubbleMinHeight ||
            appearance.BubbleMaxHeight != settings.BubbleMaxHeight ||
            appearance.BubbleFontTenths != settings.BubbleFontTenths;
        appearance = settings;
        Opacity = settings.BubbleOpacityPercent / 100.0;
        hideSeconds = settings.AnswerHideSeconds;
        if (dimensionsChanged) Reflow();
        Invalidate();
    }

    private void Reflow()
    {
        // Streamed partials show latest text; final replies keep the opening
        // and reveal the canonical full response using the overflow button.
        var fit = CapriAnswerBubblePolicy.Measure(
            fullText, (value, width) => TextRenderer.MeasureText(
                value, messageFont,
                new Size(Math.Max(1, width -
                    (tail is CapriBubbleTail.Left or CapriBubbleTail.Right
                        ? CapriAnswerBubblePolicy.TailHeight : 0)), 10000),
                TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix |
                TextFormatFlags.NoPadding).Height,
            latestDuringStream: !contentCompleted,
            // Lateral tails consume 14px of the window's width; account
            // for that in measurement so text/expand never get clipped.
            minWidth: appearance.BubbleMinWidth,
            maxWidth: appearance.BubbleMaxWidth,
            minHeight: appearance.BubbleMinHeight,
            maxHeight: appearance.BubbleMaxHeight);
            maxWidth: appearance.BubbleMaxWidth,
            minHeight: appearance.BubbleMinHeight,
            maxHeight: appearance.BubbleMaxHeight);
        shownText = fit.Text;
        if (ClientSize != fit.Size) ClientSize = fit.Size;
        expand.Visible = fit.Overflow;
        expand.AccessibleDescription = contentError
            ? "Perluas pemberitahuan Capri" : "Lihat teks lengkap";
        PositionExpand();
        Invalidate();
    }

    internal void ApplyAnswer(string text, bool completed, bool isError,
        int autoHideSeconds)
    {
        hideSeconds = Math.Clamp(autoHideSeconds, 0, 300);
        fullText = text ?? "";
        contentCompleted = completed;
        contentError = isError;
        Reflow();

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
        int rightTail = tail == CapriBubbleTail.Right
            ? CapriAnswerBubblePolicy.TailHeight : 0;
        int bottomTail = tail == CapriBubbleTail.Down
            ? CapriAnswerBubblePolicy.TailHeight : 0;
        expand.Location = new Point(Width - expand.Width - 10 - rightTail,
            Height - bottomTail - expand.Height - 5);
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
        // Recompute after a change to tail direction. The text layout needs
        // a horizontal tail inset on left/right and a vertical one above/
        // below, but its content and completion clock must not change.
        for (int attempt = 0; attempt < 3; attempt++)
        {
            var location = CapriChatPlacement.Answer(visibleSprite, Size,
                workArea, reservedHover, appearance.BubblePreferredSide,
                appearance.BubbleGap);
            var bubbleBounds = new Rectangle(location, Size);
            var direction = CapriBubbleTailPolicy.Direction(
                bubbleBounds, visibleSprite);
            int centerX = CapriBubbleTailPolicy.HorizontalTip(
                bubbleBounds, visibleSprite);
            int centerY = CapriBubbleTailPolicy.VerticalTip(
                bubbleBounds, visibleSprite);
            bool orientationChanged = tail != direction;
            bool shapeChanged = orientationChanged ||
                tailCenterX != centerX || tailCenterY != centerY;
            tail = direction;
            tailCenterX = centerX;
            tailCenterY = centerY;
            if (orientationChanged)
            {
                Reflow();
                if (attempt < 2) continue;
            }
            // No repeated Region allocations during the 120ms follow tick
            // when Capri and the tail are already at the same position.
            if (shapeChanged) UpdateShape();
            if (Location != location) Location = location;
            return;
        }
    }

    internal void ShowAnswerNear(Rectangle visibleSprite, Rectangle workArea,
        Form owner, Rectangle reservedHover = default)
    {
        Follow(visibleSprite, workArea, reservedHover);
        if (!Visible) Show(owner);
    }

    private GraphicsPath BubbleShape()
    {
        // Four real speech-tail directions: down when above Capri, up
        // when below, right when the bubble sits left of Capri and left
        // when it sits to Capri's right.
        int w = Math.Max(2, Width - 1), h = Math.Max(2, Height - 1);
        const int cut = 8, tailHalf = 10;
        int inset = CapriAnswerBubblePolicy.TailHeight;
        int x0 = tail == CapriBubbleTail.Left ? inset : 0;
        int x1 = tail == CapriBubbleTail.Right ? w - inset : w;
        int y0 = tail == CapriBubbleTail.Up ? inset : 0;
        int y1 = tail == CapriBubbleTail.Down ? h - inset : h;
        int cx = tailCenterX > 0 ? tailCenterX : w / 2;
        int cy = tailCenterY > 0 ? tailCenterY : h / 2;
        var points = new System.Collections.Generic.List<Point> {
            new(x0 + cut, y0)
        };
        if (tail == CapriBubbleTail.Up)
        {
            points.Add(new(cx - tailHalf, y0));
            points.Add(new(cx, 0));
            points.Add(new(cx + tailHalf, y0));
        }
        points.Add(new(x1 - cut, y0));
        points.Add(new(x1, y0 + cut));
        if (tail == CapriBubbleTail.Right)
        {
            points.Add(new(x1, cy - tailHalf));
            points.Add(new(w, cy));
            points.Add(new(x1, cy + tailHalf));
        }
        points.Add(new(x1, y1 - cut));
        points.Add(new(x1 - cut, y1));
        if (tail == CapriBubbleTail.Down)
        {
            points.Add(new(cx + tailHalf, y1));
            points.Add(new(cx, h));
            points.Add(new(cx - tailHalf, y1));
        }
        points.Add(new(x0 + cut, y1));
        points.Add(new(x0, y1 - cut));
        if (tail == CapriBubbleTail.Left)
        {
            points.Add(new(x0, cy + tailHalf));
            points.Add(new(0, cy));
            points.Add(new(x0, cy - tailHalf));
        }
        points.Add(new(x0, y0 + cut));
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
        int inset = CapriAnswerBubblePolicy.TailHeight;
        int top = tail == CapriBubbleTail.Up ? inset : 0;
        int bottom = tail == CapriBubbleTail.Down ? inset : 0;
        int left = tail == CapriBubbleTail.Left ? inset : 0;
        int right = tail == CapriBubbleTail.Right ? inset : 0;
        e.Graphics.DrawLine(rail, 12 + left, top + 3,
            Width - 13 - right, top + 3);

        var textArea = new Rectangle(12 + left, top + 10,
            Math.Max(1, Width - CapriAnswerBubblePolicy.HorizontalPadding -
                left - right),
            Math.Max(1, Height - top - bottom -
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
