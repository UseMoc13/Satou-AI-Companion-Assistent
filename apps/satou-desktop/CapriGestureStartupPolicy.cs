using System;

namespace Satou.Desktop;

/// <summary>
/// G17.2: fixed local child-process startup stages. No raw stdout, file paths,
/// camera data, exception text, AI output or coordinates are shown in UI.
/// </summary>
internal static class CapriGestureStartupPolicy
{
    internal static string? StageLabel(string? line) => line switch
    {
        "[C16-G172] phase=awaiting_consent" =>
            "STARTING · Menunggu konfirmasi Python",
        "[C16-G172] phase=consent_accepted" =>
            "STARTING · Izin sesi diterima Python",
        "[C16-G172] phase=waiting_input_lock" =>
            "STARTING · Memeriksa kendali input Windows",
        "[C16-G172] phase=lock_acquired" =>
            "STARTING · Kendali input diperoleh",
        "[C16-G172] phase=validating_model" =>
            "STARTING · Memeriksa model tangan lokal",
        "[C16-G172] phase=loading_dependencies" =>
            "STARTING · Memeriksa dependensi gesture",
        "[C16-G172] phase=preloading_opencv" =>
            "STARTING · Memuat OpenCV sebelum input lock",
        "[C16-G172] phase=opencv_preloaded" =>
            "STARTING · OpenCV sudah dimuat",
        "[C16-G172] phase=preloading_mediapipe" =>
            "STARTING · Memuat MediaPipe sebelum input lock",
        "[C16-G172] phase=mediapipe_preloaded" =>
            "STARTING · MediaPipe sudah dimuat",
        "[C16-G172] phase=dependencies_preloaded" =>
            "STARTING · Dependensi lokal siap; memasang pengaman G15",
        "[C16-G172] phase=stop_listener_ready" =>
            "STARTING · Pengaman STOP aktif",
        "[C16-G172] phase=preload_failed" =>
            "STARTING · Gagal memuat dependensi lokal",
        "[C16-G172] phase=importing_opencv" =>
            "STARTING · Mengimpor OpenCV (cv2)",
        "[C16-G172] phase=opencv_ready" =>
            "STARTING · OpenCV siap",
        "[C16-G172] phase=importing_mediapipe" =>
            "STARTING · Mengimpor MediaPipe",
        "[C16-G172] phase=mediapipe_ready" =>
            "STARTING · MediaPipe siap",
        "[C16-G172] phase=initializing_landmarker" =>
            "STARTING · Menyiapkan detektor tangan",
        "[C16-G172] phase=opening_camera" =>
            "STARTING · Meminta akses kamera",
        "[C16-G172] phase=prearm" =>
            "CAMERA ON · Menunggu cursor stabil",
        _ => null
    };

    internal static string WithElapsed(string currentStatus, long elapsedSeconds)
    {
        if (!currentStatus.StartsWith("STARTING · ", StringComparison.Ordinal))
            return currentStatus;
        long seconds = Math.Max(0, Math.Min(elapsedSeconds, 86400));
        string note = seconds >= 15
            ? " · Masih memuat; STOP dapat membatalkan"
            : "";
        return currentStatus + " · " + seconds + "s" + note;
    }
}
