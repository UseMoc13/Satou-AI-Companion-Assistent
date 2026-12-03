using System;
using System.Drawing;
using System.Windows.Forms;

namespace Satou.Desktop;

// G20.2: compact, local, human-clicked confirmation. No webcam or OS
// input occurs while this dialog is shown. Python still independently
// validates a fixed per-session pipe token AFTER a confirmed button click.
internal static class CapriGestureConsentPolicy
{
    internal static FormStartPosition PopupPosition => FormStartPosition.CenterScreen;

    internal static string SessionSummary(CapriGesturePreferences preferences)
    {
        if (preferences is null || !preferences.Valid)
            return "Pengaturan tidak valid. Gesture tidak dapat dimulai.";
        string duration = preferences.SessionMinutes == 0
            ? "Manual · sampai STOP / F12"
            : preferences.SessionMinutes + " menit";
        string selectedTheme = preferences.PreviewTheme switch {
            "modern_black" => "Modern Black",
            "night_city_dock" => "Night City / Dock",
            _ => "Night City"
        };
        string preview = preferences.EffectivePreviewMode switch {
            "shown" => "Tampil / ON · " + selectedTheme,
            "hidden" => "Tersembunyi / HIDE · " + selectedTheme +
                        " (kamera tetap aktif)",
            _ => "Tersembunyi / OFF · " + selectedTheme +
                 " (kamera tetap aktif)"
        };
        string mic = preferences.HoldToTalkEnabled
            ? "AKTIF · pose " + preferences.HoldToTalkPose +
              " · tahan = rekam, lepas = kirim"
            : "OFF · tidak ada perekaman suara melalui gesture";
        string dictation = preferences.DictationEnabled
            ? "AKTIF · pose " + preferences.DictationPose +
              " · tahan rekam, lepas ketik ke kolom aktif (tanpa Enter/AI)"
            : "OFF";
        return "Durasi      " + duration +
               "\nPreview     " + preview +
               "\nMouse       Kontrol desktop selama sesi aktif" +
               "\nMIC         " + mic +
               "\nDIKTE       " + dictation +
               "\nHentikan   F12 atau STOP / RELEASE";
    }
}

internal sealed class CapriGestureConsentDialog : Form
{
    internal CapriGestureConsentDialog(
        CapriGesturePreferences preferences, SettingsVisualTheme theme)
    {
        if (preferences is null || !preferences.Valid)
            throw new ArgumentException("Invalid gesture preferences.", nameof(preferences));
        if (theme is null)
            throw new ArgumentNullException(nameof(theme));

        Text = "Capri · Konfirmasi Gesture";
        FormBorderStyle = FormBorderStyle.FixedDialog;
        // The consent dialog is shared by Settings and the Chat slash menu.
        // Center it on the current display, not next to the avatar/dock.
        StartPosition = CapriGestureConsentPolicy.PopupPosition;
        ShowInTaskbar = false;
        TopMost = true;
        MaximizeBox = false;
        MinimizeBox = false;
        AutoScaleMode = AutoScaleMode.Dpi;
        ClientSize = new Size(570, 365);
        Font = new Font("Segoe UI", 9f);
        BackColor = theme.Background;
        ForeColor = theme.Foreground;
        Padding = new Padding(20);

        var root = new TableLayoutPanel {
            Dock = DockStyle.Fill,
            ColumnCount = 1, RowCount = 4,
            BackColor = theme.Background,
            Margin = Padding.Empty,
            Padding = Padding.Empty
        };
        root.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        root.RowStyles.Add(new RowStyle(SizeType.Absolute, 48));
        root.RowStyles.Add(new RowStyle(SizeType.Absolute, 175));
        root.RowStyles.Add(new RowStyle(SizeType.Absolute, 51));
        root.RowStyles.Add(new RowStyle(SizeType.Percent, 100));

        Label Line(string text, float size, Color foreground, bool bold = false) =>
            new Label {
                Text = text, Dock = DockStyle.Fill,
                AutoSize = false,
                ForeColor = foreground,
                TextAlign = ContentAlignment.MiddleLeft,
                Margin = Padding.Empty,
                Font = new Font("Segoe UI", size,
                    bold ? FontStyle.Bold : FontStyle.Regular)
            };

        root.Controls.Add(Line("NIGHT CITY // KONFIRMASI GESTURE",
            12f, theme.Accent, true), 0, 0);

        var detail = Line(CapriGestureConsentPolicy.SessionSummary(preferences),
            9.2f, theme.Foreground);
        detail.BackColor = theme.Surface;
        detail.BorderStyle = BorderStyle.FixedSingle;
        detail.Padding = new Padding(13, 6, 8, 6);
        root.Controls.Add(detail, 0, 1);

        root.Controls.Add(Line(
            preferences.DictationEnabled
                ? "MULAI + DIKTE mengizinkan kamera, mouse, mic dan input teks lokal untuk sesi ini. F12/STOP membatalkan."
                : preferences.HoldToTalkEnabled
                ? "Klik MULAI + MIC mengizinkan kamera, kontrol mouse dan mic " +
                  "UNTUK SESI INI SAJA. F12/STOP membatalkan rekaman."
                : "Klik MULAI mengizinkan kamera + kontrol mouse; mic gesture tetap OFF.",
            8.5f, theme.Muted), 0, 2);

        var actions = new FlowLayoutPanel {
            Dock = DockStyle.Fill,
            FlowDirection = FlowDirection.RightToLeft,
            WrapContents = false,
            BackColor = theme.Background,
            Margin = Padding.Empty
        };
        var approve = new Button {
            Text = preferences.DictationEnabled ? "MULAI + DIKTE" :
                preferences.HoldToTalkEnabled ? "MULAI + MIC" : "MULAI",
            Width = 136, Height = 37,
            BackColor = theme.Accent, ForeColor = theme.Background,
            FlatStyle = FlatStyle.Flat,
            Cursor = Cursors.Hand
        };
        var cancel = new Button {
            Text = "BATAL", Width = 124, Height = 37,
            BackColor = theme.Surface, ForeColor = theme.Foreground,
            FlatStyle = FlatStyle.Flat,
            Cursor = Cursors.Hand,
            DialogResult = DialogResult.Cancel
        };
        approve.FlatAppearance.BorderColor = theme.Accent;
        cancel.FlatAppearance.BorderColor = theme.Border;
        // No text input, no auto-click, and no Enter-key implicit Start.
        // A real button click (mouse or keyboard activation of the focused
        // button) is the only way to return DialogResult.OK.
        approve.Click += (_, _) => {
            approve.Enabled = false;
            DialogResult = DialogResult.OK;
            Close();
        };
        actions.Controls.Add(approve);
        actions.Controls.Add(cancel);
        root.Controls.Add(actions, 0, 3);
        Controls.Add(root);
        CancelButton = cancel;
        Shown += (_, _) => {
            cancel.Focus();
            Activate();
            BringToFront();
        };
    }
}

// G20.2: Settings START and Capri Chat "/" START must share this exact
// confirmation dialog. Consent is a positive UI button decision, not
// a stored setting or language-model tool action.
internal static class CapriGestureStartFlow
{
    // Pure fail-closed gate: cancellation, invalid preferences and save
    // failure never invoke the local gesture subprocess.
    internal static string TryApprovedStart(
        CapriGesturePreferences preferences, bool approved,
        Func<CapriGesturePreferences, bool>? save,
        Func<CapriGesturePreferences, string, string> start)
    {
        if (preferences is null || !preferences.Valid || start is null)
            return "Pengaturan gesture tidak valid; tidak memulai sesi.";
        if (!approved)
            return "Dibatalkan. Tidak ada sesi gesture baru yang dimulai.";
        if (save != null && !save(preferences))
            return "Gagal menyimpan preferensi; sesi tidak dimulai.";
        // This constant is a local subprocess protocol token, NOT text
        // entered by the person. Only a confirmed button click reaches
        // this line; Python still checks it before loading any camera code.
        return start(preferences, CapriGestureProcess.Consent);
    }

    internal static string PromptAndStart(
        IWin32Window owner, CapriGesturePreferences preferences,
        SettingsVisualTheme theme,
        Func<CapriGesturePreferences, bool>? save,
        Func<CapriGesturePreferences, string, string> start)
    {
        if (preferences is null || !preferences.Valid)
            return "Pengaturan gesture tidak valid; kamera belum dimulai.";
        using var prompt = new CapriGestureConsentDialog(preferences, theme);
        bool approved = prompt.ShowDialog(owner) == DialogResult.OK;
        return TryApprovedStart(preferences, approved, save, start);
    }
}
