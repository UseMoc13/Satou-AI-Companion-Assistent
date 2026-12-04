using System;
using System.IO;
using System.Security;
using System.Windows.Forms;
using Microsoft.Win32;

namespace Satou.Desktop;

internal sealed partial class SettingsForm
{
    private const string CapriRunKey = @"Software\Microsoft\Windows\CurrentVersion\Run";
    private const string CapriRunValue = "Capri Companion";

    private void BuildCapriStartup(FlowLayoutPanel panel)
    {
        string? launcher = projectRoot is null ? null : Path.Combine(projectRoot,
            "workspace", "capri-launcher", "Capri.exe");
        string? command = launcher is not null && Path.IsPathFullyQualified(launcher)
            ? "\"" + launcher + "\"" : null;

        var check = new CheckBox {
            Text = "Jalankan Capri saat masuk Windows",
            AutoSize = true, ForeColor = Foreground, BackColor = Surface
        };
        var status = TextLine("", 48);
        panel.Controls.Add(SettingRow("Startup Windows",
            "Untuk akun Windows ini. Perubahan langsung disimpan dan berlaku pada login berikutnya.",
            check, 84));
        panel.Controls.Add(status);

        bool refreshing = false;
        void RefreshStatus()
        {
            refreshing = true;
            try
            {
                using var run = Registry.CurrentUser.OpenSubKey(CapriRunKey);
                var registered = run?.GetValue(CapriRunValue, null, RegistryValueOptions.DoNotExpandEnvironmentNames);
                check.Checked = registered is not null;
                bool canEnable = command is { Length: <= 260 } && File.Exists(launcher);
                check.Enabled = check.Checked || canEnable;
                status.Text = registered is string value &&
                              string.Equals(value, command, StringComparison.OrdinalIgnoreCase) && canEnable
                    ? "Terdaftar di Windows. Status izin startup bisa dilihat di Pengaturan Windows → Aplikasi → Startup."
                    : check.Checked
                        ? "Entri startup menunjuk lokasi lama atau file yang belum tersedia. Hapus centang, lalu daftarkan kembali."
                        : canEnable
                            ? "Capri tidak terdaftar untuk startup."
                            : command is { Length: > 260 }
                                ? "Lokasi Capri terlalu panjang. Gunakan folder proyek dengan path yang lebih pendek."
                                : "Capri.exe belum tersedia. Jalankan Build-CapriExe.ps1, lalu buka kembali Settings.";
            }
            catch (Exception ex) when (ex is SecurityException or UnauthorizedAccessException or IOException)
            {
                check.Enabled = false;
                status.Text = "Status startup tidak dapat dibaca untuk akun Windows ini.";
            }
            finally { refreshing = false; }
        }

        check.CheckedChanged += (_, _) =>
        {
            if (refreshing) return;
            try
            {
                if (check.Checked)
                {
                    if (command is null || command.Length > 260 || !File.Exists(launcher))
                        throw new IOException("Capri launcher unavailable.");
                    using var run = Registry.CurrentUser.CreateSubKey(CapriRunKey)
                        ?? throw new IOException("Startup key unavailable.");
                    run.SetValue(CapriRunValue, command, RegistryValueKind.String);
                }
                else
                {
                    using var run = Registry.CurrentUser.OpenSubKey(CapriRunKey, writable: true);
                    run?.DeleteValue(CapriRunValue, throwOnMissingValue: false);
                }
                RefreshStatus();
            }
            catch (Exception ex) when (ex is SecurityException or UnauthorizedAccessException or IOException)
            {
                RefreshStatus();
                status.Text = "Pengaturan startup gagal disimpan. Periksa apakah Capri.exe masih tersedia dan Windows mengizinkannya.";
            }
        };
        RefreshStatus();
    }
}
