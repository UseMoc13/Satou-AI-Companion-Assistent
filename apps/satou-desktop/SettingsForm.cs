using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Windows.Forms;

namespace Satou.Desktop;

/// <summary>
/// Owner-driven settings panel. Only visual profile and explicitly allowlisted
/// non-secret .env fields are writable. Permission flags/API keys are excluded.
/// </summary>
internal sealed class SettingsForm : Form
{
    private readonly string? projectRoot;
    private readonly Action<string> setMode;
    private readonly Action<int> resize;
    private readonly Action reloadArt;
    private readonly Func<string> currentMode;
    private readonly Dictionary<string, TextBox> envFields = new();

    public SettingsForm(string? root, Action<string> onMode, Action<int> onResize,
                        Action onReload, Func<string> getMode)
    {
        projectRoot = root;
        setMode = onMode;
        resize = onResize;
        reloadArt = onReload;
        currentMode = getMode;

        Text = "Satou — Settings";
        StartPosition = FormStartPosition.CenterScreen;
        MinimumSize = new Size(480, 530);
        Size = new Size(570, 650);
        BackColor = Color.FromArgb(25, 28, 39);
        ForeColor = Color.FromArgb(235, 237, 248);
        Font = new Font("Segoe UI", 10f);

        var tabs = new TabControl { Dock = DockStyle.Fill, Padding = new Point(12, 6) };
        tabs.TabPages.Add(BuildAppearance());
        tabs.TabPages.Add(BuildRuntime());
        tabs.TabPages.Add(BuildControls());
        Controls.Add(tabs);
    }

    private static Label Title(string value) => new() {
        Text = value, Dock = DockStyle.Top, Height = 35,
        Font = new Font("Segoe UI", 12f, FontStyle.Bold),
        ForeColor = Color.FromArgb(50, 59, 76), TextAlign = ContentAlignment.MiddleLeft,
    };

    private static Label Hint(string value) => new() {
        Text = value, Dock = DockStyle.Top, Height = 50,
        AutoEllipsis = true, ForeColor = Color.FromArgb(72, 79, 95),
        TextAlign = ContentAlignment.MiddleLeft,
    };

    private static Button ActionButton(string text, EventHandler handler)
    {
        var button = new Button {
            Text = text, Height = 38, Dock = DockStyle.Top, Cursor = Cursors.Hand,
            FlatStyle = FlatStyle.System,
        };
        button.Click += handler;
        return button;
    }

    private TabPage BuildAppearance()
    {
        var page = new TabPage("Appearance") { AutoScroll = true };
        var flow = new FlowLayoutPanel {
            Dock = DockStyle.Fill, FlowDirection = FlowDirection.TopDown,
            WrapContents = false, AutoScroll = true, Padding = new Padding(14),
        };
        page.Controls.Add(flow);
        var width = 470;
        var heading = Title("Model visual Satou");
        heading.Width = width;
        flow.Controls.Add(heading);
        var info = Hint("Pilih chibi kecil atau full-size. Ukuran setiap profil tersimpan secara terpisah.");
        info.Width = width;
        flow.Controls.Add(info);
        var selector = new ComboBox {
            Width = width, Height = 36, DropDownStyle = ComboBoxStyle.DropDownList,
        };
        selector.Items.AddRange(new object[] { "Chibi 2D", "Full-size 2D" });
        selector.SelectedIndex = currentMode() == "full" ? 1 : 0;
        selector.SelectedIndexChanged += (_, _) =>
            setMode(selector.SelectedIndex == 0 ? "chibi" : "full");
        flow.Controls.Add(selector);
        flow.Controls.Add(new Label {
            Text = "Ukuran karakter", Width = width, Height = 28,
        });
        var buttons = new FlowLayoutPanel { Width = width, Height = 48 };
        var minus = new Button { Text = "−", Width = 70, Height = 36 };
        minus.Click += (_, _) => resize(-20);
        var plus = new Button { Text = "+", Width = 70, Height = 36 };
        plus.Click += (_, _) => resize(20);
        buttons.Controls.Add(minus);
        buttons.Controls.Add(plus);
        flow.Controls.Add(buttons);

        var folderInfo = Hint("Custom sprite: letakkan manifest.json dan PNG ke folder profil. Klik Reload.");
        folderInfo.Width = width;
        flow.Controls.Add(folderInfo);
        var folderButton = ActionButton("Buka folder model visual", (_, _) => OpenArtFolder());
        folderButton.Width = width;
        flow.Controls.Add(folderButton);
        var reloadButton = ActionButton("Reload custom sprite", (_, _) => reloadArt());
        reloadButton.Width = width;
        flow.Controls.Add(reloadButton);
        var privacy = Hint("Aset visual tetap lokal. Model AI dan suara tidak berubah saat mengganti profil.");
        privacy.Width = width;
        flow.Controls.Add(privacy);
        return page;
    }

    private TabPage BuildRuntime()
    {
        var page = new TabPage("AI & Environment") { AutoScroll = true };
        var table = new TableLayoutPanel {
            Dock = DockStyle.Fill, AutoScroll = true, Padding = new Padding(14),
            ColumnCount = 1, RowCount = 0,
        };
        table.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        page.Controls.Add(table);

        void Add(Control control, int height)
        {
            control.Dock = DockStyle.Top;
            control.Height = height;
            table.RowStyles.Add(new RowStyle(SizeType.Absolute, height + 6));
            table.Controls.Add(control);
        }

        Add(new Label { Text = "Pengaturan model AI dan voice", Font = new Font("Segoe UI", 12, FontStyle.Bold) }, 32);
        Add(new Label {
            Text = "Hanya kunci non-rahasia yang tersedia. Klik Save, lalu restart Satou.",
            AutoEllipsis = true,
        }, 43);

        var values = SafeEnvSettings.Read(projectRoot);
        var names = new (string Key, string Label)[] {
            ("SATOU_MODEL_CHAT", "Chat model Ollama"),
            ("SATOU_MODEL_FAST", "Fast model Ollama"),
            ("SATOU_MODEL_VISION", "Vision model Ollama"),
            ("SATOU_STT_MODEL", "Whisper model"),
            ("SATOU_TTS_BACKEND", "TTS backend"),
            ("SATOU_LLM_STREAMING", "LLM streaming (true/false)"),
            ("SATOU_VOICE_CONCISE", "Voice concise (true/false)"),
            ("SATOU_NUM_CTX", "Context window"),
        };
        foreach (var (key, name) in names)
        {
            Add(new Label { Text = name }, 23);
            var field = new TextBox { Text = values[key], MaxLength = 96 };
            envFields[key] = field;
            Add(field, 31);
        }

        var save = ActionButton("Save runtime settings — restart required", (_, _) => {
            var updates = new Dictionary<string, string>(StringComparer.Ordinal);
            foreach (var (key, field) in envFields)
                updates[key] = field.Text.Trim();
            var ok = SafeEnvSettings.TrySave(projectRoot, updates, out var message);
            MessageBox.Show(this, message, ok ? "Satou Settings Saved" : "Invalid Settings",
                            MessageBoxButtons.OK,
                            ok ? MessageBoxIcon.Information : MessageBoxIcon.Warning);
        });
        Add(save, 40);
        Add(new Label {
            Text = "Cloud permissions, tool approval, screen access dan API keys tidak bisa diubah dari panel ini.",
            AutoEllipsis = true,
        }, 48);
        return page;
    }

    private TabPage BuildControls()
    {
        var page = new TabPage("Controls") { AutoScroll = true };
        var label = new Label {
            Dock = DockStyle.Fill, Padding = new Padding(22),
            Font = new Font("Segoe UI", 10f),
            Text = "Kontrol avatar\n\n" +
                   "Klik kanan karakter: buka panel chat\n" +
                   "Drag karakter: pindahkan posisi\n" +
                   "Drag grip di panel chat: resize avatar\n" +
                   "− / + : perkecil / perbesar\n\n" +
                   "Kontrol voice terminal (belum dapat diubah)\n\n" +
                   "F9 — mulai / ulang rekaman\n" +
                   "F8 — konfirmasi transkrip\n" +
                   "F7 — edit transkrip di terminal\n" +
                   "ESC — batalkan / stop playback\n" +
                   "Ctrl+C — keluar mode voice\n\n" +
                   "Konfigurasi shortcut custom akan dikembangkan terpisah.\n" +
                   "F8 tidak pernah memberikan izin tool.",
        };
        page.Controls.Add(label);
        return page;
    }

    private void OpenArtFolder()
    {
        if (string.IsNullOrWhiteSpace(projectRoot)) return;
        var profile = currentMode() == "full" ? "full" : "chibi";
        var folder = Path.Combine(projectRoot, "workspace", "avatar", profile);
        try
        {
            Directory.CreateDirectory(folder);
            Process.Start(new ProcessStartInfo {
                FileName = "explorer.exe", ArgumentList = { folder },
                UseShellExecute = false,
            });
        }
        catch (Exception exc) when (exc is IOException
                                   or System.ComponentModel.Win32Exception
                                   or UnauthorizedAccessException)
        {
            MessageBox.Show(this, "Folder model visual tidak bisa dibuka.",
                            "Satou", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }
}
