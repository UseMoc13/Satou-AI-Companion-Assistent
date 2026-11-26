using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace Satou.Desktop;

// Presentation-only, bounded placement; never moves the answer bubble.
internal static class CapriVoiceConfirmationPlacement
{
    internal static Point Choose(Rectangle avatar, Rectangle work,
        Rectangle bubble, Size size, Rectangle dock = default)
    {
        int xLeft = avatar.Left - size.Width - 8;
        int xRight = avatar.Right + 8;
        int y = avatar.Top + Math.Max(0, (avatar.Height - size.Height) / 2);
        Rectangle Fit(int x, int top) => new(
            Math.Clamp(x, work.Left, Math.Max(work.Left, work.Right - size.Width)),
            Math.Clamp(top, work.Top, Math.Max(work.Top, work.Bottom - size.Height)),
            size.Width, size.Height);
        // Prefer the side with more space. Never cover the existing bubble.
        Rectangle left = Fit(xLeft, y), right = Fit(xRight, y);
        bool leftFits = xLeft >= work.Left, rightFits = xRight + size.Width <= work.Right;
        Rectangle chosen = rightFits && !leftFits
            ? right : leftFits ? left : right;
        bool Clear(Rectangle rectangle) =>
            !rectangle.IntersectsWith(avatar) &&
            (bubble.IsEmpty || !rectangle.IntersectsWith(bubble)) &&
            (dock.IsEmpty || !rectangle.IntersectsWith(dock));
        if (Clear(chosen)) return chosen.Location;
        // User rule: if the preferred avatar side hits the speech bubble,
        // place the four actions BELOW the bubble before trying another side.
        // If the dock blocks the fallback, use the available above position.
        if (!bubble.IsEmpty && chosen.IntersectsWith(bubble))
        {
            // Try the avatar's flanks at the bubble-bottom height first.
            // Centered below-bubble placement often covers Capri's body.
            int preferredX = leftFits ? xLeft : xRight;
            int alternateX = rightFits ? xRight : xLeft;
            foreach (int x in new[] { preferredX, alternateX,
                avatar.Left + (avatar.Width - size.Width) / 2 })
            {
                var below = Fit(x, bubble.Bottom + 6);
                if (Clear(below)) return below.Location;
            }
            foreach (int x in new[] { preferredX, alternateX })
            {
                var above = Fit(x, bubble.Top - size.Height - 6);
                if (Clear(above)) return above.Location;
            }
        }
        Rectangle opposite = chosen == left ? right : left;
        bool oppositeFits = chosen == left ? rightFits : leftFits;
        if (oppositeFits && Clear(opposite)) return opposite.Location;
        // Search nearby safe rows before the final bounded fallback. A dock
        // can occupy the entire preferred flank below the bubble, so simply
        // returning 'chosen' would put all four buttons behind that dock.
        // Candidate order keeps actions near the avatar and avoids jumping
        // to the opposite monitor edge unless no nearby slot is available.
        int[] xs = { xLeft, xRight,
            avatar.Left + (avatar.Width - size.Width) / 2,
            bubble.IsEmpty ? avatar.Left : bubble.Left,
            work.Left, work.Right - size.Width };
        int[] ys = { y,
            bubble.IsEmpty ? avatar.Bottom + 6 : bubble.Bottom + 6,
            bubble.IsEmpty ? avatar.Top - size.Height - 6 :
                             bubble.Top - size.Height - 6,
            dock.IsEmpty ? avatar.Top - size.Height - 6 :
                           dock.Top - size.Height - 6,
            dock.IsEmpty ? avatar.Bottom + 6 : dock.Bottom + 6,
            work.Top, work.Bottom - size.Height };
        Rectangle? best = null;
        long bestDistance = long.MaxValue;
        foreach (int x in xs)
        foreach (int candidateY in ys)
        {
            var candidate = Fit(x, candidateY);
            if (!Clear(candidate)) continue;
            long dx = candidate.Left + candidate.Width / 2 -
                      (avatar.Left + avatar.Width / 2);
            long dy = candidate.Top + candidate.Height / 2 -
                      (avatar.Top + avatar.Height / 2);
            long distance = dx * dx + dy * dy;
            if (distance < bestDistance)
            {
                best = candidate;
                bestDistance = distance;
            }
        }
        if (best.HasValue) return best.Value.Location;
        // Extremely constrained monitors: stay on screen rather than create
        // offscreen controls. Visual QA should inspect this last resort.
        return chosen.Location;
    }
}

// Dock-inspired, clipped-corner button without a Windows-native border.
internal sealed class CapriVoiceActionButton : Button
{
    private readonly DockVisualStyle colors;
    private readonly bool subdued;
    private bool hovered;

    internal CapriVoiceActionButton(string label, DockVisualStyle palette,
        bool isCancel = false)
    {
        colors = palette;
        subdued = isCancel;
        Text = label;
        Cursor = Cursors.Hand;
        TabStop = true;
        Font = new Font("Segoe UI", 7.75f, FontStyle.Bold);
        FlatStyle = FlatStyle.Flat;
        FlatAppearance.BorderSize = 0;
        BackColor = palette.ShellBase;
        ForeColor = palette.Text;
        SetStyle(ControlStyles.AllPaintingInWmPaint |
            ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint, true);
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
        int w = Width - 1, h = Height - 1, cut = 7;
        Point[] clipped = {
            new(0, 0), new(w - cut, 0), new(w, cut),
            new(w, h), new(cut, h), new(0, h - cut)
        };
        using var shape = new GraphicsPath();
        shape.AddPolygon(clipped);
        using var fill = new SolidBrush(!Enabled ? colors.ShellShade :
            hovered ? colors.ButtonHover :
            subdued ? colors.ShellShade : colors.ButtonFill);
        using var edge = new Pen(subdued ? colors.Border : colors.ButtonBorder, 1.25f);
        e.Graphics.FillPath(fill, shape);
        e.Graphics.DrawPath(edge, shape);
        using var rail = new Pen(subdued ? colors.RailSecondary : colors.RailPrimary, 2f);
        e.Graphics.DrawLine(rail, 4, 5, 4, h - cut - 2);
        TextRenderer.DrawText(e.Graphics, Text, Font,
            new Rectangle(8, 1, Math.Max(0, Width - 16), Math.Max(0, Height - 2)),
            Enabled ? colors.Text : colors.Border,
            TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter |
            TextFormatFlags.SingleLine | TextFormatFlags.NoPrefix);
    }
}

internal sealed class CapriVoiceConfirmationPopup : Form
{
    private readonly DockVisualStyle palette;
    private readonly Button retry, edit, accept, cancel;
    private readonly Action<string> openCorrection;
    private readonly Action<string, string> send;
    private readonly Action<string> onTranscriptChanged;
    private string committed = "";
    private string? pendingEdit;
    internal string Transcript => committed;
    internal string PendingId { get; private set; } = "";
    protected override bool ShowWithoutActivation => false;

    // Ordinary review contains exactly four vertical actions — no heading,
    // transcript preview, status text, or menu panel. Text lives in the
    // already accepted Capri speech bubble.
    internal CapriVoiceConfirmationPopup(string dockTheme,
        Action<string, string> onAction, Action<string> showTranscript,
        Action<string> requestCorrection)
    {
        send = onAction;
        onTranscriptChanged = showTranscript;
        openCorrection = requestCorrection;
        palette = DockVisualStyle.ForTheme(
            dockTheme is "capricorn" or "cyberchip" ? dockTheme : "capricorn");
        Text = "Capri · Voice Actions";
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        TopMost = true;
        AutoScaleMode = AutoScaleMode.Dpi;
        ClientSize = new Size(144, 134);
        BackColor = palette.ShellBase;
        ForeColor = palette.Text;
        Font = new Font("Segoe UI", 8f);
        DoubleBuffered = true;

        Button Make(string title, int y, bool subdued = false)
        {
            return new CapriVoiceActionButton(title, palette, subdued) {
                Location = new Point(6, y),
                Size = new Size(132, 28),
                AccessibleName = title
            };
        }

        retry = Make("Bicara Lagi", 5);
        edit = Make("Ketik Ulang", 37);
        accept = Make("Benar", 69);
        cancel = Make("Batal", 101, subdued: true);
        retry.Click += (_, _) => send("retry", "");
        cancel.Click += (_, _) => send("cancel", "");
        // Exactly the same Quick Input as the avatar's short right-click.
        edit.Click += (_, _) =>
        {
            if (pendingEdit == null) openCorrection(committed);
        };
        accept.Click += (_, _) =>
        {
            if (pendingEdit == null && committed.Length > 0)
                send("accept", "");
        };
        Controls.AddRange(new Control[] { retry, edit, accept, cancel });
        Paint += (_, e) =>
        {
            using var border = new Pen(palette.ButtonBorder, 1f);
            using var accent = new Pen(palette.RailPrimary, 2f);
            e.Graphics.DrawRectangle(border, 1, 1, Width - 3, Height - 3);
            e.Graphics.DrawLine(accent, 6, 4, 39, 4);
            e.Graphics.DrawLine(accent, 6, 4, 6, 17);
        };
    }

    // Called only after the existing Quick Input sends the validated correction.
    internal void BeginCorrection(string value)
    {
        pendingEdit = value;
        edit.Enabled = false;
        accept.Enabled = false;
    }

    internal void Present(string id, string transcript, Rectangle avatar,
        Rectangle work, Rectangle bubble, Rectangle dock = default)
    {
        if (PendingId != id)
        {
            PendingId = id;
            committed = transcript;
            pendingEdit = null;
            edit.Text = "Ketik Ulang";
            edit.Enabled = true;
            accept.Enabled = transcript.Length > 0;
        }
        Follow(avatar, work, bubble, dock);
        if (!Visible) Show();
    }

    internal void AcknowledgeEdit(string text)
    {
        if (PendingId.Length == 0) return;
        if (pendingEdit == null)
        {
            if (text.Length > 0)
            {
                committed = text;
                accept.Enabled = true;
                onTranscriptChanged(text);
            }
            return;
        }
        string normalized = string.Join(" ", pendingEdit.Split(
            (char[]?)null, StringSplitOptions.RemoveEmptyEntries));
        if (normalized != text) return;
        committed = text;
        pendingEdit = null;
        edit.Enabled = true;
        accept.Enabled = true;
        onTranscriptChanged(text);
    }

    internal void Follow(Rectangle avatar, Rectangle work, Rectangle bubble,
        Rectangle dock = default)
    {
        if (Visible || PendingId.Length > 0)
            Location = CapriVoiceConfirmationPlacement.Choose(
                avatar, work, bubble, Size, dock);
    }

    internal void Dismiss()
    {
        PendingId = "";
        pendingEdit = null;
        Hide();
    }
}
