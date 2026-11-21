using System;
using System.Drawing;
using System.Linq;
using System.Text;
using System.Windows.Forms;

namespace Satou.Desktop;

/// <summary>
/// Right-click companion panel. In voice+avatar mode it can send short
/// local-model questions; it never speaks tool, shell or permission protocols.
/// Chat transcript is ephemeral UI state and is not saved by this panel.
/// </summary>
internal sealed class ChatPanel : Form
{
    private readonly RichTextBox transcript;
    private readonly TextBox input;
    private readonly Button send;
    private readonly Label state;
    private readonly Action openSettings;
    private readonly Action openMore;
    private readonly Action<int> resizeAvatar;
    private readonly Func<string, string, bool> submitChat;
    private string? waitingFor;

    public ChatPanel(Action settings, Action openMenu, Action<int> resize,
                     Func<string, string, bool> submit)
    {
        openSettings = settings;
        openMore = openMenu;
        resizeAvatar = resize;
        submitChat = submit;

        Text = "Satou — Chat";
        MinimumSize = new Size(340, 365);
        Size = new Size(430, 510);
        StartPosition = FormStartPosition.Manual;
        ShowInTaskbar = false;
        BackColor = Color.FromArgb(27, 31, 42);
        ForeColor = Color.FromArgb(241, 242, 250);
        Font = new Font("Segoe UI", 10f);
        FormBorderStyle = FormBorderStyle.SizableToolWindow;

        var frame = new TableLayoutPanel {
            Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 4,
            Padding = new Padding(11),
        };
        frame.RowStyles.Add(new RowStyle(SizeType.Absolute, 45));
        frame.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        frame.RowStyles.Add(new RowStyle(SizeType.Absolute, 32));
        frame.RowStyles.Add(new RowStyle(SizeType.Absolute, 50));
        Controls.Add(frame);

        var top = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 5 };
        top.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        for (var i = 0; i < 4; i++)
            top.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 43));
        top.Controls.Add(new Label {
            Text = "Satou · Companion Chat", Dock = DockStyle.Fill,
            TextAlign = ContentAlignment.MiddleLeft,
            ForeColor = Color.White, Font = new Font("Segoe UI", 11f, FontStyle.Bold),
        }, 0, 0);
        var minus = new Button { Text = "−", Dock = DockStyle.Fill };
        minus.Click += (_, _) => resizeAvatar(-20);
        var plus = new Button { Text = "+", Dock = DockStyle.Fill };
        plus.Click += (_, _) => resizeAvatar(20);
        var settingsButton = new Button { Text = "⚙", Dock = DockStyle.Fill };
        settingsButton.Click += (_, _) => openSettings();
        var moreButton = new Button { Text = "⋯", Dock = DockStyle.Fill };
        moreButton.Click += (_, _) => openMore();
        top.Controls.Add(minus, 1, 0);
        top.Controls.Add(plus, 2, 0);
        top.Controls.Add(settingsButton, 3, 0);
        top.Controls.Add(moreButton, 4, 0);
        frame.Controls.Add(top, 0, 0);

        transcript = new RichTextBox {
            Dock = DockStyle.Fill, ReadOnly = true, WordWrap = true,
            BorderStyle = BorderStyle.None, BackColor = Color.FromArgb(37, 41, 55),
            ForeColor = Color.White, Font = new Font("Segoe UI", 10f),
            DetectUrls = false,
        };
        transcript.Text = "Satou\nKetik pertanyaan untuk model lokal. " +
                          "Panel ini tidak menjalankan tools atau cloud.\n\n";
        frame.Controls.Add(transcript, 0, 1);

        state = new Label {
            Dock = DockStyle.Fill, Text = "Ready · Drag handle di pojok kanan bawah untuk resize",
            TextAlign = ContentAlignment.MiddleLeft,
            ForeColor = Color.FromArgb(154, 168, 197),
            AutoEllipsis = true,
            Font = new Font("Segoe UI", 8.5f),
        };
        frame.Controls.Add(state, 0, 2);

        var bottom = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 2 };
        bottom.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        bottom.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 82));
        input = new TextBox {
            Dock = DockStyle.Fill, PlaceholderText = "Tanya Satou...",
            MaxLength = 500, Multiline = false,
        };
        input.KeyDown += (_, e) => {
            if (e.KeyCode == Keys.Enter && !e.Shift) {
                e.SuppressKeyPress = true;
                SendCurrent();
            }
        };
        send = new Button { Text = "Kirim", Dock = DockStyle.Fill };
        send.Click += (_, _) => SendCurrent();
        bottom.Controls.Add(input, 0, 0);
        bottom.Controls.Add(send, 1, 0);
        frame.Controls.Add(bottom, 0, 3);

        FormClosing += (_, e) => {
            if (e.CloseReason == CloseReason.UserClosing) {
                e.Cancel = true;
                Hide();
            }
        };
    }

    private void Append(string speaker, string message)
    {
        transcript.SelectionStart = transcript.TextLength;
        transcript.SelectionLength = 0;
        transcript.SelectionColor = speaker == "Kamu"
            ? Color.FromArgb(133, 198, 255)
            : Color.FromArgb(218, 226, 241);
        transcript.AppendText(speaker + "\n" + message + "\n\n");
        transcript.SelectionColor = transcript.ForeColor;
        transcript.ScrollToCaret();
    }

    private void SendCurrent()
    {
        if (waitingFor != null) return;
        var question = input.Text.Trim();
        if (question.Length == 0) return;
        if (question.StartsWith('/') || question.StartsWith('!') ||
            Encoding.UTF8.GetByteCount(question) > 1400 ||
            question.Any(char.IsControl))
        {
            state.Text = "Hanya pertanyaan biasa. Perintah /, ! dan karakter kontrol ditolak.";
            return;
        }
        var id = "chat-" + Guid.NewGuid().ToString("N");
        if (!submitChat(id, question)) {
            state.Text = "Mode chat GUI memerlukan python main.py --voice --avatar.";
            return;
        }
        waitingFor = id;
        send.Enabled = false;
        input.Enabled = false;
        input.Text = "";
        Append("Kamu", question);
        state.Text = "Memproses pertanyaan...";
    }

    public void ShowAnswer(string requestId, string answer, bool isError)
    {
        if (waitingFor != requestId) return;
        waitingFor = null;
        input.Enabled = true;
        send.Enabled = true;
        Append(isError ? "Satou · info" : "Satou", answer);
        state.Text = isError ? "Permintaan tidak diproses." : "Selesai";
        input.Focus();
    }

    public void ShowNear(Form avatar)
    {
        var work = Screen.FromControl(avatar).WorkingArea;
        var x = avatar.Left >= work.Left + Width + 16
            ? avatar.Left - Width - 12
            : avatar.Right + 12;
        var y = Math.Clamp(avatar.Top, work.Top, Math.Max(work.Top, work.Bottom - Height));
        x = Math.Clamp(x, work.Left, Math.Max(work.Left, work.Right - Width));
        Location = new Point(x, y);
        TopMost = avatar.TopMost;
        if (!Visible) Show(avatar);
        BringToFront();
        input.Focus();
    }
}
