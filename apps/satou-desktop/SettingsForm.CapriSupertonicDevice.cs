using System;
using System.Collections.Generic;
using System.IO;
using System.Windows.Forms;

namespace Satou.Desktop;

internal sealed partial class SettingsForm
{
    private void BuildCapriSupertonicDevice(FlowLayoutPanel panel)
    {
        const string key = SafeEnvSettings.CapriCudaPythonKey;
        var saved = initialValues[key];
        var defaultPython = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "Satou", "supertonic-cuda", "Scripts", "python.exe");
        var mode = MakeChoice(new[] { "CPU", "GPU CUDA (jawaban Groq)" }, saved.Length == 0 ? 0 : 1);
        var python = new TextBox {
            Text = saved.Length > 0 ? saved : File.Exists(defaultPython) ? defaultPython : "",
            AccessibleName = "Path Python CUDA",
            ReadOnly = true, BackColor = Surface, ForeColor = Foreground,
            BorderStyle = BorderStyle.FixedSingle, Width = 560,
        };
        DarkNative(python);
        var status = TextLine("", 48);
        void RefreshStatus()
        {
            bool gpu = mode.SelectedIndex == 1;
            python.Enabled = gpu;
            status.Text = !gpu ? "CPU memakai lingkungan Supertonic utama."
                : File.Exists(python.Text)
                    ? "Python ditemukan. CUDA diperiksa saat jawaban Groq mulai disintesis."
                    : "Pilih python.exe dari venv terpisah yang sudah berisi ONNX Runtime GPU.";
        }

        var browse = MakeButton("Pilih Python CUDA…", (_, _) =>
        {
            using var dialog = new OpenFileDialog {
                Title = "Pilih Python dari venv Supertonic CUDA",
                Filter = "Python (python.exe)|python.exe",
                CheckFileExists = true,
                Multiselect = false,
            };
            if (File.Exists(python.Text))
                dialog.InitialDirectory = Path.GetDirectoryName(python.Text) ?? "";
            if (dialog.ShowDialog(this) != DialogResult.OK) return;
            if (!SafeEnvSettings.IsCapriCudaPythonPath(dialog.FileName))
            {
                status.Text = "Pilih python.exe dengan path lokal yang valid.";
                return;
            }
            python.Text = dialog.FileName;
            RefreshStatus();
        });
        mode.SelectedIndexChanged += (_, _) =>
        {
            browse.Enabled = mode.SelectedIndex == 1;
            RefreshStatus();
        };
        browse.Enabled = mode.SelectedIndex == 1;
        RefreshStatus();

        panel.Controls.Add(SettingRow("Perangkat Supertonic",
            "CUDA hanya untuk jawaban Groq. Capri memakai CPU saat memakai Qwen atau jika CUDA gagal.",
            mode, 100));
        panel.Controls.Add(python);
        panel.Controls.Add(browse);
        panel.Controls.Add(MakeButton("Simpan perangkat suara", (_, _) =>
        {
            string value = mode.SelectedIndex == 1 ? python.Text : "";
            if (mode.SelectedIndex == 1 &&
                (!SafeEnvSettings.IsCapriCudaPythonPath(value) || !File.Exists(value)))
            {
                status.Text = "Pilih python.exe dari venv CUDA terlebih dahulu.";
                return;
            }
            if (!SafeEnvSettings.TrySave(projectRoot, new Dictionary<string, string> { [key] = value },
                                        out var message))
            {
                status.Text = message;
                return;
            }
            initialValues[key] = value;
            status.Text = value.Length == 0
                ? "CPU tersimpan. Mulai ulang Capri untuk menerapkan."
                : "GPU CUDA untuk Groq tersimpan. Mulai ulang Capri untuk menerapkan.";
        }));
        panel.Controls.Add(status);
    }
}
