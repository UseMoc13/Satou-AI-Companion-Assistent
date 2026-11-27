using System;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Threading;
using System.Threading.Tasks;

namespace Satou.Desktop;

/// <summary>
/// G17.7: Capri-managed, NO-camera G15-specific startup differential.
/// Each isolated probe recreates G15's STOP listener and/or exclusive
/// desktop input lock BEFORE importing CV2/MediaPipe. No video or input.
/// Only diagnostic children (never the real G15 session) can be killed.
/// </summary>
internal static class CapriGestureG15Doctor
{
    internal const string ProbeToken = "AUDIT G15 G177";
    internal static readonly TimeSpan TimeoutPerProfile = TimeSpan.FromSeconds(45);
    internal static readonly string[] Profiles = {
        "stop_listener", "input_lock", "both"
    };

    internal static ProcessStartInfo BuildStartInfo(string root, string profile)
    {
        if (Array.IndexOf(Profiles, profile) < 0)
            throw new ArgumentException("Invalid fixed G177 profile", nameof(profile));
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
        info.ArgumentList.Add("satou.control.gesture_g15_isolation_g177");
        info.ArgumentList.Add("--offline-g15-isolation");
        info.ArgumentList.Add(profile);
        return info;
    }

    internal static string? Stage(string? line) => line switch
    {
        "[C16-G177] phase=awaiting_probe" => "awaiting_probe",
        "[C16-G177] phase=probe_ack" => "probe_ack",
        "[C16-G177] phase=probe_denied" => "probe_denied",
        "[C16-G177] phase=stop_listener_starting" => "stop_listener_starting",
        "[C16-G177] phase=stop_listener_started" => "stop_listener_started",
        "[C16-G177] phase=model_checking" => "model_checking",
        "[C16-G177] phase=model_valid" => "model_valid",
        "[C16-G177] phase=model_invalid" => "model_invalid",
        "[C16-G177] phase=lock_wait" => "lock_wait",
        "[C16-G177] phase=lock_acquired" => "lock_acquired",
        "[C16-G177] phase=lock_denied" => "lock_denied",
        "[C16-G177] phase=opencv_loading" => "opencv_loading",
        "[C16-G177] phase=opencv_ready" => "opencv_ready",
        "[C16-G177] phase=mediapipe_loading" => "mediapipe_loading",
        "[C16-G177] phase=mediapipe_ready" => "mediapipe_ready",
        "[C16-G177] phase=landmarker_initializing" => "landmarker_initializing",
        "[C16-G177] phase=landmarker_closed" => "landmarker_closed",
        "[C16-G177] phase=stop_requested" => "stop_requested",
        "[C16-G177] phase=dependency_or_model_failed" => "dependency_or_model_failed",
        _ => null
    };

    internal static async Task<(string Result, string Profile, string Stage)> RunAsync(
        string root, Action<string> status, CancellationToken cancel)
    {
        foreach (string profile in Profiles)
        {
            if (cancel.IsCancellationRequested)
                return ("cancelled", profile, "before_launch");

            Process? child = null;
            string phase = "launch";
            try
            {
                using var timeout = CancellationTokenSource.CreateLinkedTokenSource(cancel);
                timeout.CancelAfter(TimeoutPerProfile);
                child = new Process { StartInfo = BuildStartInfo(root, profile) };
                if (!child.Start())
                    return ("launch_failed", profile, phase);
                await child.StandardInput.WriteLineAsync(ProbeToken);
                await child.StandardInput.FlushAsync();
                status("DIAG G15 · " + profile + " · Menyiapkan Python · Kamera OFF");
                while (await child.StandardOutput.ReadLineAsync(timeout.Token)
                       is { } line)
                {
                    string? stage = Stage(line);
                    if (stage is null) continue; // never show arbitrary stdout
                    phase = stage;
                    status("DIAG G15 · " + profile + " · " + stage + " · Kamera OFF");
                    // An actual G15 STOP reader may still block on redirected
                    // stdin after its no-camera model checks finish. Release
                    // it using EOF ONLY after a terminal stage, never during
                    // imports, or the probe would falsely cancel itself.
                    if (stage is "landmarker_closed" or "model_invalid" or
                        "dependency_or_model_failed" or "lock_denied" or
                        "stop_requested" or "probe_denied")
                    {
                        try { child.StandardInput.Close(); }
                        catch (Exception e) when (e is IOException or
                                                   ObjectDisposedException or
                                                   InvalidOperationException) { }
                    }
                }
                await child.WaitForExitAsync(timeout.Token);
                if (child.ExitCode != 0 || phase != "landmarker_closed")
                    return ("probe_failed", profile, phase);
            }
            catch (OperationCanceledException)
            {
                return (cancel.IsCancellationRequested ? "cancelled" : "timeout",
                        profile, phase);
            }
            catch (Exception e) when (e is IOException or Win32Exception or
                                       InvalidOperationException or
                                       ObjectDisposedException or
                                       UnauthorizedAccessException)
            {
                return ("transport_failed", profile, phase);
            }
            finally
            {
                if (child != null)
                {
                    // The G177 child never owns camera or cursor handles.
                    // DO NOT use this cleanup policy for the real G15 child.
                    try {
                        if (!child.HasExited)
                            child.Kill(entireProcessTree: true);
                    }
                    catch (Exception e) when (e is Win32Exception or
                                               InvalidOperationException or
                                               UnauthorizedAccessException) { }
                    using var exitWait = new CancellationTokenSource(
                        TimeSpan.FromSeconds(2));
                    try { await child.WaitForExitAsync(exitWait.Token); }
                    catch (Exception e) when (e is Win32Exception or
                                               InvalidOperationException or
                                               OperationCanceledException) { }
                    child.Dispose();
                }
            }
        }
        return ("ready", "both", "landmarker_closed");
    }
}
