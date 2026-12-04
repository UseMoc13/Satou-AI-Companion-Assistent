using System;
using System.Drawing;
using System.Windows.Forms;

namespace Satou.Desktop;

/// <summary>
/// A lightweight model-console surface in the common tab workspace.
/// This is NOT cmd.exe/PowerShell and never executes OS commands locally.
/// Its input uses the same authoritative, gated chat.submit IPC as ChatPanel.
/// </summary>
internal sealed class WorkspaceTerminalPage : UserControl
{
    private static readonly Color Surface = Color.FromArgb(18, 21, 28);
    private readonly Func<string, string, bool> submit;
    private readonly RichTextBox transcript = new();
    private readonly TextBox input = new();
    private readonly Button send = new();
    private readonly Label connectionStatus = new();
    private string? pending;
    private readonly System.Windows.Forms.Timer responseWatchdog = new() { Interval = 120000 };
    private const int MaxHistoryChars = 50_000;

    internal WorkspaceTerminalPage(Func<string, string, bool> submit)
    {
        this.submit = submit;
        responseWatchdog.Tick += (_, _) => {
            responseWatchdog.Stop();
            if (pending == null) return;
            pending = null;
            AppendLine("[Tidak ada respons dari backend. Periksa koneksi dan coba lagi.]");
            connectionStatus.Text = "CONSOLE  ·  Koneksi tidak merespons";
            input.Enabled = true;
            send.Enabled = true;
        };
        Dock = DockStyle.Fill;
        BackColor = Surface;
        ForeColor = Color.FromArgb(222, 227, 237);
        Font = new Font("Segoe UI", 9f);

        var layout = new TableLayoutPanel {
            Dock = DockStyle.Fill,
            RowCount = 3, ColumnCount = 1,
            Padding = new Padding(17, 15, 17, 14)
        };
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 39));
        layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 49));

        connectionStatus.Text = "CONSOLE  ·  Model lokal";
        connectionStatus.Dock = DockStyle.Fill;
        connectionStatus.ForeColor = Color.FromArgb(151, 163, 181);
        connectionStatus.TextAlign = ContentAlignment.MiddleLeft;
        connectionStatus.Font = new Font("Segoe UI", 9.2f);
        transcript.Dock = DockStyle.Fill;
        transcript.ReadOnly = true;
        transcript.BorderStyle = BorderStyle.None;
        transcript.BackColor = Surface;
        transcript.ForeColor = ForeColor;
        transcript.Font = new Font("Cascadia Mono", 10.2f);
        transcript.DetectUrls = false;
        transcript.ScrollBars = RichTextBoxScrollBars.Vertical;
        transcript.TabStop = false;

        var bottom = new TableLayoutPanel {
            Dock = DockStyle.Fill, ColumnCount = 2, RowCount = 1,
            BackColor = Surface
        };
        bottom.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        bottom.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 70));

        input.Dock = DockStyle.Fill;
        input.BorderStyle = BorderStyle.FixedSingle;
        input.BackColor = Color.FromArgb(35, 40, 52);
        input.ForeColor = ForeColor;
        input.PlaceholderText = "Tanya Satou atau Capri...";
        input.Font = new Font("Segoe UI", 10f);
        input.KeyDown += (_, e) => {
            if (e.KeyCode != Keys.Enter) return;
            e.SuppressKeyPress = true;
            SendInput();
        };

        send.Text = "Kirim";
        send.Dock = DockStyle.Fill;
        send.FlatStyle = FlatStyle.Flat;
        send.FlatAppearance.BorderSize = 0;
        send.BackColor = Color.FromArgb(49, 56, 72);
        send.ForeColor = ForeColor;
        send.Click += (_, _) => SendInput();

        bottom.Controls.Add(input, 0, 0);
        bottom.Controls.Add(send, 1, 0);
        layout.Controls.Add(connectionStatus, 0, 0);
        layout.Controls.Add(transcript, 0, 1);
        layout.Controls.Add(bottom, 0, 2);
        Controls.Add(layout);
        AppendLine("Ketik pesan untuk memulai percakapan.");
    }

    private void SendInput()
    {
        if (IsDisposed || pending != null) return;
        string question = input.Text.Trim();
        if (question.Length == 0) return;
        if (question.Length > 500) {
            AppendLine("[Input terlalu panjang; batas 500 karakter.]");
            return;
        }
        if (question.StartsWith("/") && question is not ("/tools" or "/tools --json")) {
            AppendLine("[Gunakan /tools untuk melihat katalog. Tool lain memerlukan palette dan persetujuan backend.]");
            return;
        }
        if (question.StartsWith("!")) {
            AppendLine("[Console model tidak menjalankan perintah shell.]");
            return;
        }
        // Python's authoritative _REQUEST_ID validator requires ^chat-...
        string id = "chat-ws-" + Guid.NewGuid().ToString("N");
        if (!submit(id, question)) {
            connectionStatus.Text = "CONSOLE  ·  Koneksi tidak tersedia";
            AppendLine("[Koneksi chat tidak tersedia atau sesi sedang terkunci.]");
            return;
        }
        pending = id;
        responseWatchdog.Start();
        connectionStatus.Text = "CONSOLE  ·  Memproses...";
        AppendLine("Kamu > " + question);
        input.Clear();
        input.Enabled = false;
        send.Enabled = false;
    }

    internal void ApplyReply(string requestId, string answer, bool error)
    {
        if (IsDisposed || pending != requestId) return;
        pending = null;
        responseWatchdog.Stop();
        connectionStatus.Text = error ? "CONSOLE  ·  Ada kesalahan" : "CONSOLE  ·  Siap";
        AppendLine((error ? "Kesalahan > " : "Satou > ") + answer);
        AppendLine("");
        input.Enabled = true;
        send.Enabled = true;
        if (Visible) input.Focus();
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing) responseWatchdog.Dispose();
        base.Dispose(disposing);
    }

    private void AppendLine(string value)
    {
        if (IsDisposed) return;
        transcript.AppendText(value + Environment.NewLine);
        if (transcript.TextLength > MaxHistoryChars) {
            transcript.Select(0, transcript.TextLength - MaxHistoryChars);
            transcript.SelectedText = "";
        }
        transcript.SelectionStart = transcript.TextLength;
        transcript.ScrollToCaret();
    }
}
