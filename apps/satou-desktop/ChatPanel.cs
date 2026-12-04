using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Linq;
using System.Globalization;
using System.Text;
using System.Windows.Forms;

namespace Satou.Desktop;

/// <summary>
/// Compact, in-memory desktop companion: one Q/A per page or an optional
/// all-log view. User text goes only to the validated local chat bridge.
/// </summary>
internal sealed class ChatPanel : Form
{
    private sealed class ChatTurn
    {
        public string Id { get; init; } = "";
        public string Question { get; init; } = "";
        public string Answer { get; set; } = "";
        public string Partial { get; set; } = "";
        public bool Final { get; set; }
        public bool IsError { get; set; }
        public bool Finished { get; set; }
        public bool SuppressPassivePreview { get; init; }
        // Owner-labelled Guided full replay already has its final text:
        // lip-sync may receive TTS chunks, but these must not replace the
        // existing complete technical explanation with a shorter partial.
        public bool PreserveFinalDuringSpeech { get; set; }
        public int RevealCount { get; set; }
        public int[] TextElements { get; set; } = Array.Empty<int>();
        public IReadOnlyList<ChatChoices.Choice> Choices { get; set; } = Array.Empty<ChatChoices.Choice>();
    }

    private static readonly Color Background = Color.FromArgb(22, 24, 29);
    private static readonly Color Surface = Color.FromArgb(31, 34, 41);
    private static readonly Color ComposerSurface = Color.FromArgb(42, 46, 55);
    private static readonly Color Accent = Color.FromArgb(190, 206, 245);
    private static readonly Color Foreground = Color.FromArgb(238, 240, 245);
    private static readonly Color Muted = Color.FromArgb(157, 164, 179);
    private const int MaxVisibleTurns = 50;

    // Presentation-only stream: current ChatPanel remains the sole owner
    // of chat history, pending requests, and tool confirmation.
    internal event Action<string, bool, bool>? CapriAnswerChanged;
    // H39-NE1F9: model suggestions are display hints, never tool grants.
    // Actual submission remains a deliberate user action on the guarded
    // chat.submit route; matching source/turn ID prevents stale clicks.
    internal event Action<string, IReadOnlyList<ChatChoices.Choice>, int>?
        CapriSuggestionChoicesReady;
    private bool suppressNextDockPreview;
    private void PublishCapriAnswer(ChatTurn? turn)
    {
        if (characterName != "Capri" || turn == null || turn.SuppressPassivePreview) return;
        // Bubble mirrors the same reveal semantics as full ChatPanel, so
        // Settings > Chat > Tampilan jawaban also affects Capri's overlay.
        // A voice reply becomes display-complete only when playback ends;
        // otherwise the six-second final timeout could hide it mid-speech.
        CapriAnswerChanged?.Invoke(VisibleAnswer(turn),
            turn.Final && turn.Finished, turn.IsError);
    }

    private List<ChatTurn> turns = new();
    private readonly Dictionary<string, List<ChatTurn>> characterTurns = new(StringComparer.Ordinal);
    private bool characterSwitchPending;
    private readonly Font messageFont = new("Segoe UI", 11f);
    private readonly Font questionFont = new("Segoe UI", 10.5f, FontStyle.Regular);
    private readonly Font iconFont = new("Segoe UI Symbol", 12f);
    private readonly Font chromeFont = new("Segoe UI", 9f);
    private readonly Font capriAnswerFont = new("Segoe UI", 9.5f);
    // Capri's two views are presentation-only. 'turns' and all request/tool
    // authority remain in this existing ChatPanel for both characters.
    private bool capriHistoryView;
    // Within read-only All Chat: false = one answer with < >,
    // true = all assistant answers in order, still no composer.
    private bool capriShowAllAnswers;
    private int capriHistoryTurnIndex = -1;
    private string capriDockTheme = "capricorn";
    private readonly TableLayoutPanel legacyToolbar;
    private readonly TableLayoutPanel capriHeader;
    private readonly Label capriHeaderTitle;
    private readonly Button capriAllModeButton;
    private readonly Button capriCommandModeButton;
    private bool capriCommandSuggestionsEnabled = true;
    private readonly Button compactButton;
    private bool compactInput;
    private int? compactWidth;
    private Point? compactLocation;
    private readonly Label compactDragHandle;
    private readonly TableLayoutPanel compactComposerLayout;
    private readonly Form suggestionPopup;
    private sealed class SuggestionPopupForm : Form
    {
        protected override bool ShowWithoutActivation=>true;
        protected override void WndProc(ref Message m)
        {
            if(m.Msg==0x0021){m.Result=new IntPtr(3);return;} // WM_MOUSEACTIVATE / MA_NOACTIVATE
            base.WndProc(ref m);
        }
        protected override CreateParams CreateParams
        {
            get
            {
                var cp=base.CreateParams;
                cp.ExStyle|=0x08000000|0x80; // NOACTIVATE | TOOLWINDOW
                return cp;
            }
        }
    }
    // Native list boxes normally take focus on WM_LBUTTONDOWN, even in
    // a nonactivating form. Natural suggestions are draft-only: intercept
    // the valid row press before default focus handling or MouseClick.
    private sealed class SuggestionListBox : ListBox
    {
        internal Action<CapriSlashCatalog.Entry>? DraftPressed;
        protected override void WndProc(ref Message m)
        {
            if(m.Msg==0x0021){m.Result=new IntPtr(3);return;}
            if(m.Msg==0x0201) // WM_LBUTTONDOWN
            {
                long packed=m.LParam.ToInt64();
                var point=new Point(unchecked((short)(packed&0xffff)),unchecked((short)((packed>>16)&0xffff)));
                int index=IndexFromPoint(point);
                if(index>=0 && index<Items.Count && GetItemRectangle(index).Contains(point) &&
                    Items[index] is CapriSlashCatalog.Entry entry && entry.Kind=="command")
                {
                    DraftPressed?.Invoke(entry);
                    m.Result=IntPtr.Zero;
                    return; // no default native focus change or tool execution
                }
            }
            base.WndProc(ref m);
        }
    }
    private Size compactPreviousMinimum;
    private int compactPreviousHeight;
    private string? selectedCommandDraft;
    private bool groqActive;
    private string lastChatBackend = "local";
    private readonly TableLayoutPanel capriNavigation;
    private readonly Label capriPageIndicator;
    private readonly Button capriPrevious;
    private readonly Button capriNext;
    private readonly RoundedPanel answerBody;
    private readonly RoundedPanel composerPanel;
    private readonly RowStyle capriNavigationRow = new(SizeType.Absolute, 0);
    private readonly RowStyle composerRow = new(SizeType.Absolute, 46);
    private readonly TableLayoutPanel mainLayout;
    private bool IsCapriPanel => characterName == "Capri";
    private readonly ToolTip hints = new() { InitialDelay = 350, AutoPopDelay = 4000 };
    private readonly DarkChatText conversation;
    private readonly ChatScrollTrack scrollTrack;
    private readonly CapriCommandPreviewTextBox input;
    private readonly Button choiceButton;
    private readonly Button toolButton;
    private readonly TableLayoutPanel toolConfirmation;
    private readonly RowStyle toolConfirmationRow = new(SizeType.Absolute, 0);
    private Size? normalMinimumSize;
    private readonly TextBox toolPreviewText;
    private readonly Func<string, string, bool, bool> submitToolDecision;
    private string? toolPreviewToken;
    private AvatarToolMenu.Entry? pathTool;
    private string draftBeforePath = "";
    private ContextMenuStrip? toolMenu;
    private readonly IReadOnlyList<AvatarToolMenu.Entry> menuTools;
    // H36-C4 inline local slash search. This list never reaches the model.
    private readonly ListBox slashList;
    private readonly RowStyle slashRow = new(SizeType.Absolute, 0);
    private readonly Action? openPcControl;
    private readonly Func<string, bool>? submitPlanner;
    private readonly Func<string,string?>? avatarCommand;
    private bool plannerPending;
    private readonly Func<string, string, Dictionary<string, string>, bool> submitTool;
    private ContextMenuStrip? choiceMenu;
    private readonly Label pageIndicator;
    private readonly Button previous;
    private readonly Button next;
    private readonly Button showAllButton;
    private readonly Action openSettings;
    // G20.1: local human-clicked START; never an AI/tool catalog item.
    private readonly Action? openLocalGestureControl;
    private readonly Func<string, string, bool> submitChat;
    private readonly Func<ChatChoices.Tool, CalendarRequest?, bool> openChoiceTool;
    private readonly Func<string, string, string, bool> submitResearch;
    private readonly string researchProvider;
    private readonly System.Windows.Forms.Timer responseWatchdog = new() { Interval = 120000 };
    private readonly System.Windows.Forms.Timer inactivityTimer = new() { Interval = 500 };
    private long lastInteractionAt = Environment.TickCount64;
    private string? awaitingId;
    private string? activeTurnId;
    private CalendarRequest? previousCalendarRequest;
    private string preview = "";
    private ChatPreferences preferences;
    private readonly string? projectRoot;
    private string characterName;
    private readonly System.Windows.Forms.Timer revealTimer = new() { Interval = 100 };
    private bool resizing;
    private bool manualAdaptiveHold;
    private int? anchorBottom;
    private Form? dockSnapTarget, attachmentParent;
    private Func<Form?>? musicSnapTarget;
    private int attachmentOffset;
    internal Form? AttachmentParent=>attachmentParent;
    internal void BindMusicSnapTarget(Func<Form?> target)=>musicSnapTarget=target;
    private CapriChatPlacement.DockSide? dockSnapSide;
    private bool dockDragMoved, followingDockSnap;

    internal void BindDockSnapTarget(Form target)
    {
        dockSnapTarget=target;
        attachmentParent=null;dockSnapSide=null;
    }
    private void MarkDockDrag(Point next)
    {
        if(next==Location)return;
        dockDragMoved=true;
        dockSnapSide=null;attachmentParent=null;
    }
    private void FinishDockDrag()
    {
        if(!dockDragMoved)return;
        dockDragMoved=false;
        if(!IsCapriPanel)return;
        foreach(var target in new[]{musicSnapTarget?.Invoke(),dockSnapTarget})
        {
            if(target is not {Visible:true,IsDisposed:false})continue;
            var side=CapriChatPlacement.DetectDockSnap(target.Bounds,Bounds,Screen.FromControl(target).Bounds,
                Math.Max(12,24*target.DeviceDpi/96));
            if(side is not { } edge)continue;
            attachmentParent=target;dockSnapSide=edge;
            attachmentOffset=CapriChatPlacement.AttachmentOffset(target.Bounds,Bounds,edge);
            break;
        }
        FollowDockAttachment();
    }
    internal void FollowDockAttachment()
    {
        if(!IsCapriPanel){dockSnapSide=null;attachmentParent=null;return;}
        if(IsDisposed||Disposing||!Visible||resizing||dockDragMoved||followingDockSnap||
            dockSnapSide is not { } side||
            attachmentParent is not {Visible:true,IsDisposed:false} target)return;
        var pos=CapriChatPlacement.AttachedLocation(target.Bounds,Size,side,attachmentOffset);
        followingDockSnap=true;
        try
        {
            if(Location!=pos)Location=pos;
            anchorBottom=Bottom;
            if(compactInput)compactLocation=Location;
        }
        finally{followingDockSnap=false;}
    }
    private Rectangle resizeStartBounds;
    private Point resizeStartMouse;
    private int resizeEdges;
    private bool applyingSize;
    private bool passiveShow;
    private int elapsedRevealTicks;
    private string voicePhase = "idle";
    private bool showAll;
    private int currentPage;
    // A blank page is a real navigation destination, not an empty chat record.
    private bool blankPage;
    private bool voiceAutoOpened;
    private bool voiceDismissed;
    private bool discardPendingVoice;
    private bool keepBlankOnVoiceResult;
    private string? acceptedVoiceId;

    public ChatPanel(Action settings, Func<string, string, bool> submit, string? root, string characterName,
        Func<ChatChoices.Tool, CalendarRequest?, bool> openChoiceTool, string researchProvider,
        Func<string, string, string, bool> submitResearch, string toolCatalog,
        Func<string, string, Dictionary<string, string>, bool> submitTool,
        Func<string, string, bool, bool> submitToolDecision,
        Action? openGestureControl = null, Action? openPcControl = null,
        Func<string, bool>? submitPlanner = null, Func<string,string?>? avatarCommand = null)
    {
        projectRoot = root;
        this.characterName = characterName;
        preferences = ChatPreferences.Load(root);
        openSettings = settings;
        openLocalGestureControl = openGestureControl;
        this.openPcControl = openPcControl;
        this.submitPlanner = submitPlanner;
        this.avatarCommand=avatarCommand;
        submitChat = submit;
        this.openChoiceTool = openChoiceTool;
        this.researchProvider = researchProvider;
        this.submitResearch = submitResearch;
        this.submitTool = submitTool;
        this.submitToolDecision = submitToolDecision;
        menuTools = AvatarToolMenu.ReadCatalog(toolCatalog);

        Text = $"{characterName} Chat";
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        FormBorderStyle = FormBorderStyle.None;
        AutoScaleMode = AutoScaleMode.Dpi;
        // A frameless, manually resizable window must repaint its full
        // client area when WinForms resizes it. Without ResizeRedraw, old
        // chamfer outlines accumulate as thin horizontal/diagonal trails.
        SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint |
            ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
        ClientSize = new Size(preferences.Width, preferences.Height);
        MinimumSize = new Size(330, 180);
        BackColor = Background;
        ForeColor = Foreground;
        Font = chromeFont;
        Padding = new Padding(10);

        var layout = new TableLayoutPanel
        {
            Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 6,
            BackColor = Background, Margin = Padding.Empty, Padding = Padding.Empty,
        };
        layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 38));
        layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        layout.RowStyles.Add(toolConfirmationRow);
        layout.RowStyles.Add(capriNavigationRow);
        layout.RowStyles.Add(slashRow);
        layout.RowStyles.Add(composerRow);
        Controls.Add(layout);
        mainLayout = layout;

        // One quiet toolbar. No title, status strip, size slider or legacy menu.
        var toolbar = new TableLayoutPanel
        {
            Dock = DockStyle.Fill, ColumnCount = 7, RowCount = 1,
            BackColor = Background, Margin = new Padding(0, 0, 0, 5),
        };
        toolbar.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 34));
        toolbar.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 50));
        toolbar.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 34));
        toolbar.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        toolbar.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 88));
        toolbar.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 34));
        toolbar.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 34));
        toolbar.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        previous = MakeButton("‹", "Chat sebelumnya", (_, _) => MovePage(-1));
        next = MakeButton("›", "Chat berikutnya", (_, _) => MovePage(+1));
        pageIndicator = new Label
        {
            Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleCenter,
            ForeColor = Muted, Text = "0 / 0", Margin = Padding.Empty,
            AccessibleName = "Halaman chat",
        };
        showAllButton = MakeButton("Show All", "Tampilkan semua chat", (_, _) =>
        {
            showAll = !showAll;
            manualAdaptiveHold = false;
            RenderConversation();
            FitWindow();
        }, icon: false);
        var dragSpace = new Panel { Dock = DockStyle.Fill, Margin = Padding.Empty };
        Point dragStart = Point.Empty;
        Point windowStart = Point.Empty;
        dragSpace.MouseDown += (_, e) =>
        {
            if (e.Button != MouseButtons.Left) return;
            dockDragMoved=false;
            dragStart = MousePosition;
            windowStart = Location;
            dragSpace.Capture = true;
        };
        dragSpace.MouseMove += (_, _) =>
        {
            if (!dragSpace.Capture || Control.MouseButtons != MouseButtons.Left) return;
            var now = MousePosition;
            var nextLocation = new Point(windowStart.X + now.X - dragStart.X,
                                 windowStart.Y + now.Y - dragStart.Y);
            MarkDockDrag(nextLocation);Location=nextLocation;
        };
        dragSpace.MouseUp += (_, e) => {if(e.Button==MouseButtons.Left){dragSpace.Capture=false;FinishDockDrag();}};
        dragSpace.MouseCaptureChanged += (_, _) => {if(!dragSpace.Capture)FinishDockDrag();};

        toolbar.Controls.Add(previous, 0, 0);
        toolbar.Controls.Add(pageIndicator, 1, 0);
        toolbar.Controls.Add(next, 2, 0);
        toolbar.Controls.Add(dragSpace, 3, 0);
        toolbar.Controls.Add(showAllButton, 4, 0);
        toolbar.Controls.Add(MakeButton("⚙", "Settings", (_, _) => openSettings()), 5, 0);
        toolbar.Controls.Add(MakeButton("×", "Tutup chat", (_, _) => CloseChat()), 6, 0);
        legacyToolbar = toolbar;

        // Capri-only Night City compact header: no legacy Show All,
        // Settings, old pagination chrome or extra controls.
        capriHeader = new TableLayoutPanel {
            Dock = DockStyle.Fill, ColumnCount = 4, RowCount = 1,
            Padding = new Padding(8, 4, 4, 4), Margin = Padding.Empty
        };
        capriHeader.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        capriHeader.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 68));
        capriHeader.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 72));
        capriHeader.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 30));
        capriHeader.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        capriHeaderTitle = new Label {
            Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft,
            Text = "CAPRI // CHAT", Font = chromeFont,
            Padding = new Padding(8, 0, 0, 0),
            AccessibleName = "Mode panel Capri"
        };
        capriHeader.Controls.Add(capriHeaderTitle, 0, 0);
        capriCommandModeButton = MakeButton("Cmd ✓", "Rekomendasi perintah Capri aktif",
            (_, _) => ToggleCapriCommandSuggestions(), icon: false);
        capriCommandModeButton.Margin = new Padding(2, 1, 2, 1);
        capriHeader.Controls.Add(capriCommandModeButton, 1, 0);
        capriAllModeButton = MakeButton("Semua",
            "Tampilkan semua jawaban Capri",
            (_, _) => ToggleCapriAllAnswers(), icon: false);
        capriAllModeButton.Margin = new Padding(2, 1, 2, 1);
        capriAllModeButton.Visible = false;
        capriHeader.Controls.Add(capriAllModeButton, 2, 0);
        capriHeader.Controls.Add(MakeButton("×", "Tutup panel Capri",
            (_, _) => CloseChat()), 3, 0);
        Point chromeDragStart = Point.Empty, chromeWindowStart = Point.Empty;
        capriHeaderTitle.MouseDown += (_, e) => {
            if (e.Button != MouseButtons.Left) return;
            dockDragMoved=false;
            chromeDragStart = MousePosition;
            chromeWindowStart = Location;
            capriHeaderTitle.Capture = true;
        };
        capriHeaderTitle.MouseMove += (_, _) => {
            if (!capriHeaderTitle.Capture ||
                Control.MouseButtons != MouseButtons.Left) return;
            var now = MousePosition;
            var nextLocation=new Point(chromeWindowStart.X + now.X - chromeDragStart.X,
                chromeWindowStart.Y + now.Y - chromeDragStart.Y);
            MarkDockDrag(nextLocation);Location=nextLocation;
        };
        capriHeaderTitle.MouseUp += (_, e) => {if(e.Button==MouseButtons.Left){capriHeaderTitle.Capture=false;FinishDockDrag();}};
        capriHeaderTitle.MouseCaptureChanged += (_, _) => {if(!capriHeaderTitle.Capture)FinishDockDrag();};
        var headerHost = new Panel { Dock = DockStyle.Fill,
            BackColor = Background, Margin = Padding.Empty };
        headerHost.Controls.Add(toolbar);
        headerHost.Controls.Add(capriHeader);
        layout.Controls.Add(headerHost, 0, 0);

        var body = new RoundedPanel(Surface)
        {
            Dock = DockStyle.Fill, Padding = new Padding(14, 14, 10, 10),
            Margin = new Padding(0, 0, 0, 8),
        };
        answerBody = body;
        conversation = new DarkChatText
        {
            Dock = DockStyle.Fill, BorderStyle = BorderStyle.None,
            ReadOnly = true, BackColor = Surface, ForeColor = Foreground,
            Font = messageFont, WordWrap = true, ScrollBars = RichTextBoxScrollBars.None,
            DetectUrls = false, Margin = Padding.Empty,
            TabStop = false, ShortcutsEnabled = true,
            AccessibleName = $"Percakapan {characterName}",
        };
        scrollTrack = new ChatScrollTrack(conversation) { Dock = DockStyle.Right, Width = 10 };
        body.Controls.Add(conversation);
        body.Controls.Add(scrollTrack);
        layout.Controls.Add(body, 0, 1);

        toolConfirmation = new TableLayoutPanel {
            Dock = DockStyle.Fill, BackColor = Surface, ColumnCount = 3, RowCount = 2,
            Margin = new Padding(0, 0, 0, 6), Padding = new Padding(8),
            Visible = false,
        };
        toolConfirmation.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        toolConfirmation.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 94));
        toolConfirmation.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 94));
        toolConfirmation.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        toolConfirmation.RowStyles.Add(new RowStyle(SizeType.Absolute, 32));
        toolPreviewText = new TextBox {
            ReadOnly = true, Multiline = true, ScrollBars = ScrollBars.Vertical,
            Dock = DockStyle.Fill, Margin = new Padding(0, 0, 0, 4), BorderStyle = BorderStyle.None,
            BackColor = ComposerSurface, ForeColor = Foreground, AccessibleName = "Pratinjau tool",
        };
        toolConfirmation.Controls.Add(toolPreviewText, 0, 0);
        toolConfirmation.SetColumnSpan(toolPreviewText, 3);
        var allowTool = MakeButton("Jalankan", "Setujui tool yang ditampilkan",
            (_, _) => ReplyToToolPreview(true), icon: false);
        var denyTool = MakeButton("Batal", "Batalkan tool",
            (_, _) => ReplyToToolPreview(false), icon: false);
        allowTool.BackColor = Color.FromArgb(53, 66, 98);
        allowTool.UseVisualStyleBackColor = false;
        denyTool.UseVisualStyleBackColor = false;
        toolConfirmation.Controls.Add(denyTool, 1, 1);
        toolConfirmation.Controls.Add(allowTool, 2, 1);
        layout.Controls.Add(toolConfirmation, 0, 2);

        slashList = new SuggestionListBox {
            Dock = DockStyle.Fill, Visible = false, TabStop = false,
            IntegralHeight = false, DrawMode = DrawMode.OwnerDrawFixed,
            ItemHeight = (int)Math.Round(44 * DeviceDpi / 96d),
            BorderStyle = BorderStyle.FixedSingle,
            BackColor = Color.FromArgb(32, 36, 46),
            ForeColor = Foreground, Margin = new Padding(0, 4, 0, 1),
            AccessibleName = "Pencarian tool lokal Capri",
        };
        slashList.DrawItem += (_, e) => {
            if (e.Index < 0 || e.Index >= slashList.Items.Count) return;
            if (slashList.Items[e.Index] is not CapriSlashCatalog.Entry entry) return;
            using var fill = new SolidBrush(e.Index == slashList.SelectedIndex
                ? Color.FromArgb(62, 75, 106) : Color.FromArgb(32, 36, 46));
            e.Graphics.FillRectangle(fill, e.Bounds);
            using var bold = new Font(Font, FontStyle.Bold);
            var headingColor = entry.Kind == "hint" ? Muted : Foreground;
            TextRenderer.DrawText(e.Graphics, entry.Label, bold,
                new Rectangle(e.Bounds.X + 12, e.Bounds.Y + 2,
                    e.Bounds.Width - 24, e.Bounds.Height / 2),
                headingColor, TextFormatFlags.Left | TextFormatFlags.VerticalCenter |
                TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix);
            TextRenderer.DrawText(e.Graphics, entry.Description, Font,
                new Rectangle(e.Bounds.X + 12, e.Bounds.Y + e.Bounds.Height / 2,
                    e.Bounds.Width - 24, e.Bounds.Height / 2 - 2),
                Muted, TextFormatFlags.Left | TextFormatFlags.VerticalCenter |
                TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix);
        };
        slashList.SelectedIndexChanged+=(_,_)=>UpdateCommandPreview();
        ((SuggestionListBox)slashList).DraftPressed=entry=>ApplyCommandSuggestion(entry);
        slashList.MouseClick += (_, e) => {
            if(e.Button!=MouseButtons.Left)return;
            int index = slashList.IndexFromPoint(e.Location);
            if (index < 0 || index>=slashList.Items.Count || !slashList.GetItemRectangle(index).Contains(e.Location)) return;
            // Natural drafts are already handled on the native row press.
            if(slashList.Items[index] is CapriSlashCatalog.Entry entry && entry.Kind=="command")return;
            slashList.SelectedIndex = index;
            SelectSlashChoice();
        };
        // Independent owned popup: the main editor never reflows for suggestions.
        suggestionPopup=new SuggestionPopupForm {
            FormBorderStyle=FormBorderStyle.None,ShowInTaskbar=false,
            StartPosition=FormStartPosition.Manual,AutoScaleMode=AutoScaleMode.None,
            BackColor=Color.FromArgb(32,36,46)
        };
        slashList.Margin=Padding.Empty;
        suggestionPopup.Controls.Add(slashList);

        var composer = new RoundedPanel(ComposerSurface)
        {
            Dock = DockStyle.Fill, Padding = new Padding(12, 10, 12, 8),
            Margin = new Padding(0, 2, 0, 0),
            Cursor = Cursors.IBeam,
        };
        composerPanel = composer;
        input = new CapriCommandPreviewTextBox
        {
            Dock = DockStyle.Fill, BorderStyle = BorderStyle.None,
            MaxLength = 500, PlaceholderText = $"Tanya {characterName}… (Enter)",
            BackColor = ComposerSurface, ForeColor = Foreground,
            Font = messageFont, Margin = Padding.Empty,
            AccessibleName = $"Pertanyaan untuk {characterName}, tekan Enter untuk mengirim",
        };
        input.KeyDown += (_, args) =>
        {
            if (HandleSlashKey(args)) return;
            if (args.KeyCode == Keys.Escape && pathTool != null)
            {
                args.SuppressKeyPress = true;
                ExitPathInput();
                return;
            }
            if (args.KeyCode != Keys.Enter) return;
            args.SuppressKeyPress = true;
            SendCurrent();
        };
        composer.Click += (_, _) => input.Focus();
        var composerLayout = new TableLayoutPanel {
            Dock = DockStyle.Fill, ColumnCount = 5, RowCount = 1,
            Margin = Padding.Empty, Padding = Padding.Empty,
        };
        compactComposerLayout=composerLayout;
        composerLayout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        composerLayout.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        composerLayout.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 46));
        composerLayout.Controls.Add(input, 0, 0);
        choiceButton = MakeButton("Pilihan ▾", "Pilih saran dari balasan terakhir",
            (_, _) => OpenChoices(), icon: false);
        choiceButton.AutoSize = true;
        choiceButton.MinimumSize = new Size(76, 0);
        choiceButton.Margin = new Padding(8, 0, 0, 0);
        choiceButton.Visible = false;
        composerLayout.Controls.Add(choiceButton, 1, 0);
        toolButton = new AvatarToolMenu.SlashButton {
            Dock = DockStyle.Fill, FlatStyle = FlatStyle.Flat, UseVisualStyleBackColor = false,
            Margin = new Padding(6, 0, 0, 0), BackColor = Color.FromArgb(53, 66, 98),
            AccessibleName = "Buka menu tool (/)", Cursor = Cursors.Hand,
        };
        toolButton.FlatAppearance.BorderSize = 0;
        toolButton.Click += (_, _) => {
            if (pathTool != null) ExitPathInput();
            else OpenToolMenu();
        };
        hints.SetToolTip(toolButton, "Buka menu tool");
        composerLayout.Controls.Add(toolButton, 2, 0);
        composerLayout.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 30));
        compactButton=MakeButton("−","Perkecil chat: sisakan input",(_,_)=>SetCompactInput(!compactInput));
        compactButton.Visible=IsCapriPanel;
        composerLayout.Controls.Add(compactButton,3,0);
        composerLayout.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute,0));
        compactDragHandle=new Label {
            Text="⋮⋮",Dock=DockStyle.Fill,TextAlign=ContentAlignment.MiddleCenter,
            ForeColor=Foreground,Cursor=Cursors.SizeAll,Margin=Padding.Empty,
            AccessibleName="Geser Compact Chat",Visible=false
        };
        hints.SetToolTip(compactDragHandle,"Tahan dan geser chat");
        Point compactDragStart=Point.Empty,compactWindowStart=Point.Empty;
        compactDragHandle.MouseDown+=(_,args)=>{
            if(args.Button!=MouseButtons.Left || !compactInput)return;
            dockDragMoved=false;
            compactDragStart=MousePosition;compactWindowStart=Location;
            compactDragHandle.Capture=true;TouchInteraction();
        };
        compactDragHandle.MouseMove+=(_,_)=>{
            if(!compactDragHandle.Capture || Control.MouseButtons!=MouseButtons.Left)return;
            var mouse=MousePosition;
            var work=Screen.FromPoint(mouse).WorkingArea;
            var nextLocation=new Point(
                Math.Clamp(compactWindowStart.X+mouse.X-compactDragStart.X,work.Left,Math.Max(work.Left,work.Right-Width)),
                Math.Clamp(compactWindowStart.Y+mouse.Y-compactDragStart.Y,work.Top,Math.Max(work.Top,work.Bottom-Height)));
            MarkDockDrag(nextLocation);Location=nextLocation;
            TouchInteraction();
        };
        compactDragHandle.MouseUp+=(_,e)=>{if(e.Button==MouseButtons.Left){compactDragHandle.Capture=false;FinishDockDrag();anchorBottom=Bottom;compactLocation=Location;}};
        compactDragHandle.MouseCaptureChanged+=(_,_)=>{
            if(!compactDragHandle.Capture){FinishDockDrag();if(compactInput&&Visible)compactLocation=Location;}
        };
        composerLayout.Controls.Add(compactDragHandle,4,0);
        composer.Controls.Add(composerLayout);

        // Answer-history mode gets ONLY a single answer plus < / >.
        // Navigation is separate from the input row, which is collapsed.
        capriNavigation = new TableLayoutPanel {
            Dock = DockStyle.Fill, ColumnCount = 3, RowCount = 1,
            Margin = new Padding(0, 4, 0, 0),
            Padding = new Padding(4, 2, 4, 2)
        };
        capriNavigation.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 40));
        capriNavigation.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        capriNavigation.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 40));
        capriNavigation.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        capriPrevious = MakeButton("<", "Jawaban sebelumnya",
            (_, _) => MovePage(-1));
        capriNext = MakeButton(">", "Jawaban berikutnya",
            (_, _) => MovePage(+1));
        capriPageIndicator = new Label {
            Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleCenter,
            Text = "0 / 0", Font = chromeFont,
            AccessibleName = "Posisi jawaban"
        };
        capriNavigation.Controls.Add(capriPrevious, 0, 0);
        capriNavigation.Controls.Add(capriPageIndicator, 1, 0);
        capriNavigation.Controls.Add(capriNext, 2, 0);
        layout.Controls.Add(capriNavigation, 0, 3);
        layout.Controls.Add(composer, 0, 5);
        ApplyCapriPanelMode();

        // Auto-hide is passive and never discards an unsent draft,
        // pending tool permission, recording, or in-flight response.
        inactivityTimer.Tick += (_, _) => {
            if (!Visible || characterName != "Capri" ||
                preferences.ChatHideSeconds <= 0) return;
            if (Bounds.Contains(Control.MousePosition)) { TouchInteraction(); return; }
            if (awaitingId != null || toolPreviewToken != null ||
                voicePhase != "idle" || pathTool != null ||
                input.TextLength != 0 || resizing) return;
            if (Environment.TickCount64 - lastInteractionAt >=
                preferences.ChatHideSeconds * 1000L) CloseChat();
        };
        inactivityTimer.Start();
        MouseMove += (_, _) => TouchInteraction();
        KeyDown += (_, _) => TouchInteraction();
        input.TextChanged += (_, _) => {
            TouchInteraction();
            RefreshSlashSuggestions();
        };
        input.KeyDown += (_, _) => TouchInteraction();
        input.Enter+=(_,_)=>RefreshSlashSuggestions();
        LocationChanged+=(_,_)=>{if(suggestionPopup.Visible)PositionSuggestionPopup();};
        SizeChanged+=(_,_)=>{if(suggestionPopup.Visible)PositionSuggestionPopup();};
        VisibleChanged+=(_,_)=>{
            if(!Visible)
            {
                if(compactInput){compactWidth=Width;compactLocation=Location;}
                compactDragHandle.Capture=false;
                if(resizing)FinishManualResize();
                CloseSlashSuggestions();
            }
            else if(IsCapriPanel)ApplyCapriPanelMode();
        };
        Deactivate+=(_,_)=>{
            if(!suggestionPopup.Visible)return;
            // Defer the outside-focus decision until native activation settles.
            // Popup interaction must not hide the row before it is consumed.
            BeginInvoke(new Action(()=>{
                if(IsDisposed || !suggestionPopup.Visible)return;
                if(!ContainsFocus && !suggestionPopup.ContainsFocus &&
                    !(suggestionPopup.Bounds.Contains(MousePosition) && Control.MouseButtons==MouseButtons.Left))
                    CloseSlashSuggestions();
            }));
        };
        // RichEdit and the custom scrollbar are child windows: interaction
        // inside them does not necessarily raise the Form's MouseMove.
        // Reading / scrolling should count as user activity for auto-hide.
        conversation.MouseMove += (_, _) => TouchInteraction();
        conversation.MouseWheel += (_, _) => TouchInteraction();
        conversation.MouseDown += (_, _) => TouchInteraction();
        conversation.KeyDown += (_, _) => TouchInteraction();
        scrollTrack.MouseDown += (_, _) => TouchInteraction();
        scrollTrack.MouseWheel += (_, _) => TouchInteraction();
        scrollTrack.MouseMove += (_, _) => TouchInteraction();
        Activated += (_, _) => TouchInteraction();
        responseWatchdog.Tick += (_, _) =>
        {
            responseWatchdog.Stop();
            if (awaitingId == null) return;
            var id = awaitingId;
            if (toolPreviewToken != null)
            {
                ReplyToToolPreview(false);
                ShowAnswer(id, "Pratinjau tool kedaluwarsa. Pilih tool lagi untuk mencoba ulang.", true);
                return;
            }
            ShowAnswer(id, "Tidak ada jawaban dari backend. Periksa koneksi "
                + "avatar lalu restart mode --voice --avatar.", true);
        };
        revealTimer.Tick += (_, _) => AdvanceReveal();
        // The outer padding is a real drag target, even on a borderless form.
        MouseMove += (_, e) => HandleResizeMove(e);
        MouseDown += (_, e) => HandleResizeStart(e);
        MouseUp += (_, _) => FinishManualResize();
        MouseCaptureChanged += (_, _) => { if (resizing && !Capture) FinishManualResize(); };
        dragSpace.MouseUp += (_, _) => { anchorBottom = Bottom; };
        Resize += (_, _) => scrollTrack.RefreshTrack();
        RenderConversation();

        FormClosing += (_, args) =>
        {
            if (args.CloseReason == CloseReason.UserClosing)
            {
                args.Cancel = true;
                CloseChat();
            }
        };
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing)
        {
            inactivityTimer.Stop();
            inactivityTimer.Dispose();
            responseWatchdog.Dispose();
            revealTimer.Dispose();
            choiceMenu?.Dispose();
            toolMenu?.Dispose();
            suggestionPopup.Dispose();
            hints.Dispose();
        }
        base.Dispose(disposing);
        if (disposing)
        {
            messageFont.Dispose();
            questionFont.Dispose();
            iconFont.Dispose();
            chromeFont.Dispose();
            capriAnswerFont.Dispose();
        }
    }

    private sealed class RoundedPanel : Panel
    {
        private DockVisualStyle? nightCity;
        private Rectangle previouslyDrawnBounds = Rectangle.Empty;
        public RoundedPanel(Color fill) {
            BackColor = fill;
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint |
                ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
        }

        internal void SetTheme(DockVisualStyle? style, Color background)
        {
            nightCity = style;
            BackColor = background;
            UpdatePanelRegion();
            Invalidate(true);
        }

        private GraphicsPath Shape(Rectangle area)
        {
            var path = new GraphicsPath();
            if (nightCity is null)
            {
                int d = Math.Min(Math.Min(area.Width, area.Height),
                    Math.Max(2, DeviceDpi * 18 / 96));
                path.AddArc(area.Left, area.Top, d, d, 180, 90);
                path.AddArc(area.Right - d, area.Top, d, d, 270, 90);
                path.AddArc(area.Right - d, area.Bottom - d, d, d, 0, 90);
                path.AddArc(area.Left, area.Bottom - d, d, d, 90, 90);
                path.CloseFigure();
            }
            else
            {
                var corners = CapriNightCityFrameGeometry.ChamferPoints(area, 8);
                if (corners.Length != 0) path.AddPolygon(corners);
            }
            return path;
        }

        private void UpdatePanelRegion()
        {
            // Windows retains already-painted pixels between intermediate
            // resize frames. Using a changing Win32 child-region for a
            // custom chamfer panel can leave each old bottom corner visible
            // as repeated stripes. Night City uses a fully painted rectangle
            // with an opaque chamfer background instead of a child region.
            var old = Region;
            if (!CapriNightCityFrameGeometry.RequiresNativeChildRegion(
                    nightCity is not null) || Width < 4 || Height < 4)
                Region = null;
            else
            {
                using var path = Shape(new Rectangle(0, 0, Width, Height));
                Region = new Region(path);
            }
            old?.Dispose();
        }

        private void InvalidateChangedBounds()
        {
            var current = Bounds;
            if (nightCity is not null && Parent is { } parent)
            {
                // Invalidate the UNION: shrinking/resizing must erase the
                // *old* border too, not only draw the newest bottom edge.
                var dirty = previouslyDrawnBounds.IsEmpty
                    ? current : Rectangle.Union(previouslyDrawnBounds, current);
                parent.Invalidate(dirty, true);
            }
            previouslyDrawnBounds = current;
        }

        protected override void OnSizeChanged(EventArgs e)
        {
            base.OnSizeChanged(e);
            UpdatePanelRegion();
            Invalidate(true);
            InvalidateChangedBounds();
        }

        protected override void OnLocationChanged(EventArgs e)
        {
            base.OnLocationChanged(e);
            InvalidateChangedBounds();
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            if (nightCity is not { } palette || Width < 5 || Height < 5) return;
            // Clear every pixel on EACH paint, even in regions formerly
            // occupied by an earlier border when the panel was shorter.
            // The transparent-looking chamfer corners match the parent.
            e.Graphics.Clear(palette.ShellBase);
            e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
            using var path = Shape(new Rectangle(0, 0, Width, Height));
            using var fill = new SolidBrush(BackColor);
            using var border = new Pen(palette.Border, 1f);
            using var rail = new Pen(palette.RailPrimary, 1.5f);
            e.Graphics.FillPath(fill, path);
            e.Graphics.DrawPath(border, path);
            e.Graphics.DrawLine(rail, 12, 3, Math.Max(12, Width - 13), 3);
        }
    }

    private static GraphicsPath CapriWindowShape(Rectangle area)
    {
        var path = new GraphicsPath();
        var corners = CapriNightCityFrameGeometry.ChamferPoints(area, 9);
        if (corners.Length != 0) path.AddPolygon(corners);
        return path;
    }

    private void RefreshCapriWindowRegion()
    {
        var old = Region;
        if (!IsCapriPanel || Width < 20 || Height < 20) Region = null;
        else
        {
            using var path = CapriWindowShape(
                new Rectangle(0, 0, Width, Height));
            Region = new Region(path);
        }
        old?.Dispose();
        Invalidate(true);
    }

    protected override void OnSizeChanged(EventArgs e)
    {
        base.OnSizeChanged(e);
        RefreshCapriWindowRegion();
    }

    protected override void OnResizeEnd(EventArgs e)
    {
        base.OnResizeEnd(e);
        // Complete an interactive drag with one full repaint, including the
        // answer body and its own border after the final bounds settle.
        Invalidate(true);
        Update();
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        if (!IsCapriPanel || Width < 20 || Height < 20) return;
        var palette = DockVisualStyle.ForTheme(capriDockTheme);
        e.Graphics.Clear(palette.ShellBase);
        e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
        using var path = CapriWindowShape(
            new Rectangle(0, 0, Width - 1, Height - 1));
        using var border = new Pen(palette.Border, 1f);
        using var rail = new Pen(palette.RailPrimary, 1.6f);
        e.Graphics.DrawPath(border, path);
        e.Graphics.DrawLine(rail, 17, 4, Math.Max(17, Width - 18), 4);
    }

    internal void ApplyCapriNightCityTheme(string dockTheme)
    {
        capriDockTheme = dockTheme == "cyberchip" ? "cyberchip" : "capricorn";
        var palette = IsCapriPanel
            ? DockVisualStyle.ForTheme(capriDockTheme) : null;
        Color backdrop = palette?.ShellBase ?? Background;
        Color surface = palette?.ShellShade ?? Surface;
        Color composer = palette?.NamePlate ?? ComposerSurface;
        Color foreground = palette?.Text ?? Foreground;
        Color accent = palette?.RailPrimary ?? Accent;
        BackColor = backdrop;
        ForeColor = foreground;
        mainLayout.BackColor = backdrop;
        legacyToolbar.BackColor = backdrop;
        capriHeader.BackColor = backdrop;
        capriNavigation.BackColor = backdrop;
        capriHeaderTitle.BackColor = backdrop;
        capriHeaderTitle.ForeColor = accent;
        capriPageIndicator.ForeColor = foreground;
        answerBody.SetTheme(palette, surface);
        composerPanel.SetTheme(palette, composer);
        conversation.BackColor = surface;
        conversation.ForeColor = foreground;
        conversation.Font = IsCapriPanel ? capriAnswerFont : messageFont;
        scrollTrack.ApplyNightCityTheme(palette);
        input.BackColor = composer;
        input.ForeColor = foreground;
        toolConfirmation.BackColor = surface;
        toolPreviewText.BackColor = composer;
        toolPreviewText.ForeColor = foreground;
        // Refresh only presentation controls; tool confirmation and form
        // state stay owned by the existing trusted ChatPanel.
        void PaintButtons(Control root)
        {
            foreach (Control child in root.Controls)
            {
                if (child is Button button)
                {
                    button.BackColor = palette?.ButtonFill ?? Background;
                    button.ForeColor = foreground;
                    button.FlatAppearance.BorderSize = palette is null ? 0 : 1;
                    button.FlatAppearance.BorderColor = palette?.ButtonBorder ?? Background;
                    button.FlatAppearance.MouseOverBackColor =
                        palette?.ButtonHover ?? ComposerSurface;
                }
                PaintButtons(child);
            }
        }
        PaintButtons(mainLayout);
        RefreshCapriWindowRegion();
        RenderConversation();
    }

    private Button MakeButton(string text, string hint, EventHandler handler, bool icon = true)
    {
        var result = new Button
        {
            Text = text, Dock = DockStyle.Fill, FlatStyle = FlatStyle.Flat,
            BackColor = Background, ForeColor = Foreground,
            Font = icon ? iconFont : chromeFont, TabStop = true,
            Cursor = Cursors.Hand, Margin = new Padding(1), Padding = Padding.Empty,
            AccessibleName = hint,
        };
        result.FlatAppearance.BorderSize = 0;
        result.FlatAppearance.MouseOverBackColor = ComposerSurface;
        result.FlatAppearance.MouseDownBackColor = Surface;
        result.Click += handler;
        hints.SetToolTip(result, hint);
        return result;
    }

    private int[] CapriConversationPages() =>
        CapriAnswerHistoryPolicy.AnswerIndexes(
            turns.Select(turn => CapriConversationTurnPolicy.HasVisibleContent(
                turn.Question, turn.Final ? turn.Answer : turn.Partial))
                .ToArray());

    private void ApplyCapriPanelMode()
    {
        bool capri = IsCapriPanel;
        var view = CapriChatPanelModePolicy.For(capri, capriHistoryView);
        legacyToolbar.Visible = view.LegacyToolbar;
        capriHeader.Visible = view.NightHeader;
        if (view.NightHeader) capriHeader.BringToFront();
        capriHeaderTitle.Text = view.AnswerNavigation
            ? "CAPRI  //  ALL CHAT" : "CAPRI  //  CHAT";
        bool singleAnswer = CapriChatPanelModePolicy.ShowAnswerNavigation(
            capri, capriHistoryView, capriShowAllAnswers);
        capriNavigation.Visible = singleAnswer;
        capriNavigationRow.Height = singleAnswer ? 36 : 0;
        capriCommandModeButton.Visible = capri && view.Input;
        capriCommandModeButton.Text = capriCommandSuggestionsEnabled ? "Cmd ✓" : "Cmd ×";
        capriCommandModeButton.AccessibleName = capriCommandSuggestionsEnabled
            ? "Matikan rekomendasi perintah Capri" : "Aktifkan rekomendasi perintah Capri";
        hints.SetToolTip(capriCommandModeButton, capriCommandModeButton.AccessibleName);
        capriAllModeButton.Visible = view.AnswerNavigation;
        capriAllModeButton.Text =
            CapriChatPanelModePolicy.HistoryToggleLabel(capriShowAllAnswers);
        capriAllModeButton.AccessibleName = capriShowAllAnswers
            ? "Tampilkan satu jawaban dan navigasi"
            : "Tampilkan semua jawaban sekaligus";
        hints.SetToolTip(capriAllModeButton, capriAllModeButton.AccessibleName);
        RefreshGroqChrome();
        composerPanel.Visible = view.Input;
        composerRow.Height = view.Input ? 46 : 0;
        bool answersOnly = view.AnswerNavigation;
        if (answersOnly)
        {
            choiceMenu?.Close();
            toolMenu?.Close();
        }
        if(!capri || answersOnly)
        {
            if(compactInput)SetCompactInput(false);
        }
        capriHeader.Visible=view.NightHeader && !compactInput;
        mainLayout.RowStyles[0].Height=compactInput?0:38;
        answerBody.Visible=!compactInput;
        compactButton.Visible=capri && view.Input;
        // Control.Visible is effective visibility (false when the parent
        // is hidden). Derive both properties from logical panel state.
        int gripWidth=CapriChatPanelModePolicy.CompactGripWidth(capri,view.Input,compactInput);
        compactDragHandle.Visible=gripWidth>0;
        compactComposerLayout.ColumnStyles[4].Width=gripWidth;
        if(!view.Input)CloseSlashSuggestions();
        mainLayout.PerformLayout();
    }

    private void SetCompactInput(bool enabled)
    {
        if(enabled && (!IsCapriPanel || capriHistoryView || toolPreviewToken!=null || pathTool!=null ||
            voicePhase=="recording" || voicePhase=="confirming"))return;
        if(enabled==compactInput)return;
        if(enabled)
        {
            compactPreviousMinimum=MinimumSize;
            compactPreviousHeight=Height;
            compactInput=true;
            MinimumSize=new Size(330,Padding.Vertical+46);
            Width=compactWidth??Width;
            choiceMenu?.Close();toolMenu?.Close();
        }
        else
        {
            compactWidth=Width;
            compactLocation=Location;
            compactInput=false;
            MinimumSize=compactPreviousMinimum;
            Height=Math.Max(MinimumSize.Height,compactPreviousHeight);
        }
        compactButton.Text=enabled?"＋":"−";
        hints.SetToolTip(compactButton,enabled?"Perbesar chat":"Perkecil chat: sisakan input");
        ApplyCapriPanelMode();
        FitWindow();
        if(input.Enabled && !capriHistoryView)input.Focus();
    }

    internal void ApplyGroqStatus(bool active)
    {
        groqActive = active;
        lastChatBackend = active ? "groq" : "local";
        RefreshGroqChrome();
    }

    internal void ApplyGroqReplyBackend(string requestId, string provider)
    {
        if (!IsCapriPanel ||
            (awaitingId != requestId && (acceptedVoiceId != requestId||discardPendingVoice)) ||
            provider is not ("groq" or "qwen" or "local")) return;
        lastChatBackend = provider;
        RefreshGroqChrome();
    }

    private void RefreshGroqChrome()
    {
        if (IsCapriPanel && !capriHistoryView)
            capriHeaderTitle.Text = groqActive
                ? lastChatBackend == "qwen" ? "CAPRI // GROQ · QWEN FALLBACK" :
                    lastChatBackend == "local" ? "CAPRI // GROQ · LOCAL" : "CAPRI // GROQ"
                : "CAPRI // CHAT";
    }

    private void SelectCapriView(bool answersOnly)
    {
        if (!IsCapriPanel) return;
        // Any pending tool approval remains visible in the trusted Chat
        // editor; read-only history is not a permission/confirmation surface.
        capriHistoryView = answersOnly && toolPreviewToken == null;
        capriShowAllAnswers = false;
        showAll = false;
        if (capriHistoryView)
            capriHistoryTurnIndex = CapriAnswerHistoryPolicy.SelectLatest(
                CapriConversationPages());
        manualAdaptiveHold = false;
        ApplyCapriPanelMode();
        TouchInteraction();
        RenderConversation();
        FitWindow();
    }

    private void ToggleCapriAllAnswers()
    {
        if (!IsCapriPanel || !capriHistoryView) return;
        capriShowAllAnswers = !capriShowAllAnswers;
        // Preserve the selected answer when returning from the combined
        // list, and reset reading position when the layout changes.
        TouchInteraction();
        ApplyCapriPanelMode();
        RenderConversation();
        FitWindow();
    }

    private void MovePage(int direction)
    {
        if (IsCapriPanel)
        {
            if (!capriHistoryView) return;
            var pages = CapriConversationPages();
            capriHistoryTurnIndex = CapriAnswerHistoryPolicy.Move(
                pages, capriHistoryTurnIndex, direction);
            TouchInteraction();
            RenderConversation();
            FitWindow();
            return;
        }
        if (showAll || turns.Count == 0 || VoiceDraftVisible) return;
        int lastPage = blankPage ? turns.Count : turns.Count - 1;
        currentPage = Math.Clamp(currentPage + direction, 0, lastPage);
        manualAdaptiveHold = false;
        RenderConversation();
        FitWindow();
    }

    private bool VoiceDraftVisible => voicePhase == "recording" ||
        (voicePhase == "confirming" && !string.IsNullOrWhiteSpace(preview));

    private void TouchInteraction() => lastInteractionAt = Environment.TickCount64;

    private void CloseChat()
    {
        choiceMenu?.Close();
        toolMenu?.Close();
        CloseSlashSuggestions();
        if (toolPreviewToken != null) ReplyToToolPreview(false);
        if (pathTool != null) ExitPathInput();
        Hide();
        if (IsCapriPanel && capriHistoryView)
        {
            // The read-only viewer must never clear an editor draft or the
            // underlying chat history even with ReopenMode=clear configured.
            capriHistoryView = false;
            capriShowAllAnswers = false;
            ApplyCapriPanelMode();
            return;
        }
        voiceDismissed = true; // No surprise auto-reopen during this F9 turn.
        if (preferences.ReopenMode == "keep") return;
        input.Clear();
        preview = "";
        manualAdaptiveHold = false;
        showAll = false;
        blankPage = true;
        keepBlankOnVoiceResult = true;
        if (preferences.ReopenMode == "clear")
        {
            // Clear only GUI history. An outstanding typed reply still owns
            // its transport slot; ShowAnswer releases it even if its page is gone.
            turns.Clear();
            previousCalendarRequest = null;
            discardPendingVoice = true;
        }
        currentPage = turns.Count;
        RenderConversation();
    }

    private void RenderConversation(bool preserveView = false)
    {
        var oldPosition = preserveView ? conversation.ScrollOffset : 0;
        var oldLimit = preserveView ? conversation.ScrollLimit : 0;
        // Follow live answers only if the combined-history reader is at its
        // tail. If the text previously fit without scrolling, start following
        // when the first overflowing answer arrives (oldLimit == 0).
        bool combinedHistory = showAll ||
            (IsCapriPanel && capriHistoryView && capriShowAllAnswers);
        bool followEnd = CapriHistoryViewportPolicy.ShouldFollowEnd(
            preserveView, combinedHistory, oldPosition, oldLimit);
        conversation.BeginUpdate();
        try
        {
        conversation.Clear();
        var count = turns.Count;
        if (IsCapriPanel && capriHistoryView)
        {
            var pages = CapriConversationPages();
            if (pages.Length == 0)
                AddLine("Belum ada percakapan untuk ditampilkan.", Muted);
            else if (capriShowAllAnswers)
            {
                // Read-only combined Q/A pairs from the EXISTING turns.
                // No input, submit button, tool approval or duplicate store.
                var palette = DockVisualStyle.ForTheme(capriDockTheme);
                for (int i = 0; i < pages.Length; i++)
                {
                    AddCapriConversationTurn(turns[pages[i]], palette);
                    if (i < pages.Length - 1) AddLine("", Muted);
                }
            }
            else
            {
                capriHistoryTurnIndex = CapriAnswerHistoryPolicy.ResolveSelection(
                    pages, capriHistoryTurnIndex);
                AddCapriConversationTurn(turns[capriHistoryTurnIndex],
                    DockVisualStyle.ForTheme(capriDockTheme));
            }
        }
        else if (voicePhase == "recording")
        {
            AddLine("Sedang merekam…", Accent);
            AddLine("F9 selesai · ESC batal", Muted);
        }
        else if (voicePhase == "confirming" && !string.IsNullOrWhiteSpace(preview))
        {
            AddLine(preview, Accent, question: true);
            AddLine("F7 koreksi · F8 konfirmasi · F9 ulang · ESC batal", Muted);
        }
        else if (showAll && count > 0)
        {
            for (var i = 0; i < count; i++)
            {
                AddTurn(turns[i]);
                if (i != count - 1) AddLine("", Muted);
            }
        }
        else if (IsCapriPanel)
        {
            // Chat is the minimal active answer + input, not the old
            // question/answer page browser (only All Chat navigates).
            // Honor the existing "blank page on reopen" preference.
            var turn = blankPage && currentPage == count
                ? null : turns.LastOrDefault();
            if (turn == null)
                AddLine("Mulai percakapan dengan Capri.", Muted);
            else
            {
                AddCapriConversationTurn(turn, DockVisualStyle.ForTheme(capriDockTheme));
            }
        }
        else if (count == 0 || (blankPage && currentPage == count))
        {
            if (voicePhase == "processing" && acceptedVoiceId == null && !voiceDismissed)
                AddLine("Memproses suara…", Muted);
            else if (!blankPage)
                AddLine($"Mulai percakapan dengan {characterName}.", Muted);
        }
        else
        {
            currentPage = Math.Clamp(currentPage, 0, count - 1);
            AddTurn(turns[currentPage]);
        }
        pageIndicator.Text = VoiceDraftVisible ? "Voice"
            : showAll ? $"{count}" : count == 0 ? "0 / 0"
            : blankPage && currentPage == count ? "New"
            : $"{currentPage + 1} / {count}";
        previous.Enabled = !VoiceDraftVisible && !showAll && count > 0 && currentPage > 0;
        next.Enabled = !VoiceDraftVisible && !showAll && count > 0 &&
            currentPage < (blankPage ? count : count - 1);
        showAllButton.Enabled = !VoiceDraftVisible && count > 0;
        showAllButton.Text = showAll ? "Single" : "Show All";
        showAllButton.AccessibleName = showAll ? "Tampilkan satu chat" : "Tampilkan semua chat";
        hints.SetToolTip(showAllButton, showAllButton.AccessibleName);
        if (IsCapriPanel)
        {
            var pages = CapriConversationPages();
            int selected = CapriAnswerHistoryPolicy.Page(pages, capriHistoryTurnIndex);
            capriPageIndicator.Text = $"{selected} / {pages.Length}";
            capriPrevious.Enabled = capriHistoryView && selected > 1;
            capriNext.Enabled = capriHistoryView && selected > 0 &&
                selected < pages.Length;
        }
        conversation.SelectionStart = 0;
        conversation.SelectionLength = 0;
        }
        finally
        {
            // RichEdit may recompute wrapped lines after WM_SETREDRAW is
            // re-enabled. Restore the saved viewport only AFTER EndUpdate.
            conversation.EndUpdate();
            conversation.ScrollOffset = CapriHistoryViewportPolicy.RestoredOffset(
                followEnd, oldPosition, conversation.ScrollLimit);
            scrollTrack.RefreshTrack();
        }
        RefreshChoiceButton();
    }

    private void RefreshChoiceButton()
    {
        bool available = CurrentChoiceTurn() != null;
        choiceButton.Visible = available && !(IsCapriPanel && capriHistoryView);
        if (!available) choiceMenu?.Close();
        toolButton.Enabled = CanSwitchCharacter;
        if (!toolButton.Enabled) toolMenu?.Close();
    }

    private ChatTurn? CurrentChoiceTurn()
    {
        if (!CanSwitchCharacter || (IsCapriPanel && capriHistoryView) ||
            pathTool != null || turns.Count == 0 || blankPage ||
            (!showAll && currentPage != turns.Count - 1))
            return null;
        var turn = turns[^1];
        return turn.Finished && !turn.IsError && turn.Choices.Count > 0 ? turn : null;
    }

    private void OpenChoices()
    {
        if (CurrentChoiceTurn() is not { } turn) return;
        choiceMenu?.Dispose();
        var choicePalette = IsCapriPanel
            ? DockVisualStyle.ForTheme(capriDockTheme) : null;
        var menu = new ContextMenuStrip {
            BackColor = choicePalette?.ShellShade ?? Surface,
            ForeColor = choicePalette?.Text ?? Foreground,
            ShowImageMargin = false
        };
        choiceMenu = menu;
        foreach (var choice in turn.Choices)
        {
            var item = new ToolStripMenuItem(choice.Label.Replace("&", "&&")) { ForeColor = Foreground };
            item.Click += (_, _) => {
                if (!ReferenceEquals(CurrentChoiceTurn(), turn)) return;
                if (choice.OpenTool != ChatChoices.Tool.None && openChoiceTool(choice.OpenTool, null)) return;
                SendQuestion(choice.FollowUp, clearDraft: false);
            };
            menu.Items.Add(item);
        }
        menu.Show(choiceButton, new Point(choiceButton.Width, 0), ToolStripDropDownDirection.AboveLeft);
    }

    // Both active Chat and read-only All Chat show the original user prompt
    // and Capri's response as a compact pair. The role labels are visual
    // only: prompts are not editable here and never re-sent by rendering.
    private void AddCapriConversationTurn(ChatTurn turn, DockVisualStyle palette)
    {
        if (CapriConversationTurnPolicy.HasQuestion(turn.Question))
        {
            AddLine(CapriConversationTurnPolicy.UserLabel, palette.RailPrimary,
                question: true);
            AddLine(turn.Question, palette.Text, question: true);
            AddLine("", Muted);
        }
        AddLine(CapriConversationTurnPolicy.AssistantLabel, palette.RailPrimary);
        var answer = VisibleAnswer(turn);
        AddMarkdownAnswer(answer, turn.IsError ? Color.FromArgb(240, 160, 168)
            : answer == "Menyiapkan jawaban…" ? Muted : palette.Text);
    }

    private void AddTurn(ChatTurn turn)
    {
        // Questions on the right, answers on the left. No repeated role labels.
        AddLine(turn.Question, Accent, question: true);
        AddLine("", Muted);
        string displayed = VisibleAnswer(turn);
        AddMarkdownAnswer(displayed, turn.IsError ? Color.FromArgb(240, 160, 168)
            : displayed == "Menyiapkan jawaban…" ? Muted : Foreground);
        AddLine("", Muted);
    }

    private void AddMarkdownAnswer(string value, Color color)
    {
        // Only answers use the presentation renderer. Requests, context,
        // tool confirmation and ChatTurn source text stay unchanged.
        ChatMarkdownRenderer.Append(conversation, value, color,
            IsCapriPanel ? capriAnswerFont : messageFont);
    }

    private void AddLine(string value, Color color, bool question = false)
    {
        conversation.SelectionStart = conversation.TextLength;
        conversation.SelectionLength = 0;
        conversation.SelectionAlignment = question ? HorizontalAlignment.Right : HorizontalAlignment.Left;
        conversation.SelectionIndent = question ? 22 : 0;
        conversation.SelectionRightIndent = question ? 0 : 8;
        conversation.SelectionColor = color;
        conversation.SelectionFont = question ? questionFont :
            IsCapriPanel ? capriAnswerFont : messageFont;
        conversation.SelectedText = value + Environment.NewLine;
    }

    public bool CanSwitchCharacter => awaitingId == null && voicePhase == "idle" &&
        !characterSwitchPending && !plannerPending;

    // A reviewed proposal is not a normal chat turn. The pending state blocks
    // new chat/tool/switch requests until Python sends an explicit result or
    // the owner UI times out; it never grants tool permission.
    internal void CompletePlannerRequest()
    {
        plannerPending = false;
        input.Enabled = awaitingId == null && !characterSwitchPending &&
                        voicePhase == "idle";
        UpdateInputHint();
        RefreshChoiceButton();
    }


    public void SetCharacterSwitchPending(bool pending)
    {
        characterSwitchPending = pending;
        input.Enabled = !pending && awaitingId == null && !plannerPending;
        UpdateInputHint();
        RefreshChoiceButton();
    }

    public void SwitchCharacter(string name)
    {
        if (pathTool != null) ExitPathInput();
        if (name is not ("Satou" or "Capri") || name == characterName) return;
        characterTurns[characterName] = turns;
        turns = characterTurns.TryGetValue(name, out var previousTurns)
            ? previousTurns : new List<ChatTurn>();
        characterName = name;
        groqActive = false;
        lastChatBackend = "local";
        Text = $"{characterName} Chat";
        conversation.AccessibleName = $"Percakapan {characterName}";
        input.AccessibleName = $"Pertanyaan untuk {characterName}, tekan Enter untuk mengirim";
        responseWatchdog.Stop();
        revealTimer.Stop();
        awaitingId = null;
        activeTurnId = null;
        previousCalendarRequest = null;
        acceptedVoiceId = null;
        plannerPending = false;
        preview = "";
        input.Clear();
        voiceAutoOpened = false;
        voiceDismissed = false;
        discardPendingVoice = false;
        keepBlankOnVoiceResult = false;
        manualAdaptiveHold = false;
        showAll = false;
        capriHistoryView = false;
        capriShowAllAnswers = false;
        capriHistoryTurnIndex = -1;
        blankPage = turns.Count == 0;
        currentPage = Math.Max(0, turns.Count - 1);
        UpdateInputHint();
        ApplyCapriPanelMode();
        ApplyCapriNightCityTheme(capriDockTheme);
        FitWindow();
    }

    // C3 delegates submission to the established ChatPanel request pipeline:
    // one transport, one history list, the same slash/calendar validation
    // and the same permission confirmation UI. Do not duplicate request IDs
    // or directly send from CapriQuickComposer.
    internal bool TryPrefillCapriAddress()
    {
        if(IsDisposed||!IsCapriPanel||!CanSwitchCharacter||!input.Enabled||
            pathTool!=null||toolPreviewToken!=null||capriHistoryView)return false;
        // Never replace an unsent draft or auto-submit any tool.
        if(input.TextLength==0)input.Text="capri, ";
        input.SelectionStart=input.TextLength;
        input.SelectionLength=0;
        input.Focus();
        return true;
    }

    internal void ClearUnusedDockAddress()
    {
        if(IsDisposed||!IsCapriPanel||!CanSwitchCharacter||!input.Enabled||
            pathTool!=null||toolPreviewToken!=null||capriHistoryView)return;
        // A bare generated prefix is not a user-authored draft.
        if(input.Text.Trim().Equals("capri,",StringComparison.OrdinalIgnoreCase))input.Clear();
        input.Focus();
    }

    internal bool TryPrefillDockTool(string draft)
    {
        if(IsDisposed||!IsCapriPanel||!CanSwitchCharacter||!input.Enabled||
            pathTool!=null||toolPreviewToken!=null||capriHistoryView)return false;
        if(input.TextLength!=0){ShowSurfaceDraftNotice();return false;}
        input.Text=draft;
        input.SelectionStart=input.TextLength;input.SelectionLength=0;input.Focus();
        return true;
    }

    internal bool TrySubmitDockQuick(string question)
    {
        // Presentation-only, scoped to the turn created synchronously below.
        // Full Chat history, TTS and tool permissions are not affected.
        suppressNextDockPreview=true;
        try{return TrySubmitQuick(question);}
        finally{suppressNextDockPreview=false;}
    }

    internal bool TrySubmitQuick(string question)
    {
        if (IsDisposed || !CanSwitchCharacter || question.Length == 0 ||
            question.Length > 500 || question.Any(char.IsControl) ||
            (IsCapriPanel && question.StartsWith('/')))
            return false;
        // A draft opened in the full chat panel must never be overwritten.
        if (input.TextLength != 0 && input.Text != question)
        {
            ShowSurfaceDraftNotice();
            return false;
        }
        input.Text = question;
        SendCurrent();
        // Calendar drafts can be accepted synchronously without an awaiting
        // chat request ID. A cleared input means the trusted handler consumed
        // it; the quick composer may close without re-submitting a tool.
        return awaitingId != null || input.TextLength == 0;
    }

    // H39-NE1F.8: the guided-choice popup submits ordinary, allowlisted
    // chat text through the SAME validated chat.submit path as the composer.
    // It grants no tool/voice/cloud permission and cannot overwrite a draft.
    internal bool TrySubmitGuidedChoice(string option)
    {
        if (!IsCapriPanel || !CanSwitchCharacter || pathTool != null ||
            option is not ("opsi 1" or "opsi 2" or "opsi 3") ||
            input.TextLength != 0)
            return false;
        return TrySubmitQuick(option);
    }

    internal bool TrySubmitSuggestedChoice(string sourceId, int index)
    {
        if (!IsCapriPanel || !CanSwitchCharacter || pathTool != null ||
            input.TextLength != 0 || turns.LastOrDefault() is not { } source ||
            source.Id != sourceId || !source.Finished || source.IsError ||
            source.Choices.Count is < 2 or > 3 ||
            source.Choices.Any(choice => choice.OpenTool != ChatChoices.Tool.None) ||
            index < 0 || index >= source.Choices.Count)
            return false;
        var followUp = source.Choices[index].FollowUp;
        if (followUp.Length > 500) return false;
        SendQuestion(followUp, clearDraft: false);
        return awaitingId != null && awaitingId != sourceId;
    }

    private void ShowSurfaceDraftNotice()
    {
        if (Visible)
            hints.Show("Draft chat sudah ada. Selesaikan atau hapus draft dahulu.",
                input, 0, -32, 3000);
    }

    private void SendCurrent()
    {
        var question = input.Text.Trim();
        if (pathTool is { } tool)
        {
            if (!CanSwitchCharacter) return;
            if (question.Length is < 1 or > 300 || question.Any(char.IsControl))
            {
                hints.Show("Ketik path relatif (maksimum 300 karakter).", input, 0, -32, 3500);
                return;
            }
            ExitPathInput();
            SendTool(tool, new Dictionary<string, string> { ["path"] = question });
            return;
        }
        // Screen intents are local-only even if the voice owner is busy.
        if (IsCapriPanel && CapriScreenCommandPolicy.Parse(question) != null &&
            (avatarCommand == null || !CanSwitchCharacter || voicePhase != "idle"))
        {
            hints.Show("Tool layar lokal sedang tidak siap; draft dipertahankan.", input, 0, -32, 3500);
            return;
        }
        // Local avatar command must be handled before any model/tool route.
        if(IsCapriPanel && avatarCommand!=null && CanSwitchCharacter && voicePhase=="idle" &&
            avatarCommand(question) is { } avatarResult)
        {
            input.Clear();
            CloseSlashSuggestions();
            ShowLocalAvatarVoiceResult(question,avatarResult);
            return;
        }
        // H36-C6C: explicit /plan on Capri Chat only. This never becomes
        // chat.submit or unreviewed Groq chat text. Python will present its
        // own exact canonical payload before separate cloud consent.
        if (IsCapriPanel && question.StartsWith("/plan",
                StringComparison.OrdinalIgnoreCase))
        {
            if (!CanSwitchCharacter) return;
            if (!CapriPlannerGuiContract.TryIntent(question, out var intent))
            {
                hints.Show(CapriPlannerGuiContract.Usage,
                    input, 0, -36, 4500);
                return;
            }
            if (submitPlanner is null || !submitPlanner(intent))
            {
                hints.Show("Planner GUI membutuhkan Capri --voice --avatar.",
                    input, 0, -36, 4000);
                return;
            }
            input.Clear();
            plannerPending = true;
            input.Enabled = false;
            CloseSlashSuggestions();
            UpdateInputHint();
            RefreshChoiceButton();
            return;
        }
        // Inline search never enters ordinary chat or the Groq prompt.
        if (IsCapriPanel && CapriSlashCatalog.TryQuery(question, out _))
        {
            if (slashList.Visible) SelectSlashChoice();
            else hints.Show("Ketik / untuk mencari tool.", input, 0, -32, 2500);
            return;
        }
        if (question == "/" && CanSwitchCharacter)
        {
            OpenToolMenu();
            return;
        }
        if (CanSwitchCharacter && CalendarRequest.FromText(question, DateOnly.FromDateTime(DateTime.Today)) is { } request)
        {
            var draft = request.IsShortcut ? previousCalendarRequest : request;
            if (openChoiceTool(ChatChoices.Tool.Calendar, draft))
            {
                previousCalendarRequest = draft;
                input.Clear();
                return;
            }
        }
        SendQuestion(question, clearDraft: true);
    }

    internal static bool IsCatalogCommand(string question) => question is "/tools" or "/tools --json";

    // UI-R2: opening the same trusted tool palette as the chat slash button.
    internal void OpenToolPaletteFromRadial()
    {
        if (IsDisposed || !Visible || !CanSwitchCharacter) return;
        OpenToolMenu();
    }

    internal bool TrySelectConfirmedVoiceTool(string toolId)
    {
        // H36-C5: the F8-confirmed voice selection is still only a
        // proposal. Reuse the existing GUI preview/one-shot consent, or
        // navigate to Settings for the separate PC focus consent.
        if (IsDisposed || !Visible || !IsCapriPanel || !CanSwitchCharacter ||
            input.TextLength != 0 || pathTool != null ||
            toolPreviewToken != null || capriHistoryView)
            return false;
        if (toolId == "pc_control")
        {
            if (openPcControl is null) return false;
            openPcControl.Invoke();
            return true;
        }
        if (!CapriVoiceToolChoice.IsLocalReadOnly(toolId))
            return false;
        var selected = menuTools.FirstOrDefault(item =>
            item.Id == toolId && !item.NeedsPath);
        if (selected is null) return false;
        RequestTool(selected); // existing explicit tool approval popup
        return true;
    }

    private bool HandleSlashKey(KeyEventArgs args)
    {
        if (!IsCapriPanel || !slashList.Visible) return false;
        bool command=slashList.SelectedItem is CapriSlashCatalog.Entry item && item.Kind=="command";
        if(command && args.KeyCode==Keys.Enter)return false; // Enter submits only the typed draft.
        if(command && args.KeyCode==Keys.Tab)
        {
            args.SuppressKeyPress=true;SelectSlashChoice();return true;
        }
        if (args.KeyCode == Keys.Escape)
        {
            args.SuppressKeyPress = true;
            if(command)selectedCommandDraft=input.Text;
            else input.Clear();
            CloseSlashSuggestions();
            return true;
        }
        if (args.KeyCode is Keys.Up or Keys.Down)
        {
            args.SuppressKeyPress = true;
            int count = slashList.Items.Count;
            if (count > 0)
                slashList.SelectedIndex = Math.Clamp(slashList.SelectedIndex +
                    (args.KeyCode == Keys.Down ? 1 : -1), 0, count - 1);
            return true;
        }
        if (args.KeyCode != Keys.Enter) return false;
        args.SuppressKeyPress = true;
        SelectSlashChoice();
        return true;
    }

    private void CloseSlashSuggestions()
    {
        input.SetPreview(null);
        slashRow.Height=0;
        slashList.Visible=false;
        if(suggestionPopup.Visible)suggestionPopup.Hide();
    }

    private bool PositionSuggestionPopup()
    {
        if(!Visible || !composerPanel.Visible)return false;
        var anchor=composerPanel.RectangleToScreen(composerPanel.ClientRectangle);
        var area=Screen.FromRectangle(anchor).WorkingArea;
        int height=Math.Min(320,Math.Max(slashList.ItemHeight+4,slashList.Items.Count*slashList.ItemHeight+4));
        var bounds=CapriCommandSuggestionPolicy.PopupBounds(anchor,area,Math.Max(Width,420),height);
        if(bounds.IsEmpty){CloseSlashSuggestions();return false;}
        suggestionPopup.Bounds=bounds;
        return true;
    }
    private void ShowSuggestionPopup()
    {
        if(!Visible || !ContainsFocus || !composerPanel.Visible)return;
        slashRow.Height=0;
        if(!PositionSuggestionPopup())return;
        slashList.Visible=true;
        if(!suggestionPopup.Visible)suggestionPopup.Show(this);
    }

    private void UpdateCommandPreview()
    {
        if(input==null)return;
        input.SetPreview(slashList.SelectedItem is CapriSlashCatalog.Entry item && item.Kind=="command"?item:null);
    }
    private void ToggleCapriCommandSuggestions()
    {
        if (!IsCapriPanel) return;
        capriCommandSuggestionsEnabled = !capriCommandSuggestionsEnabled;
        capriCommandModeButton.Text = capriCommandSuggestionsEnabled ? "Cmd ✓" : "Cmd ×";
        capriCommandModeButton.AccessibleName = capriCommandSuggestionsEnabled
            ? "Matikan rekomendasi perintah Capri" : "Aktifkan rekomendasi perintah Capri";
        hints.SetToolTip(capriCommandModeButton, capriCommandModeButton.AccessibleName);
        if (capriCommandSuggestionsEnabled) RefreshSlashSuggestions();
        else CloseSlashSuggestions();
        TouchInteraction();
    }

    private void RefreshSlashSuggestions()
    {
        if (!IsCapriPanel || !capriCommandSuggestionsEnabled || !CanSwitchCharacter || pathTool != null ||
            toolPreviewToken != null || (IsCapriPanel && capriHistoryView))
        {
            CloseSlashSuggestions();
            return;
        }
        if(selectedCommandDraft!=null && selectedCommandDraft!=input.Text)selectedCommandDraft=null;
        if(CapriCommandSuggestionPolicy.TryQuery(input.Text,out _))
        {
            var suggestions=selectedCommandDraft==input.Text?Array.Empty<CapriSlashCatalog.Entry>():
                CapriCommandDiscovery.Search(input.Text,projectRoot).ToArray();
            if(suggestions.Length==0){CloseSlashSuggestions();return;}
            slashList.BeginUpdate();slashList.Items.Clear();
            foreach(var suggestion in suggestions)slashList.Items.Add(suggestion);
            slashList.SelectedIndex=0;slashList.EndUpdate();
            ShowSuggestionPopup();
            if(suggestionPopup.Visible)UpdateCommandPreview();
            else input.SetPreview(null);
            return;
        }
        if(!CapriSlashCatalog.TryQuery(input.Text,out _)){CloseSlashSuggestions();return;}
        // Only names/short descriptions from the already-validated local
        // read-only catalog. Focus Notepad is a Settings navigation item,
        // NEVER a SafeToolRegistry action from this panel.
        var offered = menuTools.Select(item => new CapriSlashCatalog.Entry(
            item.Id, item.Id, item.Description, "tool")).ToList();
        if (openPcControl != null)
            offered.Add(new CapriSlashCatalog.Entry(
                "pc_control", "PC Control · Fokus Notepad",
                "Buka pengaturan untuk izin aksi Notepad yang terpisah.",
                "settings"));
        if(avatarCommand!=null) offered.Insert(0,new CapriSlashCatalog.Entry(
            "avatar","Avatar Control","Daftar perintah avatar lokal /avatar","settings"));
        var found = CapriSlashCatalog.Search(input.Text, offered);
        slashList.BeginUpdate();
        slashList.Items.Clear();
        foreach (var entry in found) slashList.Items.Add(entry);
        if (found.Count == 0)
            slashList.Items.Add(new CapriSlashCatalog.Entry(
                "", "Tidak ada tool yang cocok",
                "Gunakan nama lain atau hapus pencarian.", "hint"));
        slashList.SelectedIndex = 0;
        slashList.EndUpdate();
        ShowSuggestionPopup();
    }

    private bool ApplyCommandSuggestion(CapriSlashCatalog.Entry suggested)
    {
        if(!Visible || !suggestionPopup.Visible || !CanSwitchCharacter || !IsCapriPanel ||
            capriHistoryView || pathTool!=null || toolPreviewToken!=null || !input.Enabled)return false;
        if(!CapriCommandDiscovery.TrySelect(input.Text,suggested,projectRoot,out string draft))
        {
            // Registration can change while the popup is open.
            RefreshSlashSuggestions();
            return false;
        }
        // Set suppression first: TextChanged is synchronous and must not
        // reopen/repopulate the popup while the selected draft is installed.
        selectedCommandDraft=draft;
        input.Text=draft;
        input.SelectionStart=input.TextLength;
        input.SelectionLength=0;
        CloseSlashSuggestions();
        input.Focus();
        TouchInteraction();
        return true;
    }
    private void SelectSlashChoice()
    {
        if(slashList.SelectedItem is CapriSlashCatalog.Entry suggested && suggested.Kind=="command")
        {
            ApplyCommandSuggestion(suggested);
            return; // never execute on recommendation click / Tab.
        }
        if (!CanSwitchCharacter || !IsCapriPanel ||
            !CapriSlashCatalog.TryQuery(input.Text, out _) ||
            slashList.SelectedItem is not CapriSlashCatalog.Entry selection ||
            selection.Kind == "hint")
        {
            hints.Show("Tool tidak ditemukan. Ubah kata pencarian.",
                input, 0, -32, 2500);
            return;
        }
        // A stale selection must not be allowed to create a tool request.
        var allowed = CapriSlashCatalog.Search(input.Text,
            menuTools.Select(item => new CapriSlashCatalog.Entry(
                item.Id, item.Id, item.Description, "tool")).Concat(
                openPcControl is null ? Array.Empty<CapriSlashCatalog.Entry>() :
                new[] { new CapriSlashCatalog.Entry(
                    "pc_control", "PC Control · Fokus Notepad",
                    "Buka pengaturan untuk izin aksi Notepad yang terpisah.",
                    "settings") }));
        if(selection.Kind=="settings" && selection.Id=="avatar" && avatarCommand!=null &&
            CapriSlashCatalog.Search(input.Text,new[]{new CapriSlashCatalog.Entry(
                "avatar","Avatar Control","Daftar perintah avatar lokal /avatar","settings")}).Contains(selection))
        {
            CloseSlashSuggestions();
            input.Text="/avatar";
            SendCurrent();
            return;
        }
        if (!allowed.Contains(selection)) return;
        CloseSlashSuggestions();
        input.Clear();
        if (selection.Kind == "settings")
        {
            openPcControl?.Invoke(); // navigation only; no PC action
            return;
        }
        var match = menuTools.FirstOrDefault(entry => entry.Id == selection.Id);
        if (match != null) RequestTool(match); // existing consent flow
    }

    private void OpenToolMenu()
    {
        if (!CanSwitchCharacter) return;
        toolMenu?.Dispose();
        var toolPalette = IsCapriPanel
            ? DockVisualStyle.ForTheme(capriDockTheme) : null;
        var menu = new ContextMenuStrip {
            BackColor = toolPalette?.ShellShade ?? Color.FromArgb(32, 36, 46),
            ForeColor = toolPalette?.Text ?? Foreground,
            ShowImageMargin = false, ShowCheckMargin = false, ShowItemToolTips = true,
            Padding = new Padding(4),
            Renderer = new ToolStripSystemRenderer(),
        };
        toolMenu = menu;
        int width = (int)Math.Round(302 * DeviceDpi / 96d);
        int height = (int)Math.Round(46 * DeviceDpi / 96d);
        void AddRow(string title, string detail, Action action)
        {
            var row = new AvatarToolMenu.Row(title, detail, width, height);
            row.Click += (_, _) => BeginInvoke((Action)(() => {
                if (Visible && !IsDisposed && CanSwitchCharacter) action();
            }));
            menu.Items.Add(row);
        }
        // Direct local user gesture: a click displays the SAME explicit
        // typed consent modal as Settings START, not the Settings page.
        // This is NOT a model-visible or automatically executable tool.
        if (IsCapriPanel && openLocalGestureControl != null)
            AddRow("Start Gesture", "Konfirmasi kamera + kontrol mouse sebelum mulai.",
                   openLocalGestureControl);
        foreach (var entry in menuTools)
            AddRow(entry.Id, entry.Description, () => RequestTool(entry));
        if (menuTools.Count > 0)
            menu.Items.Add(new ToolStripLabel("Tool lokal meminta konfirmasi di chat.") { ForeColor = Muted });
        if (researchProvider.Length > 0)
            AddRow("Riset web", "Cari sumber untuk kueri di kotak chat.", ConfirmResearch);
        if (menu.Items.Count == 0)
            menu.Items.Add(new ToolStripLabel("Tool tidak tersedia pada sesi ini.") { ForeColor = Muted });
        menu.Show(toolButton, new Point(toolButton.Width, 0), ToolStripDropDownDirection.AboveLeft);
    }

    private void RequestTool(AvatarToolMenu.Entry entry)
    {
        if (!CanSwitchCharacter) return;
        if (!entry.NeedsPath)
        {
            SendTool(entry, new Dictionary<string, string>());
            return;
        }
        pathTool = entry;
        draftBeforePath = input.Text;
        input.Clear();
        UpdateInputHint();
        RefreshChoiceButton();
        input.Focus();
    }

    private void ExitPathInput()
    {
        pathTool = null;
        input.Text = draftBeforePath;
        draftBeforePath = "";
        UpdateInputHint();
        RefreshChoiceButton();
    }

    private void SendTool(AvatarToolMenu.Entry entry, Dictionary<string, string> arguments)
    {
        var id = "chat-" + Guid.NewGuid().ToString("N");
        if (!submitTool(id, entry.Id, arguments))
        {
            hints.Show("Tool perlu mode --voice --avatar.", input, 0, -32, 3500);
            return;
        }
        BeginRequest(id, entry.Id, clearDraft: false, timeoutMs: 90000);
    }

    public void ShowToolPreview(string requestId, string token, string text)
    {
        if (awaitingId != requestId || toolPreviewToken != null) return;
        toolPreviewToken = token;
        if (!Visible || voicePhase != "idle")
        {
            ReplyToToolPreview(false);
            return;
        }
        toolPreviewText.Text = text.Replace("\n", Environment.NewLine);
        SetToolConfirmationVisible(true);
        UpdateInputHint();
        FitWindow();
    }

    private void SetToolConfirmationVisible(bool visible)
    {
        if (visible)
        {
            if(compactInput)SetCompactInput(false);
            if (IsCapriPanel && capriHistoryView)
                SelectCapriView(false);
            normalMinimumSize ??= MinimumSize;
            MinimumSize = new Size(MinimumSize.Width,
                Math.Max(MinimumSize.Height, (int)Math.Ceiling(232 * DeviceDpi / 96d)));
        }
        else if (normalMinimumSize is { } minimum)
        {
            MinimumSize = minimum;
            normalMinimumSize = null;
        }
        toolConfirmationRow.Height = visible ? (float)Math.Ceiling(96 * DeviceDpi / 96d) : 0;
        toolConfirmation.Visible = visible;
    }

    protected override bool ProcessCmdKey(ref Message message, Keys keyData)
    {
        if(keyData==Keys.Tab && input.Focused && slashList.Visible &&
            slashList.SelectedItem is CapriSlashCatalog.Entry selected && selected.Kind=="command")
        {SelectSlashChoice();return true;}
        if (keyData == Keys.Escape && toolPreviewToken != null)
        {
            ReplyToToolPreview(false);
            return true;
        }
        return base.ProcessCmdKey(ref message, keyData);
    }

    private void ReplyToToolPreview(bool accepted)
    {
        if (awaitingId is not { } id || toolPreviewToken is not { } token) return;
        toolPreviewToken = null;
        SetToolConfirmationVisible(false);
        UpdateInputHint();
        if (!submitToolDecision(id, token, accepted))
            ShowAnswer(id, "Konfirmasi tool tidak dapat dikirim.", true);
        else
            FitWindow();
    }

    private void ConfirmResearch()
    {
        if (!CanSwitchCharacter || researchProvider.Length == 0) return;
        var query = string.Join(' ', input.Text.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries));
        if (query.EnumerateRunes().Count() is < 2 or > 220 || query.StartsWith('/') || query.StartsWith('!') || query.Any(char.IsControl))
        {
            hints.Show("Ketik kueri web 2–220 karakter di kotak chat.", input, 0, -32, 3500);
            input.Focus();
            return;
        }
        if (MessageBox.Show(this, $"Kirim kueri ini ke {researchProvider}?\n\n{query}",
            "Konfirmasi riset web", MessageBoxButtons.YesNo, MessageBoxIcon.Question,
            MessageBoxDefaultButton.Button2) == DialogResult.Yes)
            SendQuestion(query, clearDraft: true, research: true);
    }

    internal void ShowLocalAvatarVoiceResult(string question,string result)
    {
        if(IsDisposed || !IsCapriPanel) return;
        string id="chat-ace-"+Guid.NewGuid().ToString("N");
        AddQuestion(id,question);
        ShowAnswer(id,result,result.StartsWith("BLOCKED",StringComparison.Ordinal) ||
            result.StartsWith("NOT_",StringComparison.Ordinal) || result=="INVALID");
    }

    // Update only the original local possession receipt, never a later
    // Groq answer or a synthetic new user message.
    internal void CompleteLocalAvatarPossession(string receipt,string result)
    {
        if(IsDisposed || !IsCapriPanel) return;
        var turn=turns.LastOrDefault(x=>x.Id.StartsWith("chat-ace-",StringComparison.Ordinal) && x.Answer==receipt);
        if(turn!=null) ShowAnswer(turn.Id,result,false);
    }

    private void SendQuestion(string question, bool clearDraft, bool research = false)
    {
        if (awaitingId != null || characterSwitchPending) return;
        if (voicePhase != "idle")
        {
            hints.Show($"{characterName} sedang sibuk. Tunggu atau tekan ESC untuk menghentikan jawaban.",
                input, 0, -32, 2500);
            return; // Keep the draft rather than submit an inevitably busy request.
        }
        if (question.Length == 0) return;
        if ((question.StartsWith('/') && !IsCatalogCommand(question)) || question.StartsWith('!') ||
            Encoding.UTF8.GetByteCount(question) > 1400 ||
            question.Any(char.IsControl))
        {
            hints.Show("Gunakan teks biasa, /tools, atau /tools --json.",
                input, 0, -32, 3500);
            return;
        }
        var id = "chat-" + Guid.NewGuid().ToString("N");
        if (!(research ? submitResearch(id, question, researchProvider) : submitChat(id, question)))
        {
            hints.Show("Chat perlu mode --voice --avatar.", input, 0, -32, 3500);
            return;
        }
        BeginRequest(id, question, clearDraft);
    }

    private void BeginRequest(string id, string question, bool clearDraft, int timeoutMs = 120000)
    {
        awaitingId = id;
        activeTurnId = id;
        previousCalendarRequest = null;
        if (clearDraft) input.Clear();
        input.Enabled = false;
        input.PlaceholderText = $"{characterName} sedang menjawab…";
        responseWatchdog.Interval = timeoutMs;
        responseWatchdog.Start();
        AddQuestion(id, question);
    }

    private void AddQuestion(string id, string question, bool preserveBlank = false)
    {
        if (turns.Any(x => x.Id == id)) return;
        bool onBlank = blankPage && currentPage == turns.Count;
        if (turns.Count >= MaxVisibleTurns)
        {
            turns.RemoveAt(0);
            currentPage = Math.Max(0, currentPage - 1);
            capriHistoryTurnIndex = CapriAnswerHistoryPolicy.AfterRemovingOldest(
                capriHistoryTurnIndex);
        }
        turns.Add(new ChatTurn { Id = id, Question = question,
            SuppressPassivePreview = suppressNextDockPreview });
        activeTurnId = id;
        manualAdaptiveHold = false;
        if (preserveBlank && blankPage)
        {
            if (onBlank) currentPage = turns.Count;
        }
        else
        {
            blankPage = false;
            currentPage = turns.Count - 1;
            showAll = false;
        }
        preview = "";
        elapsedRevealTicks = 0;
        PublishCapriAnswer(turns[^1]);
        // A newly submitted question is not yet an answer page. Do not
        // reset an already-open All Chat reader to the first line.
        RenderConversation(preserveView: IsCapriPanel && capriHistoryView);
        FitWindow();
    }

    // H36-C6D: display only the Python-owned, schema-checked result.
    // This bypasses no tool gate: Python already verified the versioned
    // standing consent, audited and performed ONE local read. Never send
    // this receipt back to Groq or ordinary chat.submit.
    internal void ShowPreapprovedToolResult(string requestId, string toolId,
                                             string formattedResult)
    {
        if (!IsCapriPanel || IsDisposed || awaitingId != null ||
            toolPreviewToken != null || characterSwitchPending ||
            requestId.Length != 37 || !requestId.StartsWith("plan-") ||
            toolId is not ("system_status" or "agent_desktop_status") ||
            formattedResult.Length is < 2 or > 600)
            return;
        CompletePlannerRequest();
        AddQuestion(requestId, toolId);
        ShowAnswer(requestId, formattedResult, isError: false);
    }

    public void ShowVoiceQuestion(string id, string question)
    {
        acceptedVoiceId = id;
        if (discardPendingVoice) return;
        previousCalendarRequest = null;
        AddQuestion(id, question, keepBlankOnVoiceResult);
    }

    public bool TakeVoiceAutoOpen(string phase)
    {
        if (voiceDismissed || voiceAutoOpened) return false;
        var mode = preferences.EffectiveVoiceOpenMode;
        bool shouldOpen = mode == "recording" && phase == "recording";
        // Only an accepted microphone Q/A qualifies, never typed playback
        // or a spoken F7/F8 confirmation. No-audio fallback opens at idle
        // once a non-error answer actually exists.
        if (mode == "answer" && acceptedVoiceId != null)
        {
            var turn = turns.FirstOrDefault(x => x.Id == acceptedVoiceId);
            shouldOpen = turn != null && (phase == "speaking" ||
                (phase == "idle" && turn.Final && !turn.IsError));
        }
        if (shouldOpen) voiceAutoOpened = true;
        return shouldOpen;
    }

    public void ShowVoicePreview(string text)
    {
        preview = text;
        RenderConversation(true);
        FitWindow();
    }

    public void ShowPartial(string id, string text)
    {
        var turn = turns.FirstOrDefault(x => x.Id == id);
        if (turn == null || turn.Finished) return;
        turn.Partial = text;
        // Audio timing is still reported, but a final rich Markdown table
        // is already fully visible. Avoid expensive RichEdit table redraws
        // for each TTS chunk and never display spoken prose in its place.
        if (turn.PreserveFinalDuringSpeech && turn.Final) return;
        if (turn == turns[^1]) PublishCapriAnswer(turn);
        if (showAll || currentPage == turns.IndexOf(turn) ||
            (IsCapriPanel && capriHistoryView &&
                (capriShowAllAnswers ||
                    capriHistoryTurnIndex == turns.IndexOf(turn))))
        {
            RenderConversation(true);
            FitWindow();
        }
    }

    private string VisibleAnswer(ChatTurn turn)
    {
        if (turn.PreserveFinalDuringSpeech && turn.Final)
            return turn.Answer;
        if (turn.IsError || turn.Finished || preferences.RevealMode == "immediate")
            return turn.Final ? turn.Answer : turn.Partial.Length > 0 ? turn.Partial : "Menyiapkan jawaban…";
        if (preferences.RevealMode == "after") return "Menyiapkan jawaban…";
        if (voicePhase != "speaking") return "Menyiapkan jawaban…";
        if (preferences.RevealMode == "instant")
            return turn.Final ? turn.Answer : turn.Partial.Length > 0 ? turn.Partial : "Menyiapkan jawaban…";
        // Chunk events track real audio boundaries. Non-streaming backends use
        // an estimated grapheme rate, starting only at the actual speaking event.
        if (preferences.RevealMode == "sync" && turn.Partial.Length > 0) return turn.Partial;
        var source = turn.Final ? turn.Answer : turn.Partial;
        var elements = turn.Final ? turn.TextElements : StringInfo.ParseCombiningCharacters(source);
        if (turn.RevealCount == 0) return "";
        if (turn.RevealCount >= elements.Length) return source;
        return source[..elements[turn.RevealCount]];
    }

    private void AdvanceReveal()
    {
        var turn = turns.FirstOrDefault(x => x.Id == activeTurnId);
        if (turn == null || turn.Finished || voicePhase != "speaking" ||
            (turn.PreserveFinalDuringSpeech && turn.Final))
        {
            revealTimer.Stop();
            return;
        }
        if (preferences.RevealMode is not ("sync" or "typewriter") ||
            (preferences.RevealMode == "sync" && turn.Partial.Length > 0)) return;
        var source = turn.Final ? turn.Answer : turn.Partial;
        int length = turn.Final ? turn.TextElements.Length : StringInfo.ParseCombiningCharacters(source).Length;
        elapsedRevealTicks++;
        int step = elapsedRevealTicks * preferences.RevealSpeed / 10 -
            (elapsedRevealTicks - 1) * preferences.RevealSpeed / 10;
        int target = Math.Min(length, turn.RevealCount + step);
        if (target == turn.RevealCount) return;
        turn.RevealCount = target;
        if (turn == turns.LastOrDefault()) PublishCapriAnswer(turn);
        if (showAll || currentPage == turns.IndexOf(turn) ||
            (IsCapriPanel && capriHistoryView &&
                (capriShowAllAnswers ||
                    capriHistoryTurnIndex == turns.IndexOf(turn))))
        {
            RenderConversation(true);
            FitWindow();
        }
    }

    public void ShowAnswer(string requestId, string answer, bool isError,
                           bool guidedReplay = false)
    {
        var turn = turns.FirstOrDefault(x => x.Id == requestId);
        if (turn != null)
        {
            turn.Answer = answer;
            turn.Final = true;
            turn.TextElements = StringInfo.ParseCombiningCharacters(answer);
            turn.IsError = isError;
            // Natural spoken Markdown is a separate representation from
            // the visual answer. Never replace a rendered table with spoken
            // TTS partial text while audio synchronization is active.
            turn.PreserveFinalDuringSpeech = !isError &&
                (guidedReplay || ChatMarkdownRenderer.HasRichMarkup(answer));
            turn.Choices = isError ? Array.Empty<ChatChoices.Choice>() : ChatChoices.FromAnswer(answer);
            if (isError || voicePhase == "idle") turn.Finished = true;
        }
        if (awaitingId == requestId)
        {
            responseWatchdog.Stop();
            toolPreviewToken = null;
            SetToolConfirmationVisible(false);
            awaitingId = null;
            input.Enabled = !characterSwitchPending;
            UpdateInputHint();
            if (Visible && ContainsFocus && !(IsCapriPanel && capriHistoryView))
                input.Focus();
        }
        PublishCapriAnswer(turns.FirstOrDefault(x => x.Id == requestId &&
            x == turns.LastOrDefault()));
        if (IsCapriPanel && !isError && turn != null &&
            ReferenceEquals(turn, turns.LastOrDefault()) &&
            turn.Choices.Count is >= 2 and <= 3 &&
            turn.Choices.All(choice => choice.OpenTool == ChatChoices.Tool.None))
            CapriSuggestionChoicesReady?.Invoke(requestId, turn.Choices, answer.Length);
        RenderConversation(true);
        FitWindow();
    }

    public void NotifyVoicePhase(string phase)
    {
        voicePhase = phase;
        if(phase!="idle")CloseSlashSuggestions();
        if (phase != "idle" && toolPreviewToken != null) ReplyToToolPreview(false);
        if (phase == "recording" && pathTool != null) ExitPathInput();
        if (phase == "recording")
        {
            // Always show a clean voice draft rather than the previous Q/A.
            blankPage = true;
            currentPage = turns.Count;
            showAll = false;
            manualAdaptiveHold = false;
            voiceAutoOpened = false;
            voiceDismissed = false;
            discardPendingVoice = false;
            keepBlankOnVoiceResult = false;
            acceptedVoiceId = null;
            preview = "";
        }
        if (phase == "idle") preview = "";
        if (phase == "speaking")
        {
            elapsedRevealTicks = 0;
            revealTimer.Start();
        }
        if (phase == "idle")
        {
            revealTimer.Stop();
            var turn = turns.FirstOrDefault(x => x.Id == activeTurnId);
            if (turn != null && turn.Final) turn.Finished = true;
            else if (turn != null && turn.Id != awaitingId)
            {
                turn.Answer = turn.Partial.Length == 0 ? "[Respons tidak tersedia]" : turn.Partial + "\n\n[Respons tidak selesai]";
                turn.Final = true;
                turn.Finished = true;
                turn.IsError = true;
            }
            activeTurnId = null;
        }
        if (phase == "processing") preview = "";
        if (phase is "speaking" or "idle")
            PublishCapriAnswer(turns.LastOrDefault());
        UpdateInputHint();
        RenderConversation(phase != "recording" ||
            (IsCapriPanel && capriHistoryView));
        FitWindow();
    }

    private void UpdateInputHint()
    {
        input.PlaceholderText = characterSwitchPending ? "Mengganti karakter…"
            : toolPreviewToken != null ? "Konfirmasi tool · Esc untuk batal"
            : awaitingId != null ? $"{characterName} sedang menjawab…"
            : voicePhase == "recording" ? "Sedang merekam…"
            : voicePhase == "speaking" ? $"{characterName} berbicara… (ESC untuk stop)"
            : voicePhase != "idle" ? $"Tunggu {characterName}…"
            : pathTool != null ? "Path relatif berkas · Enter lanjut, Esc batal"
            : $"Tanya {characterName}… (Enter)";
    }

    public ChatPreferences Preferences => preferences;

    public void ApplyPreferences(ChatPreferences value)
    {
        preferences = value;
        PublishCapriAnswer(turns.LastOrDefault());
        TouchInteraction();
        manualAdaptiveHold = false;
        ChatPreferences.Save(projectRoot, value);
        RenderConversation(preserveView: IsCapriPanel && capriHistoryView);
        FitWindow();
    }

    private void FitWindow()
    {
        if (resizing || applyingSize || !Visible) return;
        bool attached=IsCapriPanel&&dockSnapSide!=null&&attachmentParent is {Visible:true,IsDisposed:false};
        var area = attached?Screen.FromControl(attachmentParent!).Bounds:Screen.FromControl(this).WorkingArea;
        if(compactInput)
        {
            if(voicePhase=="recording" || voicePhase=="confirming"){SetCompactInput(false);return;}
            int h=Padding.Vertical+(int)Math.Ceiling(composerRow.Height);
            applyingSize=true;
            try
            {
                Height=Math.Max(MinimumSize.Height,Math.Min(h,area.Height));
                Width=Math.Clamp(Width,MinimumSize.Width,Math.Max(MinimumSize.Width,area.Width));
                if(!attached)
                {
                    Left=Math.Clamp(Left,area.Left,Math.Max(area.Left,area.Right-Width));
                    Top=Math.Clamp(Top,area.Top,Math.Max(area.Top,area.Bottom-Height));
                }
            }
            finally{applyingSize=false;}
            FollowDockAttachment();
            return;
        }
        int width = Math.Max(MinimumSize.Width, Math.Min(preferences.Width, area.Width));
        bool adaptive = preferences.SizeMode == "adaptive" && !showAll &&
            !(IsCapriPanel && capriHistoryView);
        int height = adaptive && manualAdaptiveHold ? Height : preferences.Height;
        int scroll = conversation.ScrollOffset;
        applyingSize = true;
        try
        {
            // Reflow at the actual width before measuring RichEdit's own
            // wrapped lines; TextRenderer's estimate could miss lines.
            if (Width != width) Width = width;
            PerformLayout();
            if (adaptive && !manualAdaptiveHold)
            {
                int chrome = Math.Max(120, Height - conversation.ClientSize.Height);
                int maximum = Math.Max(MinimumSize.Height, Math.Min(900, area.Height));
                height = Math.Clamp(conversation.ContentHeight + chrome + 8,
                    Math.Min(preferences.AdaptiveMinHeight, maximum), maximum);
            }
            height = Math.Max(MinimumSize.Height, Math.Min(height, area.Height));
            int bottom = anchorBottom ?? Bottom;
            // Capri Chat stays wherever the user dragged its top edge.
            // Voice partials / speaking / idle must not relocate the window
            // when its adaptive content height changes. All Chat uses Top.
            int top = adaptive
                ? CapriChatReflowPolicy.TopForAdaptiveResize(
                    IsCapriPanel, Top, bottom, height)
                : Top;
            var newSize=new Size(width,height);
            var nextLocation=attached
                ?CapriChatPlacement.AttachedLocation(attachmentParent!.Bounds,newSize,dockSnapSide!.Value,attachmentOffset)
                :new Point(Math.Clamp(Left,area.Left,Math.Max(area.Left,area.Right-width)),
                    Math.Clamp(top,area.Top,Math.Max(area.Top,area.Bottom-height)));
            var bounds=new Rectangle(nextLocation,newSize);
            if (Bounds != bounds) Bounds = bounds;
            conversation.ScrollOffset = scroll;
            scrollTrack.RefreshTrack();
        }
        finally { applyingSize = false; }
        FollowDockAttachment();
    }

    protected override bool ShowWithoutActivation => passiveShow;

    private int HitEdges(Point p)
    {
        int band = Math.Max(7, DeviceDpi * 8 / 96);
        int horizontal=(p.X<band?1:0)|(p.X>=ClientSize.Width-band?2:0);
        return compactInput?horizontal:horizontal|(p.Y<band?4:0)|(p.Y>=ClientSize.Height-band?8:0);
    }

    private void HandleResizeStart(MouseEventArgs e)
    {
        if (e.Button != MouseButtons.Left) return;
        resizeEdges = HitEdges(e.Location);
        if (resizeEdges == 0) return;
        resizeStartBounds = Bounds;
        resizeStartMouse = MousePosition;
        resizing = true;
        Capture = true;
    }

    private void HandleResizeMove(MouseEventArgs e)
    {
        int edge = resizing ? resizeEdges : HitEdges(e.Location);
        Cursor = edge switch
        {
            1 or 2 => Cursors.SizeWE,
            4 or 8 => Cursors.SizeNS,
            5 or 10 => Cursors.SizeNWSE,
            6 or 9 => Cursors.SizeNESW,
            _ => Cursors.Default,
        };
        if (!resizing) return;
        if (Control.MouseButtons != MouseButtons.Left) { FinishManualResize(); return; }
        var area = Screen.FromRectangle(resizeStartBounds).WorkingArea;
        int dx = MousePosition.X - resizeStartMouse.X;
        int dy = MousePosition.Y - resizeStartMouse.Y;
        int left = resizeStartBounds.Left, right = resizeStartBounds.Right;
        int top = resizeStartBounds.Top, bottom = resizeStartBounds.Bottom;
        if ((edge & 1) != 0) left = Math.Clamp(left + dx,
            Math.Min(right - 330, Math.Max(area.Left, right - 1100)), right - 330);
        if ((edge & 2) != 0) right = Math.Clamp(right + dx,
            left + 330, Math.Max(left + 330, Math.Min(area.Right, left + 1100)));
        if ((edge & 4) != 0) top = Math.Clamp(top + dy,
            Math.Min(bottom - 180, Math.Max(area.Top, bottom - 900)), bottom - 180);
        if ((edge & 8) != 0) bottom = Math.Clamp(bottom + dy,
            top + 180, Math.Max(top + 180, Math.Min(area.Bottom, top + 900)));
        Bounds = Rectangle.FromLTRB(left, top, right, bottom);
    }

    private void FinishManualResize()
    {
        if (!resizing) return;
        resizing = false;
        Capture = false;
        anchorBottom = Bottom;
        if(compactInput){compactWidth=Width;compactLocation=Location;FitWindow();return;}
        bool vertical = (resizeEdges & 12) != 0;
        bool adaptive = preferences.SizeMode == "adaptive" && !showAll &&
            !(IsCapriPanel && capriHistoryView);
        if (adaptive && vertical) manualAdaptiveHold = true;
        preferences = preferences with {
            Width = Math.Clamp(Width, 330, 1100),
            Height = !adaptive && vertical ? Math.Clamp(Height, 180, 900) : preferences.Height,
            AdaptiveMinHeight = adaptive && vertical ? Math.Clamp(Height, 180, 900) : preferences.AdaptiveMinHeight,
        };
        ChatPreferences.Save(projectRoot, preferences);
        scrollTrack.RefreshTrack();
        if (adaptive && !manualAdaptiveHold) FitWindow();
        FollowDockAttachment();
    }

    // Only explicit user clicks toggle a visible chat; voice auto-open still
    // calls ShowNear and never accidentally closes the existing conversation.
    // Route hide through CloseChat to preserve voice-dismiss and reopen policy.
    public bool ToggleNear(Form avatar, bool activate = true,
        Form? owner = null, bool above = false)
    {
        // The Chat button switches All Chat back to the active composer.
        // Repeated Chat clicks still perform the user's normal hide toggle.
        if (IsCapriPanel && capriHistoryView)
        {
            SelectCapriView(false);
            ShowNear(avatar, activate, owner, above);
            return true;
        }
        if (Visible)
        {
            CloseChat();
            return false;
        }
        if (IsCapriPanel) SelectCapriView(false);
        ShowNear(avatar, activate, owner, above);
        return true;
    }

    internal void ShowChatNear(Form avatar, Form? owner = null)
    {
        if (IsCapriPanel) SelectCapriView(false);
        ShowNear(avatar, activate: true, owner: owner);
    }

    public void ShowAllNear(Form avatar, Form? owner = null)
    {
        if (IsCapriPanel)
        {
            SelectCapriView(true);
            ShowNear(avatar, activate: true, owner: owner);
            return;
        }
        ShowNear(avatar, activate: true, owner: owner);
        showAll = true;
        manualAdaptiveHold = false;
        TouchInteraction();
        RenderConversation();
        FitWindow();
    }

    public void ShowNear(Form avatar, bool activate = true, Form? owner = null, bool above = false)
    {
        TouchInteraction();
        if (Visible)
        {
            if (activate)
            {
                BringToFront();
                Activate();
                if (input.Enabled && !(IsCapriPanel && capriHistoryView))
                    input.Focus();
            }
            return;
        }
        var area = Screen.FromControl(avatar).WorkingArea;
        var preferred = above ? avatar.Right - Width : avatar.Left > area.Left + Width + 16
            ? avatar.Left - Width - 12 : avatar.Right + 12;
        var x = Math.Clamp(preferred, area.Left, Math.Max(area.Left, area.Right - Width));
        var y = Math.Clamp(above ? avatar.Top - Height - 8 : avatar.Top,
            area.Top, Math.Max(area.Top, area.Bottom - Height));
        if(compactInput && compactLocation is Point saved)
        {
            var savedArea=Screen.FromPoint(saved).WorkingArea;
            x=Math.Clamp(saved.X,savedArea.Left,Math.Max(savedArea.Left,savedArea.Right-Width));
            y=Math.Clamp(saved.Y,savedArea.Top,Math.Max(savedArea.Top,savedArea.Bottom-Height));
        }
        Location = IsCapriPanel&&dockSnapSide is { } edge&&attachmentParent is {Visible:true,IsDisposed:false} parent
            ?CapriChatPlacement.AttachedLocation(parent.Bounds,Size,edge,attachmentOffset)
            :new Point(x,y);
        anchorBottom = Bottom;
        TopMost = avatar.TopMost;
        passiveShow = !activate;
        try { if (!Visible) Show(owner ?? avatar); }
        finally { passiveShow = false; }
        if(IsCapriPanel)ApplyCapriPanelMode(); // reapply logical grip after parent becomes visible
        FitWindow();
        if (activate)
        {
            BringToFront();
            Activate();
            if (input.Enabled && !(IsCapriPanel && capriHistoryView))
                input.Focus();
        }
    }
}
