using System;
using System.Drawing;
using System.Windows.Forms;

namespace Satou.Desktop;

/// <summary>
/// H39-NE1F.8: display-only guided Capri response choices.
/// Reuses the same CapriVoiceActionButton skin as the uncertain-Mic popup.
/// Clicks submit ordinary chat text through the existing guarded ChatPanel;
/// they are NOT voice-confirmation actions, tool approval or cloud consent.
/// </summary>
internal sealed class CapriGuidedChoicesPopup : Form
{
    private readonly DockVisualStyle palette;
    private readonly Func<string, bool> submitChoice;
    private readonly System.Windows.Forms.Timer expiry = new() { Interval = 240000 };
    private readonly Label heading;
    private readonly CapriVoiceActionButton[] buttons = new CapriVoiceActionButton[3];
    private readonly Label[] descriptions = new Label[3];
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
        BackColor = palette.ShellBase;
        ForeColor = palette.Text;
        Font = new Font("Segoe UI", 8f);
        ClientSize = new Size(308, 252);
        MinimumSize = Size;
        MaximumSize = Size;
        DoubleBuffered = true;
        heading = new Label {
            Text = "CAPRI // PILIH PENJELASAN",
            Location = new Point(14, 10),
            Size = new Size(280, 22),
            ForeColor = palette.Text,
            Font = new Font("Segoe UI", 8.5f, FontStyle.Bold),
            TextAlign = ContentAlignment.MiddleLeft
        };
        Controls.Add(heading);
        for (int i = 0; i < 3; i++)
        {
            int index = i;
            var button = new CapriVoiceActionButton("Opsi " + (i + 1), palette) {
                Location = new Point(12, 38 + i * 69),
                Size = new Size(284, 30),
                AccessibleName = "Opsi " + (i + 1)
            };
            button.Click += (_, _) => ClickChoice(index);
            var explanation = new Label {
                Location = new Point(17, 70 + i * 69),
                Size = new Size(276, 30),
                ForeColor = palette.Text,
                Font = new Font("Segoe UI", 7.8f),
                TextAlign = ContentAlignment.TopLeft
            };
            buttons[i] = button;
            descriptions[i] = explanation;
            Controls.Add(button);
            Controls.Add(explanation);
        }
        expiry.Tick += (_, _) => Dismiss();
        Paint += (_, e) =>
        {
            using var border = new Pen(palette.ButtonBorder, 1f);
            using var rail = new Pen(palette.RailPrimary, 2f);
            e.Graphics.DrawRectangle(border, 1, 1, Width - 3, Height - 3);
            e.Graphics.DrawLine(rail, 6, 5, 6, 19);
        };
        FormClosed += (_, _) => expiry.Dispose();
        SetStage("choose");
        SetReady(false);
    }

    private void SetStage(string selected)
    {
        stage = selected;
        heading.Text = stage == "choose"
            ? "CAPRI // PILIH PENJELASAN"
            : "CAPRI // LANJUT KE VERSI LENGKAP?";
        var names = stage == "choose"
            ? new[] { "Opsi 1 · Kesimpulan", "Opsi 2 · Lengkap", "Opsi 3 · Cuplikan" }
            : new[] { "Opsi 1 · Ya, lanjut", "Opsi 2 · Tidak, cukup", "" };
        var details = stage == "choose"
            ? new[] {
                "Inti jawaban jika ada; jika tidak, poin pembuka.",
                "Baca seluruh penjelasan yang sudah ada di chat.",
                "Baca bagian awal, lalu tawarkan versi lengkap."
            }
            : new[] {
                "Bacakan seluruh penjelasan yang tadi.",
                "Akhiri pembacaan, jawaban tetap tersimpan di chat.",
                ""
            };
        for (int i = 0; i < buttons.Length; i++)
        {
            bool active = names[i].Length > 0;
            buttons[i].Visible = active;
            descriptions[i].Visible = active;
            buttons[i].Text = names[i];
            buttons[i].AccessibleName = names[i];
            descriptions[i].Text = details[i];
            buttons[i].Enabled = ready && active;
        }
        ClientSize = new Size(308, stage == "choose" ? 252 : 185);
    }

    private void ClickChoice(int index)
    {
        if (!ready || PendingId.Length == 0 ||
            stage is not ("choose" or "full_offer") ||
            index < 0 || index >= buttons.Length || !buttons[index].Visible)
            return;
        // Only the fixed chat choices may cross the existing chat.submit
        // route. The owner still checks its actual current guided state.
        string answer = "opsi " + (index + 1);
        if (submitChoice(answer))
            Dismiss();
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
