using System;
using System.Collections.Generic;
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
    public string IconFile { get; init; } = "";

    internal bool Configured => !string.IsNullOrWhiteSpace(Command);

    internal bool Valid =>
        Safe(Name, 32) && Safe(Icon, 8) && Safe(Command, 500) &&
        CapriCommandPresetIconCatalog.ValidAssetPath(IconFile);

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

internal sealed class CapriCommandPresetMenu : CapriDockModuleForm
{
    private readonly Func<string, bool> submitCommand;
    private readonly Func<CapriCommandPresetPreferences, bool> savePreferences;
    private readonly string? projectRoot;
    private readonly TableLayoutPanel shell;
    private readonly Panel header;
    private readonly FlowLayoutPanel grid;
    private readonly Label title;
    private readonly Label status;
    private readonly Button expandButton;
    private readonly Button editButton;
    private readonly Button closeButton;
    private readonly Font headerFont = new("Segoe UI", 8f, FontStyle.Bold);
    private readonly Font titleFont = new("Segoe UI", 9f, FontStyle.Bold);
    private readonly ToolTip tips = new();
    private CapriCommandPresetPreferences preferences;
    private DockVisualStyle palette;
    private bool editorOpen;
    private bool layoutDirty = true;
    private int renderedSlotCount;
    private Form? placementDock;
    private Rectangle lastAnchor;
    private Rectangle lastAvoid;

    internal CapriCommandPresetMenu(
        CapriCommandPresetPreferences initial,
        string theme,
        string? root,
        Func<string, bool> submit,
        Func<CapriCommandPresetPreferences, bool> save) : base(true)
    {
        preferences = initial.Valid ? initial : CapriCommandPresetPreferences.Default;
        projectRoot = root;
        submitCommand = submit;
        savePreferences = save;
        palette = DockVisualStyle.ForTheme(theme);

        Text = "Capri Command Presets";
        TopMost = true;
        Padding = new Padding(2);
        BackColor = palette.RailPrimary;
        ForeColor = palette.Text;

        shell = new TableLayoutPanel {
            Dock = DockStyle.Fill,
            ColumnCount = 1,
            RowCount = 3,
            Margin = Padding.Empty,
            Padding = Padding.Empty,
            BackColor = palette.ShellBase
        };
        shell.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        shell.RowStyles.Add(new RowStyle(SizeType.Absolute, 36));
        shell.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        shell.RowStyles.Add(new RowStyle(SizeType.Absolute, 26));

        header = new Panel { Dock = DockStyle.Fill, BackColor = palette.ShellShade };
        title = new Label {
            Text = "CAPRI  /  COMMAND PRESETS",
            Dock = DockStyle.Left,
            Width = 178,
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
        editButton.Click += (_, _) => OpenEditor(FirstEmptySlot());
        expandButton.Click += (_, _) => ToggleExpanded();
        header.Controls.Add(title);
        header.Controls.Add(closeButton);
        header.Controls.Add(editButton);
        header.Controls.Add(expandButton);

        grid = new FlowLayoutPanel {
            Dock = DockStyle.Fill,
            FlowDirection = FlowDirection.LeftToRight,
            WrapContents = true,
            AutoScroll = true,
            Padding = new Padding(5),
            Margin = Padding.Empty,
            BackColor = palette.ShellBase
        };
        status = new Label {
            Dock = DockStyle.Fill,
            TextAlign = ContentAlignment.MiddleLeft,
            Padding = new Padding(8, 0, 4, 0),
            AutoEllipsis = true,
            Font = new Font("Segoe UI", 8f),
            BackColor = palette.ShellShade,
            ForeColor = palette.Text,
            Text = "Klik slot untuk menjalankan · klik kanan untuk mengubah"
        };

        shell.Controls.Add(header, 0, 0);
        shell.Controls.Add(grid, 0, 1);
        shell.Controls.Add(status, 0, 2);
        Controls.Add(shell);

        RefreshLayout();
    }

    internal void ApplyPalette(string theme)
    {
        palette = DockVisualStyle.ForTheme(theme);
        base.ApplyPalette(palette);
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
        layoutDirty = true;
        RefreshLayout();
        RepositionLast();
    }

    internal bool ShowAboveDock(Form dock, Rectangle anchor, Rectangle avoid)
    {
        if (IsDisposed || dock.IsDisposed || !dock.Visible) return false;
        placementDock = dock;
        lastAnchor = anchor;
        lastAvoid = avoid;
        if (!PlaceAboveDock(dock, anchor, avoid)) return false;
        if (!Visible) Show(dock);
        BringToFront();
        return true;
    }

    internal bool PlaceAboveDock(Form dock, Rectangle anchor, Rectangle avoid)
    {
        if (IsDisposed || dock.IsDisposed || !dock.Visible) return false;
        placementDock = dock;
        lastAnchor = anchor;
        lastAvoid = avoid;

        Rectangle work = Screen.FromRectangle(dock.Bounds).WorkingArea;
        int availableHeight = dock.Top - work.Top - 6;
        if (availableHeight < 144) return false;

        int desiredHeight = 36 + (preferences.Expanded ? 3 : 2) * 70 + 26 + 4;
        var preferred = CapriCommandPresetPlacement.Above(
            dock.Bounds, anchor, avoid, new Size(390, desiredHeight), work);
        if (preferred.IsEmpty) return false;

        RefreshLayout(availableHeight, preferred.Width);
        var placement = CapriCommandPresetPlacement.Above(
            dock.Bounds, anchor, avoid, Size, work);
        if (placement.IsEmpty) return false;
        Bounds = placement;
        TopMost = dock.TopMost;
        return true;
    }

    private void RepositionLast()
    {
        if (Visible && placementDock is { IsDisposed: false, Visible: true })
            PlaceAboveDock(placementDock, lastAnchor, lastAvoid);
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
            TabStop = false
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

    private int FirstEmptySlot()
    {
        var slots = preferences.Slots ?? CapriCommandPresetPreferences.Default.Slots!;
        for (int i = 0; i < slots.Length; i++)
            if (!slots[i].Configured) return i;
        return 0;
    }

    private void RefreshLayout(int? availableHeight = null, int? availableWidth = null)
    {
        if (IsDisposed) return;
        int visibleCount = preferences.Expanded ? 12 : 6;
        int rows = preferences.Expanded ? 3 : 2;
        int desiredHeight = 36 + rows * 70 + 26 + 4;
        int height = availableHeight.HasValue
            ? Math.Min(desiredHeight, availableHeight.Value)
            : desiredHeight;
        int width = Math.Clamp(availableWidth ?? 390, 280, 390);
        if (height < 144) return;

        var wantedSize = new Size(width, height);
        if (ClientSize != wantedSize) ClientSize = wantedSize;
        expandButton.Text = preferences.Expanded ? "6 SLOT" : "12 SLOT";
        grid.AutoScroll = true;

        if (!layoutDirty && renderedSlotCount == visibleCount) return;
        grid.SuspendLayout();
        foreach (Control control in grid.Controls.Cast<Control>().ToArray())
            control.Dispose();
        grid.Controls.Clear();

        var slots = preferences.Slots ?? CapriCommandPresetPreferences.Default.Slots!;
        int tileWidth = preferences.Expanded ? 80 : 112;
        for (int index = 0; index < visibleCount; index++)
        {
            int slotIndex = index;
            var slot = slots[slotIndex];
            string label = string.IsNullOrWhiteSpace(slot.Name)
                ? "Slot " + (slotIndex + 1).ToString("00")
                : slot.Name;
            string icon = string.IsNullOrWhiteSpace(slot.Icon) ? "＋" : slot.Icon;
            var customImage = CapriCommandPresetIconCatalog.Load(projectRoot, slot.IconFile);
            var button = new CapriCommandPresetTile(
                label, icon, customImage, slot.Configured, palette)
            {
                Size = new Size(tileWidth, 64),
                Margin = new Padding(2),
                AccessibleName = slot.Configured
                    ? "Jalankan preset " + label
                    : "Atur preset slot " + (slotIndex + 1).ToString(),
                AccessibleDescription = slot.Command
            };
            button.Click += (_, _) => ActivateSlot(slotIndex);
            button.MouseUp += (_, e) => {
                if (e.Button == MouseButtons.Right)
                    OpenEditor(slotIndex);
            };
            tips.SetToolTip(button, slot.Configured
                ? label + " · " + slot.Command
                : "Atur perintah untuk " + label);
            grid.Controls.Add(button);
        }
        grid.ResumeLayout(true);
        renderedSlotCount = visibleCount;
        layoutDirty = false;
        status.Text = preferences.Expanded
            ? "12 slot · gulir jika ruang layar terbatas · klik kanan edit"
            : "6 slot · klik untuk menjalankan · klik kanan edit";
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
        layoutDirty = true;
        RefreshLayout();
        RepositionLast();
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
                preferences, palette, selectedSlot, projectRoot);
            if (editor.ShowDialog(this) == DialogResult.OK)
            {
                if (Persist(editor.Result))
                    status.Text = "Preset tersimpan.";
                else
                {
                    CapriCommandPresetIconCatalog.CleanupUnreferenced(projectRoot, preferences);
                    MessageBox.Show(this,
                        "Preset tidak dapat disimpan. Periksa akses folder workspace/avatar.",
                        "Capri Command Presets", MessageBoxButtons.OK,
                        MessageBoxIcon.Warning);
                }
            }
        }
        finally
        {
            editorOpen = false;
            if (!IsDisposed && Visible)
                BringToFront();
        }
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing)
        {
            tips.Dispose();
            headerFont.Dispose();
            titleFont.Dispose();
            status.Font.Dispose();
        }
        base.Dispose(disposing);
    }
}

internal sealed class CapriCommandPresetEditor : Form
{
    private readonly CapriCommandPresetSlot[] slots;
    private readonly CapriCommandPresetPreferences original;
    private readonly DockVisualStyle palette;
    private readonly string? projectRoot;
    private readonly ComboBox slotPicker;
    private readonly TextBox nameEditor;
    private readonly TextBox iconEditor;
    private readonly CapriCommandPreviewTextBox commandEditor;
    private readonly ListBox commandSuggestions;
    private readonly FlowLayoutPanel iconGallery;
    private readonly PictureBox iconPreview;
    private readonly Label iconGlyphPreview;
    private readonly Font headingFont = new("Segoe UI", 9f, FontStyle.Bold);
    private readonly ToolTip iconTips = new();
    private readonly HashSet<string> importedIcons = new(StringComparer.Ordinal);
    private string customIconFile = "";
    private int selectedSlot;
    private bool loading;

    internal CapriCommandPresetPreferences Result { get; private set; }

    internal CapriCommandPresetEditor(
        CapriCommandPresetPreferences initial,
        DockVisualStyle style,
        int selectedIndex,
        string? root)
    {
        original = initial.Valid ? initial : CapriCommandPresetPreferences.Default;
        slots = original.Slots!.ToArray();
        Result = original;
        palette = style;
        projectRoot = root;

        Text = "Capri Command Preset";
        FormBorderStyle = FormBorderStyle.FixedDialog;
        StartPosition = FormStartPosition.CenterParent;
        ShowInTaskbar = false;
        MinimizeBox = false;
        MaximizeBox = false;
        ClientSize = new Size(760, 500);
        BackColor = palette.ShellBase;
        ForeColor = palette.Text;
        Font = new Font("Segoe UI", 9f);

        var layout = new TableLayoutPanel {
            Dock = DockStyle.Fill,
            ColumnCount = 2,
            RowCount = 8,
            Padding = new Padding(14),
            BackColor = palette.ShellBase
        };
        layout.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 132));
        layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 40));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 40));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 44));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 88));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 30));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 36));
        layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 44));

        var header = new TableLayoutPanel {
            Dock = DockStyle.Fill,
            ColumnCount = 2,
            RowCount = 1,
            BackColor = palette.ShellShade,
            Padding = new Padding(8, 3, 8, 3)
        };
        header.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        header.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 190));
        var heading = new Label {
            Text = "COMMAND PRESET  /  EDITOR",
            Dock = DockStyle.Fill,
            TextAlign = ContentAlignment.MiddleLeft,
            Font = headingFont,
            BackColor = palette.ShellShade,
            ForeColor = palette.Text
        };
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
        header.Controls.Add(heading, 0, 0);
        header.Controls.Add(slotPicker, 1, 0);
        layout.Controls.Add(header, 0, 0);
        layout.SetColumnSpan(header, 2);

        nameEditor = EditorBox(32);
        layout.Controls.Add(FieldLabel("Nama preset"), 0, 1);
        layout.Controls.Add(nameEditor, 1, 1);

        iconEditor = EditorBox(8);
        iconPreview = new PictureBox {
            Size = new Size(38, 38),
            SizeMode = PictureBoxSizeMode.Zoom,
            BackColor = palette.NamePlate,
            Visible = false,
            Margin = new Padding(2)
        };
        iconGlyphPreview = new Label {
            Size = new Size(38, 38),
            Text = "＋",
            TextAlign = ContentAlignment.MiddleCenter,
            Font = new Font("Segoe UI Emoji", 19f),
            BackColor = palette.NamePlate,
            ForeColor = palette.Text,
            Margin = new Padding(2)
        };
        var iconSettings = new FlowLayoutPanel {
            Dock = DockStyle.Fill,
            FlowDirection = FlowDirection.LeftToRight,
            WrapContents = false,
            BackColor = palette.ShellBase,
            Margin = Padding.Empty
        };
        iconSettings.Controls.Add(iconPreview);
        iconSettings.Controls.Add(iconGlyphPreview);
        iconEditor.Width = 150;
        iconEditor.Margin = new Padding(4, 8, 4, 4);
        iconSettings.Controls.Add(iconEditor);
        var browseImage = ActionButton("Pilih logo…", false, 96);
        var clearImage = ActionButton("Reset ikon", false, 86);
        iconTips.SetToolTip(browseImage, "Impor logo gambar dari file lokal");
        iconTips.SetToolTip(clearImage, "Hapus logo gambar dan gunakan ikon teks");
        browseImage.Click += (_, _) => BrowseCustomIcon();
        clearImage.Click += (_, _) => {
            customIconFile = "";
            iconEditor.Clear();
            UpdateIconPreview();
        };
        iconSettings.Controls.Add(browseImage);
        iconSettings.Controls.Add(clearImage);
        layout.Controls.Add(FieldLabel("Ikon / logo"), 0, 2);
        layout.Controls.Add(iconSettings, 1, 2);

        iconGallery = new FlowLayoutPanel {
            Dock = DockStyle.Fill,
            FlowDirection = FlowDirection.LeftToRight,
            WrapContents = true,
            AutoScroll = true,
            BackColor = palette.ShellBase,
            Padding = new Padding(2),
            Margin = Padding.Empty
        };
        foreach (var item in CapriCommandPresetIconCatalog.BuiltIn)
        {
            var iconButton = new Button {
                Text = item.Glyph,
                Size = new Size(34, 30),
                Margin = new Padding(2),
                FlatStyle = FlatStyle.Flat,
                UseVisualStyleBackColor = false,
                BackColor = palette.ButtonFill,
                ForeColor = palette.Text,
                Font = new Font("Segoe UI Emoji", 14f),
                Cursor = Cursors.Hand,
                AccessibleName = "Ikon " + item.Name
            };
            iconButton.FlatAppearance.BorderSize = 1;
            iconButton.FlatAppearance.BorderColor = palette.ButtonBorder;
            iconButton.FlatAppearance.MouseOverBackColor = palette.ButtonHover;
            iconTips.SetToolTip(iconButton, item.Name);
            iconButton.Click += (_, _) => SelectBuiltInIcon(item.Glyph);
            iconGallery.Controls.Add(iconButton);
        }
        var galleryPanel = new TableLayoutPanel {
            Dock = DockStyle.Fill,
            ColumnCount = 1,
            RowCount = 2,
            BackColor = palette.ShellBase,
            Margin = Padding.Empty
        };
        galleryPanel.RowStyles.Add(new RowStyle(SizeType.Absolute, 20));
        galleryPanel.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        var galleryTitle = new Label {
            Text = "Pilih ikon bawaan atau gunakan logo gambar milikmu",
            Dock = DockStyle.Fill,
            TextAlign = ContentAlignment.MiddleLeft,
            ForeColor = palette.Text,
            BackColor = palette.ShellBase
        };
        galleryPanel.Controls.Add(galleryTitle, 0, 0);
        galleryPanel.Controls.Add(iconGallery, 0, 1);
        layout.Controls.Add(galleryPanel, 0, 3);
        layout.SetColumnSpan(galleryPanel, 2);

        layout.Controls.Add(FieldLabel("Perintah Capri"), 0, 4);
        commandEditor = new CapriCommandPreviewTextBox {
            Dock = DockStyle.Fill,
            BorderStyle = BorderStyle.FixedSingle,
            BackColor = palette.NamePlate,
            ForeColor = palette.Text,
            Font = new Font("Segoe UI", 9f),
            MaxLength = 500,
            Margin = new Padding(2, 4, 2, 4),
            PlaceholderText = "Contoh: capri buka firefox",
            AccessibleName = "Perintah yang dijalankan oleh preset"
        };
        layout.Controls.Add(commandEditor, 1, 4);
        var commandHint = new Label {
            Text = "Rekomendasi lokal · pilih untuk mengisi draft, tidak langsung menjalankan",
            Dock = DockStyle.Fill,
            TextAlign = ContentAlignment.MiddleLeft,
            ForeColor = palette.Text,
            BackColor = palette.ShellBase
        };
        layout.Controls.Add(commandHint, 0, 5);
        layout.SetColumnSpan(commandHint, 2);

        commandSuggestions = new ListBox {
            Dock = DockStyle.Fill,
            Visible = false,
            IntegralHeight = false,
            DrawMode = DrawMode.OwnerDrawFixed,
            ItemHeight = 34,
            BorderStyle = BorderStyle.FixedSingle,
            BackColor = palette.ShellShade,
            ForeColor = palette.Text,
            Font = new Font("Segoe UI", 8.5f),
            AccessibleName = "Rekomendasi perintah Capri"
        };
        commandSuggestions.DrawItem += (_, e) => {
            if (e.Index < 0 || e.Index >= commandSuggestions.Items.Count ||
                commandSuggestions.Items[e.Index] is not CapriSlashCatalog.Entry entry)
                return;
            e.DrawBackground();
            bool selected = (e.State & DrawItemState.Selected) != 0;
            Color headingColor = selected ? palette.RailPrimary : palette.Text;
            TextRenderer.DrawText(e.Graphics, entry.Label, Font,
                new Rectangle(e.Bounds.X + 8, e.Bounds.Y + 2,
                    e.Bounds.Width - 16, 16),
                headingColor, TextFormatFlags.Left | TextFormatFlags.VerticalCenter |
                TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix);
            TextRenderer.DrawText(e.Graphics, entry.Description, commandSuggestions.Font,
                new Rectangle(e.Bounds.X + 8, e.Bounds.Y + 17,
                    e.Bounds.Width - 16, 15),
                palette.Text, TextFormatFlags.Left | TextFormatFlags.VerticalCenter |
                TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix);
            e.DrawFocusRectangle();
        };
        commandSuggestions.SelectedIndexChanged += (_, _) => UpdateCommandPreview();
        commandSuggestions.MouseClick += (_, e) => {
            int index = commandSuggestions.IndexFromPoint(e.Location);
            if (index < 0 || index >= commandSuggestions.Items.Count) return;
            commandSuggestions.SelectedIndex = index;
            AcceptSelectedSuggestion();
        };
        layout.Controls.Add(commandSuggestions, 0, 6);
        layout.SetColumnSpan(commandSuggestions, 2);

        var actions = new FlowLayoutPanel {
            Dock = DockStyle.Fill,
            FlowDirection = FlowDirection.RightToLeft,
            WrapContents = false,
            BackColor = palette.ShellBase,
            Margin = Padding.Empty
        };
        var save = ActionButton("Simpan", true, 96);
        var cancel = ActionButton("Batal", false, 88);
        var clear = ActionButton("Kosongkan slot", false, 126);
        save.Click += (_, _) => SaveAndClose();
        cancel.Click += (_, _) => { DialogResult = DialogResult.Cancel; Close(); };
        clear.Click += (_, _) => {
            nameEditor.Clear();
            iconEditor.Clear();
            commandEditor.Clear();
            customIconFile = "";
            UpdateIconPreview();
        };
        actions.Controls.Add(save);
        actions.Controls.Add(cancel);
        actions.Controls.Add(clear);
        layout.Controls.Add(actions, 0, 7);
        layout.SetColumnSpan(actions, 2);
        Controls.Add(layout);

        iconEditor.TextChanged += (_, _) => {
            if (loading) return;
            customIconFile = "";
            UpdateIconPreview();
        };
        commandEditor.TextChanged += (_, _) => RefreshCommandSuggestions();
        commandEditor.KeyDown += (_, e) => {
            if (e.KeyCode is Keys.Down or Keys.Up && commandSuggestions.Visible &&
                commandSuggestions.Items.Count > 0)
            {
                e.SuppressKeyPress = true;
                int delta = e.KeyCode == Keys.Down ? 1 : -1;
                commandSuggestions.SelectedIndex = Math.Clamp(
                    commandSuggestions.SelectedIndex + delta, 0,
                    commandSuggestions.Items.Count - 1);
            }
            else if (e.KeyCode == Keys.Enter && commandSuggestions.Visible &&
                commandSuggestions.SelectedItem is CapriSlashCatalog.Entry)
            {
                e.SuppressKeyPress = true;
                AcceptSelectedSuggestion();
            }
        };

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

    private Button ActionButton(string text, bool primary, int width)
    {
        var button = new Button {
            Text = text,
            Width = width,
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

    private void SelectBuiltInIcon(string glyph)
    {
        loading = true;
        try
        {
            customIconFile = "";
            iconEditor.Text = glyph;
        }
        finally { loading = false; }
        UpdateIconPreview();
    }

    private void BrowseCustomIcon()
    {
        using var dialog = new OpenFileDialog {
            Title = "Pilih logo untuk preset Capri",
            Filter = "Gambar|*.png;*.jpg;*.jpeg;*.bmp;*.gif;*.ico|Semua file|*.*",
            CheckFileExists = true,
            Multiselect = false
        };
        if (dialog.ShowDialog(this) != DialogResult.OK) return;
        string? imported = CapriCommandPresetIconCatalog.Import(projectRoot, dialog.FileName);
        if (string.IsNullOrEmpty(imported))
        {
            MessageBox.Show(this,
                "Logo tidak dapat digunakan. Gunakan PNG/JPG/BMP/GIF/ICO maksimal 4 MB.",
                "Logo preset", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            return;
        }
        importedIcons.Add(imported);
        loading = true;
        try
        {
            customIconFile = imported;
            iconEditor.Clear();
        }
        finally { loading = false; }
        UpdateIconPreview();
    }

    private void UpdateIconPreview()
    {
        iconPreview.Image?.Dispose();
        iconPreview.Image = CapriCommandPresetIconCatalog.Load(projectRoot, customIconFile);
        iconPreview.Visible = iconPreview.Image != null;
        iconGlyphPreview.Visible = !iconPreview.Visible;
        iconGlyphPreview.Text = string.IsNullOrWhiteSpace(iconEditor.Text)
            ? "＋" : iconEditor.Text;
    }

    private string DiscoveryQuery()
    {
        string value = commandEditor.Text.Trim();
        if (value.Length == 0) return "Capri, ";
        return CapriCommandSuggestionPolicy.TryQuery(value, out _)
            ? value : "Capri, " + value;
    }

    private void RefreshCommandSuggestions()
    {
        if (loading || commandEditor == null || commandSuggestions == null) return;
        var rows = CapriCommandDiscovery.Search(DiscoveryQuery(), projectRoot)
            .Where(row => row.Kind == "command").Take(12).ToArray();
        commandSuggestions.BeginUpdate();
        commandSuggestions.Items.Clear();
        foreach (var row in rows) commandSuggestions.Items.Add(row);
        commandSuggestions.EndUpdate();
        commandSuggestions.Visible = rows.Length > 0;
        if (rows.Length > 0)
        {
            commandSuggestions.SelectedIndex = 0;
            UpdateCommandPreview();
        }
        else commandEditor.SetPreview(null);
    }

    private void UpdateCommandPreview()
    {
        if (commandEditor == null) return;
        bool addressed = CapriCommandSuggestionPolicy.TryQuery(
            commandEditor.Text, out _);
        commandEditor.SetPreview(addressed &&
            commandSuggestions.SelectedItem is CapriSlashCatalog.Entry entry
                ? entry : null);
    }

    private void AcceptSelectedSuggestion()
    {
        if (commandSuggestions.SelectedItem is not CapriSlashCatalog.Entry entry)
            return;
        if (CapriCommandDiscovery.TrySelect(
            DiscoveryQuery(), entry, projectRoot, out string draft))
        {
            commandEditor.Text = draft;
            commandEditor.SelectionStart = commandEditor.TextLength;
            commandEditor.SelectionLength = 0;
            commandSuggestions.Visible = false;
            commandSuggestions.Items.Clear();
            commandEditor.SetPreview(null);
            commandEditor.Focus();
        }
        else RefreshCommandSuggestions();
    }

    protected override bool ProcessCmdKey(ref Message msg, Keys keyData)
    {
        if (keyData == Keys.Tab && commandEditor.Focused &&
            commandSuggestions.Visible &&
            commandSuggestions.SelectedItem is CapriSlashCatalog.Entry)
        {
            AcceptSelectedSuggestion();
            return true;
        }
        return base.ProcessCmdKey(ref msg, keyData);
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
            customIconFile = slot.IconFile;
            commandEditor.Text = slot.Command;
        }
        finally { loading = false; }
        UpdateIconPreview();
        RefreshCommandSuggestions();
    }

    private void CaptureSelected()
    {
        if (loading || selectedSlot < 0 || selectedSlot >= slots.Length) return;
        slots[selectedSlot] = new CapriCommandPresetSlot(
            nameEditor.Text.Trim(), iconEditor.Text.Trim(),
            commandEditor.Text.Trim())
        {
            IconFile = customIconFile
        };
    }

    private void SaveAndClose()
    {
        CaptureSelected();
        var next = original with { Slots = slots.ToArray() };
        if (!next.Valid)
        {
            MessageBox.Show(this,
                "Nama maksimal 32 karakter, ikon maksimal 8 karakter, dan perintah maksimal 500 karakter. Logo harus berasal dari pustaka preset Capri.",
                "Preset tidak valid", MessageBoxButtons.OK,
                MessageBoxIcon.Warning);
            return;
        }
        Result = next;
        DialogResult = DialogResult.OK;
        Close();
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing)
        {
            iconPreview.Image?.Dispose();
            iconPreview.Image = null;
            iconTips.Dispose();
            headingFont.Dispose();
            if (DialogResult != DialogResult.OK)
                foreach (string asset in importedIcons)
                    CapriCommandPresetIconCatalog.Delete(projectRoot, asset);
            foreach (Control control in iconGallery.Controls)
                if (control is Button button) button.Font.Dispose();
            commandEditor.Font.Dispose();
            commandSuggestions.Font.Dispose();
            iconGlyphPreview.Font.Dispose();
            Font.Dispose();
        }
        base.Dispose(disposing);
    }
}
