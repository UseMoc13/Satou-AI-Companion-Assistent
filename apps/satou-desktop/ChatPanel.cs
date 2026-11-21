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
        public int RevealCount { get; set; }
        public int[] TextElements { get; set; } = Array.Empty<int>();
    }

    private static readonly Color Background = Color.FromArgb(22, 24, 29);
    private static readonly Color Surface = Color.FromArgb(31, 34, 41);
    private static readonly Color ComposerSurface = Color.FromArgb(42, 46, 55);
    private static readonly Color Accent = Color.FromArgb(190, 206, 245);
    private static readonly Color Foreground = Color.FromArgb(238, 240, 245);
    private static readonly Color Muted = Color.FromArgb(157, 164, 179);
    private const int MaxVisibleTurns = 50;

    private readonly List<ChatTurn> turns = new();
    private readonly Font messageFont = new("Segoe UI", 11f);
    private readonly Font questionFont = new("Segoe UI", 10.5f, FontStyle.Regular);
    private readonly Font iconFont = new("Segoe UI Symbol", 12f);
    private readonly Font chromeFont = new("Segoe UI", 9f);
    private readonly ToolTip hints = new() { InitialDelay = 350, AutoPopDelay = 4000 };
    private readonly RichTextBox conversation;
    private readonly TextBox input;
    private readonly Label pageIndicator;
    private readonly Button previous;
    private readonly Button next;
    private readonly Button showAllButton;
    private readonly Action openSettings;
    private readonly Func<string, string, bool> submitChat;
    private readonly System.Windows.Forms.Timer responseWatchdog = new() { Interval = 120000 };
    private string? awaitingId;
    private string? activeTurnId;
    private string preview = "";
    private ChatPreferences preferences;
    private readonly string? projectRoot;
    private readonly System.Windows.Forms.Timer revealTimer = new() { Interval = 100 };
    private bool resizing;
    private bool applyingSize;
    private bool passiveShow;
    private int elapsedRevealTicks;
    private string voicePhase = "idle";
    private bool showAll;
    private int currentPage;

    public ChatPanel(Action settings, Func<string, string, bool> submit, string? root)
    {
        projectRoot = root;
        preferences = ChatPreferences.Load(root);
        openSettings = settings;
        submitChat = submit;

        Text = "Satou Chat";
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        FormBorderStyle = FormBorderStyle.None;
        AutoScaleMode = AutoScaleMode.Dpi;
        ClientSize = new Size(preferences.Width, preferences.Height);
        MinimumSize = new Size(330, 180);
        BackColor = Background;
        ForeColor = Foreground;
        Font = chromeFont;
        Padding = new Padding(10);

        var layout = new TableLayoutPanel
        {
            Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 3,
            BackColor = Background, Margin = Padding.Empty, Padding = Padding.Empty,
        };
        layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 38));
        layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 46));
        Controls.Add(layout);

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
            RenderConversation();
            FitWindow();
        }, icon: false);
        var dragSpace = new Panel { Dock = DockStyle.Fill, Margin = Padding.Empty };
        Point dragStart = Point.Empty;
        Point windowStart = Point.Empty;
        dragSpace.MouseDown += (_, e) =>
        {
            if (e.Button != MouseButtons.Left) return;
            dragStart = MousePosition;
            windowStart = Location;
            dragSpace.Capture = true;
        };
        dragSpace.MouseMove += (_, _) =>
        {
            if (!dragSpace.Capture || Control.MouseButtons != MouseButtons.Left) return;
            var now = MousePosition;
            Location = new Point(windowStart.X + now.X - dragStart.X,
                                 windowStart.Y + now.Y - dragStart.Y);
        };
        dragSpace.MouseUp += (_, _) => dragSpace.Capture = false;

        toolbar.Controls.Add(previous, 0, 0);
        toolbar.Controls.Add(pageIndicator, 1, 0);
        toolbar.Controls.Add(next, 2, 0);
        toolbar.Controls.Add(dragSpace, 3, 0);
        toolbar.Controls.Add(showAllButton, 4, 0);
        toolbar.Controls.Add(MakeButton("⚙", "Settings", (_, _) => openSettings()), 5, 0);
        toolbar.Controls.Add(MakeButton("×", "Tutup chat", (_, _) => Hide()), 6, 0);
        layout.Controls.Add(toolbar, 0, 0);

        var body = new RoundedPanel(Surface)
        {
            Dock = DockStyle.Fill, Padding = new Padding(14, 14, 10, 10),
            Margin = new Padding(0, 0, 0, 8),
        };
        conversation = new RichTextBox
        {
            Dock = DockStyle.Fill, BorderStyle = BorderStyle.None,
            ReadOnly = true, BackColor = Surface, ForeColor = Foreground,
            Font = messageFont, WordWrap = true, ScrollBars = RichTextBoxScrollBars.Vertical,
            DetectUrls = false, Margin = Padding.Empty,
            TabStop = false, ShortcutsEnabled = true,
            AccessibleName = "Percakapan Satou",
        };
        body.Controls.Add(conversation);
        layout.Controls.Add(body, 0, 1);

        var composer = new RoundedPanel(ComposerSurface)
        {
            Dock = DockStyle.Fill, Padding = new Padding(12, 10, 12, 8),
            Margin = new Padding(0, 2, 0, 0),
            Cursor = Cursors.IBeam,
        };
        input = new TextBox
        {
            Dock = DockStyle.Fill, BorderStyle = BorderStyle.None,
            MaxLength = 500, PlaceholderText = "Tanya Satou… (Enter)",
            BackColor = ComposerSurface, ForeColor = Foreground,
            Font = messageFont, Margin = Padding.Empty,
            AccessibleName = "Pertanyaan untuk Satou, tekan Enter untuk mengirim",
        };
        input.KeyDown += (_, args) =>
        {
            if (args.KeyCode != Keys.Enter) return;
            args.SuppressKeyPress = true;
            SendCurrent();
        };
        composer.Click += (_, _) => input.Focus();
        composer.Controls.Add(input);
        layout.Controls.Add(composer, 0, 2);

        responseWatchdog.Tick += (_, _) =>
        {
            responseWatchdog.Stop();
            if (awaitingId == null) return;
            var id = awaitingId;
            ShowAnswer(id, "Tidak ada jawaban dari backend. Periksa koneksi "
                + "avatar lalu restart mode --voice --avatar.", true);
        };
        revealTimer.Tick += (_, _) => AdvanceReveal();
        ResizeBegin += (_, _) => resizing = true;
        ResizeEnd += (_, _) =>
        {
            resizing = false;
            preferences = preferences with {
                Width = Math.Clamp(Width, 330, 1100),
                Height = preferences.SizeMode == "fixed" ? Math.Clamp(Height, 180, 900) : preferences.Height,
            };
            ChatPreferences.Save(projectRoot, preferences);
            FitWindow();
        };
        RenderConversation();

        FormClosing += (_, args) =>
        {
            if (args.CloseReason == CloseReason.UserClosing)
            {
                args.Cancel = true;
                Hide();
            }
        };
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing)
        {
            responseWatchdog.Dispose();
            revealTimer.Dispose();
            hints.Dispose();
        }
        base.Dispose(disposing);
        if (disposing)
        {
            messageFont.Dispose();
            questionFont.Dispose();
            iconFont.Dispose();
            chromeFont.Dispose();
        }
    }

    private sealed class RoundedPanel : Panel
    {
        public RoundedPanel(Color fill) { BackColor = fill; }
        protected override void OnSizeChanged(EventArgs e)
        {
            base.OnSizeChanged(e);
            if (Width < 2 || Height < 2) return;
            var d = Math.Min(Math.Min(Width, Height), Math.Max(2, DeviceDpi * 18 / 96));
            using var path = new GraphicsPath();
            path.AddArc(0, 0, d, d, 180, 90);
            path.AddArc(Width - d, 0, d, d, 270, 90);
            path.AddArc(Width - d, Height - d, d, d, 0, 90);
            path.AddArc(0, Height - d, d, d, 90, 90);
            path.CloseFigure();
            Region = new Region(path);
        }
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

    private void MovePage(int direction)
    {
        if (showAll || turns.Count == 0) return;
        currentPage = Math.Clamp(currentPage + direction, 0, turns.Count - 1);
        RenderConversation();
        FitWindow();
    }

    private void RenderConversation(bool followEnd = false)
    {
        conversation.SuspendLayout();
        conversation.Clear();
        if (turns.Count == 0)
        {
            AddLine("Mulai percakapan dengan Satou.", Muted);
        }
        else if (showAll)
        {
            for (var i = 0; i < turns.Count; i++)
            {
                AddTurn(turns[i]);
                if (i != turns.Count - 1) AddLine("", Muted);
            }
        }
        else
        {
            currentPage = Math.Clamp(currentPage, 0, turns.Count - 1);
            AddTurn(turns[currentPage]);
        }
        if (!string.IsNullOrWhiteSpace(preview))
        {
            AddLine(preview, Accent, question: true);
            AddLine("F7 koreksi · F8 konfirmasi · F9 ulang · ESC batal", Muted);
        }
        else if (voicePhase == "recording")
            AddLine("Mendengarkan… F9 untuk selesai", Muted);
        var count = turns.Count;
        pageIndicator.Text = count == 0 ? "0 / 0"
            : showAll ? $"{count}" : $"{currentPage + 1} / {count}";
        previous.Enabled = !showAll && count > 0 && currentPage > 0;
        next.Enabled = !showAll && count > 0 && currentPage < count - 1;
        showAllButton.Text = showAll ? "Single" : "Show All";
        showAllButton.AccessibleName = showAll ? "Tampilkan satu chat" : "Tampilkan semua chat";
        hints.SetToolTip(showAllButton, showAllButton.AccessibleName);
        conversation.SelectionStart = followEnd ? conversation.TextLength : 0;
        conversation.ScrollToCaret();
        conversation.ResumeLayout();
    }

    private void AddTurn(ChatTurn turn)
    {
        // Questions on the right, answers on the left. No repeated role labels.
        AddLine(turn.Question, Accent, question: true);
        AddLine("", Muted);
        string displayed = VisibleAnswer(turn);
        AddLine(displayed, turn.IsError ? Color.FromArgb(240, 160, 168)
            : displayed == "Menyiapkan jawaban…" ? Muted : Foreground);
        AddLine("", Muted);
    }

    private void AddLine(string value, Color color, bool question = false)
    {
        conversation.SelectionStart = conversation.TextLength;
        conversation.SelectionLength = 0;
        conversation.SelectionAlignment = question ? HorizontalAlignment.Right : HorizontalAlignment.Left;
        conversation.SelectionIndent = question ? 22 : 0;
        conversation.SelectionRightIndent = question ? 0 : 8;
        conversation.SelectionColor = color;
        conversation.SelectionFont = question ? questionFont : messageFont;
        conversation.SelectedText = value + Environment.NewLine;
    }

    private void SendCurrent()
    {
        if (awaitingId != null) return;
        if (voicePhase != "idle")
        {
            hints.Show("Satou sedang sibuk. Tunggu atau tekan ESC untuk menghentikan jawaban.",
                input, 0, -32, 2500);
            return; // Keep the draft rather than submit an inevitably busy request.
        }
        var question = input.Text.Trim();
        if (question.Length == 0) return;
        if (question.StartsWith('/') || question.StartsWith('!') ||
            Encoding.UTF8.GetByteCount(question) > 1400 ||
            question.Any(char.IsControl))
        {
            hints.Show("Pertanyaan terlalu panjang atau mengandung perintah /, ! atau karakter kontrol.",
                input, 0, -32, 3500);
            return;
        }
        var id = "chat-" + Guid.NewGuid().ToString("N");
        if (!submitChat(id, question))
        {
            hints.Show("Chat perlu mode --voice --avatar.", input, 0, -32, 3500);
            return;
        }
        awaitingId = id;
        activeTurnId = id;
        input.Clear();
        input.Enabled = false;
        input.PlaceholderText = "Satou sedang menjawab…";
        responseWatchdog.Start();
        AddQuestion(id, question);
    }

    private void AddQuestion(string id, string question)
    {
        if (turns.Any(x => x.Id == id)) return;
        if (turns.Count >= MaxVisibleTurns) turns.RemoveAt(0);
        turns.Add(new ChatTurn { Id = id, Question = question });
        activeTurnId = id;
        currentPage = turns.Count - 1;
        showAll = false;
        preview = "";
        elapsedRevealTicks = 0;
        RenderConversation();
        FitWindow();
    }

    public void ShowVoiceQuestion(string id, string question) => AddQuestion(id, question);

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
        if (showAll || currentPage == turns.IndexOf(turn))
        {
            RenderConversation(true);
            FitWindow();
        }
    }

    private string VisibleAnswer(ChatTurn turn)
    {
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
        if (turn == null || turn.Finished || voicePhase != "speaking")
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
        if (showAll || currentPage == turns.IndexOf(turn))
        {
            RenderConversation(true);
            FitWindow();
        }
    }

    public void ShowAnswer(string requestId, string answer, bool isError)
    {
        var turn = turns.FirstOrDefault(x => x.Id == requestId);
        if (turn == null) return;
        turn.Answer = answer;
        turn.Final = true;
        turn.TextElements = StringInfo.ParseCombiningCharacters(answer);
        turn.IsError = isError;
        if (isError || voicePhase == "idle") turn.Finished = true;
        if (awaitingId == requestId)
        {
            responseWatchdog.Stop();
            awaitingId = null;
            input.Enabled = true;
            UpdateInputHint();
            if (Visible) input.Focus();
        }
        RenderConversation();
        FitWindow();
    }

    public void NotifyVoicePhase(string phase)
    {
        voicePhase = phase;
        if (phase == "recording" || phase == "idle") preview = "";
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
        UpdateInputHint();
        RenderConversation();
        FitWindow();
    }

    private void UpdateInputHint()
    {
        input.PlaceholderText = awaitingId != null ? "Satou sedang menjawab…"
            : voicePhase == "speaking" ? "Satou berbicara… (ESC untuk stop)"
            : voicePhase != "idle" ? "Tunggu Satou…"
            : "Tanya Satou… (Enter)";
    }

    public ChatPreferences Preferences => preferences;

    public void ApplyPreferences(ChatPreferences value)
    {
        preferences = value;
        ChatPreferences.Save(projectRoot, value);
        RenderConversation();
        FitWindow();
    }

    private void FitWindow()
    {
        if (resizing || applyingSize || !Visible) return;
        var area = Screen.FromControl(this).WorkingArea;
        int width = Math.Min(preferences.Width, area.Width);
        int height = preferences.Height;
        if (preferences.SizeMode == "adaptive" && !showAll)
        {
            var turn = turns.Count == 0 ? null : turns[Math.Clamp(currentPage, 0, turns.Count - 1)];
            var content = turn == null ? "" : turn.Question + "\n\n" + VisibleAnswer(turn);
            if (preview.Length > 0) content += "\n" + preview + "\nF7 F8 F9 ESC";
            var measured = TextRenderer.MeasureText(content, messageFont,
                new Size(Math.Max(100, width - 80), 10000),
                TextFormatFlags.WordBreak | TextFormatFlags.TextBoxControl | TextFormatFlags.NoPrefix);
            height = Math.Clamp(measured.Height + 150, 210, Math.Min(780, Math.Max(210, area.Height - 30)));
        }
        applyingSize = true;
        try
        {
            Size = new Size(Math.Max(MinimumSize.Width, width),
                Math.Max(MinimumSize.Height, Math.Min(height, area.Height)));
            Location = new Point(Math.Clamp(Left, area.Left, Math.Max(area.Left, area.Right - Width)),
                Math.Clamp(Top, area.Top, Math.Max(area.Top, area.Bottom - Height)));
        }
        finally { applyingSize = false; }
    }

    protected override bool ShowWithoutActivation => passiveShow;

    // Resize from any border without adding permanent UI controls.
    protected override void WndProc(ref Message m)
    {
        base.WndProc(ref m);
        if (m.Msg != 0x0084 || m.Result != (IntPtr)1) return;
        var point = PointToClient(new Point(unchecked((short)(long)m.LParam),
            unchecked((short)((long)m.LParam >> 16))));
        int edge = Math.Max(5, DeviceDpi * 6 / 96);
        bool l = point.X < edge, r = point.X >= ClientSize.Width - edge;
        bool t = point.Y < edge, b = point.Y >= ClientSize.Height - edge;
        int hit = t && l ? 13 : t && r ? 14 : b && l ? 16 : b && r ? 17 :
            l ? 10 : r ? 11 : t ? 12 : b ? 15 : 1;
        if (preferences.SizeMode == "adaptive" && (t || b))
            hit = l ? 10 : r ? 11 : 1;
        m.Result = (IntPtr)hit;
    }

    public void ShowNear(Form avatar, bool activate = true)
    {
        if (Visible && !activate) return;
        var area = Screen.FromControl(avatar).WorkingArea;
        var preferred = avatar.Left > area.Left + Width + 16
            ? avatar.Left - Width - 12 : avatar.Right + 12;
        var x = Math.Clamp(preferred, area.Left, Math.Max(area.Left, area.Right - Width));
        var y = Math.Clamp(avatar.Top, area.Top, Math.Max(area.Top, area.Bottom - Height));
        Location = new Point(x, y);
        TopMost = avatar.TopMost;
        passiveShow = !activate;
        try { if (!Visible) Show(avatar); }
        finally { passiveShow = false; }
        FitWindow();
        if (activate)
        {
            BringToFront();
            Activate();
            if (input.Enabled) input.Focus();
        }
    }
}
