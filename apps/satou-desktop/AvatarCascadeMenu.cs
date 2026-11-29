using System;
using System.Collections.Generic;
using System.Drawing;
using System.Windows.Forms;

namespace Satou.Desktop;

/// <summary>
/// H36: rectangular hold-right menu inspired by angular game menus.
/// Only navigation via existing per-category action callbacks.
/// No model instructions, desktop execution, tool grants or extra IPC.
/// </summary>
internal sealed class AvatarCascadeMenu : ContextMenuStrip
{
    private readonly float scale;

    internal AvatarCascadeMenu(Control actionOwner, int sourceDpi,
        RadialMenuPreferences preferences,
        Func<AvatarRadialCategory, List<AvatarCategoryItem>> buildItems)
    {
        if (actionOwner is null || actionOwner.IsDisposed ||
            !preferences.Valid || preferences.HoldMenuLayout != "cascade")
            throw new ArgumentException("Invalid cascade preferences");
        // Dispatch selected actions after the native MenuItem click message.
        // The WinForms toolstrip owns AutoClose; callers must not Close()
        // or Dispose() the dropdown from inside a click event.
        var uiContext = System.Threading.SynchronizationContext.Current;
        scale = Math.Clamp(sourceDpi / 96f, .75f, 2f);
        int P(float v) => Math.Max(1, (int)Math.Round(v * scale));

        bool persona = preferences.Theme is "persona" or "persona_shatter";
        bool neon = preferences.Theme == "cyberpunk";
        var accent = persona ? Color.FromArgb(255, 32, 79) :
            neon ? Color.FromArgb(0, 215, 241) : Color.FromArgb(111, 158, 224);
        var shell = persona ? Color.FromArgb(19, 12, 24) :
            neon ? Color.FromArgb(13, 22, 31) : Color.FromArgb(27, 32, 42);
        var hover = persona ? Color.FromArgb(70, 28, 51) :
            neon ? Color.FromArgb(23, 65, 82) : Color.FromArgb(43, 63, 84);
        var ink = Color.FromArgb(240, 240, 249);
        var renderer = new CascadeRenderer(shell, accent, hover);

        Renderer = renderer;
        BackColor = shell;
        ForeColor = ink;
        ShowImageMargin = false;
        ShowCheckMargin = false;
        ShowItemToolTips = true;
        AutoClose = true;
        AutoSize = true;
        Padding = new Padding(P(4), P(4), P(4), P(4));
        Font = new Font("Segoe UI", Math.Max(10, P(12)), FontStyle.Regular,
            GraphicsUnit.Pixel);

        Items.Add(new ToolStripLabel("CAPRI  /  COMMANDS") {
            ForeColor = accent,
            BackColor = shell,
            Font = new Font("Segoe UI", Math.Max(11, P(13)),
                FontStyle.Bold, GraphicsUnit.Pixel),
            Padding = new Padding(P(8), P(6), P(8), P(6)),
            AccessibleName = "Capri menu kategori"
        });
        Items.Add(new ToolStripSeparator());

        foreach (var category in AvatarRadialPolicy.Sectors)
        {
            var title = AvatarCategoryMenu.CategoryLabel(category).Title;
            var parent = new ToolStripMenuItem(title) {
                BackColor = shell,
                ForeColor = ink,
                ToolTipText = title,
                AccessibleName = title,
                Padding = new Padding(P(8), P(5), P(8), P(5))
            };
            parent.DropDown.BackColor = shell;
            parent.DropDown.ForeColor = ink;
            parent.DropDown.Renderer = renderer;
            parent.DropDown.Padding = new Padding(P(3));
            if (parent.DropDown is ToolStripDropDownMenu sub)
            {
                sub.ShowImageMargin = false;
                sub.ShowCheckMargin = false;
            }
            var actionRows = new List<(ToolStripMenuItem Row, AvatarCategoryItem Action)>();
            string? previousGroup = null;
            foreach (var action in buildItems(category))
            {
                if (previousGroup != null && previousGroup != action.Section)
                    parent.DropDownItems.Add(new ToolStripSeparator());
                previousGroup = action.Section;
                var child = new ToolStripMenuItem(action.Title) {
                    Enabled = action.Available,
                    BackColor = shell,
                    ForeColor = ink,
                    ToolTipText = action.Description,
                    AccessibleName = action.Title,
                    Padding = new Padding(P(6), P(4), P(8), P(4))
                };
                actionRows.Add((child, action));
                child.Click += (_, _) => {
                    // Do NOT Close here; native ToolStrip auto-closes after
                    // its own ItemClicked and MouseUp processing. Defer
                    // any navigation/window opening until that has completed.
                    if (!action.Available) return;
                    void RunAllowed()
                    {
                        if (!actionOwner.IsDisposed && action.Available)
                            action.Execute?.Invoke();
                    }
                    if (uiContext != null)
                        uiContext.Post(_ => RunAllowed(), null);
                    else if (!actionOwner.IsDisposed && actionOwner.IsHandleCreated)
                        actionOwner.BeginInvoke((Action)RunAllowed);
                    // No UI dispatcher available => fail closed: no action.
                };
                parent.DropDownItems.Add(child);
            }
            parent.DropDownOpening += (_, _) => {
                foreach (var (row, item) in actionRows)
                {
                    row.Enabled = item.Available;
                    row.Text = item.IsChecked == null
                        ? item.Title : (item.IsChecked() ? "☑  " : "☐  ") + item.Title;
                }
            };
            Items.Add(parent);
        }
        Items.Add(new ToolStripSeparator());
        var close = new ToolStripMenuItem("Tutup  /  ESC") {
            BackColor = shell, ForeColor = ink,
            Padding = new Padding(P(8), P(5), P(8), P(5))
        };
        // AutoClose closes the menu on selection. A synchronous Close()
        // inside ToolStripItem.Click can race WinForms ModalMenuFilter.
        Items.Add(close);
    }

    internal void OpenAt(Point pressedAt)
    {
        // Do not place a menu item beneath the held right-click: releasing
        // that button must not inadvertently activate an action.
        var work = Screen.FromPoint(pressedAt).WorkingArea;
        var preferred = GetPreferredSize(Size.Empty);
        int width = Math.Max(preferred.Width, 190);
        int height = Math.Max(preferred.Height, 170);
        int gap = Math.Max(14, (int)Math.Round(25 * scale));
        int x = pressedAt.X + gap;
        if (x + width + 5 > work.Right)
            x = pressedAt.X - width - gap;
        x = Math.Clamp(x, work.Left + 4,
            Math.Max(work.Left + 4, work.Right - width - 4));
        int y = Math.Clamp(pressedAt.Y - (int)Math.Round(24 * scale),
            work.Top + 4,
            Math.Max(work.Top + 4, work.Bottom - height - 4));
        Show(new Point(x, y));
    }

    private sealed class CascadeRenderer : ToolStripProfessionalRenderer
    {
        private readonly Color shell;
        private readonly Color accent;
        private readonly Color hover;

        internal CascadeRenderer(Color shell, Color accent, Color hover)
            : base(new CascadeColors(shell, accent, hover))
        {
            this.shell = shell;
            this.accent = accent;
            this.hover = hover;
            RoundedEdges = false;
        }

        protected override void OnRenderToolStripBackground(ToolStripRenderEventArgs e)
        {
            using var brush = new SolidBrush(shell);
            e.Graphics.FillRectangle(brush, e.AffectedBounds);
        }

        protected override void OnRenderToolStripBorder(ToolStripRenderEventArgs e)
        {
            using var pen = new Pen(accent, 1.4f);
            var rect = e.ToolStrip.ClientRectangle;
            rect.Width = Math.Max(0, rect.Width - 1);
            rect.Height = Math.Max(0, rect.Height - 1);
            e.Graphics.DrawRectangle(pen, rect);
        }

        protected override void OnRenderMenuItemBackground(ToolStripItemRenderEventArgs e)
        {
            if (!e.Item.Selected || !e.Item.Enabled) return;
            using var fill = new SolidBrush(hover);
            e.Graphics.FillRectangle(fill, new Rectangle(Point.Empty, e.Item.Size));
            using var line = new Pen(accent, 2f);
            e.Graphics.DrawLine(line, 1, 2, 1, Math.Max(2, e.Item.Height - 3));
        }

        protected override void OnRenderSeparator(ToolStripSeparatorRenderEventArgs e)
        {
            using var line = new Pen(Color.FromArgb(115, accent), 1f);
            int y = e.Item.Height / 2;
            e.Graphics.DrawLine(line, 10, y, Math.Max(11, e.Item.Width - 10), y);
        }

        protected override void OnRenderArrow(ToolStripArrowRenderEventArgs e)
        {
            e.ArrowColor = accent;
            base.OnRenderArrow(e);
        }
    }

    private sealed class CascadeColors : ProfessionalColorTable
    {
        private readonly Color shell, accent, hover;

        internal CascadeColors(Color shell, Color accent, Color hover)
        {
            this.shell = shell;
            this.accent = accent;
            this.hover = hover;
        }
        public override Color ToolStripDropDownBackground => shell;
        public override Color MenuBorder => accent;
        public override Color MenuItemBorder => accent;
        public override Color MenuItemSelected => hover;
        public override Color MenuItemSelectedGradientBegin => hover;
        public override Color MenuItemSelectedGradientEnd => hover;
        public override Color MenuItemPressedGradientBegin => hover;
        public override Color MenuItemPressedGradientEnd => hover;
        public override Color ImageMarginGradientBegin => shell;
        public override Color ImageMarginGradientMiddle => shell;
        public override Color ImageMarginGradientEnd => shell;
        public override Color SeparatorDark => accent;
        public override Color SeparatorLight => shell;
    }
}
