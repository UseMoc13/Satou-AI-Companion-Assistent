using System;
using System.Drawing;
using System.Windows.Forms;

namespace Satou.Desktop;

internal static class CapriCommandPresetLayoutNameDialog
{
    internal static string? Prompt(
        string caption,
        string initial,
        DockVisualStyle palette,
        Func<string, string?> validate)
    {
        using var dialog = new Form {
            Text = caption,
            FormBorderStyle = FormBorderStyle.FixedDialog,
            StartPosition = FormStartPosition.CenterScreen,
            ShowInTaskbar = false,
            MinimizeBox = false,
            MaximizeBox = false,
            TopMost = true,
            ClientSize = new Size(360, 148),
            BackColor = palette.ShellBase,
            ForeColor = palette.Text,
            Font = SystemFonts.MessageBoxFont
        };

        var heading = new Label {
            Text = "Nama layout (maksimal 32 karakter)",
            Left = 14,
            Top = 12,
            Width = 332,
            Height = 22,
            TextAlign = ContentAlignment.MiddleLeft,
            ForeColor = palette.Text,
            BackColor = palette.ShellBase
        };
        var input = new TextBox {
            Left = 14,
            Top = 39,
            Width = 332,
            Height = 28,
            MaxLength = 32,
            BorderStyle = BorderStyle.FixedSingle,
            BackColor = palette.NamePlate,
            ForeColor = palette.Text,
            Text = initial
        };
        var error = new Label {
            Left = 14,
            Top = 70,
            Width = 332,
            Height = 22,
            TextAlign = ContentAlignment.MiddleLeft,
            ForeColor = Color.IndianRed,
            BackColor = palette.ShellBase,
            AutoEllipsis = true
        };
        var cancel = new Button {
            Text = "Batal",
            Left = 168,
            Top = 105,
            Width = 82,
            Height = 30,
            DialogResult = DialogResult.Cancel,
            FlatStyle = FlatStyle.Flat,
            UseVisualStyleBackColor = false,
            BackColor = palette.NamePlate,
            ForeColor = palette.Text,
            Cursor = Cursors.Hand
        };
        var save = new Button {
            Text = "Simpan",
            Left = 260,
            Top = 105,
            Width = 86,
            Height = 30,
            FlatStyle = FlatStyle.Flat,
            UseVisualStyleBackColor = false,
            BackColor = palette.ButtonFill,
            ForeColor = palette.Text,
            Cursor = Cursors.Hand
        };
        foreach (var button in new[] { cancel, save })
        {
            button.FlatAppearance.BorderSize = 1;
            button.FlatAppearance.BorderColor = palette.ButtonBorder;
            button.FlatAppearance.MouseOverBackColor = palette.ButtonHover;
        }

        save.Click += (_, _) => {
            string value = input.Text.Trim();
            string? problem = validate(value);
            if (problem != null)
            {
                error.Text = problem;
                input.Focus();
                input.SelectAll();
                return;
            }
            dialog.Tag = value;
            dialog.DialogResult = DialogResult.OK;
            dialog.Close();
        };
        dialog.Shown += (_, _) => {
            input.Focus();
            input.SelectAll();
        };
        dialog.Controls.AddRange(new Control[] {
            heading, input, error, cancel, save
        });
        dialog.AcceptButton = save;
        dialog.CancelButton = cancel;

        return dialog.ShowDialog() == DialogResult.OK
            ? dialog.Tag as string
            : null;
    }
}
