using System;
using System.Drawing;
using System.Windows.Forms;

namespace Satou.Desktop;

// Presentation-only, bounded placement; never moves the answer bubble.
internal static class CapriVoiceConfirmationPlacement
{
    internal static Point Choose(Rectangle avatar, Rectangle work,
        Rectangle bubble, Size size)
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
        Rectangle chosen = rightFits && (!leftFits || bubble.IntersectsWith(left))
            ? right : leftFits ? left : right;
        if (!bubble.IsEmpty && chosen.IntersectsWith(bubble))
        {
            // Requested fallback: below speech bubble, then clamp to monitor.
            var below = Fit(bubble.Left, bubble.Bottom + 8);
            if (!below.IntersectsWith(bubble)) return below.Location;
            // Tiny work area: choose the least-colliding side or above bubble.
            var above = Fit(bubble.Left, bubble.Top - size.Height - 8);
            if (!above.IntersectsWith(bubble)) return above.Location;
            chosen = left.IntersectsWith(bubble) && !right.IntersectsWith(bubble)
                ? right : left;
        }
        return chosen.Location;
    }
}

internal sealed class CapriVoiceConfirmationPopup : Form
{
    private readonly DockVisualStyle palette;
    private readonly RichTextBox message;
    private readonly TextBox editor;
    private readonly Label status;
    private readonly Button retry, edit, accept, cancel;
    private readonly Action<string, string> send;
    private string committed = "";
    private string? pendingEdit;
    private bool editing;
    internal string PendingId { get; private set; } = "";
    protected override bool ShowWithoutActivation => false;

    internal CapriVoiceConfirmationPopup(string dockTheme, Action<string, string> onAction)
    {
        send = onAction;
        palette = DockVisualStyle.ForTheme(
            dockTheme is "capricorn" or "cyberchip" ? dockTheme : "capricorn");
        Text = "Capri · Konfirmasi Suara";
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        TopMost = true;
        ClientSize = new Size(258, 344);
        BackColor = palette.ShellBase;
        ForeColor = palette.Text;
        Font = new Font("Segoe UI", 9f);
        Padding = new Padding(13);
        DoubleBuffered = true;
        var header = new Label {
            Text = "CAPRI  /  VOICE CHECK", Location = new Point(16, 13),
            Size = new Size(224, 23), ForeColor = palette.RailPrimary,
            Font = new Font("Segoe UI", 9f, FontStyle.Bold)
        };
        // A natural dialogue message, not a separate transcript preview card.
        // The entire utterance is readable by scrolling inside this borderless
        // text area, so approval never depends on a silently truncated string.
        message = new RichTextBox {
            Location = new Point(15, 44), Size = new Size(228, 93),
            ReadOnly = true, BorderStyle = BorderStyle.None,
            BackColor = palette.ShellBase, ForeColor = palette.Text,
            Font = new Font("Segoe UI", 9f), ScrollBars = RichTextBoxScrollBars.Vertical,
            DetectUrls = false, TabStop = false, ShortcutsEnabled = false
        };
        editor = new TextBox {
            Location = new Point(15, 44), Size = new Size(228, 93),
            Visible = false, Multiline = true, ScrollBars = ScrollBars.Vertical,
            MaxLength = 500, BackColor = palette.ShellShade,
            ForeColor = palette.Text, BorderStyle = BorderStyle.FixedSingle
        };
        status = new Label {
            Text = "Pilih satu tindakan di bawah.", Location = new Point(15, 144),
            Size = new Size(228, 27), ForeColor = palette.RailSecondary,
            Font = new Font("Segoe UI", 8f)
        };
        Button Make(string label, int y, bool caution = false)
        {
            var button = new Button {
                Text = label, Location = new Point(15, y),
                Size = new Size(228, 34), FlatStyle = FlatStyle.Flat,
                BackColor = caution ? palette.ShellShade : palette.ButtonFill,
                ForeColor = palette.Text, Font = new Font("Segoe UI", 9f),
                Cursor = Cursors.Hand, UseVisualStyleBackColor = false
            };
            button.FlatAppearance.BorderColor =
                caution ? palette.Border : palette.ButtonBorder;
            button.FlatAppearance.BorderSize = 1;
            button.FlatAppearance.MouseOverBackColor = palette.ButtonHover;
            return button;
        }
        retry = Make("Bicara Lagi", 176);
        edit = Make("Ketik Ulang", 214);
        accept = Make("Benar", 252);
        cancel = Make("Batal", 290, caution: true);
        retry.Click += (_, _) => send("retry", "");
        cancel.Click += (_, _) => send("cancel", "");
        edit.Click += (_, _) =>
        {
            if (!editing)
            {
                editing = true;
                message.Visible = false;
                editor.Text = committed;
                editor.Visible = true;
                editor.BringToFront();
                editor.Focus();
                editor.SelectAll();
                edit.Text = "Simpan Teks";
                status.Text = "Ubah teks, kemudian simpan.";
                accept.Enabled = false;
                return;
            }
            var value = editor.Text.Trim();
            if (string.IsNullOrWhiteSpace(value) || value.Length > 500)
            {
                status.Text = "Isi teks yang benar terlebih dahulu.";
                return;
            }
            pendingEdit = value;
            editing = false;
            editor.Visible = false;
            message.Visible = true;
            edit.Text = "Ketik Ulang";
            edit.Enabled = false;
            accept.Enabled = false;
            status.Text = "Memeriksa koreksi...";
            send("edit", value);
        };
        accept.Click += (_, _) =>
        {
            if (!editing && pendingEdit == null && committed.Length > 0)
                send("accept", "");
        };
        Controls.AddRange(new Control[] {
            header, message, editor, status, retry, edit, accept, cancel
        });
        Paint += (_, e) =>
        {
            using var rail = new Pen(palette.RailPrimary, 2f);
            using var frame = new Pen(palette.ButtonBorder, 1f);
            e.Graphics.DrawLine(rail, 9, 5, 63, 5);
            e.Graphics.DrawLine(rail, 9, 5, 9, 28);
            e.Graphics.DrawRectangle(frame, 1, 1, Width - 3, Height - 3);
            e.Graphics.DrawLine(frame, 15, 169, Width - 15, 169);
        };
    }

    internal void Present(string id, string transcript, string dialogue,
        Rectangle avatar, Rectangle work, Rectangle bubble)
    {
        if (PendingId != id)
        {
            PendingId = id;
            committed = transcript;
            pendingEdit = null;
            editing = false;
            editor.Visible = false;
            message.Visible = true;
            message.Text = dialogue;
            message.SelectionStart = 0;
            message.ScrollToCaret();
            status.Text = transcript.Length == 0
                ? "Tak ada ucapan terdeteksi."
                : "Pilih satu tindakan di bawah.";
            edit.Text = "Ketik Ulang";
            edit.Enabled = true;
            accept.Enabled = transcript.Length > 0;
        }
        Follow(avatar, work, bubble);
        if (!Visible) Show();
    }

    internal void AcknowledgeEdit(string text)
    {
        if (PendingId.Length == 0) return;
        if (pendingEdit == null)
        {
            // Terminal F7 remains a supported fallback.
            if (!editing && text.Length > 0)
            {
                committed = text;
                message.Text = "Kalimat yang sudah dikoreksi:\n\n“" + text + "”";
                accept.Enabled = true;
            }
            return;
        }
        string normalized = string.Join(" ", pendingEdit.Split(
            (char[]?)null, StringSplitOptions.RemoveEmptyEntries));
        if (normalized != text) return;
        committed = text;
        pendingEdit = null;
        message.Text = "Oke, ini hasil koreksinya:\n\n“" + text + "”";
        status.Text = "Tekan Benar untuk mengirim.";
        edit.Enabled = true;
        accept.Enabled = true;
    }

    internal void Follow(Rectangle avatar, Rectangle work, Rectangle bubble)
    {
        if (Visible || PendingId.Length > 0)
            Location = CapriVoiceConfirmationPlacement.Choose(
                avatar, work, bubble, Size);
    }

    internal void Dismiss()
    {
        PendingId = "";
        pendingEdit = null;
        editing = false;
        Hide();
    }
}
