namespace Satou.Desktop;

internal sealed class CapriExitDialog : Form
{
    internal CapriExitDialog()
    {
        var theme = SettingsVisualTheme.ForPack("capri-desktop");
        Text = "Capri";
        FormBorderStyle = FormBorderStyle.FixedDialog;
        StartPosition = FormStartPosition.CenterScreen;
        ShowInTaskbar = false;
        TopMost = true;
        MaximizeBox = false;
        MinimizeBox = false;
        AutoScaleMode = AutoScaleMode.Dpi;
        ClientSize = new Size(406, 184);
        BackColor = theme.Background;
        ForeColor = theme.Foreground;
        Padding = new Padding(20, 14, 20, 16);

        var layout = new TableLayoutPanel {
            Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 3,
            Margin = Padding.Empty
        };
        layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 43));
        layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        layout.RowStyles.Add(new RowStyle(SizeType.Absolute, 40));

        layout.Controls.Add(new Label {
            Text = "Keluar dari Capri?",
            Dock = DockStyle.Fill,
            Margin = Padding.Empty,
            ForeColor = theme.Foreground,
            Font = new Font(Font.FontFamily, 17f, FontStyle.Bold),
            TextAlign = ContentAlignment.MiddleLeft
        }, 0, 0);
        layout.Controls.Add(new Label {
            Text = "Avatar akan ditutup dan sesi suara yang aktif akan berhenti.",
            Dock = DockStyle.Fill,
            Margin = new Padding(0, 2, 0, 13),
            Padding = new Padding(12, 0, 12, 0),
            BackColor = theme.Surface,
            ForeColor = theme.Foreground,
            TextAlign = ContentAlignment.MiddleLeft
        }, 0, 1);

        var actions = new FlowLayoutPanel {
            Dock = DockStyle.Fill,
            FlowDirection = FlowDirection.RightToLeft,
            WrapContents = false,
            Margin = Padding.Empty
        };
        var cancel = MakeButton("Batal", DialogResult.Cancel, theme.Surface,
            theme.Foreground, theme.Border, 0);
        var exit = MakeButton("Keluar", DialogResult.OK, theme.Accent,
            theme.Background, theme.Accent, 1);
        exit.Margin = new Padding(8, 0, 0, 0);
        actions.Controls.Add(exit);
        actions.Controls.Add(cancel);
        layout.Controls.Add(actions, 0, 2);
        Controls.Add(layout);

        AcceptButton = cancel;
        CancelButton = cancel;
        Shown += (_, _) => cancel.Select();
    }

    private static Button MakeButton(string text, DialogResult result,
        Color background, Color foreground, Color border, int tabIndex)
    {
        var button = new Button {
            Text = text, DialogResult = result, TabIndex = tabIndex,
            Size = new Size(104, 38), Margin = Padding.Empty,
            BackColor = background, ForeColor = foreground,
            FlatStyle = FlatStyle.Flat, UseVisualStyleBackColor = false,
            Cursor = Cursors.Hand
        };
        button.FlatAppearance.BorderColor = border;
        return button;
    }
}
