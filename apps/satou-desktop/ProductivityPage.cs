using System;
using System.Collections.Generic;
using System.Drawing;
using System.Text.Json;
using System.Windows.Forms;

namespace Satou.Desktop;

/// <summary>
/// H35-E2: independently movable read-only feature view. Data supplied by
/// the authoritative Python IPC; no SQLite reads or file writes in C#.
/// </summary>
internal sealed class ProductivityPage : UserControl
{
    private sealed record Entry(string Id, string Title, string Summary, string Detail)
    {
        public override string ToString() => Title;
    }

    private readonly Func<string, int, int, string?> request;
    private readonly ListBox entries = new();
    private readonly TextBox details = new();
    private readonly Label status = new();
    private readonly Label heading = new();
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

    public ProductivityPage(string category, Func<string, int, int, string?> request)
    {
        if (category is not ("calendar" or "notes" or "todo" or "reminders"))
            throw new ArgumentOutOfRangeException(nameof(category));
        this.category = category;
        this.request = request;
        Dock = DockStyle.Fill;
        AutoScaleMode = AutoScaleMode.Dpi;
        BackColor = Color.FromArgb(18, 20, 30);
        ForeColor = Color.FromArgb(240, 243, 249);
        Font = new Font("Segoe UI", 9f);

        var shell = new TableLayoutPanel {
            Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 5,
            Padding = new Padding(12, 9, 12, 11),
            BackColor = BackColor
        };
        shell.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        shell.RowStyles.Add(new RowStyle(SizeType.Absolute, 52));
        shell.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        shell.RowStyles.Add(new RowStyle(SizeType.Absolute, 100));
        shell.RowStyles.Add(new RowStyle(SizeType.Absolute, 28));
        shell.RowStyles.Add(new RowStyle(SizeType.Absolute, 45));
        Controls.Add(shell);

        var top = new Panel { Dock = DockStyle.Fill };
        var title = new Label {
            Text = category switch {
                "calendar" => "CALENDAR / LOCAL",
                "notes" => "NOTES / LOCAL",
                "todo" => "TODO / LOCAL",
                _ => "REMINDERS / LOCAL",
            },
            ForeColor = Color.FromArgb(247, 250, 255),
            Font = new Font("Segoe UI Semibold", 12f, FontStyle.Bold),
            Dock = DockStyle.Top, Height = 28
        };
        var note = new Label {
            Text = "Baca-saja · data privat tetap di perangkat",
            ForeColor = Color.FromArgb(141, 158, 189),
            Dock = DockStyle.Bottom, Height = 20
        };
        top.Controls.Add(title);
        top.Controls.Add(note);
        var reload = new Button {
            Text = "↻ Muat", Dock = DockStyle.Right,
            Width = 82, Height = 29, FlatStyle = FlatStyle.Flat,
            ForeColor = ForeColor, BackColor = Color.FromArgb(40, 48, 65),
            Cursor = Cursors.Hand
        };
        reload.FlatAppearance.BorderSize = 0;
        reload.Click += (_, _) => RefreshItems();
        top.Controls.Add(reload);
        reload.BringToFront();
        shell.Controls.Add(top, 0, 0);


        var listing = new Panel { Dock = DockStyle.Fill, Padding = new Padding(0, 0, 0, 7) };
        heading.Text = "Belum dimuat";
        heading.ForeColor = Color.FromArgb(124, 177, 255);
        heading.Font = new Font("Segoe UI", 9f, FontStyle.Bold);
        heading.Dock = DockStyle.Top;
        heading.Height = 25;
        entries.Dock = DockStyle.Fill;
        entries.DrawMode = DrawMode.OwnerDrawFixed;
        entries.ItemHeight = 50;
        entries.IntegralHeight = false;
        entries.BorderStyle = BorderStyle.None;
        entries.BackColor = Color.FromArgb(29, 33, 45);
        entries.ForeColor = ForeColor;
        entries.DrawItem += DrawEntry;
        entries.SelectedIndexChanged += (_, _) => {
            details.Text = entries.SelectedItem is Entry selected
                ? selected.Detail : "Pilih item untuk melihat ringkasannya.";
        };
        listing.Controls.Add(entries);
        listing.Controls.Add(heading);
        shell.Controls.Add(listing, 0, 1);

        details.Dock = DockStyle.Fill;
        details.Multiline = true;
        details.ReadOnly = true;
        details.WordWrap = true;
        details.ScrollBars = ScrollBars.Vertical;
        details.BackColor = Color.FromArgb(32, 37, 52);
        details.ForeColor = Color.FromArgb(225, 231, 244);
        details.BorderStyle = BorderStyle.FixedSingle;
        details.Text = "Pilih item untuk melihat ringkasannya.";
        details.TabStop = false;
        shell.Controls.Add(details, 0, 2);

        status.Dock = DockStyle.Fill;
        status.ForeColor = Color.FromArgb(148, 170, 198);
        status.TextAlign = ContentAlignment.MiddleLeft;
        status.Text = "Baca-saja. Tidak ada perubahan yang dilakukan.";
        shell.Controls.Add(status, 0, 3);

        var controls = new FlowLayoutPanel {
            Dock = DockStyle.Fill, WrapContents = false,
            Margin = Padding.Empty
        };
        Button CreatePagingButton(string text, Action action)
        {
            var b = new Button {
                Text = text, Width = 104, Height = 30,
                Margin = new Padding(2, 2, 3, 2),
                FlatStyle = FlatStyle.Flat,
                BackColor = Color.FromArgb(35, 40, 56),
                ForeColor = ForeColor,
                Cursor = Cursors.Hand
            };
            b.FlatAppearance.BorderColor = Color.FromArgb(62, 76, 107);
            b.Click += (_, _) => action();
            controls.Controls.Add(b);
            return b;
        }
        priorMonth = CreatePagingButton("‹ Bulan", () => ChangeMonth(-1));
        followingMonth = CreatePagingButton("Bulan ›", () => ChangeMonth(+1));
        previous = CreatePagingButton("‹ Halaman", () => ChangePage(-12));
        next = CreatePagingButton("Halaman ›", () => ChangePage(+12));
        shell.Controls.Add(controls, 0, 4);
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
        previous.Enabled = !loading && offset > 0;
        next.Enabled = !loading && hasMore;
        priorMonth.Enabled = !loading && category == "calendar" && monthDelta > -12;
        followingMonth.Enabled = !loading && category == "calendar" && monthDelta < 12;
    }

    private void RefreshItems()
    {
        loaded = true;
        pendingId = null;
        hasMore = false;
        entries.Items.Clear();
        details.Text = "Pilih item untuk melihat ringkasannya.";
        heading.Text = "Mengambil data " + category + "...";
        status.Text = "Membaca database lokal melalui Python...";
        pendingId = request(category, offset, monthDelta);
        if (pendingId == null)
            status.Text = "Tidak terhubung: jalankan voice + avatar dengan Assistant aktif.";
        UpdateButtons();
    }

    public void ApplyResult(string requestId, JsonElement payload)
    {
        // A reply from another category, character or closed panel is stale.
        if (pendingId == null || pendingId != requestId || IsDisposed) return;
        pendingId = null;
        if (payload.ValueKind != JsonValueKind.Object ||
            !payload.TryGetProperty("ok", out var ok) ||
            ok.ValueKind is not (JsonValueKind.True or JsonValueKind.False))
        {
            status.Text = "Format jawaban Productivity tidak valid.";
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
                entries.Items.Add(new Entry(Field("id"), Field("title"),
                                             Field("summary"), Field("detail")));
            }
        }
        finally { entries.EndUpdate(); }
        hasMore = data.TryGetProperty("has_more", out var more) &&
                  more.ValueKind == JsonValueKind.True;
        if (entries.Items.Count == 0)
            details.Text = "Belum ada item untuk kategori atau periode ini.";
        status.Text = $"{entries.Items.Count} item · Halaman {offset / 12 + 1} · Baca-saja";
        UpdateButtons();
    }

    private void DrawEntry(object? sender, DrawItemEventArgs e)
    {
        if (e.Index < 0 || e.Index >= entries.Items.Count) return;
        if (entries.Items[e.Index] is not Entry item) return;
        bool selected = (e.State & DrawItemState.Selected) != 0;
        using var bg = new SolidBrush(selected
            ? Color.FromArgb(54, 76, 116) : Color.FromArgb(29, 33, 45));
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
                              Color.FromArgb(168, 187, 213), flags);
        e.DrawFocusRectangle();
    }
}
