using System;
using System.Collections.Generic;
using System.Linq;
using System.Drawing;
using System.Windows.Forms;

namespace Satou.Desktop;

/// <summary>
/// H39-NE1F9: compact Capri response selector. The closing button is UI-only:
/// Chat/F9 remain available and the Python owner session stays authoritative.
/// Reuses the exact voice confirmation button theme; no tools/consent channel.
/// Can also host explicitly framed non-tool suggestions from ChatPanel.
/// </summary>
internal sealed class CapriGuidedChoicesPopup : Form
{
    private readonly DockVisualStyle palette;
    private readonly Func<string, bool> submitChoice;
    private readonly Func<string, int, bool>? submitSuggestion;
    private readonly System.Windows.Forms.Timer expiry = new() { Interval = 240000 };
    private readonly ToolTip hints = new() {
        InitialDelay = 350, AutoPopDelay = 6500, ReshowDelay = 150
    };
    private readonly CapriVoiceActionButton[] buttons = new CapriVoiceActionButton[3];
    private readonly CapriVoiceActionButton closeButton;
    private string stage = "";
    private bool ready;
    // A microphone confirmation dialog always has exclusive overlay priority.
    // Hiding its underlying guided choices does NOT consume the Python-owned
    // choice, alter its expiry, or prevent user Chat/F9 input.
    private bool suspendedForMicReview;
    private int suggestionCount;

    internal string PendingId { get; private set; } = "";
    internal string Stage => stage;

    internal CapriGuidedChoicesPopup(string dockTheme, Func<string, bool> submit,
        Func<string, int, bool>? submitSuggested = null)
    {
        submitChoice = submit;
        submitSuggestion = submitSuggested;
        palette = DockVisualStyle.ForTheme(
            dockTheme is "capricorn" or "cyberchip" ? dockTheme : "capricorn");
        Text = "Capri · Pilihan Penjelasan";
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

        // Exactly the same 132x28/32px vertical action pattern as the Mic
        // confirmation popup. An extra final row closes ONLY this popup.
        for (int i = 0; i < buttons.Length; i++)
        {
            int choice = i;
            var button = new CapriVoiceActionButton("", palette) {
                Location = new Point(6, 5 + i * 32),
                Size = new Size(132, 28)
            };
            button.Click += (_, _) => ClickChoice(choice);
            buttons[i] = button;
            Controls.Add(button);
        }
        closeButton = new CapriVoiceActionButton("Tutup", palette, isCancel: true) {
            Location = new Point(6, 101), Size = new Size(132, 28),
            AccessibleName = "Tutup tombol pilihan; chat dan F9 tetap aktif"
        };
        closeButton.Click += (_, _) => Dismiss();
        hints.SetToolTip(closeButton,
            "Hanya sembunyikan tombol, tidak membatalkan pilihan lewat chat atau F9.");
        Controls.Add(closeButton);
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
        SetGuidedStage("choose");
        SetReady(false);
    }

    private void SetRows(string[] names, string[] details)
    {
        if (names.Length != 3 || details.Length != 3)
            throw new ArgumentException("Three bounded action slots are required.");
        int active = 0;
        for (int i = 0; i < buttons.Length; i++)
        {
            bool visible = names[i].Length > 0;
            if (visible) active++;
            buttons[i].Text = names[i];
            buttons[i].AccessibleName = visible
                ? names[i] + " — " + details[i] : "";
            hints.SetToolTip(buttons[i], visible ? details[i] : "");
            buttons[i].Visible = visible;
            buttons[i].Enabled = ready && visible;
        }
        closeButton.Location = new Point(6, 5 + active * 32);
        ClientSize = new Size(144, 6 + (active + 1) * 32);
    }

    private void SetGuidedStage(string selected)
    {
        stage = selected;
        suggestionCount = 0;
        string[] names = selected == "choose"
            ? new[] { "Kesimpulan", "Lengkap", "Cuplikan" }
            : new[] { "Ya, lanjut", "Tidak, cukup", "" };
        string[] details = selected == "choose"
            ? new[] {
                "Inti jawaban bila ada, atau poin pembuka.",
                "Bacakan penjelasan lengkap yang sudah ada di chat.",
                "Bacakan cuplikan, lalu tawarkan versi lengkap."
            }
            : new[] {
                "Bacakan seluruh jawaban sebelumnya.",
                "Selesai; jawaban lengkap tetap tersedia di chat.",
                ""
            };
        SetRows(names, details);
    }

    private static string ShortLabel(string label)
    {
        // Truncate untrusted model text visually; the full label is available
        // only as a local tooltip. Never treat it as code or authority.
        string value = label.Trim();
        return value.Length <= 17 ? value : value[..16].TrimEnd() + "…";
    }

    internal void PresentSuggestions(string requestId, IReadOnlyList<ChatChoices.Choice> choices,
        Rectangle avatar, Rectangle work, Rectangle bubble, Rectangle dock = default)
    {
        if (string.IsNullOrEmpty(requestId) || choices.Count is < 2 or > 3 ||
            choices.Any(choice => choice.OpenTool != ChatChoices.Tool.None))
            return;
        PendingId = requestId;
        ready = false;
        stage = "suggestion";
        suggestionCount = choices.Count;
        var labels = new string[3];
        var details = new string[3];
        for (int i = 0; i < suggestionCount; i++)
        {
            labels[i] = ShortLabel(choices[i].Label);
            details[i] = "Pilihan " + (i + 1) + ": " + choices[i].Text;
        }
        SetRows(labels, details);
        expiry.Stop();
        expiry.Start();
        Follow(avatar, work, bubble, dock);
        if (!suspendedForMicReview && !Visible) Show();
        if (!suspendedForMicReview) BringToFront();
    }

    private void ClickChoice(int index)
    {
        if (!ready || suspendedForMicReview || PendingId.Length == 0 ||
            stage is not ("choose" or "full_offer" or "suggestion") ||
            index < 0 || index >= buttons.Length || !buttons[index].Visible)
            return;
        string captured = PendingId;
        ready = false; // one-shot even under rapid double-click
        SetReady(false);
        bool sent = stage == "suggestion"
            ? index < suggestionCount &&
              submitSuggestion?.Invoke(captured, index) == true
            : submitChoice("opsi " + (index + 1));
        if (sent)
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
        SetGuidedStage(selected);
        expiry.Stop();
        expiry.Start();
        Follow(avatar, work, bubble, dock);
        if (!suspendedForMicReview && !Visible) Show();
        if (!suspendedForMicReview) BringToFront();
    }

    /// <summary>
    /// Keep the pending choice and the running TTL, but yield all overlay
    /// space to uncertain-Mic transcript review and its correction composer.
    /// An authoritative later stage can update while hidden; it becomes
    /// visible only after the Mic flow returns to idle, and only if still
    /// pending. A user-selected Tutup/Dismiss remains dismissed.
    /// </summary>
    internal void SuspendForMicReview(bool suspend)
    {
        suspendedForMicReview = suspend;
        if (suspend)
        {
            if (Visible) Hide();
            return;
        }
        if (!IsDisposed && PendingId.Length > 0 && !Visible)
        {
            Show();
            BringToFront();
        }
    }

    internal void SetReady(bool value)
    {
        ready = value;
        for (int i = 0; i < buttons.Length; i++)
            buttons[i].Enabled = ready && !suspendedForMicReview && buttons[i].Visible;
        // Close stays available even when the microphone/speech is busy.
        closeButton.Enabled = PendingId.Length > 0;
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
