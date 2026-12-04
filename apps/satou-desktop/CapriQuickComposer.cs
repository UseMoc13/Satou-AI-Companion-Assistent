using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Linq;
using System.Windows.Forms;

namespace Satou.Desktop;

// UI-only, Capri-exclusive compact text composer. Never owns a transcript,
// tool grants, chat transport or a second chat request ID generator.
internal sealed class CapriQuickComposer : Form
{
    private readonly CapriCommandPreviewTextBox editor;
    private readonly string? projectRoot;
    private string? acceptedPreview;
    private readonly Button slashButton;
    private readonly ListBox commandSuggestions;
    private readonly TableLayoutPanel shell;
    private readonly ToolTip tips = new();
    private readonly System.Windows.Forms.Timer idle = new() { Interval = 450 };
    private readonly Func<string, bool> submit;
    private Func<string, bool>? voiceCorrection;
    private string? savedChatDraft;
    private readonly Action openSlash;
    private readonly DockVisualStyle colors;
    private long lastInteraction = Environment.TickCount64;
    private int timeoutSeconds;

    internal CapriQuickComposer(Func<string, bool> send, Action tools,
        string theme, int autoHideSeconds,string? root=null)
    {
        projectRoot=root;
        submit = send;
        openSlash = tools;
        timeoutSeconds = autoHideSeconds;
        colors = DockVisualStyle.ForTheme(theme is "capricorn" or "cyberchip"
            ? theme : "capricorn");
        Text = "Capri — Quick Input";
        StartPosition = FormStartPosition.Manual;
        FormBorderStyle = FormBorderStyle.None;
        ShowInTaskbar = false;
        TopMost = true;
        AutoScaleMode = AutoScaleMode.Dpi;
        ClientSize = new Size(290, 46);
        BackColor = colors.ShellBase;
        ForeColor = colors.Text;
        Padding = new Padding(10, 9, 10, 8);
        SetStyle(ControlStyles.AllPaintingInWmPaint |
            ControlStyles.UserPaint | ControlStyles.OptimizedDoubleBuffer, true);

        shell = new TableLayoutPanel {
            Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 2,
            Margin = Padding.Empty, Padding = Padding.Empty,
            BackColor = colors.ShellBase
        };
        shell.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        shell.RowStyles.Add(new RowStyle(SizeType.Absolute, 29));
        shell.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        Controls.Add(shell);

        var row = new TableLayoutPanel {
            Dock = DockStyle.Fill, ColumnCount = 2, RowCount = 1,
            Margin = Padding.Empty, Padding = Padding.Empty,
            BackColor = colors.ShellBase
        };
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        row.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 38));
        row.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        shell.Controls.Add(row, 0, 0);

        commandSuggestions = new ListBox {
            Dock = DockStyle.Fill, Visible = false, IntegralHeight = false,
            DrawMode = DrawMode.OwnerDrawFixed, ItemHeight = 34,
            BorderStyle = BorderStyle.FixedSingle,
            BackColor = colors.ShellShade, ForeColor = colors.Text,
            Font = new Font("Segoe UI", 8.5f), Margin = new Padding(0, 3, 0, 0),
            AccessibleName = "Rekomendasi perintah Capri"
        };
        commandSuggestions.DrawItem += (_, e) => {
            if(e.Index<0 || e.Index>=commandSuggestions.Items.Count ||
                commandSuggestions.Items[e.Index] is not CapriSlashCatalog.Entry entry)return;
            e.DrawBackground();
            Color textColor=(e.State&DrawItemState.Selected)!=0?colors.RailPrimary:colors.Text;
            TextRenderer.DrawText(e.Graphics,entry.Id,Font,
                new Rectangle(e.Bounds.X+8,e.Bounds.Y+2,e.Bounds.Width-16,16),
                textColor,TextFormatFlags.Left|TextFormatFlags.VerticalCenter|TextFormatFlags.EndEllipsis);
            TextRenderer.DrawText(e.Graphics,entry.Description,commandSuggestions.Font,
                new Rectangle(e.Bounds.X+8,e.Bounds.Y+17,e.Bounds.Width-16,15),
                colors.Text,TextFormatFlags.Left|TextFormatFlags.VerticalCenter|TextFormatFlags.EndEllipsis);
            e.DrawFocusRectangle();
        };
        commandSuggestions.SelectedIndexChanged += (_,_)=>UpdatePreviewFromSelection();
        commandSuggestions.MouseClick += (_,e)=>{
            int index=commandSuggestions.IndexFromPoint(e.Location);
            if(index<0 || index>=commandSuggestions.Items.Count)return;
            commandSuggestions.SelectedIndex=index;
            AcceptSelectedSuggestion();
        };
        shell.Controls.Add(commandSuggestions,0,1);

        // One right-hand action only. Enter sends; Escape closes.
        // The slash button reuses the existing ChatPanel tool palette.
        editor = new CapriCommandPreviewTextBox {
            Dock = DockStyle.Fill, BorderStyle = BorderStyle.None,
            BackColor = colors.NamePlate, ForeColor = colors.Text,
            Font = new Font("Segoe UI", 9f),
            MaxLength = 500, Margin = new Padding(6, 8, 4, 0),
            PlaceholderText = "Ketik ke Capri...",
            AccessibleName = "Pertanyaan singkat untuk Capri"
        };
        editor.TextChanged += (_, _) => {Touch();RefreshPreview();};
        editor.Enter+=(_,_)=>RefreshPreview();
        VisibleChanged+=(_,_)=>{if(!Visible)editor.SetPreview(null);else RefreshPreview();};
        editor.KeyDown += (_, e) => {
            Touch();
            if (e.KeyCode == Keys.Escape) {
                e.SuppressKeyPress = true;
                CloseVoiceCorrection();
                Hide();
            }
            else if(e.KeyCode is Keys.Down or Keys.Up && commandSuggestions.Visible) {
                e.SuppressKeyPress=true;
                int delta=e.KeyCode==Keys.Down?1:-1;
                commandSuggestions.SelectedIndex=Math.Clamp(
                    commandSuggestions.SelectedIndex+delta,0,commandSuggestions.Items.Count-1);
            }
            else if (e.KeyCode == Keys.Enter) {
                e.SuppressKeyPress = true;
                Submit();
            }
        };
        row.Controls.Add(editor, 0, 0);
        slashButton = Button("/", "Tool lokal dan slash palette", () => {
            if (voiceCorrection != null) return;
            Touch();
            openSlash();
        });
        row.Controls.Add(slashButton, 1, 0);

        idle.Tick += (_, _) => {
            if (!Visible || timeoutSeconds <= 0) return;
            // Never throw away a draft, even when a different window gets focus.
            if (editor.TextLength != 0) return;
            if (Environment.TickCount64 - lastInteraction >= timeoutSeconds * 1000L)
                Hide();
        };
        idle.Start();
        MouseMove += (_, _) => Touch();
        Resize += (_, _) => RoundCorners();
        RoundCorners();
    }

    private Button Button(string text, string hint, Action click)
    {
        var b = new Button {
            Text = text, Dock = DockStyle.Fill,
            FlatStyle = FlatStyle.Flat, UseVisualStyleBackColor = false,
            BackColor = colors.ButtonFill, ForeColor = colors.Text,
            Font = new Font("Segoe UI", 10f, FontStyle.Bold),
            Margin = new Padding(2, 2, 2, 2), Cursor = Cursors.Hand,
            AccessibleName = hint, TabStop = true
        };
        b.FlatAppearance.BorderSize = 1;
        b.FlatAppearance.BorderColor = colors.ButtonBorder;
        b.FlatAppearance.MouseOverBackColor = colors.ButtonHover;
        b.Click += (_, _) => { Touch(); click(); };
        tips.SetToolTip(b, hint);
        return b;
    }

    private void RefreshPreview()
    {
        if(acceptedPreview!=editor.Text)acceptedPreview=null;
        if(voiceCorrection!=null || !Visible || acceptedPreview==editor.Text)
        {CloseCommandSuggestions();return;}
        var rows=CapriCommandDiscovery.Search(editor.Text,projectRoot)
            .Where(row=>row.Kind=="command").Take(24).ToArray();
        commandSuggestions.BeginUpdate();
        commandSuggestions.Items.Clear();
        foreach(var entry in rows)commandSuggestions.Items.Add(entry);
        commandSuggestions.EndUpdate();
        bool show=rows.Length>0;
        commandSuggestions.Visible=show;
        int listHeight=show?Math.Min(rows.Length,4)*34+4:0;
        ClientSize=new Size(290,46+listHeight);
        if(show)
        {
            commandSuggestions.SelectedIndex=0;
            UpdatePreviewFromSelection();
        }
        else editor.SetPreview(null);
    }

    private void UpdatePreviewFromSelection()
    {
        if(editor==null)return;
        editor.SetPreview(commandSuggestions.SelectedItem is CapriSlashCatalog.Entry entry
            ? entry:null);
    }

    private void CloseCommandSuggestions()
    {
        if(commandSuggestions==null)return;
        commandSuggestions.Visible=false;
        commandSuggestions.Items.Clear();
        ClientSize=new Size(290,46);
        editor.SetPreview(null);
    }

    private void AcceptSelectedSuggestion()
    {
        if(commandSuggestions.SelectedItem is not CapriSlashCatalog.Entry entry)return;
        if(CapriCommandDiscovery.TrySelect(editor.Text,entry,projectRoot,out string draft))
        {
            acceptedPreview=draft;
            editor.Text=draft;
            editor.SelectionStart=editor.TextLength;
            editor.SelectionLength=0;
            CloseCommandSuggestions();
            editor.Focus();
            Touch();
        }
        else RefreshPreview();
    }
    protected override bool ProcessCmdKey(ref Message msg,Keys keyData)
    {
        if(keyData==Keys.Tab && editor.Focused && voiceCorrection==null &&
            commandSuggestions.Visible && commandSuggestions.SelectedItem is CapriSlashCatalog.Entry)
        {
            AcceptSelectedSuggestion();
            return true;
        }
        return base.ProcessCmdKey(ref msg,keyData);
    }

    private void Submit()
    {
        string value = editor.Text.Trim();
        if (value.Length == 0) { editor.Focus(); return; }
        if (voiceCorrection == null && value == "/") { openSlash(); return; }
        var correction = voiceCorrection;
        CloseCommandSuggestions();
        if ((correction ?? submit)(value))
        {
            if (correction != null) CloseVoiceCorrection();
            else editor.Clear();
            Hide();
        }
        else editor.Focus(); // Keep failed drafts; no silent data loss.
    }

    // Keep an unsent draft across a Night City theme recreation. This is
    // transient local UI state only; never written to settings, logs or IPC.
    internal string DraftText => savedChatDraft ?? editor.Text;

    internal bool IsVoiceCorrection => voiceCorrection != null;

    // Reuse the real right-click Quick Input, never a second editor or a
    // normal chat.submit. Original unsent chat drafts survive this detour.
    internal void BeginVoiceCorrection(string transcript, Func<string, bool> onSave)
    {
        if (voiceCorrection == null) savedChatDraft = editor.Text;
        voiceCorrection = onSave;
        CloseCommandSuggestions();
        slashButton.Enabled = false;
        editor.Text = transcript.Length > editor.MaxLength
            ? transcript[..editor.MaxLength] : transcript;
        editor.PlaceholderText = "Koreksi suara, Enter untuk menyimpan...";
        editor.SelectionStart = editor.TextLength;
        Touch();
    }

    internal void CloseVoiceCorrection()
    {
        if (voiceCorrection == null) return;
        voiceCorrection = null;
        slashButton.Enabled = true;
        editor.Text = savedChatDraft ?? "";
        savedChatDraft = null;
        editor.PlaceholderText = "Ketik ke Capri...";
        RefreshPreview();
    }

    internal void RestoreDraft(string? text)
    {
        if (string.IsNullOrEmpty(text)) return;
        editor.Text = text.Length > editor.MaxLength
            ? text[..editor.MaxLength] : text;
        editor.SelectionStart = editor.TextLength;
        Touch();
    }

    private void Touch() => lastInteraction = Environment.TickCount64;

    internal void UpdateTimeout(int seconds) => timeoutSeconds = seconds;

    internal void Follow(Rectangle visual, Rectangle workingArea,
        Rectangle dockObstacle = default)
    {
        var target = CapriChatPlacement.Composer(
            visual, Size, workingArea, dockObstacle);
        if (Location != target) Location = target;
    }

    internal void ShowNear(Rectangle visual, Rectangle workingArea,
        Form owner, Rectangle dockObstacle = default)
    {
        Touch();
        Follow(visual, workingArea, dockObstacle);
        if (!Visible) Show(owner);
        BringToFront();
        Activate();
        editor.Focus();
    }

    private void RoundCorners()
    {
        if (Width < 2 || Height < 2) return;
        using var path = Shape(new Rectangle(0, 0, Width, Height), 10);
        var old = Region;
        Region = new Region(path);
        old?.Dispose();
    }

    private static GraphicsPath Shape(Rectangle r, int cut)
    {
        var p = new GraphicsPath();
        p.AddPolygon(new[] {
            new Point(r.Left + cut, r.Top), new Point(r.Right - cut, r.Top),
            new Point(r.Right, r.Top + cut), new Point(r.Right, r.Bottom - cut),
            new Point(r.Right - cut, r.Bottom), new Point(r.Left + cut, r.Bottom),
            new Point(r.Left, r.Bottom - cut), new Point(r.Left, r.Top + cut)
        });
        return p;
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
        using var outline = new Pen(colors.Border, 1f);
        using var top = new Pen(colors.RailPrimary, 2f);
        using var path = Shape(new Rectangle(0, 0, Width - 1, Height - 1), 10);
        e.Graphics.DrawPath(outline, path);
        e.Graphics.DrawLine(top, 14, 4, Width - 15, 4);
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing)
        {
            idle.Stop();
            idle.Dispose();
            tips.Dispose();
            commandSuggestions.Font.Dispose();
            editor.Font.Dispose();
            foreach (Control control in Controls)
                if (control is Button button) button.Font.Dispose();
        }
        base.Dispose(disposing);
    }
}
