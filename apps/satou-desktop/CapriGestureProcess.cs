using System;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading;
using System.Threading.Tasks;

namespace Satou.Desktop;

/// <summary>
/// One local, user-approved Capri gesture subprocess at a time. The dock
/// never authorizes camera/tool input from chat, voice, cloud or startup.
/// STOP is a cooperative stdin command; do not forcibly kill a process
/// while synthetic Windows mouse buttons may still be held.
/// </summary>
internal sealed class CapriGestureProcess
{
    // G20.2: internal, fixed local pipe protocol token. Never shown or
    // stored as user-entered text; emitted ONLY after a human clicks
    // Mulai in the shared modal. Python still verifies before preload.
    internal const string Consent = "Mulai Gesture";
    internal const string StopCommand = "STOP GESTURE G15";

    private readonly object sync = new();
    private Process? current;
    // G24.5 display-only on the WinForms UI thread; no OS input ownership.
    private CapriGestureCursorFeedback? cursorFeedback;
    // G23.3i: parent-minted, ephemeral per-process identity. Never read
    // from child stdout and never reused on restart.
    private string? activeSessionId;
    internal event Action<string, bool, string>? TrustedSessionStarted;
    internal event Action<string>? TrustedSessionExited;
    internal event Action<string, string>? TrustedMicSignal;
    private bool activeMicConsent;
    private bool activeDictationConsent;
    private int dictationSequence;
    private string? dictationRequest;
    private string dictationStatus = "";
    internal event Action<string, bool, string, string>? TrustedDictationSessionStarted;
    internal event Action<string, string, string>? TrustedDictationSignal;
    private string status = "OFF · Kamera mati";
    private bool stopSent;
    private bool mappingSession;
    private string performanceStatus = "";
    private string activeRateStatus = "";
    private string lastRateDenialStatus = "";
    private string micPoseDiagnostic = "";
    private string externalAppDiagnostic = "";
    private string liveGateStatus = "";
    private string lastHandoffStatus = "";
    private string lastKeyboardStatus = "";
    private string previewFallbackStatus = "";
    private int keyboardStatusCount;
    private long lastGatePulseTicks;
    private long lastRateDenialTicks;
    private long startedAtTicks;
    private long stageStartedAtTicks;
    private bool diagnosisRunning;
    private CancellationTokenSource? diagnosisCancel;

    internal string Status
    {
        get {
            lock (sync)
            {
                if (diagnosisRunning)
                {
                    long elapsed = (long)Stopwatch.GetElapsedTime(
                        startedAtTicks).TotalSeconds;
                    return status + " · " + Math.Clamp(elapsed, 0L, 3600L) +
                           "s · Kamera OFF";
                }
                if (current == null || stopSent)
                    return status;
                long seconds = (long)Stopwatch.GetElapsedTime(
                    stageStartedAtTicks).TotalSeconds;
                return CapriGestureStartupPolicy.WithElapsed(status, seconds) +
                       performanceStatus + activeRateStatus +
                       micPoseDiagnostic + externalAppDiagnostic +
                       previewFallbackStatus +
                       (dictationStatus.Length == 0 ? "" : " · " + dictationStatus) +
                       (lastRateDenialTicks != 0 &&
                        Stopwatch.GetElapsedTime(lastRateDenialTicks)
                            .TotalSeconds <= 4
                            ? lastRateDenialStatus : "");
            }
        }
    }
    // Displayed on its own panel line: never hide input diagnostics
    // behind lengthy camera FPS / action-rate metrics.
    internal string InputDiagnostic
    {
        get {
            lock (sync)
            {
                if (current == null || stopSent)
                    return "INPUT · Sesi gesture tidak aktif";
                if (liveGateStatus.Length == 0 || lastGatePulseTicks == 0)
                    return "INPUT · Menunggu data pose dan gate (1,5 detik)" +
                           lastHandoffStatus + lastKeyboardStatus;
                if (Stopwatch.GetElapsedTime(lastGatePulseTicks).TotalSeconds > 5)
                    return "INPUT · Tidak ada keputusan gate baru (>5 detik)" +
                           externalAppDiagnostic + lastHandoffStatus +
                           lastKeyboardStatus;
                return "INPUT LIVE" + liveGateStatus + lastHandoffStatus +
                       lastKeyboardStatus;
            }
        }
    }

    // G24.5b fixed, cosmetic status protocol only. No user text, frame,
    // coordinates or authority comes from the Python stdout line.
    internal static string? ParseGestureStateFeedback(string? line) =>
        line switch {
            "[C16-G245B] state=clear" => "clear",
            "[C16-G245B] state=rearm" => "rearm",
            "[C16-G245B] state=hold" => "hold",
            "[C16-G245B] state=cooldown" => "cooldown",
            "[C16-G245B] state=rate" => "rate",
            "[C16-G245B] state=handoff" => "handoff",
            _ => null
        };

    internal static string? ParseHandoffDiagnostic(string? line)
    {
        const string prefix = "[C16-G23Z] ";
        if (line == null || line.Length > 110 ||
            !line.StartsWith(prefix, StringComparison.Ordinal))
            return null;
        var match = System.Text.RegularExpressions.Regex.Match(
            line[prefix.Length..],
            @"\Acause=(physical_button|physical_displacement|button_race|move_denied|output_constrained|gate_handoff) clip=(full|restricted|unknown) count=([1-9][0-9]{0,5})\z");
        if (!match.Success) return null;
        return Environment.NewLine + "HANDOFF | Cause=" +
               match.Groups[1].Value + " Clip=" +
               match.Groups[2].Value + " Count=" +
               match.Groups[3].Value;
    }

    // Status parser only: never run keystrokes from stdout or from AI.
    internal static int ParseKeyboardSlotStatus(string? line)
    {
        if (line is null || line.Length != 34) return 0;
        const string prefix = "[C16-G24K] slot=";
        const string suffix = " result=submitted";
        if (!line.StartsWith(prefix, StringComparison.Ordinal) ||
            !line.EndsWith(suffix, StringComparison.Ordinal))
            return 0;
        char slot = line[prefix.Length];
        return slot is >= '1' and <= '5' ? slot - '0' : 0;
    }

    internal bool IsRunning
    {
        get { lock (sync) return current != null; }
    }

    internal static string PythonPath(string root) =>
        Path.Combine(root, "workspace", ".venv-gesture",
                     "Scripts", "python.exe");

    // Keep execution restricted to the explicitly selected local venv;
    // never interpret shell, search PATH or accept settings as executable paths.
    internal static bool TrustedPython(string? root)
    {
        if (string.IsNullOrWhiteSpace(root)) return false;
        try
        {
            string exe = PythonPath(root);
            if (!File.Exists(exe)) return false;
            foreach (string path in new[] {
                root, Path.Combine(root, "workspace"),
                Path.Combine(root, "workspace", ".venv-gesture"),
                Path.Combine(root, "workspace", ".venv-gesture", "Scripts"), exe
            })
                if ((File.Exists(path) || Directory.Exists(path)) &&
                    (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
                    return false;
            return File.Exists(Path.Combine(
                root, "satou", "control", "gesture_runtime_g14.py"));
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException
                                   or ArgumentException)
        {
            return false;
        }
    }

    // Pure preparation; no camera, OS input or process launch. The
    // persisted G19.2/G19.3 profile is always the source of truth, even
    // when an OLD file still says RuntimeEnabled=false (draft-era flag).
    // Python still requires RuntimeEnabled=true in the fixed session
    // snapshot, then G20.2's exact internal token sent ONLY after the
    // person clicks Mulai on the local consent popup.
    internal static bool TryBuildMappingSnapshot(
        string? root, out string? encoded, out string error,
        string? reservedMicPose = null, string? reservedDictationPose = null)
    {
        encoded = null;
        error = "";
        if (string.IsNullOrWhiteSpace(root)) {
            error = "Lokasi project tidak tersedia; kamera tetap OFF.";
            return false;
        }
        string path = CapriGestureMappingPreferences.PathFor(root);
        if (!File.Exists(path)) {
            if (reservedDictationPose == null) return true;
            error = "Simpan Gesture Mapping dahulu; pose dikte harus bebas.";
            return false;
        }
        if (!CapriGestureMappingPreferences.TryLoad(root, out var profile)) {
            error = "File mapping G19 rusak atau tidak valid. Kamera OFF. " +
                    "Buka Gesture Mapping dan simpan konfigurasi yang benar.";
            return false;
        }
        if (!profile.RuntimeSupported) {
            error = "Mapping tidak dapat dijalankan: ada pose aktif " +
                    "dengan aksi belum didukung. Edit lalu Simpan Mapping.";
            return false;
        }
        if (reservedDictationPose != null && profile.Poses.Any(row =>
            row.PoseId == reservedDictationPose && row.Enabled &&
                (row.ActionId != "none" || row.MoveCursor))) {
            error = "Pose dikte masih memiliki aksi aktif. Nonaktifkan di Gesture Mapping.";
            return false;
        }
        // When the *separately consented* Gesture Control mic is enabled,
        // reserve the chosen pose exclusively for voice on this process.
        // Suppress any mouse mapping for that pose in the ephemeral
        // snapshot only. Never rewrite the saved mapping/other poses.
        var active = profile with {
            RuntimeEnabled = true,
            Poses = reservedMicPose is null ? profile.Poses :
                profile.Poses.Select(row =>
                    row.PoseId == reservedMicPose ? row with {
                        ActionId = "none", Enabled = false, MoveCursor = false,
                        TriggerEnabled = true, HoldEnabled = false,
                        AutoRearmEnabled = false, CursorMoveWhileHoldingOnly = false
                    } : row).ToList()
        };
        string json = System.Text.Json.JsonSerializer.Serialize(active);
        if (Encoding.UTF8.GetByteCount(json) > 16384) {
            error = "Mapping terlalu besar; kamera dan input tetap OFF.";
            return false;
        }
        encoded = Convert.ToBase64String(Encoding.UTF8.GetBytes(json));
        return true;
    }

    // Strict numeric-only protocol for camera FPS and timing telemetry.
    // No image/hand contents, command args, paths or arbitrary stdout.
    internal static string? ParsePerformanceStatus(string line)
    {
        if (line == null || line.Length > 140) return null;
        var match = System.Text.RegularExpressions.Regex.Match(
            line,
            @"\A\[C16-G194\] perf fps=(\d{1,3}) infer_ms=(\d{1,3}) preview_ms=(\d{1,3}) mode=(shown|minimized|hidden|off)(?: read_ms=(\d{1,3}) read_peak_ms=(\d{1,3}))?(?: drops=(\d{1,6}))?\z");
        if (!match.Success ||
            !int.TryParse(match.Groups[1].Value, out int fps) ||
            !int.TryParse(match.Groups[2].Value, out int inference) ||
            !int.TryParse(match.Groups[3].Value, out int preview) ||
            fps > 240 || inference > 999 || preview > 999)
            return null;
        bool hasRead = match.Groups[5].Success;
        int readMs = 0, readPeak = 0;
        if (hasRead &&
            (!int.TryParse(match.Groups[5].Value, out readMs) ||
             !int.TryParse(match.Groups[6].Value, out readPeak) ||
             readMs > 999 || readPeak > 999 || readMs > readPeak))
            return null;
        bool hasDrops = match.Groups[7].Success;
        int drops = 0;
        if (hasDrops && (!hasRead ||
                         !int.TryParse(match.Groups[7].Value, out drops) ||
                         drops > 999999))
            return null;
        return " · FPS " + fps +
               " · Infer " + inference + "ms" +
               " · Preview " + preview + "ms" +
               " (" + match.Groups[4].Value + ")" +
               (hasRead ? " · Kamera " + readMs + "ms (peak " +
                           readPeak + "ms)" : "") +
               (hasDrops ? " · Frame drop " + drops : "");
    }

    // G22.4: only exact bounded numeric/profile strings can enter Capri UI.
    // Raw stdout, positions, window titles, paths and camera frames are
    // deliberately NEVER forwarded into the status interface.
    internal static string? ParseActiveRateStatus(string line)
    {
        if (line == null || line.Length > 180) return null;
        var match = System.Text.RegularExpressions.Regex.Match(line,
            @"\A\[C16-G224\] ACTIVE_RATE CLICK/NAV (6|12|20|30)/(5|10|15|30)s \| DRAG (2|4|6)/(10|20|30)s \| SCROLL (50|100|150)/(15|30|60)s \| NEUTRAL (cursor_move|open_palm|index_only|thumb_only|middle_only|ring_only|pinky_only)\z");
        if (!match.Success) return null;
        return " · Rate C" + match.Groups[1].Value + "/" +
               match.Groups[2].Value + "s D" +
               match.Groups[3].Value + "/" + match.Groups[4].Value +
               "s S" + match.Groups[5].Value + "/" +
               match.Groups[6].Value + "s (" +
               match.Groups[7].Value + ")";
    }

    internal static string? ParseRateDenialStatus(string line)
    {
        if (line == null || line.Length > 210) return null;
        var m = System.Text.RegularExpressions.Regex.Match(line,
            @"\A\[C16-G224\] TRUE_RATE_DENIAL (mapped_action_rate_limit|mapped_drag_rate_limit|mapped_scroll_rate_limit) ACTIVE QUOTA C (\d{1,2})/(6|12|20|30)@(5|10|15|30)s D (\d)/(2|4|6)@(10|20|30)s S (\d{1,3})/(50|100|150)@(15|30|60)s\z");
        if (!m.Success) return null;
        if (!int.TryParse(m.Groups[2].Value, out int usedClick) ||
            !int.TryParse(m.Groups[3].Value, out int limitClick) ||
            !int.TryParse(m.Groups[5].Value, out int usedDrag) ||
            !int.TryParse(m.Groups[6].Value, out int limitDrag) ||
            !int.TryParse(m.Groups[8].Value, out int usedScroll) ||
            !int.TryParse(m.Groups[9].Value, out int limitScroll) ||
            usedClick > limitClick || usedDrag > limitDrag ||
            usedScroll > limitScroll)
            return null;
        string type = m.Groups[1].Value switch {
            "mapped_action_rate_limit" => "CLICK/NAV",
            "mapped_drag_rate_limit" => "DRAG",
            "mapped_scroll_rate_limit" => "SCROLL",
            _ => ""
        };
        int used = type == "CLICK/NAV" ? usedClick :
            type == "DRAG" ? usedDrag : usedScroll;
        int limit = type == "CLICK/NAV" ? limitClick :
            type == "DRAG" ? limitDrag : limitScroll;
        return " · BLOCKED " + type + " " + used + "/" + limit;
    }

    internal string Start(string? root, CapriGesturePreferences preferences,
                          string confirmedSessionToken, bool micConsent = false,
                          bool dictationConsent = false)
    {
        if (confirmedSessionToken != Consent)
            return "Izin sesi G20 tidak valid (token konfirmasi).";
        if (preferences == null || !preferences.Valid)
            return "Pengaturan gesture tidak valid.";
        if (preferences.HoldToTalkEnabled && !micConsent)
            return "Izin microphone Hold-to-Talk belum diberikan.";
        if (preferences.DictationEnabled && !dictationConsent)
            return "Izin dikte belum diberikan.";
        if (!TrustedPython(root))
            return "Python gesture lokal atau repo tidak ditemukan. Periksa workspace/.venv-gesture.";

        // G23.3m: Gesture Control is the ONLY Mic pose source.
        // Mapping never grants Mic permission or overrides the pose.
        string effectiveMicPose = preferences.HoldToTalkPose;
        bool micEnabled = preferences.HoldToTalkEnabled && micConsent;
        if (!TryBuildMappingSnapshot(root, out var mappedSnapshot,
                                     out var mappingError,
                                     micEnabled ? effectiveMicPose : null,
                                     preferences.DictationEnabled ? preferences.DictationPose : null))
            return mappingError;
        lock (sync)
        {
            if (current != null || diagnosisRunning)
                return "Gesture atau pemeriksaan startup masih berjalan.";
            Process? process = null;
            try
            {
                var psi = new ProcessStartInfo
                {
                    FileName = PythonPath(root!),
                    WorkingDirectory = root!,
                    UseShellExecute = false,
                    CreateNoWindow = true,
                    RedirectStandardInput = true,
                    RedirectStandardOutput = true,
                    RedirectStandardError = false,
                };
                psi.ArgumentList.Add("-u");
                psi.ArgumentList.Add("-m");
                psi.ArgumentList.Add("satou.control.gesture_runtime_g14");
                psi.ArgumentList.Add("--capri-gesture-g20");
                psi.ArgumentList.Add(preferences.Speed);
                psi.ArgumentList.Add(preferences.CursorSensitivity.ToString(
                    System.Globalization.CultureInfo.InvariantCulture));
                psi.ArgumentList.Add(preferences.Smoothing);
                psi.ArgumentList.Add(preferences.ScrollSensitivity.ToString(
                    System.Globalization.CultureInfo.InvariantCulture));
                psi.ArgumentList.Add(preferences.ScrollUnits.ToString(
                    System.Globalization.CultureInfo.InvariantCulture));
                psi.ArgumentList.Add(preferences.LeftHoldEnabled ? "1" : "0");
                psi.ArgumentList.Add(preferences.RightHoldEnabled ? "1" : "0");
                psi.ArgumentList.Add(preferences.ScrollEnabled ? "1" : "0");
                psi.ArgumentList.Add(preferences.ThumbDeadzonePercent.ToString(
                    System.Globalization.CultureInfo.InvariantCulture));
                psi.ArgumentList.Add(preferences.ThumbDeadzoneHeightPercent.ToString(
                    System.Globalization.CultureInfo.InvariantCulture));
                // Session timer and preview visibility follow legacy G15
                // parameters; mapping suffix remains last.
                psi.ArgumentList.Add(preferences.SessionMinutes.ToString(
                    System.Globalization.CultureInfo.InvariantCulture));
                string previewMode = preferences.EffectivePreviewMode;
                psi.ArgumentList.Add(previewMode == "shown" ? "1" : "0");
                // G21.5: session-frozen allowlisted cursor anchor.
                psi.ArgumentList.Add(preferences.CursorLandmark.ToString(
                    System.Globalization.CultureInfo.InvariantCulture));
                // G22.2: bounded action quota window for this approved
                // session only. 12 click/nav actions per 10/15/30 seconds.
                psi.ArgumentList.Add(preferences.ActionRateWindowSeconds.ToString(
                    System.Globalization.CultureInfo.InvariantCulture));
                psi.ArgumentList.Add(preferences.ButtonActionLimit.ToString(
                    System.Globalization.CultureInfo.InvariantCulture));
                psi.ArgumentList.Add(preferences.DragActionLimit.ToString(
                    System.Globalization.CultureInfo.InvariantCulture));
                psi.ArgumentList.Add(preferences.ScrollActionLimit.ToString(
                    System.Globalization.CultureInfo.InvariantCulture));
                // G22.3: frozen per-session neutral/rearm pose policy.
                // This cannot enable new camera or mouse actions.
                psi.ArgumentList.Add(preferences.NeutralRearmPose);
                // G22.4: all budgets are session-frozen local-only values.
                psi.ArgumentList.Add(preferences.DragRateWindowSeconds.ToString(
                    System.Globalization.CultureInfo.InvariantCulture));
                psi.ArgumentList.Add(preferences.ScrollRateWindowSeconds.ToString(
                    System.Globalization.CultureInfo.InvariantCulture));
                // G24.3: frozen display-only controls, after the existing
                // 21 positional arguments and before the mapping suffix.
                // The parent's process ID is only for avoiding overlap
                // with Capri windows; never a privilege or input grant.
                psi.ArgumentList.Add(previewMode);
                psi.ArgumentList.Add(preferences.PreviewSize);
                psi.ArgumentList.Add(preferences.PreviewPosition);
                psi.ArgumentList.Add(preferences.PreviewTopMost ? "1" : "0");
                // G24.4: a single allowlisted theme ID. This is not a
                // permission, command, window title or path.
                psi.ArgumentList.Add(preferences.PreviewTheme);
                psi.Environment["SATOU_GESTURE_CAPRI_PID"] =
                    Environment.ProcessId.ToString(
                        System.Globalization.CultureInfo.InvariantCulture);
                if (mappedSnapshot != null)
                {
                    psi.ArgumentList.Add("--mapping-g193");
                    psi.ArgumentList.Add(mappedSnapshot);
                }
                // Child sees only a fixed allowlisted pose, never a mic
                // owner token or private voice permission handle.
                psi.Environment.Remove("SATOU_GESTURE_MIC_POSE");
                psi.Environment.Remove("SATOU_GESTURE_DICTATION_POSE");
                if (micEnabled)
                    psi.Environment["SATOU_GESTURE_MIC_POSE"] =
                        effectiveMicPose;
                if (preferences.DictationEnabled && dictationConsent)
                    psi.Environment["SATOU_GESTURE_DICTATION_POSE"] = preferences.DictationPose;
                process = new Process { StartInfo = psi };
                if (!process.Start())
                {
                    process.Dispose();
                    return "Proses gesture tidak bisa dijalankan.";
                }
                current = process;
                // A hidden, click-through visual overlay; no camera access.
                // Created only after a human-approved process starts.
                if (preferences.CursorFeedbackEnabled)
                {
                    try
                    {
                        var overlay = new CapriGestureCursorFeedback(preferences);
                        _ = overlay.Handle; // enables safe GUI-thread BeginInvoke
                        cursorFeedback = overlay;
                    }
                    catch (Exception)
                    {
                        // An OS/font/display error in an OPTIONAL overlay
                        // must never cancel the consented gesture process.
                        // Never log private settings, HWNDs or exception text.
                        cursorFeedback = null;
                    }
                }
                activeSessionId = Guid.NewGuid().ToString("N");
                activeMicConsent = preferences.HoldToTalkEnabled && micConsent;
                activeDictationConsent = preferences.DictationEnabled && dictationConsent;
                dictationSequence = 0;
                dictationRequest = null;
                dictationStatus = activeDictationConsent ? "DIKTE · Siap" : "";
                // Owner GUI is the only producer. Event contains no pose,
                // transcript, camera frame, audio or machine data.
                bool lifecycleSent = true;
                try {
                    if (activeDictationConsent)
                    {
                        if (TrustedDictationSessionStarted == null)
                            throw new InvalidOperationException("Dictation bridge absent");
                        TrustedDictationSessionStarted.Invoke(activeSessionId, micEnabled,
                            micEnabled ? effectiveMicPose : "", preferences.DictationPose);
                    }
                    else
                        TrustedSessionStarted?.Invoke(
                            activeSessionId, micEnabled,
                            micEnabled ? effectiveMicPose : "");
                }
                catch (Exception) { lifecycleSent = !activeDictationConsent; }
                mappingSession = mappedSnapshot != null;
                performanceStatus = "";
                activeRateStatus = "";
                micPoseDiagnostic = "";
                externalAppDiagnostic = "";
                liveGateStatus = "";
                lastHandoffStatus = "";
                lastKeyboardStatus = "";
                previewFallbackStatus = "";
                keyboardStatusCount = 0;
                lastRateDenialStatus = "";
                lastRateDenialTicks = 0;
                stopSent = false;
                startedAtTicks = Stopwatch.GetTimestamp();
                stageStartedAtTicks = startedAtTicks;
                status = "STARTING · Proses Python diluncurkan; kamera belum aktif";
                var running = process;
                _ = Task.Run(() => WatchProcessAsync(running));
                if (!lifecycleSent)
                {
                    // Child still awaits consent. Never send the token
                    // when the required managed dictation route failed.
                    RequestStopInternal(running);
                    return "Bridge dikte tidak tersedia; kamera tidak diizinkan mulai.";
                }
                // Only the explicit local Mulai-button confirmation can
                // supply this per-session internal relay token. Do not
                // persist, auto-retry or obtain it from a chat/model tool.
                running.StandardInput.WriteLine(confirmedSessionToken);
                running.StandardInput.Flush();
                return (mappingSession
                    ? "Mapping G24 mouse/scroll/keyboard aktif untuk SESI INI; "
                    : "Mapping G15 lama aktif untuk SESI INI; ") +
                    (preferences.SessionMinutes == 0
                        ? "Manual hingga F12/Stop; "
                        : preferences.SessionMinutes + " menit; ") +
                    (previewMode == "shown" ? "Preview ON. "
                        : previewMode == "hidden"
                            ? "Preview HIDE, kamera tetap aktif. "
                            : "Preview OFF (tanpa render), kamera tetap aktif. ") +
                    "Tema " + (preferences.PreviewTheme switch {
                        "modern_black" => "Modern Black",
                        "night_city_dock" => "Night City / Dock",
                        _ => "Night City"
                    }) + ". " +
                    (micEnabled ? "Mic Hold=" + effectiveMicPose +
                        " (izin sesi ini). " : "Mic Gesture OFF. ") +
                    (activeDictationConsent ? "Dikte=" + preferences.DictationPose + " (izin sesi ini). " : "") +
                    "STARTING. F12 / Stop tetap tersedia.";
            }
            catch (Exception e) when (e is Win32Exception or IOException
                                       or InvalidOperationException or
                                          UnauthorizedAccessException)
            {
                status = "ERROR · Tidak dapat membuka proses gesture";
                if (process != null && current == null)
                    process.Dispose();
                else if (process != null)
                    RequestStopInternal(process);
                return "Gagal menjalankan gesture lokal; periksa venv dan izin.";
            }
        }
    }

    internal string DiagnoseStartup(string? root) =>
        DiagnoseStartupInternal(root, false);

    internal string DiagnoseG15Parity(string? root) =>
        DiagnoseStartupInternal(root, true);

    private string DiagnoseStartupInternal(string? root, bool g15Parity)
    {
        if (!TrustedPython(root))
            return "Python gesture lokal tidak tersedia; kamera tetap OFF.";
        lock (sync)
        {
            if (current != null)
                return "STOP gesture lebih dahulu sebelum melakukan audit.";
            if (diagnosisRunning)
                return "Audit startup masih berjalan; kamera tetap OFF.";
            var cancel = new CancellationTokenSource();
            diagnosisCancel = cancel;
            diagnosisRunning = true;
            startedAtTicks = Stopwatch.GetTimestamp();
            status = g15Parity
                ? "DIAG G15 · Memeriksa lock input dan thread STOP, kamera OFF"
                : "DIAG · Memulai pemeriksaan lingkungan Capri";
            _ = Task.Run(() => RunDiagnosisAsync(root!, cancel, g15Parity));
            return "Pemeriksaan tanpa kamera dimulai. Status tampil di bawah.";
        }
    }

    private async Task RunDiagnosisAsync(string root, CancellationTokenSource cancel,
                                         bool g15Parity)
    {
        (string Result, string Stage, string Environment) outcome =
            ("transport_failed", "launch", "unknown");
        try
        {
            outcome = await CapriGestureStartupDoctor.RunAsync(
                root,
                label => {
                    lock (sync)
                    {
                        if (diagnosisRunning && !cancel.IsCancellationRequested &&
                            ReferenceEquals(diagnosisCancel, cancel))
                            status = label;
                    }
                }, cancel.Token, g15Parity);
        }
        catch (Exception)
        {
            // This is the no-camera probe only. Never leave the UI in
            // DIAG RUNNING if an unexpected managed exception occurs.
            outcome = ("transport_failed", "unknown", "unknown");
        }
        finally
        {
            lock (sync)
            {
                if (ReferenceEquals(diagnosisCancel, cancel))
                {
                    diagnosisRunning = false;
                    diagnosisCancel = null;
                    status = (g15Parity ? "OFF · DIAG G15 " :
                              "OFF · DIAG ") + outcome.Result +
                             " | last_stage=" + outcome.Stage +
                             " | env_flags=" + outcome.Environment +
                             " | camera=OFF";
                }
            }
            cancel.Dispose();
        }
    }

    internal string Stop()
    {
        lock (sync)
        {
            if (current == null && diagnosisRunning)
            {
                diagnosisCancel?.Cancel();
                status = "DIAG · Pembatalan diminta; kamera OFF";
                return "Menghentikan audit tanpa kamera.";
            }
            if (current == null) return "Sesi gesture sudah OFF.";
            RequestStopInternal(current);
            return "Menghentikan gesture... tunggu status OFF; F12 cadangan.";
        }
    }

    private void RequestStopInternal(Process process)
    {
        if (stopSent) return;
        bool starting = status.StartsWith("STARTING · ", StringComparison.Ordinal);
        stopSent = true;
        if (activeDictationConsent && activeSessionId != null && dictationRequest != null)
            try { TrustedDictationSignal?.Invoke(activeSessionId, "cancel",
                "gmic-" + Guid.NewGuid().ToString("N")); } catch (Exception) { }
        cursorFeedback?.RequestHide();
        status = starting
            ? "STOPPING · Stop dikirim; menunggu import native selesai jika masih berjalan"
            : "STOPPING · Meminta pelepasan mouse dan kamera";
        try
        {
            if (!process.HasExited)
            {
                process.StandardInput.WriteLine(StopCommand);
                process.StandardInput.Flush();
                process.StandardInput.Close(); // EOF also requests stop
            }
        }
        catch (Exception e) when (e is IOException or InvalidOperationException
                                   or ObjectDisposedException)
        {
            status = "STOP REQUEST FAILED · Tekan F12 di Windows";
        }
    }

    // Safe for avatar exit or character/pack change. No forced process kill;
    // the Python stdin watcher stops and releases via its finally block.
    internal void RequestShutdown() => Stop();

    internal string DictationStatus
    {
        get { lock (sync) return dictationStatus; }
    }

    // Only an owner-loop receipt correlated to the current hold unlocks
    // the child input gate. Stale receipts cannot unlock a later hold.
    internal bool AcceptDictationStatus(string session, string request, string state)
    {
        lock (sync)
        {
            if (current == null || stopSent || !activeDictationConsent ||
                session != activeSessionId || request != dictationRequest)
                return false;
            string next = state switch {
                "recording" => "DIKTE · Sedang merekam",
                "transcribing" => "DIKTE · Memproses Whisper",
                "submitted" => "DIKTE · Teks dikirim ke Windows (hasil belum diverifikasi)",
                "target_blocked" => "DIKTE · Kolom input tidak terverifikasi",
                "invalid_text" => "DIKTE · Teks kosong/tidak valid",
                "cancelled" => "DIKTE · Dibatalkan",
                "blocked" => "DIKTE · Tidak tersedia / sibuk",
                "unverified" => "DIKTE · Input tidak terverifikasi",
                "recorder_blocked" => "DIKTE · Recorder tidak aman; STOP",
                _ => ""
            };
            if (next.Length == 0) return false;
            dictationStatus = next;
            if (state is "recording" or "transcribing") return true;
            if (state is "recorder_blocked" or "unverified")
            {
                RequestStopInternal(current);
                return true;
            }
            try
            {
                current.StandardInput.WriteLine("CUI DICTATION DONE " + dictationSequence);
                current.StandardInput.Flush();
                dictationRequest = null;
                return true;
            }
            catch (Exception e) when (e is IOException or InvalidOperationException or ObjectDisposedException)
            {
                RequestStopInternal(current);
                return false;
            }
        }
    }

    private async Task WatchProcessAsync(Process process)
    {
        string? exitSessionId = null;
        bool exitConfirmed = false;
        string lastReason = "";
        string lastAudit = "";
        string lastFailureStage = "";
        string lastPhase = "process_launch";
        try
        {
            while (await process.StandardOutput.ReadLineAsync() is { } line)
            {
                // G24.3: one fixed informational failure state. Never
                // authorize camera, tool or window action from stdout.
                if (line == "[C16-G243] preview_hidden_fallback_off")
                {
                    lock (sync)
                        if (ReferenceEquals(current, process) && !stopSent)
                            previewFallbackStatus =
                                " · Preview HIDE tidak tersedia → OFF";
                    continue;
                }
                // G24.2: status-only acknowledgement for a bounded
                // already-consented keyboard preset. This cannot initiate
                // any OS input from the parent, run tools or change mapping.
                int keyboardSlot = ParseKeyboardSlotStatus(line);
                if (keyboardSlot != 0)
                {
                    lock (sync)
                        if (ReferenceEquals(current, process) &&
                            mappingSession && !stopSent &&
                            keyboardStatusCount < 30)
                        {
                            keyboardStatusCount++;
                            lastKeyboardStatus = Environment.NewLine +
                                "KEYBOARD | Slot " + keyboardSlot +
                                " submitted (respons aplikasi tidak dijamin)";
                        }
                    continue;
                }
                // Only exact, local G17.2 stage tokens are allowed. Any
                // startup wait is visible (with elapsed seconds) without
                // dumping arbitrary Python stdout or private camera data.
                if (line.StartsWith("[CUI-DICTATION] ", StringComparison.Ordinal))
                {
                    var match = System.Text.RegularExpressions.Regex.Match(line,
                        @"\A\[CUI-DICTATION\] (hold|release|cancel) ([1-9][0-9]{0,2})\z");
                    if (match.Success && int.TryParse(match.Groups[2].Value, out int sequence))
                    {
                        lock (sync)
                        {
                            if (ReferenceEquals(current, process) && activeDictationConsent &&
                                !stopSent && activeSessionId != null)
                            {
                                string action = match.Groups[1].Value;
                                if (action == "hold" && dictationRequest == null && sequence > dictationSequence)
                                {
                                    dictationSequence = sequence;
                                    dictationRequest = "gmic-" + Guid.NewGuid().ToString("N");
                                    dictationStatus = "DIKTE · Meminta mic";
                                    try { TrustedDictationSignal?.Invoke(activeSessionId, action, dictationRequest); }
                                    catch (Exception) { RequestStopInternal(process); }
                                }
                                else if (action != "hold" && sequence == dictationSequence && dictationRequest != null)
                                    try { TrustedDictationSignal?.Invoke(activeSessionId, action,
                                        "gmic-" + Guid.NewGuid().ToString("N")); }
                                    catch (Exception) { RequestStopInternal(process); }
                            }
                        }
                    }
                    continue;
                }
                if (line is "[C16-G23MIC] hold" or
                             "[C16-G23MIC] release" or
                             "[C16-G23MIC] cancel")
                {
                    string? micSession = null;
                    lock (sync)
                        if (ReferenceEquals(current, process) &&
                            activeMicConsent && !stopSent)
                            micSession = activeSessionId;
                    if (micSession is not null)
                        try { TrustedMicSignal?.Invoke(
                            micSession, line["[C16-G23MIC] ".Length..]); }
                        catch (Exception) { }
                    continue;
                }
                string? stage = CapriGestureStartupPolicy.StageLabel(line);
                if (stage != null)
                {
                    lastPhase = line["[C16-G172] phase=".Length..];
                    lock (sync)
                        if (ReferenceEquals(current, process) && !stopSent)
                        {
                            status = stage;
                            stageStartedAtTicks = Stopwatch.GetTimestamp();
                        }
                    continue;
                }
                // Only known constant state markers from our owned
                // subprocess, no arbitrary stdout or camera coordinates.
                if (line == "[C16-G15] camera_active" ||
                    line == "[C16-G15] input_armed")
                {
                    lastPhase = line.EndsWith("camera_active",
                        StringComparison.Ordinal) ? "camera_active" : "input_armed";
                    lock (sync)
                        if (ReferenceEquals(current, process) && !stopSent)
                            status = line.EndsWith("camera_active",
                                StringComparison.Ordinal)
                                ? "CAMERA ON · Menunggu stabilisasi"
                                : mappingSession
                                    ? "ACTIVE · MAPPING G24 mouse/keyboard (F12 / STOP)"
                                    : "ACTIVE · Gesture G15 siap (F12 / STOP)";
                    continue;
                }
                // G24.5b: visual-only noninput feedback, exact six-token
                // contract. The parent must still own the active mapping
                // session. No stdout-derived text or input control.
                string? cue = ParseGestureStateFeedback(line);
                if (cue != null)
                {
                    CapriGestureCursorFeedback? feedback = null;
                    lock (sync)
                        if (ReferenceEquals(current, process) &&
                            mappingSession && !stopSent)
                            feedback = cursorFeedback;
                    feedback?.NotifyState(cue);
                    continue;
                }
                // G23.3w: bounded, fixed-schema input gate snapshot. This
                // is a STATUS ONLY and can never authorize a camera
                // session, change a mapping, or send a mouse action.
                const string gatePrefix = "[C16-G23W] ";
                if (line.StartsWith(gatePrefix, StringComparison.Ordinal) &&
                    line.Length <= 140)
                {
                    var match = System.Text.RegularExpressions.Regex.Match(
                        line[gatePrefix.Length..],
                        @"\Apose=([a-z_]{3,24}|NEUTRAL|MOVE|SCROLL|LEFT_CLICK|RIGHT_CLICK) mode=(off|move|click|scroll|hold|drag|none|nav|pause|legacy|keyboard) gate=(no_hand|neutral|disabled|tracking|rearm|handoff|blocked|moving|rate|dwell|action|other) ready=([01]) rearm=([01]) moves=([0-9]{1,7})\z");
                    if (match.Success &&
                        (CapriGestureMappingPreferences.PoseIds.Contains(
                             match.Groups[1].Value, StringComparer.Ordinal) ||
                         match.Groups[1].Value is "NEUTRAL" or "MOVE" or
                                                  "SCROLL" or "LEFT_CLICK" or
                                                  "RIGHT_CLICK"))
                    {
                        string label = " | Pose=" + match.Groups[1].Value +
                            " Map=" + match.Groups[2].Value +
                            " Gate=" + match.Groups[3].Value +
                            " R=" + match.Groups[4].Value +
                            "/" + match.Groups[5].Value +
                            " Moves=" + match.Groups[6].Value +
                            (match.Groups[3].Value == "handoff"
                                ? " · Tahan Open Palm 150ms" : "");
                        lock (sync)
                            if (ReferenceEquals(current, process) && !stopSent)
                                {
                                    liveGateStatus = label;
                                    lastGatePulseTicks = Stopwatch.GetTimestamp();
                                }
                    }
                    continue;
                }
                // G23.3z: provenance of an actual safe handoff.
                // Strict, fixed, local-only values; never parse arbitrary
                // child output into Settings text or into an action.
                var handoff = ParseHandoffDiagnostic(line);
                if (handoff != null)
                {
                    lock (sync)
                        if (ReferenceEquals(current, process) && !stopSent)
                            lastHandoffStatus = handoff;
                    continue;
                }
                // G23.3o: display-only allowlisted mic pose diagnostics.
                // This NEVER grants microphone ownership or permissions.
                const string posePrefix = "[C16-G23MIC] pose selected=";
                if (line.StartsWith(posePrefix, StringComparison.Ordinal) &&
                    line.Length <= 110)
                {
                    string[] pair = line[posePrefix.Length..].Split(
                        " observed=", StringSplitOptions.None);
                    if (pair.Length == 2 &&
                        CapriGesturePreferences.HoldToTalkPoseChoices.Contains(
                            pair[0], StringComparer.Ordinal) &&
                        (CapriGesturePreferences.HoldToTalkPoseChoices.Contains(
                            pair[1], StringComparer.Ordinal) ||
                         pair[1] is "neutral_none" or "cursor_only" or "open_palm"))
                        lock (sync)
                            if (ReferenceEquals(current, process) &&
                                activeMicConsent && !stopSent)
                                micPoseDiagnostic = " | MIC " + pair[0] +
                                                    " → " + pair[1];
                    continue;
                }
                if (line is "[C16-G23V] cursor_output_constrained" or
                             "[C16-G23T] cursor_output_blocked" or
                             "[C16-G23O] pointer_takeover_pause" or
                             "[C16-G23O] app_focus_changed" or
                             "[C16-G23O] external_mouse_pause" or
                             "[C16-G23O] external_mouse_rearmed" or
                             "[C16-G23O] neutral_rearmed" or
                             "[C16-G23O] preview_hidden")
                {
                    string label = line switch {
                        "[C16-G23V] cursor_output_constrained" =>
                            " | Jeda: posisi kursor tidak cocok · Open Palm",
                        "[C16-G23T] cursor_output_blocked" =>
                            " | Jeda: Windows menolak gerak kursor · Open Palm",
                        "[C16-G23O] pointer_takeover_pause" =>
                            " | Kursor dipindah aplikasi · telapak netral",
                        "[C16-G23O] app_focus_changed" =>
                            " | Berpindah aplikasi · rearm",
                        "[C16-G23O] external_mouse_pause" =>
                            " | Jeda mouse fisik",
                        "[C16-G23O] external_mouse_rearmed" =>
                            " | Menunggu telapak netral",
                        "[C16-G23O] neutral_rearmed" =>
                            " | Gesture siap lintas aplikasi",
                        _ => " | Preview tersembunyi (kamera aktif)",
                    };
                    lock (sync)
                        if (ReferenceEquals(current, process) && !stopSent)
                            externalAppDiagnostic = label;
                    continue;
                }
                // Numeric performance data is shown even when preview is
                // minimized/hidden. Do not echo arbitrary child stdout.
                string? perf = ParsePerformanceStatus(line);
                if (perf != null)
                {
                    lock (sync)
                        if (ReferenceEquals(current, process) && !stopSent)
                            performanceStatus = perf;
                    continue;
                }
                string? activeRate = ParseActiveRateStatus(line);
                if (activeRate != null)
                {
                    lock (sync)
                        if (ReferenceEquals(current, process) && !stopSent)
                            activeRateStatus = activeRate;
                    continue;
                }
                string? blockedRate = ParseRateDenialStatus(line);
                if (blockedRate != null)
                {
                    CapriGestureCursorFeedback? feedback = null;
                    lock (sync)
                        if (ReferenceEquals(current, process) &&
                            mappingSession && !stopSent)
                        {
                            lastRateDenialStatus = blockedRate;
                            lastRateDenialTicks = Stopwatch.GetTimestamp();
                            feedback = cursorFeedback;
                        }
                    // Only the already allowlisted TRUE_RATE_DENIAL marker
                    // may request a visual cue. The cue cannot send input.
                    feedback?.NotifyRateLimit();
                    continue;
                }
                // G23.3s: fixed allowlisted fault category and stage only.
                // Never render raw exception messages or arbitrary stdout.
                const string failurePrefix = "[C16-G23S] failure phase=";
                if (line.StartsWith(failurePrefix, StringComparison.Ordinal) &&
                    line.Length <= 90)
                {
                    string[] parts = line[failurePrefix.Length..].Split(
                        " kind=", StringSplitOptions.None);
                    if (parts.Length == 2 &&
                        (parts[0] is "preparing" or "landmarker" or
                         "camera_open" or "owner_loop" or "prearm" or
                         "inference" or "input_gate" or "preview") &&
                        (parts[1] is "permission" or "io" or "value" or
                         "runtime" or "other"))
                        lastFailureStage = " · stage=" + parts[0] +
                                           " · kind=" + parts[1];
                    continue;
                }
                // Decode only a fixed numeric diagnostic grammar. The
                // status never includes free-form stdout, coordinates or
                // camera/hand data from the child process.
                var audit = CapriGestureAuditPolicy.Summary(line);
                if (audit != null)
                {
                    lastAudit = audit;
                    continue;
                }
                // No raw stdout forwarding into UI. Accept ONLY a bounded
                // constant stop reason; never expose camera paths or data.
                const string marker = "[C16-G14] stopped: ";
                int start = line.IndexOf(marker, StringComparison.Ordinal);
                if (start < 0) continue;
                start += marker.Length;
                int end = line.IndexOf(';', start);
                if (end < 0 || end - start is < 1 or > 48) continue;
                string proposed = line[start..end];
                if (System.Text.RegularExpressions.Regex.IsMatch(
                    proposed, @"\A[a-z0-9_]+\z"))
                    lastReason = proposed;
            }
            await process.WaitForExitAsync();
            exitConfirmed = true;
        }
        catch (Exception e) when (e is IOException or InvalidOperationException
                                   or ObjectDisposedException)
        {
            lastReason = "transport_error";
        }
        finally
        {
            // EOF/reader failure is NOT evidence of process termination.
            // Stop cooperatively, then retain the managed process lease
            // until the OS confirms exit; never allow a second camera child.
            if (!exitConfirmed)
            {
                try
                {
                    lock (sync)
                        if (ReferenceEquals(current, process))
                            RequestStopInternal(process);
                    await process.WaitForExitAsync();
                    exitConfirmed = true;
                }
                catch (Exception e) when (e is IOException or
                       InvalidOperationException or ObjectDisposedException)
                {
                    // Retain handle as uncertain. Never publish an exit ACK.
                }
            }
            CapriGestureCursorFeedback? finishedOverlay = null;
            lock (sync)
            {
                if (ReferenceEquals(current, process))
                {
                    finishedOverlay = cursorFeedback;
                    if (exitConfirmed) cursorFeedback = null;
                    // Never infer session identity or authority from stdout.
                    // Only notify if the managed process really terminated.
                    if (!exitConfirmed)
                        try { exitConfirmed = process.HasExited; }
                        catch (InvalidOperationException) { }
                    if (exitConfirmed)
                    {
                        exitSessionId = activeSessionId;
                        activeSessionId = null;
                        activeMicConsent = false;
                        activeDictationConsent = false;
                        dictationRequest = null;
                        dictationStatus = "";
                    }
                    if (!exitConfirmed)
                    {
                        status = "UNCERTAIN · Proses kamera belum terbukti berhenti";
                    }
                    else
                    {
                    // An abrupt child crash or broken output transport may
                    // skip the ordinary [C16-G14] stopped marker. Distinguish
                    // that from a legitimate operator STOP, without logging
                    // process args, window names or user content.
                    string exitReason = lastReason;
                    if (exitReason.Length == 0)
                    {
                        try {
                            exitReason = process.ExitCode == 0
                                ? "no_stop_marker_exit_zero"
                                : "no_stop_marker_exit_nonzero";
                        }
                        catch (Exception e) when (e is InvalidOperationException
                                                 or Win32Exception)
                        {
                            exitReason = "no_stop_marker_exit_unknown";
                        }
                    }
                    status = "OFF · " + exitReason + lastFailureStage +
                        lastAudit +
                        (lastReason == "operator_stop" ?
                            " · stop_at=" + lastPhase : "");
                    current = null;
                    stopSent = false;
                    mappingSession = false;
                    performanceStatus = "";
                    activeRateStatus = "";
                    micPoseDiagnostic = "";
                    externalAppDiagnostic = "";
                    liveGateStatus = "";
                    lastHandoffStatus = "";
                    lastKeyboardStatus = "";
                    previewFallbackStatus = "";
                    keyboardStatusCount = 0;
                    lastGatePulseTicks = 0;
                    lastRateDenialStatus = "";
                    lastRateDenialTicks = 0;
                    }
                }
            }
            if (finishedOverlay != null)
                if (exitConfirmed) finishedOverlay.RequestDispose();
                else finishedOverlay.RequestHide();
            if (exitSessionId is not null)
                try { TrustedSessionExited?.Invoke(exitSessionId); }
                catch (Exception) { /* never crash the gesture watcher */ }
            if (exitConfirmed)
                process.Dispose();
        }
    }
}
