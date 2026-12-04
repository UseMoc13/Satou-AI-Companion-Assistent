using System;
using System.Diagnostics;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
using Satou.Desktop;

// C16-G10.3: explicit one-shot, purely synthetic Python->.NET transport test.
// NEVER launches a real gesture session, Windows cursor, webcam or desktop UI.
// The executable is fixed to the user's local gesture venv inside the repo;
// the ONLY Python flag permitted here is --synthetic (hardcoded below).
if (args.Length != 1 || args[0] != "--synthetic")
{
    Console.WriteLine("[C16-G10.3] Usage: dotnet run --project apps/satou-gesture-status-smoke -- --synthetic");
    Console.WriteLine("[C16-G10.3] Refuses live camera, cursor or PC tool modes.");
    return 2;
}

string? repoRoot = null;
foreach (var start in new[] { Directory.GetCurrentDirectory(), AppContext.BaseDirectory })
{
    var cursor = new DirectoryInfo(start);
    for (var i = 0; i < 12 && cursor is not null; i++, cursor = cursor.Parent)
    {
        if (File.Exists(Path.Combine(cursor.FullName, "satou", "control",
                                     "gesture_status_demo_g101.py")))
        {
            repoRoot = cursor.FullName;
            break;
        }
    }
    if (repoRoot is not null) break;
}

if (repoRoot is null)
{
    Console.WriteLine("[C16-G10.3] BLOCKED: repository_not_found; no_process_started.");
    return 1;
}

string py = Path.Combine(repoRoot, "workspace", ".venv-gesture", "Scripts", "python.exe");
if (!File.Exists(py))
{
    Console.WriteLine("[C16-G10.3] BLOCKED: local_gesture_python_not_found; no_process_started.");
    return 1;
}

var startInfo = new ProcessStartInfo
{
    FileName = py,
    WorkingDirectory = repoRoot,
    UseShellExecute = false,
    RedirectStandardOutput = true,
    RedirectStandardError = false,
    CreateNoWindow = true,
};
startInfo.Environment.Remove("PYTHONPATH");
startInfo.Environment.Remove("PYTHONHOME");
foreach (var argument in new[] {
    "-B", "-E", "-s", "-m", "satou.control.gesture_status_demo_g101", "--synthetic"
})
    startInfo.ArgumentList.Add(argument);

using var process = new Process { StartInfo = startInfo };
using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(12));
var accepted = 0;
var childStarted = false;
var phases = new[] {
    "prearm", "waiting_hand", "armed", "moving",
    "paused", "armed", "stopped", "off"
};
var monitor = new GestureStatusStreamMonitor();

try
{
    if (!process.Start())
    {
        Console.WriteLine("[C16-G10.3] BLOCKED: process_start_failed.");
        return 1;
    }
    childStarted = true;

    bool gotSummary = false;
    while (true)
    {
        // WaitAsync bounds a stalled stdout pipe; never run indefinitely.
        string? line = await process.StandardOutput.ReadLineAsync()
            .WaitAsync(timeout.Token);
        if (line is null)
            break;

        if (line == "[C16-G10.1] synthetic_only; camera=OFF; cursor_moves=0; cloud=OFF.")
        {
            gotSummary = true;
            continue;
        }

        if (gotSummary || accepted >= phases.Length ||
            !monitor.TryConsume(line, out var status) || status is null ||
            status.Phase != phases[accepted])
        {
            Console.WriteLine("[C16-G10.3] FAIL: invalid_or_out_of_order_status; camera=OFF; cursor_moves=0.");
            return 1;
        }

        // No raw output is logged, including even malformed subprocess lines.
        if ((status.Phase == "stopped" && !status.CameraMayBeActive) ||
            (status.Phase == "off" && status.CameraMayBeActive))
        {
            Console.WriteLine("[C16-G10.3] FAIL: unsafe_cleanup_claim.");
            return 1;
        }
        accepted++;
    }

    await process.WaitForExitAsync(timeout.Token);
    if (process.ExitCode != 0 || accepted != phases.Length ||
        !gotSummary || monitor.Current.Phase != "off" ||
        monitor.Current.CameraMayBeActive)
    {
        Console.WriteLine("[C16-G10.3] FAIL: incomplete_synthetic_lifecycle.");
        return 1;
    }

    Console.WriteLine("[C16-G10.3] PASS: trusted_synthetic_subprocess; " +
        "events=8; camera=OFF; cursor_moves=0; cloud=OFF.");
    return 0;
}
catch (Exception ex) when (ex is IOException or InvalidOperationException
                                or System.ComponentModel.Win32Exception
                                or OperationCanceledException
                                or UnauthorizedAccessException)
{
    // No arbitrary exception message, process path or stdout is printed.
    Console.WriteLine("[C16-G10.3] BLOCKED: synthetic_transport_unavailable.");
    return 1;
}
finally
{
    if (childStarted)
    {
        try
        {
            if (!process.HasExited)
                process.Kill(entireProcessTree: true);
        }
        catch (InvalidOperationException) { }
        catch (System.ComponentModel.Win32Exception) { }
    }
}
