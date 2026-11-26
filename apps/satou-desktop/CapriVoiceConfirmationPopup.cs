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
        int xLeft = avatar.Left - size.Width - 12;
        int xRight = avatar.Right + 12;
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
            (bubble.IsEmpty || !rectangle.IntersectsWith(bubble)) &&
            (dock.IsEmpty || !rectangle.IntersectsWith(dock));
        if (Clear(chosen)) return chosen.Location;
        // User rule: if the preferred avatar side hits the speech bubble,
        // place the four actions BELOW the bubble before trying another side.
        // If the dock blocks the fallback, use the available above position.
        if (!bubble.IsEmpty && chosen.IntersectsWith(bubble))
        {
            var below = Fit(bubble.Left, bubble.Bottom + 8);
            if (Clear(below)) return below.Location;
            var above = Fit(bubble.Left, bubble.Top - size.Height - 8);
            if (Clear(above)) return above.Location;
        }
        Rectangle opposite = chosen == left ? right : left;
        bool oppositeFits = chosen == left ? rightFits : leftFits;
        if (oppositeFits && Clear(opposite)) return opposite.Location;
        // The work area can be too small for all three floating surfaces;
        // clamp the control to the monitor rather than extending offscreen.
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
        Font = new Font("Segoe UI", 8.5f, FontStyle.Bold);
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
    private readonly TextBox editor;
    private readonly Button retry, edit, accept, cancel;
    private readonly Action<string, string> send;
    private readonly Action<string> onTranscriptChanged;
    private string committed = "";
    private string? pendingEdit;
    private bool editing;
    internal string PendingId { get; private set; } = "";
    protected override bool ShowWithoutActivation => false;

    // Ordinary review contains exactly four vertical actions — no heading,
    // transcript preview, status text, or menu panel. Text lives in the
    // already accepted Capri speech bubble.
    internal CapriVoiceConfirmationPopup(string dockTheme,
        Action<string, string> onAction, Action<string> showTranscript)
    {
        send = onAction;
        onTranscriptChanged = showTranscript;
        palette = DockVisualStyle.ForTheme(
            dockTheme is "capricorn" or "cyberchip" ? dockTheme : "capricorn");
        Text = "Capri · Voice Actions";
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        TopMost = true;
        AutoScaleMode = AutoScaleMode.Dpi;
        ClientSize = new Size(178, 170);
        BackColor = palette.ShellBase;
        ForeColor = palette.Text;
        Font = new Font("Segoe UI", 9f);
        DoubleBuffered = true;

        Button Make(string title, int y, bool subdued = false)
        {
            return new CapriVoiceActionButton(title, palette, subdued) {
                Location = new Point(8, y),
                Size = new Size(162, 35),
                AccessibleName = title
            };
        }

        retry = Make("Bicara Lagi", 8);
        edit = Make("Ketik Ulang", 48);
        accept = Make("Benar", 88);
        cancel = Make("Batal", 128, subdued: true);
        // Only displayed during edit mode. Four buttons remain in place; the
        // action panel grows temporarily instead of opening a second menu.
        editor = new TextBox {
            Multiline = true, ScrollBars = ScrollBars.Vertical,
            MaxLength = 500, BorderStyle = BorderStyle.FixedSingle,
            BackColor = palette.ShellShade, ForeColor = palette.Text,
            Font = new Font("Segoe UI", 9f),
            Location = new Point(8, 8), Size = new Size(162, 62),
            Visible = false, AccessibleName = "Perbaiki transkrip suara"
        };
        retry.Click += (_, _) => send("retry", "");
        cancel.Click += (_, _) => send("cancel", "");
        edit.Click += (_, _) =>
        {
            if (!editing)
            {
                editing = true;
                editor.Text = committed;
                editor.Visible = true;
                ResizeForEdit(true);
                editor.BringToFront();
                editor.Focus();
                editor.SelectAll();
                edit.Text = "Simpan Teks";
                accept.Enabled = false;
                return;
            }
            string value = editor.Text.Trim();
            if (value.Length == 0 || value.Length > 500)
            {
                editor.Focus();
                return;
            }
            // Do not permit Benar until the Python owner echoes the accepted
            // correction. Never implicitly approve the previous transcript.
            pendingEdit = value;
            editing = false;
            editor.Visible = false;
            ResizeForEdit(false);
            edit.Text = "Ketik Ulang";
            edit.Enabled = false;
            accept.Enabled = false;
            send("edit", value);
        };
        accept.Click += (_, _) =>
        {
            if (!editing && pendingEdit == null && committed.Length > 0)
                send("accept", "");
        };
        Controls.AddRange(new Control[] { editor, retry, edit, accept, cancel });
        Paint += (_, e) =>
        {
            using var border = new Pen(palette.ButtonBorder, 1f);
            using var accent = new Pen(palette.RailPrimary, 2f);
            e.Graphics.DrawRectangle(border, 1, 1, Width - 3, Height - 3);
            e.Graphics.DrawLine(accent, 6, 4, 39, 4);
            e.Graphics.DrawLine(accent, 6, 4, 6, 17);
        };
    }

    private void ResizeForEdit(bool expanded)
    {
        int offset = expanded ? 68 : 0;
        ClientSize = new Size(178, 170 + offset);
        retry.Top = 8 + offset;
        edit.Top = 48 + offset;
        accept.Top = 88 + offset;
        cancel.Top = 128 + offset;
    }

    internal void Present(string id, string transcript, Rectangle avatar,
        Rectangle work, Rectangle bubble, Rectangle dock = default)
    {
        if (PendingId != id)
        {
            PendingId = id;
            committed = transcript;
            pendingEdit = null;
            editing = false;
            editor.Visible = false;
            ResizeForEdit(false);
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
            if (!editing && text.Length > 0)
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
        editing = false;
        Hide();
    }
}
