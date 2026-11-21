using System;
using System.Collections.Generic;
using System.Drawing;
using System.Linq;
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
        public string Answer { get; set; } = "Satou sedang menyiapkan jawaban...";
        public bool IsError { get; set; }
    }

    private static readonly Color Background = Color.FromArgb(24, 27, 38);
    private static readonly Color Surface = Color.FromArgb(34, 38, 53);
    private static readonly Color Accent = Color.FromArgb(144, 170, 233);
    private static readonly Color Foreground = Color.FromArgb(236, 238, 247);
    private static readonly Color Muted = Color.FromArgb(167, 176, 197);
    private const int MaxVisibleTurns = 50;

    private readonly List<ChatTurn> turns = new();
    private readonly Font messageFont = new("Segoe UI", 9.6f);
    private readonly Font headingFont = new("Segoe UI", 9.6f, FontStyle.Bold);
    private readonly RichTextBox conversation;
    private readonly TextBox input;
    private readonly Button send;
    private readonly Label status;
    private readonly Label pageIndicator;
    private readonly Label sizeLabel;
    private readonly TrackBar sizeSlider;
    private readonly Button previous;
    private readonly Button next;
    private readonly Button showAllButton;
    private readonly Action openSettings;
    private readonly Action openLegacyMenu;
    private readonly Action<int> setAvatarHeight;
    private readonly Func<string, string, bool> submitChat;
    private readonly System.Windows.Forms.Timer responseWatchdog = new() { Interval = 120000 };
    private string? awaitingId;
    private bool showAll;
    private bool adjustingSlider;
    private int currentPage;

    public ChatPanel(Action settings, Action menu, Action<int> setHeight,
                     Func<int> getHeight, Func<string> getMode,
                     Func<string, string, bool> submit)
    {
        openSettings = settings;
        openLegacyMenu = menu;
        setAvatarHeight = setHeight;
        submitChat = submit;

        Text = "Satou · Companion";
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        FormBorderStyle = FormBorderStyle.FixedToolWindow;
        MaximizeBox = false;
        MinimizeBox = false;
        MinimumSize = new Size(420, 430);
        Size = new Size(450, 468);
        BackColor = Background;
        ForeColor = Foreground;
        Font = new Font("Segoe UI", 9.5f);
        Padding = new Padding(12);

        var layout = new TableLayoutPanel
        {
            Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 6,
            BackColor = Background, Margin = Padding.Empty, Padding = Padding.Empty,
        };
        layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 44));   // title / actions
        layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));  // current answer
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 42));  // history arrows
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 44));  // volume slider
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 27));  // status
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 42));  // text prompt
        Controls.Add(layout);

        var header = new TableLayoutPanel
        {
            Dock = DockStyle.Fill, ColumnCount = 3, BackColor = Background,
            Margin = Padding.Empty,
        };
        header.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        header.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 43));
        header.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 43));
        header.Controls.Add(new Label
        {
            Text = "Satou", Font = new Font("Segoe UI", 13f, FontStyle.Bold),
            ForeColor = Foreground, TextAlign = ContentAlignment.MiddleLeft,
            Dock = DockStyle.Fill,
        }, 0, 0);
        header.Controls.Add(MakeButton("⚙", (_, _) => openSettings()), 1, 0);
        header.Controls.Add(MakeButton("⋯", (_, _) => openLegacyMenu()), 2, 0);
        layout.Controls.Add(header, 0, 0);

        conversation = new RichTextBox
        {
            Dock = DockStyle.Fill, BorderStyle = BorderStyle.None,
            ReadOnly = true, BackColor = Surface, ForeColor = Foreground,
            Font = new Font("Segoe UI", 10f), WordWrap = true,
            DetectUrls = false, Margin = new Padding(0, 7, 0, 7),
            TabStop = false, ShortcutsEnabled = true,
        };
        layout.Controls.Add(conversation, 0, 1);

        var navigation = new TableLayoutPanel
        {
            Dock = DockStyle.Fill, ColumnCount = 4, BackColor = Background,
            Margin = Padding.Empty,
        };
        navigation.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 42));
        navigation.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        navigation.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 42));
        navigation.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 94));
        previous = MakeButton("‹", (_, _) => MovePage(-1));
        next = MakeButton("›", (_, _) => MovePage(+1));
        pageIndicator = new Label
        {
            Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleCenter,
            ForeColor = Muted, Text = "0 / 0",
        };
        showAllButton = MakeButton("Show All", (_, _) =>
        {
            showAll = !showAll;
            RenderConversation();
        });
        navigation.Controls.Add(previous, 0, 0);
        navigation.Controls.Add(pageIndicator, 1, 0);
        navigation.Controls.Add(next, 2, 0);
        navigation.Controls.Add(showAllButton, 3, 0);
        layout.Controls.Add(navigation, 0, 2);

        // Slider behaves like a volume control. No grip on the chibi window.
        var sizeRow = new TableLayoutPanel
        {
            Dock = DockStyle.Fill, ColumnCount = 4, Margin = Padding.Empty,
            BackColor = Background,
        };
        sizeRow.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 38));
        sizeRow.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        sizeRow.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 38));
        sizeRow.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 62));
        sizeRow.Controls.Add(MakeButton("−", (_, _) => AdjustSize(-20)), 0, 0);
        sizeSlider = new TrackBar
        {
            Dock = DockStyle.Fill, TickStyle = TickStyle.None,
            AutoSize = false, Height = 31, SmallChange = 10,
            LargeChange = 20, BackColor = Background,
            Minimum = 80, Maximum = 600, Margin = new Padding(2, 3, 2, 3),
        };
        sizeSlider.ValueChanged += (_, _) =>
        {
            if (!adjustingSlider) setAvatarHeight(sizeSlider.Value);
        };
        sizeRow.Controls.Add(sizeSlider, 1, 0);
        sizeRow.Controls.Add(MakeButton("+", (_, _) => AdjustSize(+20)), 2, 0);
        sizeLabel = new Label
        {
            Dock = DockStyle.Fill, ForeColor = Muted,
            TextAlign = ContentAlignment.MiddleRight, Text = "200 px",
        };
        sizeRow.Controls.Add(sizeLabel, 3, 0);
        layout.Controls.Add(sizeRow, 0, 3);

        status = new Label
        {
            Dock = DockStyle.Fill, ForeColor = Muted,
            TextAlign = ContentAlignment.MiddleLeft,
            Text = "Local chat · perintah tool tidak tersedia",
            AutoEllipsis = true,
        };
        layout.Controls.Add(status, 0, 4);

        var composer = new TableLayoutPanel
        {
            Dock = DockStyle.Fill, ColumnCount = 2, Margin = Padding.Empty,
        };
        composer.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        composer.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 78));
        input = new TextBox
        {
            Dock = DockStyle.Fill, BorderStyle = BorderStyle.FixedSingle,
            MaxLength = 500, PlaceholderText = "Tanya Satou...",
            BackColor = Surface, ForeColor = Foreground, Margin = new Padding(0, 8, 8, 4),
        };
        input.KeyDown += (_, args) =>
        {
            if (args.KeyCode != Keys.Enter) return;
            args.SuppressKeyPress = true;
            SendCurrent();
        };
        send = MakeButton("Kirim", (_, _) => SendCurrent());
        composer.Controls.Add(input, 0, 0);
        composer.Controls.Add(send, 1, 0);
        layout.Controls.Add(composer, 0, 5);

        responseWatchdog.Tick += (_, _) =>
        {
            responseWatchdog.Stop();
            if (awaitingId == null) return;
            var id = awaitingId;
            ShowAnswer(id, "Tidak ada jawaban dari backend. Periksa koneksi "
                + "avatar lalu restart mode --voice --avatar.", true);
        };
        NotifyAvatarSize(getMode(), getHeight());
        RenderConversation();

        FormClosing += (_, args) =>
        {
            if (args.CloseReason == CloseReason.UserClosing)
            {
                args.Cancel = true;
                Hide();
            }
        };
        FormClosed += (_, _) =>
        {
            responseWatchdog.Dispose();
            messageFont.Dispose();
            headingFont.Dispose();
        };
    }

    private static Button MakeButton(string text, EventHandler handler)
    {
        var result = new Button
        {
            Text = text, Dock = DockStyle.Fill, FlatStyle = FlatStyle.Flat,
            BackColor = Surface, ForeColor = Foreground,
            Font = new Font("Segoe UI", 9.5f), TabStop = false,
            Cursor = Cursors.Hand, Margin = new Padding(2, 3, 2, 3),
        };
        result.FlatAppearance.BorderSize = 0;
        result.Click += handler;
        return result;
    }

    private void AdjustSize(int delta)
    {
        var value = Math.Clamp(sizeSlider.Value + delta,
                               sizeSlider.Minimum, sizeSlider.Maximum);
        setAvatarHeight(value);
    }

    public void NotifyAvatarSize(string mode, int height)
    {
        var low = mode == "full" ? 300 : 80;
        var high = mode == "full" ? 900 : 600;
        adjustingSlider = true;
        try
        {
            sizeSlider.Minimum = low;
            sizeSlider.Maximum = high;
            sizeSlider.Value = Math.Clamp(height, low, high);
            sizeLabel.Text = sizeSlider.Value + " px";
        }
        finally { adjustingSlider = false; }
    }

    private void MovePage(int direction)
    {
        if (showAll || turns.Count == 0) return;
        currentPage = Math.Clamp(currentPage + direction, 0, turns.Count - 1);
        RenderConversation();
    }

    private void RenderConversation()
    {
        conversation.Clear();
        if (turns.Count == 0)
        {
            AddLine("Mulai percakapan", Accent, true);
            AddLine("Tulis pertanyaan untuk Satou. Satu pasangan chat "
                    + "ditampilkan setiap halaman.", Muted);
        }
        else if (showAll)
        {
            for (var i = 0; i < turns.Count; i++)
            {
                AddTurn(turns[i], i);
                if (i != turns.Count - 1) AddLine("────────────", Muted);
            }
        }
        else
        {
            currentPage = Math.Clamp(currentPage, 0, turns.Count - 1);
            AddTurn(turns[currentPage], currentPage);
        }
        var count = turns.Count;
        pageIndicator.Text = showAll ? $"{count} chat · semua"
            : count == 0 ? "0 / 0" : $"{currentPage + 1} / {count}";
        previous.Enabled = !showAll && count > 0 && currentPage > 0;
        next.Enabled = !showAll && count > 0 && currentPage < count - 1;
        showAllButton.Text = showAll ? "1 Chat" : "Show All";
        conversation.SelectionStart = 0;
        conversation.ScrollToCaret();
    }

    private void AddTurn(ChatTurn turn, int index)
    {
        AddLine($"KAMU · {index + 1}", Accent, true);
        AddLine(turn.Question, Foreground);
        AddLine("", Muted);
        AddLine("SATOU", turn.IsError ? Color.FromArgb(232, 150, 160) : Accent, true);
        AddLine(turn.Answer, Foreground);
        AddLine("", Muted);
    }

    private void AddLine(string value, Color color, bool bold = false)
    {
        conversation.SelectionStart = conversation.TextLength;
        conversation.SelectionLength = 0;
        conversation.SelectionColor = color;
        conversation.SelectionFont = bold ? headingFont : messageFont;
        conversation.AppendText(value + Environment.NewLine);
    }

    private void SendCurrent()
    {
        if (awaitingId != null) return;
        var question = input.Text.Trim();
        if (question.Length == 0) return;
        if (question.StartsWith('/') || question.StartsWith('!') ||
            Encoding.UTF8.GetByteCount(question) > 1400 ||
            question.Any(char.IsControl))
        {
            status.Text = "Perintah /, ! dan karakter kontrol ditolak.";
            return;
        }
        var id = "chat-" + Guid.NewGuid().ToString("N");
        if (!submitChat(id, question))
        {
            status.Text = "Chat perlu mode --voice --avatar.";
            return;
        }
        awaitingId = id;
        input.Clear();
        input.Enabled = false;
        send.Enabled = false;
        responseWatchdog.Start();
        if (turns.Count >= MaxVisibleTurns) turns.RemoveAt(0);
        turns.Add(new ChatTurn { Id = id, Question = question });
        currentPage = turns.Count - 1;
        showAll = false;
        status.Text = "Memproses pertanyaan...";
        RenderConversation();
    }

    public void ShowAnswer(string requestId, string answer, bool isError)
    {
        var turn = turns.FirstOrDefault(x => x.Id == requestId);
        if (turn == null) return;
        turn.Answer = answer;
        turn.IsError = isError;
        if (awaitingId == requestId)
        {
            responseWatchdog.Stop();
            awaitingId = null;
            input.Enabled = true;
            send.Enabled = true;
            status.Text = isError ? "Permintaan gagal." : "Siap untuk pertanyaan berikutnya";
            if (Visible) input.Focus();
        }
        RenderConversation();
    }

    public void ShowNear(Form avatar)
    {
        var area = Screen.FromControl(avatar).WorkingArea;
        var preferred = avatar.Left > area.Left + Width + 16
            ? avatar.Left - Width - 12 : avatar.Right + 12;
        var x = Math.Clamp(preferred, area.Left, Math.Max(area.Left, area.Right - Width));
        var y = Math.Clamp(avatar.Top, area.Top, Math.Max(area.Top, area.Bottom - Height));
        Location = new Point(x, y);
        TopMost = avatar.TopMost;
        if (!Visible) Show(avatar);
        BringToFront();
        input.Focus();
    }
}
