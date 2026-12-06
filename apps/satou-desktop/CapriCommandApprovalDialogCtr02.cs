using System;
using System.Drawing;
using System.Windows.Forms;

namespace Satou.Desktop;

/// <summary>
/// Local, modal, single-request approval. No standing grant or remember option.
/// Closing, Escape, or timeout is denial.
/// </summary>
internal sealed class CapriCommandApprovalDialogCtr02 : Form
{
    private readonly Label countdown;
    private readonly System.Windows.Forms.Timer expiryTimer = new() { Interval = 1000 };
    private int remaining;

    private CapriCommandApprovalDialogCtr02(CapriCommandApprovalPrompt prompt)
    {
        remaining = prompt.ExpiresIn;
        Text = "Capri · Persetujuan tindakan lokal";
        FormBorderStyle = FormBorderStyle.FixedDialog;
        StartPosition = FormStartPosition.CenterParent;
        MaximizeBox = false;
        MinimizeBox = false;
        ShowInTaskbar = false;
        ClientSize = new Size(560, 360);
        BackColor = Color.FromArgb(19, 23, 33);
        ForeColor = Color.FromArgb(235, 239, 247);
        Font = new Font("Segoe UI", 9F, FontStyle.Regular);

        var heading = new Label {
            Text = prompt.ApprovalMode == "plan"
                ? "TINJAU RENCANA CAPRI"
                : "TINJAU TINDAKAN CAPRI",
            AutoSize = false, Location = new Point(24, 20),
            Size = new Size(510, 30), Font = new Font("Segoe UI Semibold", 14F),
            ForeColor = Color.FromArgb(242, 75, 153),
        };
        var warning = new Label {
            Text = "Persetujuan ini hanya berlaku untuk satu permintaan yang ditampilkan. " +
                   "Tidak ada izin berulang yang dibuat.",
            AutoSize = false, Location = new Point(24, 58),
            Size = new Size(510, 42), ForeColor = Color.FromArgb(190, 198, 213),
        };
        var details = new TableLayoutPanel {
            Location = new Point(24, 110), Size = new Size(510, 160),
            ColumnCount = 2, RowCount = 4, BackColor = Color.FromArgb(29, 34, 47),
            Padding = new Padding(12),
        };
        details.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 132));
        details.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        for (int i = 0; i < 4; i++)
            details.RowStyles.Add(new RowStyle(SizeType.Percent, 25));
        AddDetail(details, 0, "Perintah", prompt.ToolId);
        AddDetail(details, 1, "Target", prompt.ScopeKey);
        AddDetail(details, 2, "Jenis scope", prompt.ScopeKind);
        AddDetail(details, 3, "Mode izin", prompt.ApprovalMode == "plan"
            ? "Rencana terbatas" : prompt.ApprovalMode == "fresh"
                ? "Persetujuan baru" : "Satu tindakan");
        var request = new Label {
            Text = "ID permintaan: " + prompt.CommandRequestId,
            AutoSize = false, Location = new Point(24, 280),
            Size = new Size(510, 22), ForeColor = Color.FromArgb(145, 155, 174),
        };
        countdown = new Label {
            Text = "Kedaluwarsa dalam " + remaining + " detik",
            AutoSize = false, Location = new Point(24, 306),
            Size = new Size(220, 22), ForeColor = Color.FromArgb(235, 181, 92),
        };
        var cancel = new Button {
            Text = "BATAL", DialogResult = DialogResult.Cancel,
            Location = new Point(304, 322), Size = new Size(104, 30),
            FlatStyle = FlatStyle.Flat, BackColor = Color.FromArgb(48, 54, 68),
            ForeColor = Color.White, UseVisualStyleBackColor = false,
        };
        var approve = new Button {
            Text = "IZINKAN SEKALI", DialogResult = DialogResult.Yes,
            Location = new Point(416, 322), Size = new Size(118, 30),
            FlatStyle = FlatStyle.Flat, BackColor = Color.FromArgb(71, 83, 125),
            ForeColor = Color.White, UseVisualStyleBackColor = false,
        };
        cancel.FlatAppearance.BorderColor = Color.FromArgb(75, 84, 101);
        approve.FlatAppearance.BorderColor = Color.FromArgb(116, 128, 178);
        Controls.AddRange(new Control[] { heading, warning, details, request, countdown, cancel, approve });
        AcceptButton = approve;
        CancelButton = cancel;

        expiryTimer.Tick += (_, _) => {
            remaining--;
            countdown.Text = remaining > 0
                ? "Kedaluwarsa dalam " + remaining + " detik"
                : "Waktu habis · permintaan dibatalkan";
            if (remaining <= 0) {
                expiryTimer.Stop();
                DialogResult = DialogResult.Cancel;
                Close();
            }
        };
        Shown += (_, _) => expiryTimer.Start();
        FormClosed += (_, _) => expiryTimer.Stop();
    }

    internal static bool Confirm(IWin32Window owner, CapriCommandApprovalPrompt prompt)
    {
        using var dialog = new CapriCommandApprovalDialogCtr02(prompt);
        return dialog.ShowDialog(owner) == DialogResult.Yes;
    }

    private static void AddDetail(TableLayoutPanel panel, int row, string title, string value)
    {
        panel.Controls.Add(new Label {
            Text = title, Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft,
            ForeColor = Color.FromArgb(153, 164, 184), AutoEllipsis = true,
        }, 0, row);
        panel.Controls.Add(new Label {
            Text = value, Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft,
            ForeColor = Color.FromArgb(239, 242, 249), AutoEllipsis = true,
        }, 1, row);
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing) expiryTimer.Dispose();
        base.Dispose(disposing);
    }
}
