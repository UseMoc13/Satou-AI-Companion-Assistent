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
    private readonly TextBox transcript;
    private readonly Button retry;
    private readonly Button edit;
    private readonly Button accept;
    private readonly Label hint;
    private readonly Action<string, string> send;
    private string committed = "";
    private bool editing;
    private string? pendingEdit;
    internal string PendingId { get; private set; } = "";
    protected override bool ShowWithoutActivation => false;

    internal CapriVoiceConfirmationPopup(string dockTheme,
        Action<string, string> onAction)
    {
        send = onAction;
        var palette = DockVisualStyle.ForTheme(
            dockTheme is "capricorn" or "cyberchip" ? dockTheme : "capricorn");
        Text = "Capri · Konfirmasi Suara";
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        TopMost = true;
        ClientSize = new Size(244, 295);
        BackColor = palette.ShellBase;
        ForeColor = palette.Text;
        Font = new Font("Segoe UI", 9f);
        Padding = new Padding(12);
        var heading = new Label {
            Text = "CAPRI  /  VOICE REVIEW", Location = new Point(12, 11),
            Size = new Size(220, 23), ForeColor = palette.Text,
            Font = new Font("Segoe UI", 9f, FontStyle.Bold)
        };
        transcript = new TextBox {
            Location = new Point(12, 39), Size = new Size(220, 78),
            Multiline = true, ScrollBars = ScrollBars.Vertical,
            ReadOnly = true, MaxLength = 500, BackColor = palette.ButtonFill,
            ForeColor = palette.Text, BorderStyle = BorderStyle.FixedSingle,
            TabStop = false
        };
        hint = new Label {
            Text = "Periksa teks sebelum mengirim.",
            Location = new Point(12, 121), Size = new Size(220, 32),
            ForeColor = palette.Text, Font = new Font("Segoe UI", 8f)
        };
        Button Make(string label, int y)
        {
            var button = new Button {
                Text = label, Location = new Point(12, y),
                Size = new Size(220, 37), FlatStyle = FlatStyle.Flat,
                BackColor = palette.ButtonFill, ForeColor = palette.Text,
                Cursor = Cursors.Hand, UseVisualStyleBackColor = false
            };
            button.FlatAppearance.BorderColor = palette.ButtonHover;
            button.FlatAppearance.MouseOverBackColor = palette.ButtonHover;
            return button;
        }
        retry = Make("Bicara Lagi", 157);
        edit = Make("Ketik Ulang", 201);
        accept = Make("Benar", 245);
        retry.Click += (_, _) => send("retry", "");
        edit.Click += (_, _) =>
        {
            if (!editing)
            {
                editing = true;
                transcript.ReadOnly = false;
                transcript.TabStop = true;
                hint.Text = "Ketik teks, lalu tekan Ketik Ulang lagi untuk menyimpan.";
                transcript.Focus();
                transcript.SelectAll();
                accept.Enabled = false;
                return;
            }
            var value = transcript.Text.Trim();
            if (value.Length == 0 || value.Length > 500)
            {
                hint.Text = "Teks harus diisi sebelum konfirmasi.";
                return;
            }
            // Do not enable Benar until the authoritative Python engine has
            // echoed the validated edit. Otherwise a rejected edit could
            // approve the old transcript without the user's knowledge.
            pendingEdit = value;
            editing = false;
            transcript.ReadOnly = true;
            transcript.TabStop = false;
            accept.Enabled = false;
            hint.Text = "Memvalidasi teks...";
            send("edit", value);
        };
        accept.Click += (_, _) => {
            if (!editing && committed.Length > 0) send("accept", "");
        };
        Controls.AddRange(new Control[] { heading, transcript, hint, retry, edit, accept });
        Paint += (_, e) =>
        {
            using var pen = new Pen(palette.ButtonHover, 1.5f);
            e.Graphics.DrawRectangle(pen, 1, 1, Width - 3, Height - 3);
        };
    }

    internal void Present(string id, string text, Rectangle avatar,
        Rectangle work, Rectangle bubble)
    {
        if (PendingId != id)
        {
            PendingId = id;
            committed = text;
            pendingEdit = null;
            editing = false;
            transcript.ReadOnly = true;
            transcript.TabStop = false;
            transcript.Text = string.IsNullOrWhiteSpace(text)
                ? "" : text;
            hint.Text = committed.Length == 0
                ? "Suara belum terbaca. Bicara Lagi atau Ketik Ulang."
                : "Periksa teks sebelum mengirim.";
            accept.Enabled = committed.Length != 0;
        }
        Follow(avatar, work, bubble);
        if (!Visible) Show();
    }

    internal void AcknowledgeEdit(string text)
    {
        if (PendingId.Length == 0) return;
        if (pendingEdit == null)
        {
            // F7 in the terminal is retained as fallback; mirror its edited
            // transcript so popup and terminal do not disagree.
            if (!editing && text.Length > 0)
            {
                committed = text;
                transcript.Text = text;
                accept.Enabled = true;
            }
            return;
        }
        var normalized = string.Join(" ", pendingEdit.Split(
            (char[]?)null, StringSplitOptions.RemoveEmptyEntries));
        if (normalized != text) return;
        committed = text;
        pendingEdit = null;
        transcript.Text = text;
        accept.Enabled = true;
        hint.Text = "Teks diperbarui. Pilih Benar untuk mengirim.";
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
