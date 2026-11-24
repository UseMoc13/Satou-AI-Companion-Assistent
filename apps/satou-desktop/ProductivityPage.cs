using System;
using System.Collections.Generic;
using System.Drawing;
using System.Text.Json;
using System.Windows.Forms;

namespace Satou.Desktop;

/// <summary>
/// Independently movable local productivity view. Data supplied by
/// the authoritative Python IPC; no SQLite reads or file writes in C#.
/// </summary>
internal sealed class ProductivityPage : UserControl
{
    private sealed record Entry(string Id, int Revision, string Title, string Summary, string Detail)
    {
        public override string ToString() => Title;
    }

    private readonly Func<string, int, int, string?> request;
    private readonly Func<object, string?> change;
    private readonly FlowLayoutPanel actions = new();
    private string? changeId;
    private readonly List<Button> selectionActions = new();
    private readonly ListBox entries = new();
    private readonly TextBox details = new();
    private readonly Label status = new();
    private readonly Label heading = new();
    private readonly Label emptyState = new();
    private readonly RowStyle detailRow = new(SizeType.Absolute, 0);
    private readonly RowStyle pagingRow = new(SizeType.Absolute, 0);
    private readonly FlowLayoutPanel pagingControls = new();
    private readonly Button previous = new();
    private readonly Button next = new();
    private readonly Button priorMonth = new();
    private readonly Button followingMonth = new();

    private readonly string category;
    private bool loaded;

    public string Category => category;
    private string? pendingId;
    private int offset;
    private int monthDelta;
    private bool hasMore;

    public ProductivityPage(string category, Func<string, int, int, string?> request,
                            Func<object, string?> change)
    {
        if (category is not ("calendar" or "notes" or "todo" or "reminders"))
            throw new ArgumentOutOfRangeException(nameof(category));
        this.category = category;
        this.request = request;
        this.change = change;
        Dock = DockStyle.Fill;
        AutoScaleMode = AutoScaleMode.Dpi;
        BackColor = Color.FromArgb(18, 21, 28);
        ForeColor = Color.FromArgb(240, 243, 249);
        Font = new Font("Segoe UI", 9f);

        var shell = new TableLayoutPanel {
            Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 6,
            Padding = new Padding(18, 15, 18, 14),
            BackColor = BackColor
        };
        shell.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        shell.RowStyles.Add(new RowStyle(SizeType.Absolute, 52));
        shell.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        shell.RowStyles.Add(detailRow);
        shell.RowStyles.Add(new RowStyle(SizeType.Absolute, 26));
        shell.RowStyles.Add(pagingRow);
        shell.RowStyles.Add(new RowStyle(SizeType.Absolute, 37));
        Controls.Add(shell);

        var top = new Panel { Dock = DockStyle.Fill };
        var title = new Label {
            Text = category switch {
                "calendar" => "Calendar",
                "notes" => "Notes",
                "todo" => "Todo",
                _ => "Reminders",
            },
            ForeColor = Color.FromArgb(247, 250, 255),
            Font = new Font("Segoe UI Semibold", 12f, FontStyle.Bold),
            Dock = DockStyle.Top, Height = 29
        };
        var note = new Label {
            Text = "Disimpan di perangkat",
            ForeColor = Color.FromArgb(140, 149, 167),
            Dock = DockStyle.Bottom, Height = 20
        };
        top.Controls.Add(title);
        top.Controls.Add(note);
        var reload = new Button {
            Text = "↻", Dock = DockStyle.Right,
            Width = 37, Height = 30, FlatStyle = FlatStyle.Flat,
            ForeColor = ForeColor, BackColor = Color.FromArgb(34, 39, 51),
            Cursor = Cursors.Hand
        };
        reload.FlatAppearance.BorderSize = 0;
        reload.Click += (_, _) => RefreshItems();
        top.Controls.Add(reload);
        reload.BringToFront();
        shell.Controls.Add(top, 0, 0);


        var listing = new Panel { Dock = DockStyle.Fill, Padding = new Padding(0, 0, 0, 3) };
        heading.Text = "Data lokal";
        heading.ForeColor = Color.FromArgb(162, 177, 195);
        heading.Font = new Font("Segoe UI", 9f, FontStyle.Regular);
        heading.Dock = DockStyle.Top;
        heading.Height = 27;
        entries.Dock = DockStyle.Fill;
        entries.DrawMode = DrawMode.OwnerDrawFixed;
        entries.ItemHeight = 54;
        entries.IntegralHeight = false;
        entries.BorderStyle = BorderStyle.None;
        entries.BackColor = Color.FromArgb(22, 25, 34);
        entries.ForeColor = ForeColor;
        entries.DrawItem += DrawEntry;
        entries.SelectedIndexChanged += (_, _) => {
            details.Text = entries.SelectedItem is Entry selected
                ? selected.Detail : "";
            bool showDetail = entries.SelectedItem is Entry;
            detailRow.Height = showDetail ? 108 : 0;
            details.Visible = showDetail;
            UpdateButtons();
        };
        emptyState.Dock = DockStyle.Fill;
        emptyState.Font = new Font("Segoe UI", 10.5f);
        emptyState.TextAlign = ContentAlignment.MiddleCenter;
        emptyState.ForeColor = Color.FromArgb(139, 152, 176);
        emptyState.Text = "Memuat data lokal...";
        emptyState.Visible = true;
        entries.Visible = false;
        listing.Controls.Add(entries);
        listing.Controls.Add(emptyState);
        listing.Controls.Add(heading);
        shell.Controls.Add(listing, 0, 1);

        details.Dock = DockStyle.Fill;
        details.Multiline = true;
        details.ReadOnly = true;
        details.WordWrap = true;
        details.ScrollBars = ScrollBars.Vertical;
        details.BackColor = Color.FromArgb(29, 34, 46);
        details.ForeColor = Color.FromArgb(225, 231, 244);
        details.BorderStyle = BorderStyle.None;
        details.Text = "";
        details.Visible = false;
        details.TabStop = false;
        shell.Controls.Add(details, 0, 2);

        status.Dock = DockStyle.Fill;
        status.ForeColor = Color.FromArgb(147, 157, 177);
        status.TextAlign = ContentAlignment.MiddleLeft;
        status.Text = "Data lokal";
        shell.Controls.Add(status, 0, 3);

        pagingControls.Dock = DockStyle.Fill;
        pagingControls.WrapContents = false;
        pagingControls.Margin = Padding.Empty;
        pagingControls.BackColor = BackColor;
        Button CreatePagingButton(string text, Action action)
        {
            var b = new Button {
                Text = text, Width = 95, Height = 30,
                Margin = new Padding(2, 2, 6, 2),
                FlatStyle = FlatStyle.Flat,
                BackColor = Color.FromArgb(36, 41, 53),
                ForeColor = ForeColor,
                Cursor = Cursors.Hand
            };
            b.FlatAppearance.BorderSize = 0;
            b.Click += (_, _) => action();
            pagingControls.Controls.Add(b);
            return b;
        }
        priorMonth = CreatePagingButton("‹ Bulan", () => ChangeMonth(-1));
        followingMonth = CreatePagingButton("Bulan ›", () => ChangeMonth(+1));
        previous = CreatePagingButton("‹ Halaman", () => ChangePage(-12));
        next = CreatePagingButton("Halaman ›", () => ChangePage(+12));
        shell.Controls.Add(pagingControls, 0, 4);
        actions.Dock = DockStyle.Fill;
        actions.WrapContents = false;
        void AddAction(string label, string operation)
        {
            var button = new Button { Text = label, AutoSize = true, Height = 28,
                FlatStyle = FlatStyle.Flat, BackColor = Color.FromArgb(36, 41, 53) };
            button.Click += (_, _) => BeginChange(operation);
            actions.Controls.Add(button);
            if (operation != "create") selectionActions.Add(button);
        }
        AddAction("Tambah", "create");
        AddAction("Edit", "update");
        AddAction("Hapus", "delete");
        if (category == "todo") AddAction("Selesai", "complete");
        if (category == "reminders")
        {
            AddAction("Tunda", "snooze");
            AddAction("Abaikan", "dismiss");
        }
        shell.Controls.Add(actions, 0, 5);
        UpdateButtons();
    }

    /// <summary>New window loads once; moving the control preserves all state.</summary>
    public void EnsureLoaded()
    {
        if (!loaded) RefreshItems();
    }

    private void ChangePage(int step)
    {
        offset = Math.Clamp(offset + step, 0, 9996);
        RefreshItems();
    }

    private void ChangeMonth(int step)
    {
        if (category != "calendar") return;
        monthDelta = Math.Clamp(monthDelta + step, -12, 12);
        offset = 0;
        RefreshItems();
    }

    private void UpdateButtons()
    {
        bool loading = pendingId != null;
        actions.Enabled = changeId is null && !loading;
        foreach (var button in selectionActions)
            button.Enabled = entries.SelectedItem is Entry;
        previous.Enabled = !loading && offset > 0;
        next.Enabled = !loading && hasMore;
        priorMonth.Enabled = !loading && category == "calendar" && monthDelta > -12;
        followingMonth.Enabled = !loading && category == "calendar" && monthDelta < 12;
        bool calendar = category == "calendar";
        bool pagesAvailable = offset > 0 || hasMore;
        priorMonth.Visible = calendar;
        followingMonth.Visible = calendar;
        previous.Visible = pagesAvailable;
        next.Visible = pagesAvailable;
        pagingRow.Height = calendar || pagesAvailable ? 39 : 0;
        pagingControls.Visible = pagingRow.Height > 0;
    }

    private void RefreshItems()
    {
        loaded = true;
        changeId = null;
        pendingId = null;
        hasMore = false;
        entries.Items.Clear();
        entries.Visible = false;
        emptyState.Visible = true;
        emptyState.Text = "Mengambil data lokal...";
        detailRow.Height = 0;
        details.Visible = false;
        details.Text = "";
        heading.Text = "Memuat " + category + "...";
        status.Text = "Membaca database lokal melalui Python...";
        pendingId = request(category, offset, monthDelta);
        if (pendingId == null)
        {
            status.Text = "Koneksi tidak tersedia.";
            emptyState.Text = "Tidak terhubung ke Satou.\nJalankan voice + avatar dengan Assistant aktif.";
        }
        UpdateButtons();
    }

    public void ApplyResult(string requestId, JsonElement payload)
    {
        if (changeId == requestId && !IsDisposed)
        {
            ApplyChangeResult(payload);
            return;
        }
        // A reply from another category, character or closed panel is stale.
        if (pendingId == null || pendingId != requestId || IsDisposed) return;
        pendingId = null;
        if (payload.ValueKind != JsonValueKind.Object ||
            !payload.TryGetProperty("ok", out var ok) ||
            ok.ValueKind is not (JsonValueKind.True or JsonValueKind.False))
        {
            status.Text = "Format jawaban Productivity tidak valid.";
            emptyState.Text = "Data tidak dapat ditampilkan.";
            UpdateButtons();
            return;
        }
        bool success = ok.GetBoolean();
        status.Text = payload.TryGetProperty("message", out var message) &&
                      message.ValueKind == JsonValueKind.String
            ? message.GetString() ?? "" : "";
        if (!success || !payload.TryGetProperty("data", out var data) ||
            data.ValueKind != JsonValueKind.Object ||
            !data.TryGetProperty("category", out var returnedCategory) ||
            returnedCategory.ValueKind != JsonValueKind.String ||
            returnedCategory.GetString() != category ||
            !data.TryGetProperty("offset", out var returnedOffset) ||
            returnedOffset.ValueKind != JsonValueKind.Number ||
            !returnedOffset.TryGetInt32(out int pageOffset) || pageOffset != offset ||
            !data.TryGetProperty("month_delta", out var returnedMonth) ||
            returnedMonth.ValueKind != JsonValueKind.Number ||
            !returnedMonth.TryGetInt32(out int pageMonth) || pageMonth != monthDelta ||
            !data.TryGetProperty("items", out var items) ||
            items.ValueKind != JsonValueKind.Array)
        {
            if (success) status.Text = "Data tidak cocok. Muat ulang.";
            emptyState.Text = "Tidak dapat memuat data.\nCoba tekan ↻ untuk mengulang.";
            UpdateButtons();
            return;
        }
        heading.Text = data.TryGetProperty("label", out var label) &&
                       label.ValueKind == JsonValueKind.String
            ? label.GetString() ?? category : category;
        entries.BeginUpdate();
        try
        {
            entries.Items.Clear();
            foreach (var item in items.EnumerateArray())
            {
                if (item.ValueKind != JsonValueKind.Object) continue;
                string Field(string name) =>
                    item.TryGetProperty(name, out var v) &&
                    v.ValueKind == JsonValueKind.String ? v.GetString() ?? "" : "";
                if (!item.TryGetProperty("revision", out var revision) ||
                    revision.ValueKind != JsonValueKind.Number ||
                    !revision.TryGetInt32(out int version) || version < 1) continue;
                entries.Items.Add(new Entry(Field("id"), version, Field("title"),
                                             Field("summary"), Field("detail")));
            }
        }
        finally { entries.EndUpdate(); }
        hasMore = data.TryGetProperty("has_more", out var more) &&
                  more.ValueKind == JsonValueKind.True;
        bool hasItems = entries.Items.Count > 0;
        entries.Visible = hasItems;
        emptyState.Visible = !hasItems;
        emptyState.Text = category == "calendar"
            ? "Belum ada jadwal di periode ini.\nAgenda yang disimpan akan muncul di sini."
            : "Belum ada " + ProductivityWorkspace.DisplayName(category).ToLowerInvariant() +
              " tersimpan.\nItem lokal akan muncul di sini.";
        if (hasItems) entries.SelectedIndex = 0;
        status.Text = $"{entries.Items.Count} item · Halaman {offset / 12 + 1}";
        UpdateButtons();
    }

    private void BeginChange(string action)
    {
        var selected = entries.SelectedItem as Entry;
        if (action != "create" && selected is null) return;
        var fields = action is "create" or "update"
            ? WorkspacePreview.Edit(this, category, action == "create", selected?.Title)
            : new Dictionary<string, string>();
        if (fields is null || IsDisposed) return;
        SendChange(new { action, category, id = action == "create" ? "" : selected!.Id,
                         revision = action == "create" ? 0 : selected!.Revision, fields });
    }

    private void SendChange(object payload)
    {
        changeId = change(payload);
        status.Text = changeId is null ? "Permintaan terlalu panjang atau koneksi tidak tersedia."
                                       : "Menunggu Satou...";
        UpdateButtons();
    }

    internal bool PrepareReminderAction(string action, string id, int revision)
    {
        if (changeId is not null) return false;
        SendChange(new { action, category, id, revision, fields = new Dictionary<string, string>() });
        return changeId is not null;
    }

    internal void ConfirmOffer(JsonElement data, bool accepted) =>
        SendChange(new { action = "confirm", token = data.GetProperty("token").GetString(), accepted });

    private void ApplyChangeResult(JsonElement response)
    {
        changeId = null;
        UpdateButtons();
        if (response.TryGetProperty("message", out var message))
            status.Text = message.GetString() ?? "";
        if (!response.TryGetProperty("data", out var data) || data.ValueKind != JsonValueKind.Object)
            return;
        if (data.TryGetProperty("saved", out var saved))
        {
            if (saved.ValueKind == JsonValueKind.True) RefreshItems();
            return;
        }
        if (!data.TryGetProperty("token", out var token)) return;
        var accepted = WorkspacePreview.Review(this, data);
        if (!IsDisposed)
            SendChange(new { action = "confirm", token = token.GetString(), accepted });
    }

    private void DrawEntry(object? sender, DrawItemEventArgs e)
    {
        if (e.Index < 0 || e.Index >= entries.Items.Count) return;
        if (entries.Items[e.Index] is not Entry item) return;
        bool selected = (e.State & DrawItemState.Selected) != 0;
        using var bg = new SolidBrush(selected
            ? Color.FromArgb(39, 49, 67) : Color.FromArgb(22, 25, 34));
        e.Graphics.FillRectangle(bg, e.Bounds);
        using var nameFont = new Font(Font, FontStyle.Bold);
        var titleBounds = new Rectangle(e.Bounds.Left + 10, e.Bounds.Top + 5,
                                        Math.Max(30, e.Bounds.Width - 20), 20);
        var subtitleBounds = new Rectangle(titleBounds.Left, e.Bounds.Top + 25,
                                           titleBounds.Width, 18);
        var flags = TextFormatFlags.Left | TextFormatFlags.VerticalCenter |
                    TextFormatFlags.EndEllipsis | TextFormatFlags.SingleLine;
        TextRenderer.DrawText(e.Graphics, item.Title, nameFont, titleBounds,
                              Color.White, flags);
        TextRenderer.DrawText(e.Graphics, item.Summary, Font, subtitleBounds,
                              Color.FromArgb(155, 169, 190), flags);
        e.DrawFocusRectangle();
    }
}
