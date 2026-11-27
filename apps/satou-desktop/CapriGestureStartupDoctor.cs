using System;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Threading;
using System.Threading.Tasks;

namespace Satou.Desktop;

/// <summary>
/// G17.6: diagnose the SAME Windows gesture subprocess launch environment
/// as Capri Start, but never consent to/start real gesture input or camera.
/// The bounded diagnostic-only child can safely be killed on timeout.
/// </summary>
internal static class CapriGestureStartupDoctor
{
    internal const string ProbeToken = "AUDIT STARTUP G176";
    internal static readonly TimeSpan Timeout = TimeSpan.FromSeconds(60);
    private const string Prefix = "[C16-G176] phase=";

    internal static string? StageLabel(string? line) => line switch
    {
        "[C16-G176] phase=begin" => "DIAG · Proses Python dijalankan",
        "[C16-G176] phase=awaiting_probe" => "DIAG · Memeriksa stdin terarah",
        "[C16-G176] phase=probe_ack" => "DIAG · Handshake stdin OK",
        "[C16-G176] phase=runtime_loading" => "DIAG · Memuat runtime gesture",
        "[C16-G176] phase=runtime_ready" => "DIAG · Runtime gesture siap",
        "[C16-G176] phase=model_invalid" => "DIAG · Model tangan tidak valid",
        "[C16-G176] phase=model_valid" => "DIAG · Model tangan valid",
        "[C16-G176] phase=opencv_loading" => "DIAG · Mengimpor OpenCV",
        "[C16-G176] phase=opencv_ready" => "DIAG · OpenCV siap",
        "[C16-G176] phase=mediapipe_loading" => "DIAG · Mengimpor MediaPipe",
        "[C16-G176] phase=mediapipe_ready" => "DIAG · MediaPipe siap",
        "[C16-G176] phase=landmarker_initializing" => "DIAG · Menyiapkan HandLandmarker",
        "[C16-G176] phase=landmarker_closed" => "DIAG · Model berhasil dibuat dan ditutup",
        "[C16-G176] phase=probe_failed" => "DIAG · Native import / model gagal",
        "[C16-G176] phase=probe_denied" => "DIAG · Token pemeriksaan ditolak",
        _ => null
    };

    internal static string? StageName(string? line) =>
        StageLabel(line) is not null ? line![Prefix.Length..] : null;

    internal static ProcessStartInfo BuildStartInfo(string root)
    {
        var info = new ProcessStartInfo {
            FileName = CapriGestureProcess.PythonPath(root),
            WorkingDirectory = root,
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = false,
        };
        info.ArgumentList.Add("-u");
        info.ArgumentList.Add("-m");
        info.ArgumentList.Add("satou.control.gesture_launch_parity_g176");
        info.ArgumentList.Add("--offline-launch-parity");
        return info;
    }

    internal static async Task<(string Result, string Stage)> RunAsync(
        string root, Action<string> update, CancellationToken cancel)
    {
        Process? process = null;
        string last = "launch";
        try
        {
            using var timeout = CancellationTokenSource.CreateLinkedTokenSource(cancel);
            timeout.CancelAfter(Timeout);
            process = new Process { StartInfo = BuildStartInfo(root) };
            if (!process.Start()) return ("launch_failed", last);

            // Not the G15 permission; child cannot ever open a camera.
            await process.StandardInput.WriteLineAsync(ProbeToken);
            await process.StandardInput.FlushAsync();

            while (await process.StandardOutput.ReadLineAsync(
                       timeout.Token) is { } line)
            {
                var label = StageLabel(line);
                if (label == null) continue; // never display arbitrary stdout
                last = StageName(line)!;
                update(label);
            }
            await process.WaitForExitAsync(timeout.Token);
            return process.ExitCode == 0 && last == "landmarker_closed"
                ? ("ready", last) : ("probe_failed", last);
        }
        catch (OperationCanceledException)
        {
            return (cancel.IsCancellationRequested ? "cancelled" : "timeout", last);
        }
        catch (Exception e) when (e is IOException or Win32Exception
                                   or InvalidOperationException or
                                   ObjectDisposedException or
                                   UnauthorizedAccessException)
        {
            return ("transport_failed", last);
        }
        finally
        {
            if (process != null)
            {
                // ONLY this opt-in no-camera child may be forcibly killed.
                // Never copy this branch to the active gesture session.
                try {
                    if (!process.HasExited)
                        process.Kill(entireProcessTree: true);
                }
                catch (Exception e) when (e is Win32Exception or
                                           InvalidOperationException or
                                           UnauthorizedAccessException) { }
                // Even if Windows denies Kill, never block the WinForms
                // diagnostic Task indefinitely while waiting for exit.
                using var exitWait = new CancellationTokenSource(
                    TimeSpan.FromSeconds(2));
                try { await process.WaitForExitAsync(exitWait.Token); }
                catch (Exception e) when (e is InvalidOperationException or
                                           Win32Exception or
                                           OperationCanceledException) { }
                process.Dispose();
            }
        }
    }
}
