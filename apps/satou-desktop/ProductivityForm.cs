using System;
using System.Collections.Generic;
using System.Drawing;
using System.Linq;
using System.Runtime.InteropServices;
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
        "terminal", "calendar", "notes", "todo", "reminders"
    };
    private readonly Func<string, int, int, string?> request;
    private readonly Func<Rectangle> avatarBounds;
    private readonly Func<object, string?> change;
    private readonly Func<string, string, bool> sendChat;
    private readonly List<ProductivityForm> windows = new();
    private readonly Dictionary<string, Control> pages =
        new(StringComparer.Ordinal);
    private bool disposed;
    private ProductivityTabDrag? activeDrag;
    private WorkspaceDragPreview? dragPreview;

    internal ProductivityWorkspace(Func<string, int, int, string?> request,
                                   Func<Rectangle> avatarBounds,
                                   Func<string, string, bool> sendChat,
                                   Func<object, string?> change)
    {
        this.request = request;
        this.change = change;
        this.avatarBounds = avatarBounds;
        this.sendChat = sendChat;
    }

    internal static bool IsCategory(string category) =>
        AllowedCategories.Contains(category, StringComparer.Ordinal);

    internal static string DisplayName(string category) => category switch {
        "terminal" => "Console",
        "calendar" => "Calendar",
        "notes" => "Notes",
        "todo" => "Todo",
        "reminders" => "Reminders",
        _ => throw new ArgumentOutOfRangeException(nameof(category))
    };

    internal IEnumerable<string> Categories => AllowedCategories;

    // Drag/drop uses a temporary random text token instead of serializing
    // .NET controls through Windows OLE. External text cannot move a tab.
    internal string? BeginTabDrag(string category, ProductivityForm source,
                                  Point grabOffset)
    {
        if (disposed || activeDrag != null || !windows.Contains(source) ||
            !source.HasCategory(category)) return null;
        string token = "satou-productivity-tab:" + Guid.NewGuid().ToString("N");
        activeDrag = new ProductivityTabDrag(token, source, category, grabOffset, source.Size);
        return token;
    }

    // A non-activating preview follows the cursor DURING OLE drag.
    // Do not reparent live controls until the drop is resolved.
    internal void UpdateTabDragPreview(Point pointer)
    {
        if (activeDrag is not { } drag || drag.Source.IsDisposed) return;
        bool overStrip = windows.Any(w => !w.IsDisposed && w.IsTabStripAt(pointer));
        if (drag.Source.TabCount < 2 ||
            overStrip || !drag.Source.IsOutsideDragStrip(pointer))
        {
            if (dragPreview is { IsDisposed: false }) dragPreview.Hide();
            return;
        }
        var area = Screen.FromPoint(pointer).WorkingArea;
        var bounds = WorkspaceDragGeometry.DetachedBounds(
            pointer, drag.GrabOffset, drag.SourceSize, area);
        if (dragPreview == null || dragPreview.IsDisposed)
            dragPreview = new WorkspaceDragPreview();
        dragPreview.ShowAt(bounds, DisplayName(drag.Category));
    }

    internal Rectangle? DetachDropBounds(string token, Point pointer)
    {
        if (activeDrag is not { } drag || drag.Token != token ||
            drag.Source.IsDisposed || drag.Source.TabCount < 2 ||
            !drag.Source.IsOutsideDragStrip(pointer) ||
            windows.Any(w => !w.IsDisposed && w != drag.Source &&
                             w.IsTabStripAt(pointer)))
            return null;
        return WorkspaceDragGeometry.DetachedBounds(
            pointer, drag.GrabOffset, drag.SourceSize,
            Screen.FromPoint(pointer).WorkingArea);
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
        if (activeDrag?.Token != token) return;
        activeDrag = null;
        dragPreview?.Hide();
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

    internal void DetachCategory(string category, ProductivityForm source,
                                 Rectangle? dropBounds = null)
    {
        // A one-tab window is already detached.
        if (disposed || !windows.Contains(source) || source.IsDisposed ||
            source.TabCount < 2 || !source.HasCategory(category)) return;
        var destination = CreateWindow(source.Bounds, dropBounds);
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

    internal bool PrepareReminderAction(string action, string id, int revision)
    {
        return pages.TryGetValue("reminders", out var control) && control is ProductivityPage page &&
            page.PrepareReminderAction(action, id, revision);
    }

    internal void ConfirmOffer(string category, JsonElement data, bool accepted)
    {
        if (pages.TryGetValue(category, out var control) && control is ProductivityPage page)
            page.ConfirmOffer(data, accepted);
    }

    internal void ApplyResult(string requestId, JsonElement payload)
    {
        if (disposed) return;
        foreach (var page in pages.Values.ToArray())
        {
            if (page is ProductivityPage productivity && !productivity.IsDisposed)
                productivity.ApplyResult(requestId, payload);
        }
    }

    internal void ApplyChatResult(string requestId, string answer, bool error)
    {
        if (disposed) return;
        foreach (var page in pages.Values.ToArray())
            if (page is WorkspaceTerminalPage terminal && !terminal.IsDisposed)
                terminal.ApplyReply(requestId, answer, error);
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
        dragPreview?.Dispose();
        dragPreview = null;
    }

    public void Dispose()
    {
        if (disposed) return;
        CloseAll();
        disposed = true;
    }

    private Control NewPage(string category)
    {
        Control page = category == "terminal"
            ? new WorkspaceTerminalPage(sendChat)
            : new ProductivityPage(category, request, change);
        pages.Add(category, page);
        return page;
    }

    private ProductivityForm? FindWindow(string category) =>
        windows.FirstOrDefault(w => !w.IsDisposed && w.HasCategory(category));

    private ProductivityForm CreateWindow(Rectangle? sourceBounds,
                                           Rectangle? exactDropBounds = null)
    {
        var host = new ProductivityForm(this);
        if (exactDropBounds.HasValue)
        {
            // Already clamped against the pointer's actual monitor;
            // use the same bounds for preview and the final real window.
            host.Bounds = exactDropBounds.Value;
        }
        else
        {
            var origin = sourceBounds ?? avatarBounds();
            var area = Screen.FromRectangle(origin).WorkingArea;
            int index = windows.Count;
            int x = sourceBounds.HasValue
                ? origin.Left + 34
                : origin.Right + 14 + host.Width <= area.Right
                    ? origin.Right + 14 : origin.Left - host.Width - 14;
            int y = sourceBounds.HasValue ? origin.Top + 34
                                          : origin.Top - 36 + 32 * index;
            host.Location = new Point(
                Math.Clamp(x, area.Left, Math.Max(area.Left, area.Right - host.Width)),
                Math.Clamp(y, area.Top, Math.Max(area.Top, area.Bottom - host.Height)));
        }
        windows.Add(host);
        foreach (var window in windows.ToArray())
            if (!window.IsDisposed) window.RefreshWindowActions();
        return host;
    }

}

internal sealed record ProductivityTabDrag(
    string Token, ProductivityForm Source, string Category,
    Point GrabOffset, Size SourceSize);

// Pure geometry shared by preview and final drop. Work area is chosen from
// the pointer monitor, not the source window; multi-monitor moves stay local.
internal static class WorkspaceDragGeometry
{
    internal static Rectangle DetachedBounds(Point pointer, Point grabOffset,
                                              Size size, Rectangle work)
    {
        int width = Math.Min(Math.Max(size.Width, 1), Math.Max(work.Width, 1));
        int height = Math.Min(Math.Max(size.Height, 1), Math.Max(work.Height, 1));
        int offsetX = Math.Clamp(grabOffset.X, 0, Math.Max(0, width - 1));
        int offsetY = Math.Clamp(grabOffset.Y, 0, Math.Max(0, height - 1));
        int x = Math.Clamp(pointer.X - offsetX, work.Left,
                           Math.Max(work.Left, work.Right - width));
        int y = Math.Clamp(pointer.Y - offsetY, work.Top,
                           Math.Max(work.Top, work.Bottom - height));
        return new Rectangle(x, y, width, height);
    }
}

// Visual-only ghost: never copy private tool data and never capture a screenshot.
// Click-through prevents it from blocking the source or destination drag target.
internal sealed class WorkspaceDragPreview : Form
{
    private string caption = "";

    internal WorkspaceDragPreview()
    {
        FormBorderStyle = FormBorderStyle.None;
        ShowInTaskbar = false;
        StartPosition = FormStartPosition.Manual;
        TopMost = true;
        Opacity = 0.77;
        DoubleBuffered = true;
        BackColor = Color.FromArgb(23, 27, 37);
        ForeColor = Color.FromArgb(235, 239, 246);
    }

    protected override bool ShowWithoutActivation => true;

    protected override CreateParams CreateParams
    {
        get
        {
            var cp = base.CreateParams;
            cp.ExStyle |= 0x08000000 | 0x00000080 | 0x00000020;
            return cp;
        }
    }

    internal void ShowAt(Rectangle bounds, string title)
    {
        caption = title;
        Bounds = bounds;
        if (!Visible) Show();
        Invalidate();
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        using var outline = new Pen(Color.FromArgb(104, 121, 153), 2f);
        e.Graphics.DrawRectangle(outline, 1, 1,
            Math.Max(1, ClientSize.Width - 3), Math.Max(1, ClientSize.Height - 3));
        using var header = new SolidBrush(Color.FromArgb(38, 44, 60));
        e.Graphics.FillRectangle(header, 3, 3, Math.Max(1, Width - 6), 42);
        TextRenderer.DrawText(e.Graphics, caption + "  ·  Satou Workspace",
            Font, new Rectangle(18, 10, Math.Max(20, Width - 40), 27),
            ForeColor, TextFormatFlags.EndEllipsis | TextFormatFlags.VerticalCenter);
    }
}

/// <summary>
/// Independent native window with detachable / mergeable tabs.
/// Drag a tab onto another Productivity window's tab strip, or use the explicit
/// "Gabung" menu. Each tab retains its own read-only page, scroll and IPC ID.
/// </summary>
internal sealed class ProductivityForm : Form
{
    private static readonly Color Background = Color.FromArgb(18, 21, 28);
    private static readonly Color Accent = Color.FromArgb(222, 94, 124);
    [DllImport("dwmapi.dll", PreserveSig = true)]
    private static extern int DwmSetWindowAttribute(
        IntPtr hwnd, int attribute, ref int value, int valueSize);
    private readonly ProductivityWorkspace workspace;
    private readonly TabControl tabControl = new();
    private readonly Button addTab = new();
    private readonly List<ContextMenuStrip> menus = new();
    private Point dragStart;
    private Point dragGrabOffset;
    private string? dragCategory;
    private bool dragCancelled;

    internal int TabCount => tabControl.TabPages.Count;
    internal IEnumerable<string> TabCategories =>
        tabControl.TabPages.Cast<TabPage>().Select(tab => tab.Name);

    internal ProductivityForm(ProductivityWorkspace workspace)
    {
        this.workspace = workspace;
        Text = "Satou Workspace";
        FormBorderStyle = FormBorderStyle.Sizable;
        MinimumSize = new Size(510, 405);
        Size = new Size(830, 590);
        MaximizeBox = true;
        MinimizeBox = true;
        ShowInTaskbar = true;
        StartPosition = FormStartPosition.Manual;
        AutoScaleMode = AutoScaleMode.Dpi;
        BackColor = Background;
        ForeColor = Color.FromArgb(240, 243, 249);
        Font = new Font("Segoe UI", 9f);

        // Browser/Windows Terminal style: tabs are the entire chrome.
        // No persistent Pisahkan/Gabung toolbar; those actions happen via
        // drag/drop, tab context menu and keyboard shortcuts instead.
        tabControl.Dock = DockStyle.Fill;
        tabControl.AllowDrop = true;
        tabControl.DrawMode = TabDrawMode.OwnerDrawFixed;
        tabControl.SizeMode = TabSizeMode.Fixed;
        tabControl.ItemSize = new Size(124, 32);
        tabControl.Padding = new Point(9, 4);
        tabControl.BackColor = Background;
        tabControl.ForeColor = ForeColor;
        tabControl.DrawItem += DrawTab;
        tabControl.SelectedIndexChanged += (_, _) => UpdateCaption();
        tabControl.MouseDown += StartTabDragOrClose;
        tabControl.MouseMove += DragTab;
        tabControl.MouseUp += (_, _) => dragCategory = null;
        tabControl.QueryContinueDrag += (_, e) => {
            if (e.EscapePressed) dragCancelled = true;
            if (!dragCancelled) workspace.UpdateTabDragPreview(Control.MousePosition);
        };
        tabControl.GiveFeedback += (_, e) => {
            e.UseDefaultCursors = true;
            if (!dragCancelled) workspace.UpdateTabDragPreview(Control.MousePosition);
        };
        tabControl.DragEnter += AcceptTabDrag;
        tabControl.DragOver += AcceptTabDrag;
        tabControl.DragDrop += DropTab;
        tabControl.MouseClick += (_, e) => {
            if (e.Button != MouseButtons.Right) return;
            int index = HitTab(e.Location);
            if (index < 0) return;
            tabControl.SelectedIndex = index;
            ShowTabMenu(e.Location);
        };

        addTab.Text = "+";
        addTab.Width = 29;
        addTab.Height = 26;
        addTab.FlatStyle = FlatStyle.Flat;
        addTab.FlatAppearance.BorderSize = 0;
        addTab.BackColor = Color.FromArgb(33, 38, 50);
        addTab.ForeColor = Color.FromArgb(237, 240, 247);
        addTab.Cursor = Cursors.Hand;
        addTab.AccessibleName = "New tab";
        addTab.Click += (_, _) => ShowAddMenu();
        tabControl.Resize += (_, _) => RepositionPlus();
        // WinForms TabControl.Controls accepts TabPage only. Overlay the + as
        // a sibling in the host Form, not as a child of the TabControl.
        Controls.Add(tabControl);
        Controls.Add(addTab);
        addTab.BringToFront();

        FormClosing += (_, _) => workspace.WindowClosing(this, TabCategories.ToArray());
        UpdateCaption();
    }

    // Keep the Windows system caption buttons and resize behavior,
    // but ask DWM for a matching dark titlebar (Windows 10/11).
    protected override void OnHandleCreated(EventArgs e)
    {
        base.OnHandleCreated(e);
        try
        {
            int dark = 1;
            if (DwmSetWindowAttribute(Handle, 20, ref dark, sizeof(int)) != 0)
                DwmSetWindowAttribute(Handle, 19, ref dark, sizeof(int));
        }
        catch (Exception ex) when (ex is DllNotFoundException or
                                   EntryPointNotFoundException)
        {
            // Older Windows versions keep the native system titlebar.
        }
    }

    internal bool IsTabStripAt(Point screenPoint)
    {
        if (!Visible || IsDisposed || !tabControl.IsHandleCreated) return false;
        Rectangle rect = tabControl.RectangleToScreen(
            new Rectangle(0, 0, tabControl.ClientSize.Width, 40));
        return rect.Contains(screenPoint);
    }

    internal bool IsOutsideDragStrip(Point screenPoint)
    {
        if (IsDisposed || !tabControl.IsHandleCreated) return false;
        Rectangle rect = tabControl.RectangleToScreen(
            new Rectangle(0, 0, tabControl.ClientSize.Width, 40));
        rect.Inflate(16, 26); // prevent accidental detach near tab edge
        return !rect.Contains(screenPoint);
    }

    private void RepositionPlus()
    {
        if (tabControl.IsDisposed || addTab.IsDisposed) return;
        int afterLast = TabCount == 0 ? 9 : tabControl.GetTabRect(TabCount - 1).Right + 7;
        int available = Math.Max(5, tabControl.ClientSize.Width - addTab.Width - 7);
        addTab.Location = new Point(Math.Clamp(afterLast, 5, available), 4);
        addTab.BringToFront();
    }

    // Menu item click handlers are still on the ToolStrip call stack.
    // Schedule actions after the menu closes, especially actions that close
    // the current tab and dispose its entire source window.
    private void PostUi(Action action)
    {
        if (IsDisposed || Disposing || !IsHandleCreated) return;
        BeginInvoke((Action)(() => {
            if (!IsDisposed && !Disposing) action();
        }));
    }

    internal bool HasCategory(string category) =>
        tabControl.TabPages.ContainsKey(category);

    internal void AttachPage(Control page)
    {
        string category = page switch {
            ProductivityPage productivity => productivity.Category,
            WorkspaceTerminalPage => "terminal",
            _ => throw new ArgumentException("Unsupported tool page", nameof(page))
        };
        if (HasCategory(category))
            throw new InvalidOperationException("Feature tab already exists.");
        var tab = new TabPage(ProductivityWorkspace.DisplayName(category)) {
            Name = category, BackColor = Background,
            ForeColor = ForeColor,
            ToolTipText = "Tarik untuk gabung atau keluar. Klik kanan untuk opsi."
        };
        page.Dock = DockStyle.Fill;
        tab.Controls.Add(page);
        tabControl.TabPages.Add(tab);
        tabControl.SelectedTab = tab;
        UpdateCaption();
    }

    internal bool TryExtractPage(string category, out Control page)
    {
        page = null!;
        if (!HasCategory(category)) return false;
        var tab = tabControl.TabPages[category];
        if (tab == null || tab.Controls.Count == 0) return false;
        var content = tab.Controls[0];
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
        if (tabControl.TabPages[category] is not { } target) return;
        tabControl.SelectedTab = target;
        if (!Visible) Show();
        if (WindowState == FormWindowState.Minimized)
            WindowState = FormWindowState.Normal;
        BringToFront();
        Activate();
    }

    internal void EnsurePageLoaded(string category)
    {
        if (HasCategory(category) &&
            tabControl.TabPages[category] is { } tab &&
            tab.Controls.OfType<ProductivityPage>().FirstOrDefault() is { } page)
            page.EnsureLoaded();
    }

    internal void RefreshWindowActions() => UpdateCaption();

    private void UpdateCaption()
    {
        Text = TabCount == 1
            ? ProductivityWorkspace.DisplayName(TabCategories.First()) + " — Satou Workspace"
            : "Satou Workspace — " + TabCount + " tabs";
        RepositionPlus();
        Invalidate();
    }

    private void ShowAddMenu()
    {
        var menu = NewMenu();
        foreach (var category in workspace.Categories)
        {
            string target = category;
            var item = menu.Items.Add(ProductivityWorkspace.DisplayName(target));
            item.Enabled = !HasCategory(target);
            item.Click += (_, _) => PostUi(() => workspace.OpenInWindow(target, this));
        }
        menu.Show(addTab, new Point(0, addTab.Height));
    }

    private void ShowTabMenu(Point point)
    {
        if (tabControl.SelectedTab is not { } tab) return;
        string category = tab.Name;
        var menu = NewMenu();
        var separate = menu.Items.Add("Pisahkan ke jendela baru");
        separate.Enabled = TabCount > 1;
        separate.Click += (_, _) => PostUi(() => workspace.DetachCategory(category, this));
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
                t.Click += (_, _) => PostUi(() => workspace.MoveCategory(category, this, destination));
            }
            menu.Items.Add(mergeInto);
        }
        menu.Items.Add(new ToolStripSeparator());
        var close = menu.Items.Add("Tutup tab");
        close.Click += (_, _) => PostUi(() => workspace.CloseCategory(category, this));
        menu.Show(tabControl, point);
    }

    private ContextMenuStrip NewMenu()
    {
        var menu = new ContextMenuStrip {
            BackColor = Color.FromArgb(27, 31, 43),
            ForeColor = Color.White,
            ShowImageMargin = false
        };
        menus.Add(menu);
        // Disposing synchronously inside Closed caused an unhandled
        // ObjectDisposedException from WinForms' ongoing menu event dispatch.
        // Dispose on the NEXT UI message instead.
        menu.Closed += (_, _) => {
            if (IsDisposed || Disposing || !IsHandleCreated) return;
            PostUi(() => {
                menus.Remove(menu);
                if (!menu.IsDisposed) menu.Dispose();
            });
        };
        return menu;
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing) {
            foreach (var menu in menus.ToArray())
                if (!menu.IsDisposed) menu.Dispose();
            menus.Clear();
        }
        base.Dispose(disposing);
    }

    private void DrawTab(object? sender, DrawItemEventArgs e)
    {
        if (e.Index < 0 || e.Index >= TabCount) return;
        var rect = tabControl.GetTabRect(e.Index);
        bool selected = e.Index == tabControl.SelectedIndex;
        var fill = selected
            ? Color.FromArgb(42, 47, 61)
            : Color.FromArgb(29, 33, 43);
        var inner = Rectangle.Inflate(rect, -2, -2);
        if (inner.Width > 9 && inner.Height > 9)
        {
            using var curve = new System.Drawing.Drawing2D.GraphicsPath();
            int rad = 7;
            curve.AddArc(inner.Left, inner.Top, rad * 2, rad * 2, 180, 90);
            curve.AddArc(inner.Right - rad * 2, inner.Top, rad * 2, rad * 2, 270, 90);
            curve.AddLine(inner.Right, inner.Bottom, inner.Left, inner.Bottom);
            curve.CloseFigure();
            using var bg = new SolidBrush(fill);
            e.Graphics.FillPath(bg, curve);
        }
        if (selected)
        {
            using var accent = new SolidBrush(Accent);
            e.Graphics.FillRectangle(accent,
                new Rectangle(rect.Left + 12, rect.Bottom - 2, rect.Width - 24, 2));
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
            PostUi(() => workspace.CloseCategory(category, this));
            return;
        }
        dragStart = e.Location;
        var grabbed = tabControl.PointToScreen(e.Location);
        dragGrabOffset = new Point(grabbed.X - Left, grabbed.Y - Top);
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
        string? token = workspace.BeginTabDrag(category, this, dragGrabOffset);
        if (token == null) return;
        DragDropEffects result = DragDropEffects.None;
        Rectangle? detachedBounds = null;
        try
        {
            result = tabControl.DoDragDrop(token, DragDropEffects.Move);
            if (result == DragDropEffects.None && !dragCancelled)
                detachedBounds = workspace.DetachDropBounds(token, Control.MousePosition);
        }
        finally
        {
            workspace.EndTabDrag(token);
        }
        // The preview's release position becomes the real window's location;
        // a canceled drag never materializes a new window.
        if (detachedBounds.HasValue && !IsDisposed && !Disposing)
            workspace.DetachCategory(category, this, detachedBounds.Value);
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
            PostUi(() => workspace.MoveCategory(item.Category, item.Source, this));
            return;
        }

        // Reorder tabs locally without disposing their per-feature views.
        if (tabControl.TabPages[item.Category] is not { } original) return;
        var point = tabControl.PointToClient(new Point(e.X, e.Y));
        int target = HitTab(point);
        if (target < 0 || target == tabControl.TabPages.IndexOf(original)) return;
        tabControl.TabPages.Remove(original);
        tabControl.TabPages.Insert(Math.Clamp(target, 0, TabCount), original);
        tabControl.SelectedTab = original;
    }

    protected override bool ProcessCmdKey(ref Message msg, Keys keyData)
    {
        if (keyData == (Keys.Control | Keys.T))
        {
            ShowAddMenu();
            return true;
        }
        if (keyData == (Keys.Control | Keys.W))
        {
            if (tabControl.SelectedTab is { } tab) {
                string category = tab.Name;
                PostUi(() => workspace.CloseCategory(category, this));
            }
            return true;
        }
        if (keyData == (Keys.Control | Keys.Shift | Keys.N))
        {
            if (tabControl.SelectedTab is { } tab) {
                string category = tab.Name;
                PostUi(() => workspace.DetachCategory(category, this));
            }
            return true;
        }
        return base.ProcessCmdKey(ref msg, keyData);
    }
}
