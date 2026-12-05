using System;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Windows.Forms;
using System.Drawing;

namespace Satou.Desktop;

internal sealed record CapriCommandPresetSlot(
    string Name = "",
    string Icon = "",
    string Command = "")
{
    internal bool Configured => !string.IsNullOrWhiteSpace(Command);

    internal bool Valid =>
        Safe(Name, 32) && Safe(Icon, 8) && Safe(Command, 500);

    private static bool Safe(string? value, int maximum) =>
        value != null && value.Length <= maximum &&
        !value.Any(char.IsControl);
}

internal sealed record CapriCommandPresetPreferences(
    bool Expanded = false,
    CapriCommandPresetSlot[]? Slots = null)
{
    internal const int SlotCount = 12;

    internal static CapriCommandPresetPreferences Default =>
        new(false, Enumerable.Range(0, SlotCount)
            .Select(_ => new CapriCommandPresetSlot()).ToArray());

    internal bool Valid =>
        Slots is { Length: SlotCount } &&
        Slots.All(slot => slot != null && slot.Valid);

    internal static string PathFor(string root) =>
        Path.Combine(root, "workspace", "avatar", "capri-command-presets.json");

    internal static CapriCommandPresetPreferences Load(string? root)
    {
        if (string.IsNullOrWhiteSpace(root)) return Default;
        try
        {
            string file = PathFor(root);
            if (!File.Exists(file) || new FileInfo(file).Length > 16 * 1024 ||
                IsReparsePoint(file)) return Default;

            string json = File.ReadAllText(file);
            using var document = JsonDocument.Parse(json,
                new JsonDocumentOptions { MaxDepth = 8 });
            if (document.RootElement.ValueKind != JsonValueKind.Object)
                return Default;

            var fields = new System.Collections.Generic.HashSet<string>(
                StringComparer.Ordinal);
            foreach (var field in document.RootElement.EnumerateObject())
                if (!fields.Add(field.Name)) return Default;

            var value = JsonSerializer.Deserialize<CapriCommandPresetPreferences>(json);
            return value?.Valid == true ? value : Default;
        }
        catch (Exception exception) when (exception is IOException or
            UnauthorizedAccessException or JsonException or ArgumentException)
        {
            return Default;
        }
    }

    internal static bool Save(string? root, CapriCommandPresetPreferences value)
    {
        if (string.IsNullOrWhiteSpace(root) || !value.Valid) return false;
        string? temporary = null;
        try
        {
            string workspace = Path.Combine(root, "workspace");
            string folder = Path.Combine(workspace, "avatar");
            string file = PathFor(root);
            foreach (string path in new[] { workspace, folder, file })
                if ((File.Exists(path) || Directory.Exists(path)) &&
                    IsReparsePoint(path)) return false;

            Directory.CreateDirectory(folder);
            temporary = Path.Combine(folder,
                ".capri-presets-" + Guid.NewGuid().ToString("N") + ".tmp");
            File.WriteAllText(temporary, JsonSerializer.Serialize(value));
            File.Move(temporary, file, true);
            return true;
        }
        catch (Exception exception) when (exception is IOException or
            UnauthorizedAccessException or ArgumentException)
        {
            return false;
        }
        finally
        {
            if (temporary != null)
            {
                try { File.Delete(temporary); }
                catch (IOException) { }
                catch (UnauthorizedAccessException) { }
            }
        }
    }

    private static bool IsReparsePoint(string path) =>
        (File.Exists(path) || Directory.Exists(path)) &&
        (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0;
}

internal sealed class CapriCommandPresetMenu : Form
{
    private readonly Func<string, bool> submitCommand;
    private readonly Func<CapriCommandPresetPreferences, bool> savePreferences;
    private readonly TableLayoutPanel shell;
    private readonly Panel header;
    private readonly FlowLayoutPanel grid;
    private readonly Label title;
    private readonly Label status;
    private readonly Button expandButton;
    private readonly Button editButton;
    private readonly Button closeButton;
    private readonly Font slotFont = new("Segoe UI Emoji", 9.5f, FontStyle.Bold);
    private readonly Font headerFont = new("Segoe UI", 8f, FontStyle.Bold);
    private readonly Font titleFont = new("Segoe UI", 9f, FontStyle.Bold);
    private CapriCommandPresetPreferences preferences;
    private DockVisualStyle palette;
    private bool editorOpen;

    internal CapriCommandPresetMenu(
        CapriCommandPresetPreferences initial,
        string theme,
        Func<string, bool> submit,
        Func<CapriCommandPresetPreferences, bool> save)
    {
        preferences = initial.Valid ? initial : CapriCommandPresetPreferences.Default;
        submitCommand = submit;
        savePreferences = save;
        palette = DockVisualStyle.ForTheme(theme);

        Text = "Capri Command Presets";
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        AutoScaleMode = AutoScaleMode.None;
        TopMost = true;
        BackColor = palette.ShellBase;
        ForeColor = palette.Text;

        shell = new TableLayoutPanel {
            Dock = DockStyle.Fill,
            ColumnCount = 1,
            RowCount = 3,
            Margin = Padding.Empty,
            Padding = new Padding(1),
            BackColor = palette.ShellBase
        };
        shell.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        shell.RowStyles.Add(new RowStyle(SizeType.Absolute, 38));
        shell.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        shell.RowStyles.Add(new RowStyle(SizeType.Absolute, 27));

        header = new Panel { Dock = DockStyle.Fill, BackColor = palette.ShellShade };
        title = new Label {
            Text = "CAPRI  /  COMMAND PRESETS",
            Dock = DockStyle.Left,
            Width = 176,
            TextAlign = ContentAlignment.MiddleLeft,
            Padding = new Padding(10, 0, 0, 0),
            Font = titleFont,
            ForeColor = palette.Text,
            BackColor = palette.ShellShade
        };
        closeButton = HeaderButton("×", 30);
        editButton = HeaderButton("EDIT", 54);
        expandButton = HeaderButton("12 SLOT", 76);
        closeButton.Click += (_, _) => Hide();
        editButton.Click += (_, _) => OpenEditor(0);
        expandButton.Click += (_, _) => ToggleExpanded();
        header.Controls.Add(title);
        header.Controls.Add(closeButton);
        header.Controls.Add(editButton);
        header.Controls.Add(expandButton);

        grid = new FlowLayoutPanel {
            Dock = DockStyle.Fill,
            FlowDirection = FlowDirection.LeftToRight,
            WrapContents = true,
            AutoScroll = false,
            Padding = new Padding(5),
            Margin = Padding.Empty,
            BackColor = palette.ShellBase
        };
        status = new Label {
            Dock = DockStyle.Fill,
            TextAlign = ContentAlignment.MiddleLeft,
            Padding = new Padding(8, 0, 4, 0),
            AutoEllipsis = true,
            Font = Font,
            BackColor = palette.ShellShade,
            ForeColor = palette.Text,
            Text = "Klik slot untuk menjalankan · klik kanan untuk mengubah"
        };

        shell.Controls.Add(header, 0, 0);
        shell.Controls.Add(grid, 0, 1);
        shell.Controls.Add(status, 0, 2);
        Controls.Add(shell);

        Deactivate += (_, _) => {
            if (!editorOpen) Hide();
        };
        RefreshLayout();
    }

    internal void ApplyPalette(string theme)
    {
        palette = DockVisualStyle.ForTheme(theme);
        BackColor = palette.ShellBase;
        ForeColor = palette.Text;
        shell.BackColor = palette.ShellBase;
        header.BackColor = palette.ShellShade;
        title.BackColor = palette.ShellShade;
        title.ForeColor = palette.Text;
        grid.BackColor = palette.ShellBase;
        status.BackColor = palette.ShellShade;
        status.ForeColor = palette.Text;
        StyleHeaderButton(closeButton);
        StyleHeaderButton(editButton);
        StyleHeaderButton(expandButton);
        RefreshLayout();
    }

    internal void ShowNear(Rectangle anchor, Form owner)
    {
        if (IsDisposed || owner.IsDisposed) return;
        if (anchor.IsEmpty) anchor = owner.Bounds;
        TopMost = owner.TopMost;
        RefreshLayout();

        Rectangle work = Screen.FromRectangle(anchor).WorkingArea;
        int x = anchor.Right - Width;
        int y = anchor.Bottom + 6;
        if (y + Height > work.Bottom)
            y = anchor.Top - Height - 6;
        x = Math.Clamp(x, work.Left, Math.Max(work.Left, work.Right - Width));
        y = Math.Clamp(y, work.Top, Math.Max(work.Top, work.Bottom - Height));
        Location = new Point(x, y);

        if (!Visible) Show(owner);
        else Activate();
        BringToFront();
    }

    private Button HeaderButton(string text, int width)
    {
        var button = new Button {
            Text = text,
            Dock = DockStyle.Right,
            Width = width,
            FlatStyle = FlatStyle.Flat,
            UseVisualStyleBackColor = false,
            BackColor = palette.ButtonFill,
            ForeColor = palette.Text,
            Font = headerFont,
            Margin = Padding.Empty,
            Cursor = Cursors.Hand,
            TabStop = true
        };
        button.FlatAppearance.BorderSize = 1;
        button.FlatAppearance.BorderColor = palette.ButtonBorder;
        button.FlatAppearance.MouseOverBackColor = palette.ButtonHover;
        return button;
    }

    private void StyleHeaderButton(Button button)
    {
        button.BackColor = palette.ButtonFill;
        button.ForeColor = palette.Text;
        button.FlatAppearance.BorderColor = palette.ButtonBorder;
        button.FlatAppearance.MouseOverBackColor = palette.ButtonHover;
    }

    private void RefreshLayout()
    {
        if (IsDisposed) return;
        int visibleCount = preferences.Expanded ? 12 : 6;
        int rows = visibleCount / 3;
        ClientSize = new Size(380, 38 + rows * 76 + 27 + 2);
        expandButton.Text = preferences.Expanded ? "6 SLOT" : "12 SLOT";

        grid.SuspendLayout();
        foreach (Control control in grid.Controls.Cast<Control>().ToArray())
            control.Dispose();
        grid.Controls.Clear();

        var slots = preferences.Slots ?? CapriCommandPresetPreferences.Default.Slots!;
        for (int index = 0; index < visibleCount; index++)
        {
            int slotIndex = index;
            var slot = slots[slotIndex];
            string label = string.IsNullOrWhiteSpace(slot.Name)
                ? "Slot " + (slotIndex + 1).ToString("00")
                : slot.Name;
            string icon = string.IsNullOrWhiteSpace(slot.Icon) ? "＋" : slot.Icon;
            string text = icon + Environment.NewLine + label;
            var button = new Button {
                Size = new Size(110, 66),
                Margin = new Padding(4),
                Text = text,
                TextAlign = ContentAlignment.MiddleCenter,
                Font = slotFont,
                FlatStyle = FlatStyle.Flat,
                UseVisualStyleBackColor = false,
                BackColor = slot.Configured ? palette.ButtonFill : palette.NamePlate,
                ForeColor = palette.Text,
                Cursor = Cursors.Hand,
                AccessibleName = slot.Configured
                    ? "Jalankan preset " + label
                    : "Atur preset slot " + (slotIndex + 1).ToString(),
                AccessibleDescription = slot.Command
            };
            button.FlatAppearance.BorderSize = 1;
            button.FlatAppearance.BorderColor = palette.ButtonBorder;
            button.FlatAppearance.MouseOverBackColor = palette.ButtonHover;
            button.Click += (_, _) => ActivateSlot(slotIndex);
            button.MouseUp += (_, e) => {
                if (e.Button == MouseButtons.Right)
                    OpenEditor(slotIndex);
            };
            grid.Controls.Add(button);
        }
        grid.ResumeLayout(true);
    }

    private void ToggleExpanded()
    {
        var next = preferences with { Expanded = !preferences.Expanded };
        if (!Persist(next))
            status.Text = "Gagal menyimpan tampilan 6/12 slot.";
    }

    private bool Persist(CapriCommandPresetPreferences next)
    {
        if (!next.Valid || !savePreferences(next)) return false;
        preferences = next;
        RefreshLayout();
        return true;
    }

    private void ActivateSlot(int index)
    {
        var slots = preferences.Slots ?? CapriCommandPresetPreferences.Default.Slots!;
        if (index < 0 || index >= slots.Length) return;
        var slot = slots[index];
        if (!slot.Configured)
        {
            OpenEditor(index);
            return;
        }

        status.Text = "Mengirim: " + (string.IsNullOrWhiteSpace(slot.Name)
            ? "Slot " + (index + 1).ToString("00") : slot.Name);
        if (submitCommand(slot.Command))
            Hide();
        else
            status.Text = "Belum terkirim. Pastikan Capri siap dan tidak ada draft Chat yang terkunci.";
    }

    private void OpenEditor(int selectedSlot)
    {
        if (editorOpen || IsDisposed) return;
        editorOpen = true;
        try
        {
            using var editor = new CapriCommandPresetEditor(
                preferences, palette, selectedSlot);
            if (editor.ShowDialog(this) == DialogResult.OK)
            {
                if (Persist(editor.Result))
                    status.Text = "Preset tersimpan.";
                else
                    MessageBox.Show(this,
                        "Preset tidak dapat disimpan. Periksa akses folder workspace/avatar.",
                        "Capri Command Presets", MessageBoxButtons.OK,
                        MessageBoxIcon.Warning);
            }
        }
        finally
        {
            editorOpen = false;
            if (!IsDisposed && Visible)
            {
                Activate();
                BringToFront();
            }
        }
    }

    protected override void Dispose(bool disposing)
    {
        base.Dispose(disposing);
        if (disposing)
        {
            slotFont.Dispose();
            headerFont.Dispose();
            titleFont.Dispose();
        }
    }
}

internal sealed class CapriCommandPresetEditor : Form
{
    private readonly CapriCommandPresetSlot[] slots;
    private readonly CapriCommandPresetPreferences original;
    private readonly DockVisualStyle palette;
    private readonly ComboBox slotPicker;
    private readonly TextBox nameEditor;
    private readonly TextBox iconEditor;
    private readonly TextBox commandEditor;
    private int selectedSlot;
    private bool loading;

    internal CapriCommandPresetPreferences Result { get; private set; }

    internal CapriCommandPresetEditor(
        CapriCommandPresetPreferences initial,
        DockVisualStyle style,
        int selectedIndex)
    {
        original = initial.Valid ? initial : CapriCommandPresetPreferences.Default;
        slots = original.Slots!.ToArray();
        Result = original;
        palette = style;

        Text = "Edit Capri Command Presets";
        FormBorderStyle = FormBorderStyle.FixedDialog;
        StartPosition = FormStartPosition.CenterParent;
        ShowInTaskbar = false;
        MinimizeBox = false;
        MaximizeBox = false;
        ClientSize = new Size(650, 322);
        BackColor = palette.ShellBase;
        ForeColor = palette.Text;
        Font = SystemFonts.MessageBoxFont;

        var layout = new TableLayoutPanel {
            Dock = DockStyle.Fill,
            ColumnCount = 2,
            RowCount = 6,
            Padding = new Padding(16),
            BackColor = palette.ShellBase
        };
        layout.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 142));
        layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 40));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 40));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 40));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 40));
        layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 44));

        slotPicker = new ComboBox {
            Dock = DockStyle.Fill,
            DropDownStyle = ComboBoxStyle.DropDownList,
            BackColor = palette.NamePlate,
            ForeColor = palette.Text,
            IntegralHeight = false
        };
        for (int i = 0; i < CapriCommandPresetPreferences.SlotCount; i++)
            slotPicker.Items.Add("Slot " + (i + 1).ToString("00"));
        slotPicker.SelectedIndexChanged += (_, _) => {
            if (loading || slotPicker.SelectedIndex < 0) return;
            CaptureSelected();
            selectedSlot = slotPicker.SelectedIndex;
            LoadSelected();
        };

        nameEditor = EditorBox(32);
        iconEditor = EditorBox(8);
        commandEditor = EditorBox(500);

        layout.Controls.Add(FieldLabel("Slot"), 0, 0);
        layout.Controls.Add(slotPicker, 1, 0);
        layout.Controls.Add(FieldLabel("Nama"), 0, 1);
        layout.Controls.Add(nameEditor, 1, 1);
        layout.Controls.Add(FieldLabel("Ikon / logo"), 0, 2);
        layout.Controls.Add(iconEditor, 1, 2);
        layout.Controls.Add(FieldLabel("Perintah Capri"), 0, 3);
        layout.Controls.Add(commandEditor, 1, 3);

        var help = new Label {
            Dock = DockStyle.Fill,
            Text = "Contoh: capri buka firefox. Ikon dapat berupa emoji atau simbol. Nama dan ikon boleh dikosongkan; slot tanpa perintah akan dianggap belum diatur.",
            TextAlign = ContentAlignment.MiddleLeft,
            ForeColor = palette.Text,
            BackColor = palette.ShellBase,
            AutoEllipsis = true
        };
        layout.Controls.Add(help, 0, 4);
        layout.SetColumnSpan(help, 2);

        var actions = new FlowLayoutPanel {
            Dock = DockStyle.Fill,
            FlowDirection = FlowDirection.RightToLeft,
            WrapContents = false,
            BackColor = palette.ShellBase,
            Margin = Padding.Empty
        };
        var save = ActionButton("Simpan", true);
        var cancel = ActionButton("Batal", false);
        var clear = ActionButton("Kosongkan slot", false);
        save.Click += (_, _) => SaveAndClose();
        cancel.Click += (_, _) => { DialogResult = DialogResult.Cancel; Close(); };
        clear.Click += (_, _) => {
            nameEditor.Clear();
            iconEditor.Clear();
            commandEditor.Clear();
        };
        actions.Controls.Add(save);
        actions.Controls.Add(cancel);
        actions.Controls.Add(clear);
        layout.Controls.Add(actions, 0, 5);
        layout.SetColumnSpan(actions, 2);
        Controls.Add(layout);

        AcceptButton = save;
        CancelButton = cancel;
        selectedSlot = Math.Clamp(selectedIndex, 0,
            CapriCommandPresetPreferences.SlotCount - 1);
        loading = true;
        try { slotPicker.SelectedIndex = selectedSlot; }
        finally { loading = false; }
        LoadSelected();
    }

    private Label FieldLabel(string value) => new() {
        Text = value,
        Dock = DockStyle.Fill,
        TextAlign = ContentAlignment.MiddleLeft,
        ForeColor = palette.Text,
        BackColor = palette.ShellBase
    };

    private TextBox EditorBox(int maximum) => new() {
        Dock = DockStyle.Fill,
        MaxLength = maximum,
        BorderStyle = BorderStyle.FixedSingle,
        BackColor = palette.NamePlate,
        ForeColor = palette.Text,
        Margin = new Padding(2, 5, 2, 5)
    };

    private Button ActionButton(string text, bool primary)
    {
        var button = new Button {
            Text = text,
            Width = primary ? 92 : 112,
            Height = 32,
            FlatStyle = FlatStyle.Flat,
            UseVisualStyleBackColor = false,
            BackColor = primary ? palette.ButtonFill : palette.NamePlate,
            ForeColor = palette.Text,
            Cursor = Cursors.Hand,
            Margin = new Padding(4, 4, 0, 4)
        };
        button.FlatAppearance.BorderSize = 1;
        button.FlatAppearance.BorderColor = palette.ButtonBorder;
        button.FlatAppearance.MouseOverBackColor = palette.ButtonHover;
        return button;
    }

    private void LoadSelected()
    {
        if (selectedSlot < 0 || selectedSlot >= slots.Length) return;
        loading = true;
        try
        {
            var slot = slots[selectedSlot];
            nameEditor.Text = slot.Name;
            iconEditor.Text = slot.Icon;
            commandEditor.Text = slot.Command;
        }
        finally { loading = false; }
    }

    private void CaptureSelected()
    {
        if (loading || selectedSlot < 0 || selectedSlot >= slots.Length) return;
        slots[selectedSlot] = new CapriCommandPresetSlot(
            nameEditor.Text.Trim(), iconEditor.Text.Trim(),
            commandEditor.Text.Trim());
    }

    private void SaveAndClose()
    {
        CaptureSelected();
        var next = original with { Slots = slots.ToArray() };
        if (!next.Valid)
        {
            MessageBox.Show(this,
                "Nama maksimal 32 karakter, ikon maksimal 8 karakter, dan perintah maksimal 500 karakter. Baris baru tidak diperbolehkan.",
                "Preset tidak valid", MessageBoxButtons.OK,
                MessageBoxIcon.Warning);
            return;
        }
        Result = next;
        DialogResult = DialogResult.OK;
        Close();
    }
}
