using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Windows.Forms;

namespace Satou.Desktop;

/// <summary>
/// Local visual/runtime settings. Explicit, validated non-secret environment
/// controls; all privileged tool, screen and cloud permission gates stay outside
/// this UI. Changes to runtime settings require a restart of the Python core.
/// </summary>
internal sealed class SettingsForm : Form
{
    private static readonly Color Background = Color.FromArgb(29, 33, 46);
    private static readonly Color Surface = Color.FromArgb(42, 47, 64);
    private static readonly Color Foreground = Color.FromArgb(236, 239, 250);
    private static readonly Color Muted = Color.FromArgb(182, 194, 217);
    private static readonly Color Accent = Color.FromArgb(145, 173, 233);

    private readonly string? projectRoot;
    private readonly Action<string> changeMode;
    private readonly Action<int> setHeight;
    private readonly Func<int> currentHeight;
    private readonly Func<string> currentMode;
    private readonly Action reloadSprites;
    private readonly Action<string> changeAnchor;
    private readonly Func<string> currentAnchor;
    private readonly Action<bool> changeAlwaysOnTop;
    private readonly Func<bool> isAlwaysOnTop;
    private readonly Action resetPosition;
    private readonly Action exitAvatar;
    private readonly Func<ChatPreferences> getChatPreferences;
    private readonly Action<ChatPreferences> setChatPreferences;
    private readonly Dictionary<string, Control> envEditors = new(StringComparer.Ordinal);
    private readonly Dictionary<string, string> initialValues;

    private TrackBar? avatarSizeSlider;
    private ComboBox? avatarModeSelector;
    private Label? sizeValue;
    private bool updatingSize;

    public SettingsForm(string? root, Action<string> onMode,
                        Action<int> onSetHeight, Func<int> getHeight,
                        Func<string> getMode, Action onReload,
                        Action<string> onAnchor, Func<string> getAnchor,
                        Action<bool> onAlwaysOnTop, Func<bool> getAlwaysOnTop,
                        Action onResetPosition, Action onExitAvatar,
                        Func<ChatPreferences> getChat, Action<ChatPreferences> setChat)
    {
        projectRoot = root;
        changeMode = onMode;
        setHeight = onSetHeight;
        currentHeight = getHeight;
        currentMode = getMode;
        reloadSprites = onReload;
        changeAnchor = onAnchor;
        currentAnchor = getAnchor;
        changeAlwaysOnTop = onAlwaysOnTop;
        isAlwaysOnTop = getAlwaysOnTop;
        resetPosition = onResetPosition;
        exitAvatar = onExitAvatar;
        getChatPreferences = getChat;
        setChatPreferences = setChat;
        initialValues = SafeEnvSettings.Read(root);

        Text = "Satou · Settings";
        StartPosition = FormStartPosition.CenterScreen;
        MinimumSize = new Size(610, 510);
        Size = new Size(690, 680);
        BackColor = Background;
        ForeColor = Foreground;
        Font = new Font("Segoe UI", 10f);

        var tabs = new TabControl
        {
            Dock = DockStyle.Fill,
            BackColor = Background,
            ForeColor = Foreground,
            Font = new Font("Segoe UI", 9.5f),
            Padding = new Point(12, 6),
            DrawMode = TabDrawMode.OwnerDrawFixed,
            SizeMode = TabSizeMode.Fixed,
            ItemSize = new Size(98, 34),
        };
        tabs.DrawItem += (_, e) =>
        {
            var selected = e.Index == tabs.SelectedIndex;
            using var brush = new SolidBrush(selected ? Surface : Background);
            e.Graphics.FillRectangle(brush, e.Bounds);
            TextRenderer.DrawText(e.Graphics, tabs.TabPages[e.Index].Text,
                tabs.Font, e.Bounds, selected ? Foreground : Muted,
                TextFormatFlags.HorizontalCenter |
                TextFormatFlags.VerticalCenter |
                TextFormatFlags.EndEllipsis);
        };
        tabs.TabPages.Add(BuildAppearance());
        tabs.TabPages.Add(BuildChat());
        tabs.TabPages.Add(BuildFields("AI Models",
            "Model AI lokal (Ollama)",
            "Gunakan nama model yang sudah terpasang di Ollama. Simpan, lalu restart Satou.",
            new[] {
                ("SATOU_MODEL_CHAT", "Chat model", "Model utama untuk percakapan.", Array.Empty<string>()),
                ("SATOU_MODEL_FAST", "Fast model", "Model ringan untuk tugas sederhana.", Array.Empty<string>()),
                ("SATOU_MODEL_VISION", "Vision model", "Model visual jika fitur vision diizinkan.", Array.Empty<string>()),
                ("SATOU_MODEL_EMBED", "Embedding model", "Model embedding lokal.", Array.Empty<string>()),
                ("SATOU_LANGUAGE", "Bahasa utama", "Bahasa untuk respons default.", new[] {"id", "en"}),
            }));
        tabs.TabPages.Add(BuildFields("Voice",
            "Speech & TTS",
            "Pengaturan STT dan TTS lokal. F7/F8/F9 tetap berlaku.",
            new[] {
                ("SATOU_STT_MODEL", "Whisper model", "tiny / base / small / medium", new[] {"tiny", "base", "small", "medium"}),
                ("SATOU_STT_LANGUAGE_MODE", "Language mode", "fixed / auto", new[] {"fixed", "auto"}),
                ("SATOU_STT_BEAM", "STT beam size", "1–10, lebih besar bisa lebih lambat.", Array.Empty<string>()),
                ("SATOU_TTS_BACKEND", "TTS backend", "Pilih backend suara aktif.", new[] {"auto", "supertonic", "piper", "windows"}),
                ("SATOU_SUPERTONIC_VOICE", "Supertonic voice", "Pilih voice style F1–F5 yang tersedia di aset lokal.", new[] {"F1", "F2", "F3", "F4", "F5"}),
                ("SATOU_SUPERTONIC_LANGUAGE", "Supertonic language", "auto / id / en / na.", new[] {"auto", "id", "en", "na"}),
                ("SATOU_SUPERTONIC_SPEED", "Supertonic speed", "Kecepatan 0.5–2.0, default 1.05.", Array.Empty<string>()),
                ("SATOU_SUPERTONIC_VOLUME_GAIN", "Supertonic volume gain", "Penguatan volume 0.1–2.0 (dibatasi backend).", Array.Empty<string>()),
                ("SATOU_SUPERTONIC_STEPS", "Supertonic steps", "1–32, bergantung kualitas dan beban CPU.", Array.Empty<string>()),
                ("SATOU_PIPER_SPEED", "Piper speed", "0.7–1.5, berpengaruh saat backend Piper aktif.", Array.Empty<string>()),
                ("SATOU_SUPERTONIC_LIVE_STREAM", "Live Supertonic streaming", "Memainkan audio secara bertahap.", new[] {"false", "true"}),
                ("SATOU_VOICE_CONCISE", "Concise voice", "Jawaban suara lebih singkat.", new[] {"false", "true"}),
                ("SATOU_VOICE_MAX_TOKENS", "Voice max tokens", "Batas panjang jawaban suara.", Array.Empty<string>()),
            }));
        tabs.TabPages.Add(BuildFields("Runtime",
            "Runtime & Performance",
            "Pengaturan performa AI; semua perubahan memerlukan restart.",
            new[] {
                ("SATOU_NUM_CTX", "Context window", "1024–32768 token; RAM lebih besar bila dinaikkan.", Array.Empty<string>()),
                ("SATOU_MAX_TOKENS", "Chat max tokens", "Panjang maksimal respons teks.", Array.Empty<string>()),
                ("SATOU_VOICE_CONCISE_MAX_TOKENS", "Concise max tokens", "Batas jawaban saat concise aktif.", Array.Empty<string>()),
                ("SATOU_LLM_STREAMING", "LLM streaming", "Streaming jawaban model.", new[] {"false", "true"}),
                ("SATOU_OLLAMA_KEEP_ALIVE", "Ollama keep-alive", "Contoh 5m, 30m, 1h, atau 0.", Array.Empty<string>()),
                ("SATOU_VOICE_WARMUP", "Voice warmup", "Preload STT/LLM saat start.", new[] {"false", "true"}),
                ("SATOU_TTS_CHUNKED", "TTS chunked", "Audio dalam potongan pendek.", new[] {"false", "true"}),
                ("SATOU_TTS_CHUNK_CHARS", "TTS chunk characters", "40–1000 karakter per chunk.", Array.Empty<string>()),
                ("SATOU_PROFILE", "Performance logs", "Tampilkan pengukuran performa di terminal.", new[] {"false", "true"}),
            }));
        tabs.TabPages.Add(BuildControls());
        Controls.Add(tabs);
    }

    private TabPage NewPage(string text)
    {
        return new TabPage(text) { BackColor = Background, ForeColor = Foreground, Padding = Padding.Empty };
    }

    private static FlowLayoutPanel Stack(TabPage page)
    {
        var panel = new FlowLayoutPanel
        {
            Dock = DockStyle.Fill, FlowDirection = FlowDirection.TopDown,
            WrapContents = false, AutoScroll = true,
            Padding = new Padding(20, 16, 16, 16),
            BackColor = Background,
        };
        page.Controls.Add(panel);
        return panel;
    }

    private static Label TextLine(string text, int height, bool heading = false)
    {
        return new Label
        {
            Text = text, Width = 570, Height = height,
            AutoEllipsis = !heading,
            ForeColor = heading ? Foreground : Muted,
            Font = new Font("Segoe UI", heading ? 12f : 9f,
                            heading ? FontStyle.Bold : FontStyle.Regular),
            TextAlign = ContentAlignment.MiddleLeft,
            Margin = new Padding(0, 0, 0, 6),
        };
    }

    private static Button MakeButton(string name, EventHandler handler)
    {
        var result = new Button
        {
            Text = name, Width = 564, Height = 39, Cursor = Cursors.Hand,
            BackColor = Surface, ForeColor = Foreground,
            FlatStyle = FlatStyle.Flat, Margin = new Padding(0, 4, 0, 5),
        };
        result.FlatAppearance.BorderColor = Color.FromArgb(66, 74, 99);
        result.Click += handler;
        return result;
    }

    private TabPage BuildChat()
    {
        var page = NewPage("Chat");
        var panel = Stack(page);
        var pref = getChatPreferences();
        panel.Controls.Add(TextLine("Chat & subtitle", 38, true));
        panel.Controls.Add(TextLine("Pilihan langsung berlaku; tidak perlu restart Satou.", 32));
        ComboBox Choice(string label, string[] items, int index)
        {
            panel.Controls.Add(TextLine(label, 28, true));
            var box = new ComboBox { Width = 564, DropDownStyle = ComboBoxStyle.DropDownList,
                BackColor = Surface, ForeColor = Foreground, FlatStyle = FlatStyle.Flat };
            box.Items.AddRange(items); box.SelectedIndex = index; panel.Controls.Add(box); return box;
        }
        var mode = Choice("Tampilan jawaban", new[] { "Instant saat suara mulai", "Sinkron suara (per bagian / estimasi)",
            "Setelah suara selesai", "Langsung saat teks tersedia", "Typewriter (karakter bertahap)" },
            pref.RevealMode switch { "sync" => 1, "after" => 2, "immediate" => 3, "typewriter" => 4, _ => 0 });
        var size = Choice("Ukuran chat", new[] { "Fixed / manual", "Adaptive / mengikuti isi" }, pref.SizeMode == "adaptive" ? 1 : 0);
        NumericUpDown Number(string name, int min, int max, int value)
        {
            panel.Controls.Add(TextLine(name, 27, true));
            var n = new NumericUpDown { Minimum = min, Maximum = max, Value = value,
                Width = 200, BackColor = Surface, ForeColor = Foreground };
            panel.Controls.Add(n); return n;
        }
        var width = Number("Lebar jendela (px)", 330, 1100, pref.Width);
        var height = Number("Tinggi mode fixed (px)", 180, 900, pref.Height);
        var speed = Number("Kecepatan typewriter / fallback (karakter/detik)", 5, 60, pref.RevealSpeed);
        var auto = new CheckBox { Text = "Buka chat otomatis saat F9 (tanpa fokus)", Width = 564, Height = 34,
            Checked = pref.AutoOpenVoice, ForeColor = Foreground, BackColor = Background };
        panel.Controls.Add(auto);
        panel.Controls.Add(MakeButton("Terapkan pengaturan chat", (_, _) => setChatPreferences(new ChatPreferences(
            new[] { "instant", "sync", "after", "immediate", "typewriter" }[mode.SelectedIndex],
            size.SelectedIndex == 1 ? "adaptive" : "fixed", (int)width.Value, (int)height.Value,
            (int)speed.Value, auto.Checked))));
        panel.Controls.Add(TextLine("Tarik pinggir jendela untuk ubah ukuran. Adaptive mengatur tinggi; Show All memakai tinggi fixed.", 44));
        return page;
    }

    private TabPage BuildAppearance()
    {
        var page = NewPage("Appearance");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("Appearance", 38, true));
        panel.Controls.Add(TextLine(
            "Ubah profil, ukuran dan aset karakter tanpa mengganti AI atau voice.", 35));
        panel.Controls.Add(TextLine("Model visual", 28, true));

        avatarModeSelector = new ComboBox
        {
            Width = 564, Height = 32, DropDownStyle = ComboBoxStyle.DropDownList,
            BackColor = Surface, ForeColor = Foreground,
            FlatStyle = FlatStyle.Flat,
        };
        avatarModeSelector.Items.AddRange(new object[] { "Chibi 2D", "Full-size 2D" });
        avatarModeSelector.SelectedIndex = currentMode() == "full" ? 1 : 0;
        avatarModeSelector.SelectedIndexChanged += (_, _) =>
        {
            if (updatingSize || avatarModeSelector == null) return;
            changeMode(avatarModeSelector.SelectedIndex == 0 ? "chibi" : "full");
            NotifyAvatarSize(currentMode(), currentHeight());
        };
        panel.Controls.Add(avatarModeSelector);
        panel.Controls.Add(TextLine("Ukuran karakter · seperti slider volume", 30, true));

        var controls = new TableLayoutPanel
        {
            Width = 564, Height = 54, ColumnCount = 4,
            Margin = new Padding(0, 0, 0, 6),
            BackColor = Background,
        };
        controls.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 42));
        controls.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        controls.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 42));
        controls.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 72));
        var minus = MakeButton("−", (_, _) => AdjustSize(-20));
        minus.Dock = DockStyle.Fill;
        minus.Width = 40;
        var plus = MakeButton("+", (_, _) => AdjustSize(+20));
        plus.Dock = DockStyle.Fill;
        plus.Width = 40;
        avatarSizeSlider = new TrackBar
        {
            Minimum = 80, Maximum = 600, Value = 200,
            TickStyle = TickStyle.None, AutoSize = false,
            Height = 32, Dock = DockStyle.Fill,
            BackColor = Background, SmallChange = 10, LargeChange = 20,
        };
        avatarSizeSlider.ValueChanged += (_, _) =>
        {
            if (!updatingSize) setHeight(avatarSizeSlider.Value);
        };
        sizeValue = new Label
        {
            Dock = DockStyle.Fill, ForeColor = Foreground,
            TextAlign = ContentAlignment.MiddleRight, Text = "200 px",
        };
        controls.Controls.Add(minus, 0, 0);
        controls.Controls.Add(avatarSizeSlider, 1, 0);
        controls.Controls.Add(plus, 2, 0);
        controls.Controls.Add(sizeValue, 3, 0);
        panel.Controls.Add(controls);
        panel.Controls.Add(MakeButton("Reset ukuran karakter", (_, _) =>
            setHeight(currentMode() == "chibi" ? 200 : 450)));
        NotifyAvatarSize(currentMode(), currentHeight());

        panel.Controls.Add(TextLine("Posisi dan jendela", 30, true));
        var anchor = new ComboBox
        {
            Width = 564, DropDownStyle = ComboBoxStyle.DropDownList,
            BackColor = Surface, ForeColor = Foreground,
            FlatStyle = FlatStyle.Flat,
        };
        anchor.Items.AddRange(new object[] { "Left", "Right" });
        anchor.SelectedIndex = currentAnchor() == "left" ? 0 : 1;
        anchor.SelectedIndexChanged += (_, _) =>
            changeAnchor(anchor.SelectedIndex == 0 ? "left" : "right");
        panel.Controls.Add(anchor);

        var topmost = new CheckBox
        {
            Text = "Always on top", Width = 564, Height = 34,
            Checked = isAlwaysOnTop(), ForeColor = Foreground,
            BackColor = Background,
        };
        topmost.CheckedChanged += (_, _) => changeAlwaysOnTop(topmost.Checked);
        panel.Controls.Add(topmost);
        panel.Controls.Add(MakeButton("Reset position ke monitor utama",
            (_, _) => resetPosition()));
        panel.Controls.Add(TextLine(
            "Sprite disimpan lokal dalam workspace/avatar/chibi atau /full.", 38));
        panel.Controls.Add(MakeButton("Buka folder custom sprite", (_, _) => OpenArtFolder()));
        panel.Controls.Add(MakeButton("Reload model visual", (_, _) => reloadSprites()));
        panel.Controls.Add(MakeButton("Tutup avatar", (_, _) => exitAvatar()));
        panel.Controls.Add(TextLine(
            "Catatan: dukungan multi-skin dalam satu profil akan menjadi tahap berikutnya.", 44));
        return page;
    }

    private void AdjustSize(int delta)
    {
        if (avatarSizeSlider == null) return;
        setHeight(Math.Clamp(avatarSizeSlider.Value + delta,
                             avatarSizeSlider.Minimum, avatarSizeSlider.Maximum));
    }

    public void NotifyAvatarSize(string mode, int height)
    {
        if (avatarSizeSlider == null) return;
        updatingSize = true;
        try
        {
            if (avatarModeSelector != null)
            {
                var expected = mode == "full" ? 1 : 0;
                if (avatarModeSelector.SelectedIndex != expected)
                    avatarModeSelector.SelectedIndex = expected;
            }
            avatarSizeSlider.Minimum = mode == "full" ? 300 : 80;
            avatarSizeSlider.Maximum = mode == "full" ? 900 : 600;
            avatarSizeSlider.Value = Math.Clamp(height, avatarSizeSlider.Minimum, avatarSizeSlider.Maximum);
            if (sizeValue != null) sizeValue.Text = avatarSizeSlider.Value + " px";
        }
        finally { updatingSize = false; }
    }

    private TabPage BuildFields(
        string title, string heading, string introduction,
        (string Key, string Label, string Help, string[] Choices)[] fields)
    {
        var page = NewPage(title);
        var panel = Stack(page);
        panel.Controls.Add(TextLine(heading, 38, true));
        panel.Controls.Add(TextLine(introduction, 38));
        foreach (var (key, label, help, options) in fields)
        {
            panel.Controls.Add(TextLine(label, 26, true));
            Control editor;
            if (options.Length > 0)
            {
                var combo = new ComboBox
                {
                    Width = 564, Height = 34,
                    DropDownStyle = ComboBoxStyle.DropDownList,
                    BackColor = Surface, ForeColor = Foreground,
                    FlatStyle = FlatStyle.Flat,
                };
                combo.Items.AddRange(options.Cast<object>().ToArray());
                var value = initialValues[key];
                combo.SelectedItem = options.Contains(value) ? value : options[0];
                editor = combo;
            }
            else
            {
                editor = new TextBox
                {
                    Text = initialValues[key], Width = 564, Height = 32,
                    MaxLength = 96, BackColor = Surface, ForeColor = Foreground,
                    BorderStyle = BorderStyle.FixedSingle,
                };
            }
            editor.Margin = new Padding(0, 0, 0, 3);
            envEditors.Add(key, editor);
            panel.Controls.Add(editor);
            panel.Controls.Add(TextLine(help, 27));
        }

        panel.Controls.Add(MakeButton("Simpan pengaturan · restart diperlukan",
            (_, _) => SaveRuntimeSettings()));
        panel.Controls.Add(TextLine(
            "Hanya model dan pengaturan non-rahasia. API key dan izin tools tidak tersedia.", 48));
        return page;
    }

    private void SaveRuntimeSettings()
    {
        var values = envEditors.ToDictionary(pair => pair.Key,
                           pair => pair.Value.Text.Trim(), StringComparer.Ordinal);
        var saved = SafeEnvSettings.TrySave(projectRoot, values, out var message);
        MessageBox.Show(this, message, saved ? "Satou · Settings" : "Pengaturan tidak valid",
                        MessageBoxButtons.OK,
                        saved ? MessageBoxIcon.Information : MessageBoxIcon.Warning);
    }

    private TabPage BuildControls()
    {
        var page = NewPage("Controls");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("Controls & Privacy", 38, true));
        panel.Controls.Add(TextLine(
            "Shortcut desktop dan voice berikut ditampilkan untuk referensi.", 44));
        foreach (var value in new[]
        {
            "Klik kanan avatar — buka chat minimalis",
            "Panah kiri/kanan — navigasi pasangan tanya dan jawab",
            "Show All — tampilkan seluruh chat sementara",
            "− / + atau slider — ubah tinggi karakter",
            "Drag pada tubuh — pindahkan avatar",
            "F9 — mulai / ulang rekaman",
            "F8 — konfirmasi transkrip (bukan izin tool)",
            "F7 — edit transkrip pada terminal",
            "ESC — batal / stop suara; Ctrl+C — keluar",
        })
            panel.Controls.Add(TextLine(value, 36));

        panel.Controls.Add(TextLine("Keamanan", 32, true));
        panel.Controls.Add(TextLine(
            "Izin screenshot, tool execution, cloud dan API key tidak dapat diubah lewat GUI.", 50));
        panel.Controls.Add(TextLine(
            "Remap F7/F8/F9 dan setting .env sensitif belum diaktifkan agar voice tetap aman.", 52));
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
            var info = new ProcessStartInfo { FileName = "explorer.exe", UseShellExecute = false };
            info.ArgumentList.Add(folder);
            Process.Start(info);
        }
        catch (Exception exception) when (exception is IOException
                                          or System.ComponentModel.Win32Exception
                                          or UnauthorizedAccessException)
        {
            MessageBox.Show(this, "Folder model visual tidak dapat dibuka.", "Satou",
                            MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }
}
