using System;
using System.Drawing;
using System.Windows.Forms;

namespace Satou.Desktop;

/// <summary>
/// H39-NE1F.8a: Guided choice popup uses the EXACT compact visual pattern
/// of CapriVoiceConfirmationPopup: 144px wide, stacked 132x28 buttons,
/// same magenta CapriVoiceActionButton, matching borders and accent.
/// Choice details live in spoken options and hover tooltips, not extra rows.
/// Buttons submit plain chat text, NEVER a tool/voice/cloud approval.
/// </summary>
internal sealed class CapriGuidedChoicesPopup : Form
{
    private readonly DockVisualStyle palette;
    private readonly Func<string, bool> submitChoice;
    private readonly System.Windows.Forms.Timer expiry = new() { Interval = 240000 };
    private readonly ToolTip hints = new() {
        InitialDelay = 350, AutoPopDelay = 6500, ReshowDelay = 150
    };
    private readonly CapriVoiceActionButton[] buttons = new CapriVoiceActionButton[3];
    private string stage = "";
    private bool ready;

    internal string PendingId { get; private set; } = "";
    internal string Stage => stage;

    internal CapriGuidedChoicesPopup(string dockTheme, Func<string, bool> submit)
    {
        submitChoice = submit;
        palette = DockVisualStyle.ForTheme(
            dockTheme is "capricorn" or "cyberchip" ? dockTheme : "capricorn");
        Text = "Capri · Pilihan Penjelasan";
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        TopMost = true;
        AutoScaleMode = AutoScaleMode.Dpi;
        ClientSize = new Size(144, 102);
        BackColor = palette.ShellBase;
        ForeColor = palette.Text;
        Font = new Font("Segoe UI", 8f);
        DoubleBuffered = true;

        // Same coordinates and dimensions as Bicara Lagi / Ketik Ulang /
        // Benar / Batal in the existing voice confirmation popup.
        for (int i = 0; i < buttons.Length; i++)
        {
            int choice = i;
            var button = new CapriVoiceActionButton("", palette, i == 2) {
                Location = new Point(6, 5 + i * 32),
                Size = new Size(132, 28)
            };
            button.Click += (_, _) => ClickChoice(choice);
            buttons[i] = button;
            Controls.Add(button);
        }
        expiry.Tick += (_, _) => Dismiss();
        Paint += (_, e) =>
        {
            using var border = new Pen(palette.ButtonBorder, 1f);
            using var accent = new Pen(palette.RailPrimary, 2f);
            e.Graphics.DrawRectangle(border, 1, 1, Width - 3, Height - 3);
            e.Graphics.DrawLine(accent, 6, 4, 39, 4);
            e.Graphics.DrawLine(accent, 6, 4, 6, 17);
        };
        FormClosed += (_, _) => {
            expiry.Dispose();
            hints.Dispose();
        };
        SetStage("choose");
        SetReady(false);
    }

    private void SetStage(string selected)
    {
        stage = selected;
        var names = selected == "choose"
            ? new[] { "Kesimpulan", "Lengkap", "Cuplikan" }
            : new[] { "Ya, lanjut", "Tidak, cukup", "" };
        var details = selected == "choose"
            ? new[] {
                "Opsi 1: Inti jawaban bila ada, atau poin pembuka.",
                "Opsi 2: Bacakan penjelasan lengkap yang sudah ada di chat.",
                "Opsi 3: Bacakan cuplikan, lalu tawarkan versi lengkap."
            }
            : new[] {
                "Opsi 1: Bacakan seluruh jawaban sebelumnya.",
                "Opsi 2: Selesai. Jawaban lengkap tetap tersedia di chat.",
                ""
            };
        for (int i = 0; i < buttons.Length; i++)
        {
            bool visible = names[i].Length > 0;
            buttons[i].Text = names[i];
            buttons[i].AccessibleName = visible
                ? names[i] + " — " + details[i] : "";
            hints.SetToolTip(buttons[i], visible ? details[i] : "");
            buttons[i].Visible = visible;
            buttons[i].Enabled = ready && visible;
        }
        // Exactly one button-height per option; no title or description rows.
        ClientSize = new Size(144, selected == "choose" ? 102 : 70);
    }

    private void ClickChoice(int index)
    {
        if (!ready || PendingId.Length == 0 ||
            stage is not ("choose" or "full_offer") ||
            index < 0 || index >= buttons.Length || !buttons[index].Visible)
            return;
        string captured = PendingId;
        ready = false; // prevent double-click while an answer is dispatched
        SetReady(false);
        string answer = "opsi " + (index + 1);
        if (submitChoice(answer))
            Dismiss();
        else if (PendingId == captured)
            SetReady(true);
    }

    internal void Present(string requestId, string selected, Rectangle avatar,
        Rectangle work, Rectangle bubble, Rectangle dock = default)
    {
        if (string.IsNullOrEmpty(requestId) ||
            selected is not ("choose" or "full_offer")) return;
        PendingId = requestId;
        ready = false;
        SetStage(selected);
        expiry.Stop();
        expiry.Start();
        Follow(avatar, work, bubble, dock);
        if (!Visible) Show();
        BringToFront();
    }

    internal void SetReady(bool value)
    {
        ready = value;
        for (int i = 0; i < buttons.Length; i++)
            buttons[i].Enabled = ready && buttons[i].Visible;
    }

    internal void Follow(Rectangle avatar, Rectangle work, Rectangle bubble,
        Rectangle dock = default)
    {
        if (PendingId.Length == 0) return;
        Location = CapriVoiceConfirmationPlacement.Choose(
            avatar, work, bubble, Size, dock);
    }

    internal void Dismiss()
    {
        expiry.Stop();
        PendingId = "";
        ready = false;
        Hide();
    }
}
