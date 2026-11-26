using System;
using System.Collections.Generic;

namespace Satou.Desktop;

/// <summary>
/// C16-G10.2: passive, local Gesture CLI status-line consumer.
/// Only a pre-approved LOCAL process stdout owner may feed this monitor.
/// Parsing is NOT process authentication and does NOT grant input consent.
/// No process launch, camera read, keyboard, Win32 input, IPC listener or cloud.
/// </summary>
internal sealed class GestureStatusStreamMonitor
{
    internal const string Prefix = "[C16-G10.1] ";
    private static readonly Dictionary<string, HashSet<string>> Next = new(StringComparer.Ordinal)
    {
        ["off"] = new(StringComparer.Ordinal) { "prearm" },
        ["prearm"] = new(StringComparer.Ordinal) { "prearm", "waiting_hand", "stopped" },
        ["waiting_hand"] = new(StringComparer.Ordinal) { "waiting_hand", "armed", "stopped" },
        ["armed"] = new(StringComparer.Ordinal) { "armed", "moving", "paused", "stopped" },
        ["moving"] = new(StringComparer.Ordinal) { "moving", "paused", "stopped" },
        ["paused"] = new(StringComparer.Ordinal) { "paused", "armed", "stopped" },
        ["stopped"] = new(StringComparer.Ordinal) { "stopped", "off" },
    };

    private static readonly HashSet<string> StopReasons = new(StringComparer.Ordinal)
    {
        "emergency_f12", "manual_pointer_takeover", "mouse_button_held",
        "user_stop", "window_closed", "move_limit", "frame_limit", "session_limit",
        "hand_not_found", "tracking_lost", "startup_unstable", "camera_read_failed",
        "camera_unavailable", "lease_revoked", "desktop_input_busy_or_unavailable",
        "consent_denied", "cursor_unavailable", "cursor_move_failed",
        "cursor_postcheck_failed", "session_runtime_failed", "invalid_transition",
        "authorization_missing", "invalid_event", "cleanup_failed", "operator_stop",
    };

    private GestureStatusView current = new("off", "idle", false);
    internal GestureStatusView Current => current;

    private static bool HasValidPhaseReason(GestureStatusView status) =>
        status.Phase switch
        {
            "off" => status.Reason == "idle" && !status.CameraMayBeActive,
            "prearm" => status.Reason == "waiting_stability" && status.CameraMayBeActive,
            "waiting_hand" => status.Reason == "waiting_open_hand" && status.CameraMayBeActive,
            "armed" => status.Reason == "anchor_ready" && status.CameraMayBeActive,
            "moving" => status.Reason == "bounded_motion" && status.CameraMayBeActive,
            "paused" => (status.Reason is "tracking_paused" or "gesture_not_open")
                && status.CameraMayBeActive,
            "stopped" => StopReasons.Contains(status.Reason),
            _ => false
        };

    internal bool TryConsume(string? line, out GestureStatusView? accepted)
    {
        accepted = null;
        // Fixed maximum length; reject shell output, MediaPipe warning, logs,
        // malformed JSON, and raw coordinate/window data by default.
        if (line is null || line.Length <= Prefix.Length ||
            line.Length > 700 || !line.StartsWith(Prefix, StringComparison.Ordinal))
            return false;
        if (!GestureStatusPolicy.TryParse(line.Substring(Prefix.Length), out var next) ||
            next is null || !HasValidPhaseReason(next))
            return false;
        if (!Next.TryGetValue(current.Phase, out var allowed) ||
            !allowed.Contains(next.Phase))
            return false;

        // A process cannot assert OFF without first emitting STOPPED. STOPPED
        // camera=true means camera MAY be active; keep that conservative
        // uncertainty until explicit cleanup is reported by the source.
        if (current.Phase == "stopped" && next.Phase == "off" &&
            current.CameraMayBeActive && next.CameraMayBeActive)
            return false;

        current = next;
        accepted = next;
        return true;
    }

    internal GestureStatusView TransportEndedUnexpectedly()
    {
        // This is a DISPLAY warning, NOT a claim the OS camera was closed.
        // Caller should still stop and reap any process it owns separately.
        if (current.Phase != "off")
            current = new GestureStatusView("stopped", "operator_stop", true);
        return current;
    }

    internal void ResetAfterExplicitCleanup()
    {
        // Only trusted owner of the process may call this after confirming
        // camera release AND process exit. No input permissions are granted.
        current = new GestureStatusView("off", "idle", false);
    }
}
