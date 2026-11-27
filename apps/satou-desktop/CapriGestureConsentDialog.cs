using System;
using System.Drawing;
using System.Windows.Forms;

namespace Satou.Desktop;

// G20: completely local, purely user-operated confirmation. This form
// NEVER starts the webcam, invokes an AI/tool, or writes the typed phrase.
internal static class CapriGestureConsentPolicy
{
    internal static bool Exact(string? typed) =>
        string.Equals(typed, CapriGestureProcess.Consent, StringComparison.Ordinal);

    internal static string SessionSummary(
        CapriGesturePreferences preferences, string profile)
    {
        if (preferences == null || !preferences.Valid)
            return "Konfigurasi tidak valid. Kamera tetap OFF.";
        string timer = preferences.SessionMinutes == 0
            ? "Manual hingga F12 / STOP"
            : preferences.SessionMinutes + " menit";
        return "PROFIL  · " + (profile.Length <= 85 ? profile : "Profil tidak valid") +
               "\nDURASI  · " + timer +
               "\nPREVIEW · " + (preferences.PreviewEnabled ? "TAMPIL" : "TERSEMBUNYI (kamera tetap ON)") +
               "\nAKSI    · Menggerakkan mouse Windows secara nyata";
    }
}

internal sealed class CapriGestureConsentDialog : Form
{
    private readonly TextBox typed;
    private readonly Button approve;

    [System.ComponentModel.DesignerSerializationVisibility(
        System.ComponentModel.DesignerSerializationVisibility.Hidden)]
    internal string TypedConsent => typed.Text;

    internal CapriGestureConsentDialog(
        CapriGesturePreferences preferences, string profile,
        SettingsVisualTheme theme)
    {
        if (preferences == null || !preferences.Valid)
            throw new ArgumentException("Invalid gesture preferences.", nameof(preferences));
        if (theme is null) throw new ArgumentNullException(nameof(theme));

        Text = "Capri · Konfirmasi Gesture";
        FormBorderStyle = FormBorderStyle.FixedDialog;
        StartPosition = FormStartPosition.CenterParent;
        ShowInTaskbar = false;
        MaximizeBox = false;
        MinimizeBox = false;
        AutoScaleMode = AutoScaleMode.Dpi;
        ClientSize = new Size(530, 444);
        MinimumSize = MaximumSize = Size;
        Font = new Font("Segoe UI", 9f);
        BackColor = theme.Background;
        ForeColor = theme.Foreground;
        Padding = new Padding(22);
        KeyPreview = true;

        var root = new TableLayoutPanel {
            Dock = DockStyle.Fill,
            ColumnCount = 1,
            RowCount = 6,
            BackColor = theme.Background,
            Padding = Padding.Empty
        };
        root.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        root.RowStyles.Add(new RowStyle(SizeType.Absolute, 43));
        root.RowStyles.Add(new RowStyle(SizeType.Absolute, 89));
        root.RowStyles.Add(new RowStyle(SizeType.Absolute, 122));
        root.RowStyles.Add(new RowStyle(SizeType.Absolute, 37));
        root.RowStyles.Add(new RowStyle(SizeType.Absolute, 46));
        root.RowStyles.Add(new RowStyle(SizeType.Percent, 100));

        Label Line(string text, float fontSize, Color color, bool bold = false) =>
            new Label {
                Text = text,
                Dock = DockStyle.Fill,
                TextAlign = ContentAlignment.MiddleLeft,
                ForeColor = color,
                AutoSize = false,
                Margin = Padding.Empty,
                Font = new Font("Segoe UI", fontSize,
                                bold ? FontStyle.Bold : FontStyle.Regular)
            };
        root.Controls.Add(Line("NIGHT CITY // IZIN KONTROL GESTURE", 13, theme.Accent, true), 0, 0);
        root.Controls.Add(Line(
            "Kamera dan gesture hanya aktif setelah izin manual. " +
            "Mouse Windows dapat bergerak, klik, menahan tombol dan scroll. " +
            "Gunakan desktop kosong untuk pengujian; F12 dan STOP selalu tersedia.",
            9.0f, theme.Foreground), 0, 1);

        var session = Line(CapriGestureConsentPolicy.SessionSummary(
            preferences, profile), 9.0f, theme.Foreground);
        session.Padding = new Padding(11);
        session.BackColor = theme.Surface;
        session.BorderStyle = BorderStyle.FixedSingle;
        root.Controls.Add(session, 0, 2);

        root.Controls.Add(Line("Ketik persis: " + CapriGestureProcess.Consent,
                               10, theme.Accent, true), 0, 3);
        typed = new TextBox {
            Dock = DockStyle.Top,
            Height = 34, MaxLength = 64,
            BackColor = theme.Surface, ForeColor = theme.Foreground,
            PlaceholderText = "Ketik manual untuk SATU sesi",
            BorderStyle = BorderStyle.FixedSingle,
            Margin = new Padding(0, 3, 0, 6),
            AccessibleName = "Izin gesture per sesi; tidak disimpan"
        };
        root.Controls.Add(typed, 0, 4);

        var actions = new FlowLayoutPanel {
            Dock = DockStyle.Fill,
            FlowDirection = FlowDirection.RightToLeft,
            WrapContents = false,
            Margin = Padding.Empty,
            BackColor = theme.Background
        };
        approve = new Button {
            Text = "MULAI GESTURE", Width = 157, Height = 38,
            Enabled = false, FlatStyle = FlatStyle.Flat,
            BackColor = theme.Accent, ForeColor = theme.Background
        };
        var cancel = new Button {
            Text = "BATAL · TANPA START", Width = 170, Height = 38,
            FlatStyle = FlatStyle.Flat,
            BackColor = theme.Surface, ForeColor = theme.Foreground,
            DialogResult = DialogResult.Cancel
        };
        typed.TextChanged += (_, _) =>
            approve.Enabled = CapriGestureConsentPolicy.Exact(typed.Text);
        approve.Click += (_, _) => {
            if (!CapriGestureConsentPolicy.Exact(typed.Text)) return;
            DialogResult = DialogResult.OK;
            Close();
        };
        actions.Controls.Add(approve);
        actions.Controls.Add(cancel);
        root.Controls.Add(actions, 0, 5);
        Controls.Add(root);
        CancelButton = cancel;
        // Enter is allowed ONLY while the typed phrase is exact.
        AcceptButton = approve;
        Shown += (_, _) => typed.Focus();
    }
}
