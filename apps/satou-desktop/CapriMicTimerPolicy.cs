using System;

namespace Satou.Desktop;

// UI-only clock, derived from Python's confirmed voice.phase event.
// Never use a button click itself as proof that audio is recording.
internal static class CapriMicTimerPolicy
{
    internal static bool IsRecording(string? phase) => phase == "recording";

    internal static string Elapsed(long nowMilliseconds, long startedMilliseconds)
    {
        long elapsed = Math.Max(0, nowMilliseconds - startedMilliseconds) / 1000;
        long minutes = elapsed / 60;
        long seconds = elapsed % 60;
        return minutes.ToString("00", System.Globalization.CultureInfo.InvariantCulture)
            + ":" + seconds.ToString("00", System.Globalization.CultureInfo.InvariantCulture);
    }

    internal const int IdleWidth = 126;
    internal const int RecordingWidth = 178;
    internal const int TimerWidth = RecordingWidth - IdleWidth;
}
