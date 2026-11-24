using System;
using System.Collections.Generic;
using System.Drawing;
using System.Linq;
using System.Text.Json;
using System.Windows.Forms;

namespace Satou.Desktop;

/// <summary>
/// H35-E2: one window per feature by default; windows can merge as browser tabs.
/// Owns only WinForms views, not SQLite, AI tools, permission or model state.
/// </summary>
internal sealed class ProductivityWorkspace : IDisposable
{
    private static readonly string[] AllowedCategories = {
        "calendar", "notes", "todo", "reminders"
    };
    private readonly Func<string, int, int, string?> request;
    private readonly Func<Rectangle> avatarBounds;
    private readonly List<ProductivityForm> windows = new();
    private readonly Dictionary<string, ProductivityPage> pages =
        new(StringComparer.Ordinal);
    private bool disposed;
    private ProductivityTabDrag? activeDrag;

    internal ProductivityWorkspace(Func<string, int, int, string?> request,
                                   Func<Rectangle> avatarBounds)
    {
        this.request = request;
        this.avatarBounds = avatarBounds;
    }

    internal static bool IsCategory(string category) =>
        AllowedCategories.Contains(category, StringComparer.Ordinal);

    internal static string DisplayName(string category) => category switch {
        "calendar" => "Calendar",
        "notes" => "Notes",
        "todo" => "Todo",
        "reminders" => "Reminders",
        _ => throw new ArgumentOutOfRangeException(nameof(category))
    };

    internal IEnumerable<string> Categories => AllowedCategories;

    // Drag/drop uses a temporary random text token instead of serializing
    // .NET controls through Windows OLE. External text cannot move a tab.
    internal string? BeginTabDrag(string category, ProductivityForm source)
    {
        if (disposed || !windows.Contains(source) || !source.HasCategory(category))
            return null;
        string token = "satou-productivity-tab:" + Guid.NewGuid().ToString("N");
        activeDrag = new ProductivityTabDrag(token, source, category);
        return token;
    }

    internal ProductivityTabDrag? ResolveTabDrag(IDataObject? data)
    {
        if (disposed || activeDrag == null || data == null) return null;
        string? token = data.GetDataPresent(DataFormats.UnicodeText)
            ? data.GetData(DataFormats.UnicodeText) as string : null;
        token ??= data.GetDataPresent(DataFormats.Text)
            ? data.GetData(DataFormats.Text) as string : null;
        return token == activeDrag.Token ? activeDrag : null;
    }

    internal void EndTabDrag(string token)
    {
        if (activeDrag?.Token == token) activeDrag = null;
    }

    internal IReadOnlyList<ProductivityForm> OtherWindows(ProductivityForm source) =>
        windows.Where(w => w != source && !w.IsDisposed && w.TabCount > 0)
               .ToArray();

    /// <summary>Radial PLAN opens a standalone window unless already open.</summary>
    internal void OpenCategory(string category)
    {
        if (disposed || !IsCategory(category)) return;
        if (pages.TryGetValue(category, out _))
        {
            FindWindow(category)?.SelectAndFocus(category);
            return;
        }
        var host = CreateWindow(null);
        host.AttachPage(NewPage(category));
        host.Show();
        host.SelectAndFocus(category);
        host.EnsurePageLoaded(category);
    }

    /// <summary>Plus tab: create there, or bring an existing feature into this host.</summary>
    internal void OpenInWindow(string category, ProductivityForm destination)
    {
        if (disposed || !IsCategory(category) || !windows.Contains(destination) ||
            destination.IsDisposed) return;
        var existing = FindWindow(category);
        if (existing != null)
        {
            if (existing != destination)
                MoveCategory(category, existing, destination);
            else destination.SelectAndFocus(category);
            return;
        }
        destination.AttachPage(NewPage(category));
        destination.SelectAndFocus(category);
        destination.EnsurePageLoaded(category);
    }

    internal void MoveCategory(string category, ProductivityForm source,
                               ProductivityForm target)
    {
        if (disposed || !windows.Contains(source) || !windows.Contains(target) ||
            source.IsDisposed || target.IsDisposed || !source.HasCategory(category))
            return;
        if (source == target)
        {
            source.SelectAndFocus(category);
            return;
        }
        if (target.HasCategory(category) || !source.TryExtractPage(category, out var page))
            return;
        target.AttachPage(page);
        target.SelectAndFocus(category);
        if (source.TabCount == 0)
            source.Close();
    }

    internal void MergeAll(ProductivityForm source, ProductivityForm target)
    {
        if (source == target || disposed || !windows.Contains(source) ||
            !windows.Contains(target)) return;
        foreach (var category in source.TabCategories.ToArray())
            MoveCategory(category, source, target);
    }

    internal void DetachCategory(string category, ProductivityForm source)
    {
        // A one-tab window is already detached.
        if (disposed || !windows.Contains(source) || source.IsDisposed ||
            source.TabCount < 2 || !source.HasCategory(category)) return;
        var destination = CreateWindow(source.Bounds);
        if (!source.TryExtractPage(category, out var page))
        {
            destination.Close();
            return;
        }
        destination.AttachPage(page);
        destination.Show();
        destination.SelectAndFocus(category);
    }

    internal void CloseCategory(string category, ProductivityForm source)
    {
        if (disposed || !windows.Contains(source) || source.IsDisposed ||
            !source.TryExtractPage(category, out var page)) return;
        pages.Remove(category);
        page.Dispose();
        if (source.TabCount == 0)
            source.Close();
    }

    internal void WindowClosing(ProductivityForm source, IEnumerable<string> categories)
    {
        // Closing a whole window closes its tabs. Moved pages are no longer
        // in the source window and are not accidentally unregistered.
        foreach (var category in categories)
            pages.Remove(category);
        windows.Remove(source);
        foreach (var window in windows.ToArray())
            if (!window.IsDisposed) window.RefreshWindowActions();
    }

    internal void ApplyResult(string requestId, JsonElement payload)
    {
        if (disposed) return;
        foreach (var page in pages.Values.ToArray())
        {
            if (!page.IsDisposed)
                page.ApplyResult(requestId, payload);
        }
    }

    internal void CloseAll()
    {
        foreach (var host in windows.ToArray())
        {
            if (!host.IsDisposed) host.Close();
        }
        windows.Clear();
        pages.Clear();
        activeDrag = null;
    }

    public void Dispose()
    {
        if (disposed) return;
        CloseAll();
        disposed = true;
    }

    private ProductivityPage NewPage(string category)
    {
        var page = new ProductivityPage(category, request);
        pages.Add(category, page);
        return page;
    }

    private ProductivityForm? FindWindow(string category) =>
        windows.FirstOrDefault(w => !w.IsDisposed && w.HasCategory(category));

    private ProductivityForm CreateWindow(Rectangle? sourceBounds)
    {
        var host = new ProductivityForm(this);
        var origin = sourceBounds ?? avatarBounds();
        var area = Screen.FromRectangle(origin).WorkingArea;
        int index = windows.Count;
        int x = sourceBounds.HasValue
            ? origin.Left + 34
            : origin.Right + 14 + host.Width <= area.Right
                ? origin.Right + 14 : origin.Left - host.Width - 14;
        int y = sourceBounds.HasValue ? origin.Top + 34 : origin.Top - 36 + 32 * index;
        host.Location = new Point(
            Math.Clamp(x, area.Left, Math.Max(area.Left, area.Right - host.Width)),
            Math.Clamp(y, area.Top, Math.Max(area.Top, area.Bottom - host.Height)));
        windows.Add(host);
        foreach (var window in windows.ToArray())
            if (!window.IsDisposed) window.RefreshWindowActions();
        return host;
    }
}

internal sealed record ProductivityTabDrag(
    string Token, ProductivityForm Source, string Category);

/// <summary>
/// Independent native window with detachable / mergeable tabs.
/// Drag a tab onto another Productivity window's tab strip, or use the explicit
/// "Gabung" menu. Each tab retains its own read-only page, scroll and IPC ID.
/// </summary>
internal sealed class ProductivityForm : Form
{
    private static readonly Color Background = Color.FromArgb(17, 19, 27);
    private static readonly Color Accent = Color.FromArgb(239, 34, 83);
    private readonly ProductivityWorkspace workspace;
    private readonly TabControl tabControl = new();
    private readonly Button addTab = new();
    private readonly Button merge = new();
    private readonly Button detach = new();
    private Point dragStart;
    private string? dragCategory;
    private bool dragCancelled;

    internal int TabCount => tabControl.TabPages.Count;
    internal IEnumerable<string> TabCategories =>
        tabControl.TabPages.Cast<TabPage>().Select(tab => tab.Name);

    internal ProductivityForm(ProductivityWorkspace workspace)
    {
        this.workspace = workspace;
        Text = "Productivity — Satou / Capri";
        FormBorderStyle = FormBorderStyle.Sizable;
        MinimumSize = new Size(495, 455);
        Size = new Size(510, 590);
        MaximizeBox = true;
        MinimizeBox = true;
        ShowInTaskbar = true; // separate windows behave like normal apps
        StartPosition = FormStartPosition.Manual;
        AutoScaleMode = AutoScaleMode.Dpi;
        BackColor = Background;
        ForeColor = Color.FromArgb(240, 243, 249);
        Font = new Font("Segoe UI", 9f);

        var header = new Panel {
            Height = 55, Dock = DockStyle.Top,
            BackColor = Color.FromArgb(27, 29, 40),
            Padding = new Padding(10, 6, 10, 5)
        };
        var heading = new Label {
            Text = "PRODUCTIVITY", Dock = DockStyle.Left, Width = 137,
            ForeColor = Color.White,
            Font = new Font("Segoe UI Semibold", 11f, FontStyle.Bold),
            TextAlign = ContentAlignment.MiddleLeft
        };
        header.Controls.Add(heading);

        Button HeaderButton(string name, int width)
        {
            var button = new Button {
                Text = name, Width = width, Height = 30,
                FlatStyle = FlatStyle.Flat,
                BackColor = Color.FromArgb(40, 46, 61),
                ForeColor = Color.FromArgb(236, 241, 248),
                Cursor = Cursors.Hand, Margin = new Padding(3, 2, 3, 2)
            };
            button.FlatAppearance.BorderSize = 0;
            return button;
        }

        // Right-docked controls are added in reverse visual order.
        detach.Text = "Pisahkan";
        detach.Width = 80;
        detach.Height = 30;
        detach.Dock = DockStyle.Right;
        merge.Text = "Gabung ▾";
        merge.Width = 87;
        merge.Height = 30;
        merge.Dock = DockStyle.Right;
        addTab.Text = "+ Tab";
        addTab.Width = 69;
        addTab.Height = 30;
        addTab.Dock = DockStyle.Right;
        foreach (var b in new[] { detach, merge, addTab })
        {
            b.FlatStyle = FlatStyle.Flat;
            b.FlatAppearance.BorderSize = 0;
            b.BackColor = Color.FromArgb(43, 49, 65);
            b.ForeColor = ForeColor;
            b.Cursor = Cursors.Hand;
            b.Padding = Padding.Empty;
            header.Controls.Add(b);
        }
        detach.Click += (_, _) => {
            if (tabControl.SelectedTab is { } selected)
                workspace.DetachCategory(selected.Name, this);
        };
        merge.Click += (_, _) => ShowMergeMenu();
        addTab.Click += (_, _) => ShowAddMenu();

        tabControl.Dock = DockStyle.Fill;
        tabControl.AllowDrop = true;
        tabControl.DrawMode = TabDrawMode.OwnerDrawFixed;
        tabControl.SizeMode = TabSizeMode.Fixed;
        tabControl.ItemSize = new Size(105, 35);
        tabControl.Padding = new Point(11, 5);
        tabControl.BackColor = Background;
        tabControl.ForeColor = ForeColor;
        tabControl.DrawItem += DrawTab;
        tabControl.SelectedIndexChanged += (_, _) => UpdateCaption();
        tabControl.MouseDown += StartTabDragOrClose;
        tabControl.MouseMove += DragTab;
        tabControl.MouseUp += (_, _) => dragCategory = null;
        tabControl.QueryContinueDrag += (_, e) => {
            if (e.EscapePressed) dragCancelled = true;
        };
        tabControl.DragEnter += AcceptTabDrag;
        tabControl.DragOver += AcceptTabDrag;
        tabControl.DragDrop += DropTab;
        tabControl.MouseClick += (_, e) => {
            if (e.Button != MouseButtons.Right) return;
            int i = HitTab(e.Location);
            if (i < 0) return;
            tabControl.SelectedIndex = i;
            ShowTabMenu(e.Location);
        };
        FormClosing += (_, _) => workspace.WindowClosing(this, TabCategories.ToArray());

        Controls.Add(tabControl);
        Controls.Add(header);
        UpdateCaption();
    }

    internal bool HasCategory(string category) =>
        tabControl.TabPages.ContainsKey(category);

    internal void AttachPage(ProductivityPage page)
    {
        if (HasCategory(page.Category))
            throw new InvalidOperationException("Feature tab already exists.");
        var tab = new TabPage(ProductivityWorkspace.DisplayName(page.Category)) {
            Name = page.Category, BackColor = Background,
            ForeColor = ForeColor,
            ToolTipText = "Klik kanan untuk memindah atau menutup tab"
        };
        page.Dock = DockStyle.Fill;
        tab.Controls.Add(page);
        tabControl.TabPages.Add(tab);
        tabControl.SelectedTab = tab;
        UpdateCaption();
    }

    internal bool TryExtractPage(string category, out ProductivityPage page)
    {
        page = null!;
        if (!HasCategory(category)) return false;
        var tab = tabControl.TabPages[category];
        if (tab.Controls.OfType<ProductivityPage>().FirstOrDefault() is not { } content)
            return false;
        tab.Controls.Remove(content);
        tabControl.TabPages.Remove(tab);
        tab.Dispose();
        page = content;
        UpdateCaption();
        return true;
    }

    internal void SelectAndFocus(string category)
    {
        if (IsDisposed || !HasCategory(category)) return;
        tabControl.SelectedTab = tabControl.TabPages[category];
        if (!Visible) Show();
        if (WindowState == FormWindowState.Minimized)
            WindowState = FormWindowState.Normal;
        BringToFront();
        Activate();
    }

    internal void EnsurePageLoaded(string category)
    {
        if (HasCategory(category) &&
            tabControl.TabPages[category].Controls.OfType<ProductivityPage>()
                .FirstOrDefault() is { } page)
            page.EnsureLoaded();
    }

    internal void RefreshWindowActions() => UpdateCaption();

    private void UpdateCaption()
    {
        int n = TabCount;
        Text = n == 1 ? ProductivityWorkspace.DisplayName(TabCategories.First()) +
             " — Productivity" : $"Productivity — {n} tab";
        detach.Enabled = n > 1;
        merge.Enabled = workspace.OtherWindows(this).Count > 0;
        Invalidate();
    }

    private void ShowAddMenu()
    {
        var menu = NewMenu();
        foreach (var category in workspace.Categories)
        {
            string target = category;
            var action = menu.Items.Add(ProductivityWorkspace.DisplayName(target));
            action.Enabled = !HasCategory(target);
            action.Click += (_, _) => workspace.OpenInWindow(target, this);
        }
        menu.Show(addTab, new Point(0, addTab.Height));
    }

    private void ShowMergeMenu()
    {
        var menu = NewMenu();
        var others = workspace.OtherWindows(this);
        if (others.Count == 0)
        {
            menu.Items.Add("Belum ada jendela lain").Enabled = false;
        }
        else
        {
            foreach (var window in others)
            {
                var source = window;
                var title = string.Join(" + ", source.TabCategories
                    .Select(ProductivityWorkspace.DisplayName));
                var item = menu.Items.Add("Gabungkan " + title + " ke sini");
                item.Click += (_, _) => workspace.MergeAll(source, this);
            }
        }
        menu.Show(merge, new Point(0, merge.Height));
    }

    private void ShowTabMenu(Point point)
    {
        if (tabControl.SelectedTab is not { } tab) return;
        string category = tab.Name;
        var menu = NewMenu();
        var separate = menu.Items.Add("Pisahkan ke jendela baru");
        separate.Enabled = TabCount > 1;
        separate.Click += (_, _) => workspace.DetachCategory(category, this);
        var targets = workspace.OtherWindows(this);
        if (targets.Count > 0)
        {
            var mergeInto = new ToolStripMenuItem("Pindahkan ke jendela");
            foreach (var target in targets)
            {
                var destination = target;
                var t = mergeInto.DropDownItems.Add(
                    string.Join(" + ", target.TabCategories
                        .Select(ProductivityWorkspace.DisplayName)));
                t.Click += (_, _) => workspace.MoveCategory(category, this, destination);
            }
            menu.Items.Add(mergeInto);
        }
        menu.Items.Add(new ToolStripSeparator());
        var close = menu.Items.Add("Tutup tab");
        close.Click += (_, _) => workspace.CloseCategory(category, this);
        menu.Show(tabControl, point);
    }

    private static ContextMenuStrip NewMenu()
    {
        var menu = new ContextMenuStrip {
            BackColor = Color.FromArgb(27, 31, 43),
            ForeColor = Color.White,
            ShowImageMargin = false
        };
        menu.Closed += (_, _) => menu.Dispose();
        return menu;
    }

    private void DrawTab(object? sender, DrawItemEventArgs e)
    {
        if (e.Index < 0 || e.Index >= TabCount) return;
        var rect = tabControl.GetTabRect(e.Index);
        bool selected = e.Index == tabControl.SelectedIndex;
        using var bg = new SolidBrush(selected
            ? Color.FromArgb(49, 55, 74) : Color.FromArgb(29, 32, 44));
        e.Graphics.FillRectangle(bg, rect);
        if (selected)
        {
            using var accent = new SolidBrush(Accent);
            e.Graphics.FillRectangle(accent,
                new Rectangle(rect.Left + 2, rect.Bottom - 3, rect.Width - 4, 3));
        }
        TextRenderer.DrawText(
            e.Graphics, tabControl.TabPages[e.Index].Text, Font,
            new Rectangle(rect.Left + 10, rect.Top + 4, rect.Width - 30, rect.Height - 8),
            Color.White, TextFormatFlags.VerticalCenter | TextFormatFlags.Left |
                         TextFormatFlags.SingleLine | TextFormatFlags.EndEllipsis);
        TextRenderer.DrawText(
            e.Graphics, "×", Font,
            new Rectangle(rect.Right - 23, rect.Top + 4, 16, rect.Height - 8),
            Color.FromArgb(179, 185, 203), TextFormatFlags.HorizontalCenter |
                         TextFormatFlags.VerticalCenter);
    }

    private int HitTab(Point point)
    {
        for (int i = 0; i < TabCount; i++)
            if (tabControl.GetTabRect(i).Contains(point))
                return i;
        return -1;
    }

    private Rectangle CloseBox(int index)
    {
        var rect = tabControl.GetTabRect(index);
        return new Rectangle(rect.Right - 25, rect.Top + 4, 21, rect.Height - 8);
    }

    private void StartTabDragOrClose(object? sender, MouseEventArgs e)
    {
        dragCategory = null;
        if (e.Button != MouseButtons.Left) return;
        int i = HitTab(e.Location);
        if (i < 0) return;
        string category = tabControl.TabPages[i].Name;
        if (CloseBox(i).Contains(e.Location))
        {
            workspace.CloseCategory(category, this);
            return;
        }
        dragStart = e.Location;
        dragCategory = category;
    }

    private void DragTab(object? sender, MouseEventArgs e)
    {
        if (dragCategory == null || (e.Button & MouseButtons.Left) == 0)
            return;
        int movement = Math.Abs(e.X - dragStart.X) +
                       Math.Abs(e.Y - dragStart.Y);
        if (movement < 10) return;
        string category = dragCategory;
        dragCategory = null;
        dragCancelled = false;
        string? token = workspace.BeginTabDrag(category, this);
        if (token == null) return;
        DragDropEffects result;
        try
        {
            result = tabControl.DoDragDrop(token, DragDropEffects.Move);
        }
        finally
        {
            workspace.EndTabDrag(token);
        }
        // Drop outside any Productivity window -> detach like a browser tab.
        // Escape cancels safely without detaching.
        if (result == DragDropEffects.None && !dragCancelled &&
            !Bounds.Contains(Control.MousePosition))
            workspace.DetachCategory(category, this);
    }

    private void AcceptTabDrag(object? sender, DragEventArgs e)
    {
        if (workspace.ResolveTabDrag(e.Data) is not { } item ||
            item.Source.IsDisposed || !item.Source.HasCategory(item.Category))
        {
            e.Effect = DragDropEffects.None;
            return;
        }
        // The same tab strip also accepts same-window reordering.
        e.Effect = DragDropEffects.Move;
    }

    private void DropTab(object? sender, DragEventArgs e)
    {
        if (workspace.ResolveTabDrag(e.Data) is not { } item ||
            item.Source.IsDisposed || !item.Source.HasCategory(item.Category))
            return;
        if (item.Source != this)
        {
            workspace.MoveCategory(item.Category, item.Source, this);
            return;
        }

        // Reorder tabs locally without disposing their per-feature views.
        var original = tabControl.TabPages[item.Category];
        var point = tabControl.PointToClient(new Point(e.X, e.Y));
        int target = HitTab(point);
        if (target < 0 || target == tabControl.TabPages.IndexOf(original)) return;
        tabControl.TabPages.Remove(original);
        tabControl.TabPages.Insert(Math.Clamp(target, 0, TabCount), original);
        tabControl.SelectedTab = original;
    }

    protected override bool ProcessCmdKey(ref Message msg, Keys keyData)
    {
        if (keyData == (Keys.Control | Keys.W))
        {
            if (tabControl.SelectedTab is { } tab)
                workspace.CloseCategory(tab.Name, this);
            return true;
        }
        if (keyData == (Keys.Control | Keys.Shift | Keys.N))
        {
            if (tabControl.SelectedTab is { } tab)
                workspace.DetachCategory(tab.Name, this);
            return true;
        }
        return base.ProcessCmdKey(ref msg, keyData);
    }
}
