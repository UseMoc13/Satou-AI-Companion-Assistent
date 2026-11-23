using System;
using System.Drawing;
using System.IO;
using System.Windows.Forms;

namespace Satou.Desktop;

internal sealed class CalendarDraftForm : Form
{
    private readonly TextBox title = new() { MaxLength = 120 };
    private readonly DateTimePicker day = new() { Format = DateTimePickerFormat.Short, ShowCheckBox = true };
    private readonly DateTimePicker time = new() {
        Format = DateTimePickerFormat.Custom, CustomFormat = "HH:mm", ShowUpDown = true, ShowCheckBox = true,
    };
    private readonly NumericUpDown duration = new() { Minimum = 5, Maximum = 1440, Value = 30 };

    internal CalendarDraftForm(CalendarRequest? request)
    {
        Text = "Buat jadwal";
        StartPosition = FormStartPosition.CenterParent;
        AutoScaleMode = AutoScaleMode.Dpi;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        ShowInTaskbar = MaximizeBox = MinimizeBox = false;
        ClientSize = new Size(386, 205);
        title.Text = request?.Title ?? "";
        if (request?.Day is { } date) day.Value = date.ToDateTime(TimeOnly.MinValue);
        if (request?.Time is { } clock) time.Value = DateTime.Today.Add(clock.ToTimeSpan());
        day.Checked = request?.Day.HasValue == true;
        time.Checked = request?.Time.HasValue == true;
        var form = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 2, Padding = new Padding(12) };
        form.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        form.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        Controls.Add(form);
        void AddField(string label, Control control)
        {
            form.Controls.Add(new Label { Text = label, AutoSize = true, Anchor = AnchorStyles.Left });
            control.AccessibleName = label;
            control.Dock = DockStyle.Fill;
            form.Controls.Add(control);
        }
        AddField("Judul acara", title);
        AddField("Tanggal lokal", day);
        AddField("Jam lokal", time);
        AddField("Durasi (menit)", duration);

        var hint = new Label { Text = "Simpan berkas .ics untuk diimpor ke kalender pilihanmu.", AutoSize = true };
        form.Controls.Add(hint);
        form.SetColumnSpan(hint, 2);
        var buttons = new FlowLayoutPanel {
            Dock = DockStyle.Fill, AutoSize = true, FlowDirection = FlowDirection.RightToLeft,
        };
        var save = new Button { Text = "Simpan .ics", AutoSize = true };
        var close = new Button { Text = "Batal", DialogResult = DialogResult.Cancel, AutoSize = true };
        buttons.Controls.Add(save);
        buttons.Controls.Add(close);
        form.Controls.Add(buttons);
        form.SetColumnSpan(buttons, 2);
        AcceptButton = save;
        CancelButton = close;
        save.Click += (_, _) => SaveDraft();
    }

    private void SaveDraft()
    {
        try
        {
            if (!day.Checked || !time.Checked)
                throw new ArgumentException("Centang tanggal dan jam acara, lalu periksa nilainya.");
            var clock = time.Value;
            var start = day.Value.Date.AddHours(clock.Hour).AddMinutes(clock.Minute);
            string draft = CalendarDraft.Build(title.Text, start, (int)duration.Value, TimeZoneInfo.Local);
            using var picker = new SaveFileDialog {
                Filter = "Berkas kalender (*.ics)|*.ics", DefaultExt = "ics", AddExtension = true,
                FileName = "jadwal.ics", OverwritePrompt = false,
            };
            if (picker.ShowDialog(this) != DialogResult.OK) return;
            CalendarDraft.SaveNew(picker.FileName, draft);
            DialogResult = DialogResult.OK;
        }
        catch (Exception error) when (error is ArgumentException or IOException or UnauthorizedAccessException)
        {
            MessageBox.Show(this, error is ArgumentException ? error.Message :
                "Berkas tidak bisa dibuat. Coba nama baru atau folder yang bisa ditulis.", Text,
                MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }
}
