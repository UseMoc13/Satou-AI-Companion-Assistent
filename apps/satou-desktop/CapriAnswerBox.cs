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
    private readonly Font expandFont = new("Segoe UI Symbol", 8f, FontStyle.Bold);
    private readonly Button expand;
    private readonly System.Windows.Forms.Timer expiry = new() { Interval = 400 };
    private bool expanded;
    private Rectangle lastVisibleSprite;
    private Rectangle lastWorkArea;
    private Rectangle lastReservedHover;
    private long finalAt = -1;
    private bool final;
    private int hideSeconds;
    // UI-only lifecycle: never clear ChatPanel's canonical response.
    internal bool AutoCleared { get; private set; }
    private CapriBubbleTail tail = CapriBubbleTail.Down;
    private int tailCenterX;
    private int tailCenterY;
    private string shownText = "";
    protected override bool ShowWithoutActivation => true;

    internal CapriAnswerBox(string dockTheme, int answerHideSeconds,
        Action showAllChat, ChatPreferences? settings = null)
    {
        hideSeconds = answerHideSeconds;
        // The expand button is now local to this bubble. Keep the constructor
        // callback for existing callers; the hover All Chat button remains separate.
        _ = showAllChat;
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
            Text = "↗", AccessibleName = "Perbesar bubble jawaban Capri",
            FlatStyle = FlatStyle.Flat, UseVisualStyleBackColor = false,
            BackColor = theme.ButtonFill, ForeColor = theme.Text,
            Font = expandFont, Cursor = Cursors.Hand,
            Size = new Size(16, 15), TabStop = false, Visible = false
        };
        expand.FlatAppearance.BorderSize = 0;
        expand.FlatAppearance.MouseOverBackColor = theme.ButtonHover;
        expand.Click += (_, _) => ToggleExpanded();
        Controls.Add(expand);

        expiry.Tick += (_, _) => {
            if (CapriAnswerVisibilityPolicy.ShouldHide(
                Visible, final, finalAt, Environment.TickCount64,
                hideSeconds, Bounds.Contains(Control.MousePosition)))
                ClearExpiredAnswer();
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
        // Compact and expanded both display only the current final paragraph.
        // Full canonical response remains in ChatPanel, never truncated here.
        string paragraph = CapriAnswerBubblePolicy.LatestParagraph(fullText);
        int maxWidth = expanded
            ? Math.Min(660, Math.Max(appearance.BubbleMaxWidth,
                (lastWorkArea.IsEmpty ? 900 : lastWorkArea.Width) - 24))
            : appearance.BubbleMaxWidth;
        int maxHeight = expanded
            ? Math.Min(480, Math.Max(appearance.BubbleMaxHeight,
                (lastWorkArea.IsEmpty ? 720 : lastWorkArea.Height) - 34))
            : appearance.BubbleMaxHeight;
        // An expanded answer should be visibly wider, not the old narrow
        // 168px column stretching toward the taskbar. Stay monitor-bounded.
        int minWidth = expanded
            ? Math.Min(maxWidth, Math.Max(320, appearance.BubbleMaxWidth + 80))
            : appearance.BubbleMinWidth;
        const TextFormatFlags wordFlags = TextFormatFlags.SingleLine |
            TextFormatFlags.NoPadding | TextFormatFlags.NoPrefix;
        int WordWidth(string value) => TextRenderer.MeasureText(
            value, messageFont, new Size(10000, 1000), wordFlags).Width;
        int lineHeight = TextRenderer.MeasureText(
            "Ag", messageFont, new Size(10000, 1000), wordFlags).Height;
        var fit = CapriAnswerBubblePolicy.Measure(
            paragraph, (value, width) => CapriJustifiedTextLayout.MeasureHeight(
                value, Math.Max(1, width -
                    (tail is CapriBubbleTail.Left or CapriBubbleTail.Right
                        ? CapriAnswerBubblePolicy.TailHeight : 0)),
                lineHeight, WordWidth),
            latestDuringStream: !contentCompleted,
            minWidth: minWidth,
            maxWidth: maxWidth,
            minHeight: appearance.BubbleMinHeight,
            maxHeight: maxHeight,
            expanded: expanded);
        shownText = fit.Text;
        bool footer = fit.Overflow || expanded;
        // Reserve room for the connected lower-right expand tab while
        // preserving the tail, reading area and avatar placement.
        var targetSize = new Size(fit.Size.Width, fit.Size.Height +
            (footer ? CapriAnswerBubblePolicy.FooterHeight : 0));
        if (ClientSize != targetSize) ClientSize = targetSize;
        expand.Visible = footer;
        expand.Text = expanded ? "↙" : "↗";
        expand.AccessibleName = expanded
            ? "Kecilkan bubble jawaban Capri" : "Perbesar bubble jawaban Capri";
        expand.AccessibleDescription = contentError
            ? "Ubah ukuran bubble pemberitahuan Capri"
            : "Perbesar atau kecilkan bubble tanpa membuka chat lama";
        PositionExpand();
        UpdateShape();
    }

    private void ToggleExpanded()
    {
        expanded = !expanded;
        Reflow();
        if (!lastWorkArea.IsEmpty)
            Follow(lastVisibleSprite, lastWorkArea, lastReservedHover);
        if (final) finalAt = Environment.TickCount64;
    }

    internal void ApplyAnswer(string text, bool completed, bool isError,
        int autoHideSeconds)
    {
        hideSeconds = Math.Clamp(autoHideSeconds, 0, 600);
        AutoCleared = false;
        // A genuinely new answer starts in compact mode; hovering/reopening
        // the completed answer must not unexpectedly collapse an open bubble.
        if (!completed && contentCompleted) expanded = false;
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

    // C6.8.2: temporary voice-review use of the SAME accepted bubble.
    // Full review is expanded for readability, never written to Chat history.
    // Normal answer geometry remains unchanged outside review mode.
    // G23.3n: listening is a short status, not a long voice review.
    // Keep normal replies and full transcription review layout unchanged.
    internal void ApplyGestureListening(int autoHideSeconds)
    {
        expanded = false;
        ApplyAnswer("Sedang Mendengar...", false, false, autoHideSeconds);
    }

    internal void ApplyVoiceReview(string dialogue, int autoHideSeconds)
    {
        ApplyAnswer(dialogue, false, false, autoHideSeconds);
        expanded = true;
        Reflow();
    }

    internal void FinishVoiceReview()
    {
        expanded = false;
        Reflow();
    }

    // A connected corner tab overlaps the body edge, unlike C5.4's
    // floating button with a fully transparent strip below the bubble.
    private Rectangle ExpandTabBounds()
    {
        if (!expand.Visible) return Rectangle.Empty;
        int sideTail = tail == CapriBubbleTail.Right
            ? CapriAnswerBubblePolicy.TailHeight : 0;
        int downTail = tail == CapriBubbleTail.Down
            ? CapriAnswerBubblePolicy.TailHeight : 0;
        return CapriAnswerBubblePolicy.ConnectedExpandTab(
            ClientSize, sideTail, downTail);
    }

    private GraphicsPath ExpandTabShape()
    {
        var tab = ExpandTabBounds();
        var shape = new GraphicsPath();
        if (tab.IsEmpty) return shape;
        const int cut = 5;
        shape.AddPolygon(new[] {
            new Point(tab.Left, tab.Top),
            new Point(tab.Right - 1, tab.Top),
            new Point(tab.Right - 1, tab.Bottom - cut - 1),
            new Point(tab.Right - cut - 1, tab.Bottom - 1),
            new Point(tab.Left + cut, tab.Bottom - 1),
            new Point(tab.Left, tab.Bottom - cut - 1)
        });
        return shape;
    }

    private void PositionExpand()
    {
        if (!expand.Visible) return;
        var tab = ExpandTabBounds();
        expand.Location = new Point(
            tab.Left + Math.Max(0, (tab.Width - expand.Width) / 2),
            tab.Top + Math.Max(0, (tab.Height - expand.Height) / 2) + 1);
    }

    internal void UpdateHideSeconds(int seconds)
    {
        hideSeconds = Math.Clamp(seconds, 0, 600);
        // Owner's changed duration starts now for the currently visible
        // final answer; no hover-driven reset and no old-answer revival.
        if (final && Visible) finalAt = Environment.TickCount64;
    }

    private void ClearExpiredAnswer()
    {
        // Retire ONLY this ephemeral visual projection. The canonical
        // answer is preserved in ChatPanel / All Chat.
        if (!final) return;
        Hide();
        AutoCleared = true;
        fullText = "";
        shownText = "";
        contentCompleted = false;
        contentError = false;
        final = false;
        finalAt = -1;
        expanded = false;
    }

    internal void Follow(Rectangle visibleSprite, Rectangle workArea,
        Rectangle reservedHover = default)
    {
        lastVisibleSprite = visibleSprite;
        lastWorkArea = workArea;
        lastReservedHover = reservedHover;
        // Reflow can change size once the side tail and footer are known.
        // Use the placement-selected direction instead of re-inferring from
        // possibly overlapping visible-alpha bounds.
        for (int attempt = 0; attempt < 4; attempt++)
        {
            var placement = CapriChatPlacement.AnswerWithTail(visibleSprite,
                Size, workArea, reservedHover, appearance.BubblePreferredSide,
                appearance.BubbleGap);
            var location = placement.Location;
            var bubbleBounds = new Rectangle(location, Size);
            var bubbleBody = new Rectangle(location, new Size(Size.Width,
                Size.Height - (expand.Visible
                    ? CapriAnswerBubblePolicy.FooterHeight : 0)));
            var direction = placement.Tail;
            int centerX = CapriBubbleTailPolicy.HorizontalTip(
                bubbleBounds, visibleSprite);
            // The speech tail must terminate on the painted body edge,
            // never in the separate expand-footer strip.
            int centerY = CapriBubbleTailPolicy.VerticalTip(
                bubbleBody, visibleSprite);
            bool orientationChanged = tail != direction;
            bool shapeChanged = orientationChanged ||
                tailCenterX != centerX || tailCenterY != centerY;
            tail = direction;
            tailCenterX = centerX;
            tailCenterY = centerY;
            if (orientationChanged)
            {
                Reflow();
                if (attempt < 3) continue;
            }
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
        int w = Math.Max(2, Width - 1);
        int h = Math.Max(2, Height -
            (expand.Visible ? CapriAnswerBubblePolicy.FooterHeight : 0) - 1);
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
        PositionExpand();
        using var shape = BubbleShape();
        var old = Region;
        var region = new Region(shape);
        if (expand.Visible)
        {
            using var tab = ExpandTabShape();
            region.Union(tab);
        }
        Region = region;
        old?.Dispose();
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
        // Draw a real attached tab, not a detached floating icon.
        if (expand.Visible)
        {
            using var tab = ExpandTabShape();
            using var tabFill = new SolidBrush(theme.ButtonFill);
            e.Graphics.FillPath(tabFill, tab);
            e.Graphics.DrawPath(border, tab);
        }
        int inset = CapriAnswerBubblePolicy.TailHeight;
        int top = tail == CapriBubbleTail.Up ? inset : 0;
        int bottom = tail == CapriBubbleTail.Down ? inset : 0;
        int left = tail == CapriBubbleTail.Left ? inset : 0;
        int right = tail == CapriBubbleTail.Right ? inset : 0;
        e.Graphics.DrawLine(rail, 12 + left, top + 3,
            Width - 13 - right, top + 3);

        // Text pixels must follow the same inset contract used by
        // CapriAnswerBubblePolicy.Measure: 10px on top, 8px on bottom.
        // Footer and triangular tail have their own areas and never
        // steal additional text height in overflow/expanded mode.
        var textArea = new Rectangle(
            12 + left, top + CapriAnswerBubblePolicy.TextTopPadding,
            Math.Max(1, Width - CapriAnswerBubblePolicy.HorizontalPadding -
                left - right),
            Math.Max(1, Height -
                (expand.Visible ? CapriAnswerBubblePolicy.FooterHeight : 0) -
                top - bottom - CapriAnswerBubblePolicy.VerticalPadding));
        CapriJustifiedTextLayout.Draw(e.Graphics, shownText, messageFont,
            theme.Text, textArea);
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
