using System;
using System.IO;
using System.Globalization;
using System.Text;

namespace Satou.Desktop;

internal readonly record struct CapriLivingPreferences(
    bool Startup, bool Speech, bool Expression,
    int SpeechMinMinutes, int SpeechMaxMinutes,
    int ExpressionMinSeconds, int ExpressionMaxSeconds)
{
    internal static CapriLivingPreferences Default => new(true, true, true, 3, 8, 30, 100);
    internal static CapriLivingPreferences SafeOff => new(false, false, false, 10, 30, 30, 100);
    internal bool Valid =>
        SpeechMinMinutes is >= 1 and <= 60 &&
        SpeechMaxMinutes >= SpeechMinMinutes && SpeechMaxMinutes <= 180 &&
        ExpressionMinSeconds is >= 10 and <= 600 &&
        ExpressionMaxSeconds >= ExpressionMinSeconds && ExpressionMaxSeconds <= 900;

    internal string Format() => FormattableString.Invariant(
        $"{(Startup ? 1 : 0)},{(Speech ? 1 : 0)},{(Expression ? 1 : 0)},{SpeechMinMinutes},{SpeechMaxMinutes},{ExpressionMinSeconds},{ExpressionMaxSeconds}");

    internal static bool TryParse(string? value, out CapriLivingPreferences p)
    {
        p = SafeOff;
        if (value == null || value.Length > 64) return false;
        var v = value.Split(',');
        if (v.Length is not (5 or 7) ||
            v[0] is not ("0" or "1") || v[1] is not ("0" or "1") ||
            v[2] is not ("0" or "1") ||
            !int.TryParse(v[3], NumberStyles.None, CultureInfo.InvariantCulture, out int speechMin) ||
            !int.TryParse(v[4], NumberStyles.None, CultureInfo.InvariantCulture, out int speechMax))
            return false;

        // Five-field files are the previous version: retain the owner's
        // conversation interval and add the new idle-chatter default.
        int expressionMin = 30, expressionMax = 100;
        if (v.Length == 7 &&
            (!int.TryParse(v[5], NumberStyles.None, CultureInfo.InvariantCulture, out expressionMin) ||
             !int.TryParse(v[6], NumberStyles.None, CultureInfo.InvariantCulture, out expressionMax)))
            return false;

        var next = new CapriLivingPreferences(v[0] == "1", v[1] == "1", v[2] == "1",
            speechMin, speechMax, expressionMin, expressionMax);
        if (!next.Valid) return false;
        p = next;
        return true;
    }

    internal static string PathFor(string root) =>
        Path.Combine(root, "workspace", "avatar", "capri-living-v1.txt");

    internal static CapriLivingPreferences Load(string? root)
    {
        if (string.IsNullOrWhiteSpace(root)) return SafeOff;
        try
        {
            string path = PathFor(root);
            if (!CapriHeadPatPreferences.SafePath(path)) return SafeOff;
            using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read);
            if (stream.Length is < 1 or > 64) return SafeOff;
            var bytes = new byte[(int)stream.Length];
            stream.ReadExactly(bytes);
            return TryParse(Encoding.ASCII.GetString(bytes), out var value) ? value : SafeOff;
        }
        catch (FileNotFoundException) { return Default; }
        catch (DirectoryNotFoundException) { return Default; }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException)
        { return SafeOff; }
    }

    internal static bool Save(string? root, CapriLivingPreferences p) =>
        !string.IsNullOrWhiteSpace(root) && p.Valid &&
        CapriHeadPatPreferences.SaveText(PathFor(root), p.Format());
}

internal enum CapriLivingEvent { None, Startup, Speech, Chatter, Expression }

internal sealed class CapriLivingSchedule
{
    private bool readySeen;
    private long startupAt = -1, startupEnd = -1, lastTick = -1;
    internal long ConversationDueAt { get; private set; } = -1;
    internal long ChatterDueAt { get; private set; } = -1;
    // Compatibility/readability alias for diagnostics that previously showed
    // the single conversation countdown.
    internal long DueAt => ConversationDueAt;
    internal bool StartupPending => startupAt >= 0;
    internal string StartupState { get; private set; } = "waiting-ready";

    internal static bool InputAllows(bool startup, Func<bool> quiet) => startup || quiet();
    internal static int AmbientIdleThresholdMs(int mischiefIdleSeconds) =>
        Math.Clamp(mischiefIdleSeconds, 5, 30) * 1000;

    internal CapriLivingPreferences Preferences { get; private set; } = CapriLivingPreferences.SafeOff;

    internal void Configure(CapriLivingPreferences p)
    {
        Preferences = p.Valid ? p : CapriLivingPreferences.SafeOff;
        ResetAmbient();
        if (!Preferences.Startup && StartupPending)
        {
            startupAt = startupEnd = -1;
            StartupState = "disabled";
        }
    }

    private static long Add(long now, long delay) =>
        now > long.MaxValue - delay ? long.MaxValue : now + delay;

    private void ResetAmbient()
    {
        ConversationDueAt = -1;
        ChatterDueAt = -1;
    }

    internal void Ready(long now, bool capri)
    {
        if (readySeen || now < 0) return;
        readySeen = true;
        if (capri && Preferences.Startup)
        {
            startupAt = Add(now, 2000);
            startupEnd = Add(now, 90000);
            StartupState = "pending";
        }
        else StartupState = capri ? "disabled" : "inactive-at-ready";
    }

    internal void Stop()
    {
        if (StartupPending) StartupState = "stopped";
        startupAt = startupEnd = -1;
        ResetAmbient();
    }

    internal CapriLivingEvent Tick(
        long now, bool active, bool eligible, bool deferDue,
        int conversationWaitRoll, int chatterWaitRoll,
        bool speechAvailable = true, bool chatterAvailable = true,
        bool expressionAvailable = true)
    {
        if (now < 0 || now < lastTick) return CapriLivingEvent.None;
        lastTick = now;
        if (!active)
        {
            Stop();
            return CapriLivingEvent.None;
        }
        if (startupAt >= 0 && now >= startupEnd)
        {
            startupAt = startupEnd = -1;
            StartupState = "expired";
        }
        if (startupAt >= 0)
        {
            if (!eligible || now < startupAt) return CapriLivingEvent.None;
            startupAt = startupEnd = -1;
            ResetAmbient();
            StartupState = "selected";
            return CapriLivingEvent.Startup;
        }

        bool conversation = Preferences.Speech && speechAvailable;
        // Silent mode may still show the legacy visual reaction; spoken idle
        // chatter additionally requires the Avatar Control voice policy.
        bool chatter = Preferences.Expression && (chatterAvailable || expressionAvailable);
        if (!eligible)
        {
            // Only a voice reservation defers already-due work. User activity,
            // pause, settings, fullscreen and other gates restart both chances.
            if (!deferDue) ResetAmbient();
            return CapriLivingEvent.None;
        }
        if (!conversation && !chatter)
        {
            ResetAmbient();
            return CapriLivingEvent.None;
        }

        if (conversation && ConversationDueAt < 0)
        {
            long span = (Preferences.SpeechMaxMinutes - Preferences.SpeechMinMinutes) * 60000L;
            ConversationDueAt = Add(now,
                Preferences.SpeechMinMinutes * 60000L + Math.Clamp((long)conversationWaitRoll, 0, span));
        }
        if (chatter && ChatterDueAt < 0)
        {
            long span = (Preferences.ExpressionMaxSeconds - Preferences.ExpressionMinSeconds) * 1000L;
            ChatterDueAt = Add(now,
                Preferences.ExpressionMinSeconds * 1000L + Math.Clamp((long)chatterWaitRoll, 0, span));
        }

        bool conversationDue = conversation && ConversationDueAt >= 0 && now >= ConversationDueAt;
        bool chatterDue = chatter && ChatterDueAt >= 0 && now >= ChatterDueAt;
        if (conversationDue)
        {
            ConversationDueAt = -1;
            return CapriLivingEvent.Speech;
        }
        if (chatterDue)
        {
            ChatterDueAt = -1;
            return CapriLivingEvent.Chatter;
        }
        return CapriLivingEvent.None;
    }

    internal static string StartupCue(int hour, int roll)
    {
        if (hour < 0 || hour > 23 || (roll & 1) == 1)
            return Cue(CapriLivingEvent.Startup, null, roll, "");
        return hour is >= 5 and < 11 ? "living-start-morning" :
            hour is >= 11 and < 15 ? "living-start-afternoon" :
            hour is >= 15 and < 19 ? "living-start-evening" : "living-start-night";
    }

    internal static string Cue(CapriLivingEvent kind, CapriMood? mood, int roll, string previous)
    {
        string[] list = kind switch
        {
            CapriLivingEvent.Startup => new[] { "living-start-a", "living-start-b", "living-start-c" },
            CapriLivingEvent.Speech when mood == CapriMood.Playful || mood == CapriMood.Happy => new[]
            {
                "living-talk-odd-idea", "living-talk-plot-twist", "living-talk-small-win",
                "living-talk-soundtrack", "living-talk-playful", "living-talk-c", "living-talk-e"
            },
            CapriLivingEvent.Speech when mood == CapriMood.Sleepy => new[]
            {
                "living-talk-breather", "living-talk-soundtrack", "living-talk-small-win",
                "living-talk-sleepy", "living-talk-b", "living-talk-d"
            },
            CapriLivingEvent.Speech => new[]
            {
                "living-talk-small-win", "living-talk-curiosity", "living-talk-plot-twist",
                "living-talk-breather", "living-talk-a", "living-talk-b", "living-talk-c", "living-talk-d", "living-talk-e"
            },
            _ => Array.Empty<string>()
        };
        if (list.Length == 0) return "";
        int i = (roll & int.MaxValue) % list.Length;
        return list[i] == previous ? list[(i + 1) % list.Length] : list[i];
    }

    internal static string ChatterCue(CapriMood? mood, int roll, string previous)
    {
        string[] list = mood == CapriMood.Sleepy
            ? new[] { "living-chatter-sleepy", "living-chatter-bored", "living-chatter-yawn", "living-chatter-quiet" }
            : mood == CapriMood.Playful || mood == CapriMood.Happy
                ? new[] { "living-chatter-tease", "living-chatter-observe", "living-chatter-prank", "living-chatter-smirk", "living-chatter-snack" }
                : new[] { "living-chatter-observe", "living-chatter-bored", "living-chatter-tease", "living-chatter-snack", "living-chatter-quiet", "living-chatter-prank" };
        int i = (roll & int.MaxValue) % list.Length;
        return list[i] == previous ? list[(i + 1) % list.Length] : list[i];
    }

    internal static string Expression(CapriMood? mood, int roll, string previous)
    {
        string[] list = mood == CapriMood.Sleepy ? new[] { "face-sleepy", "face-blink" } :
            mood == CapriMood.Playful ? new[] { "face-smug", "face-wink", "face-laugh" } :
            new[] { "face-smile", "face-wink", "face-blink" };
        int i = (roll & int.MaxValue) % list.Length;
        return list[i] == previous ? list[(i + 1) % list.Length] : list[i];
    }
}
