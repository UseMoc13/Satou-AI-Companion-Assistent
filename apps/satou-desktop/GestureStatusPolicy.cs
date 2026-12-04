using System;
using System.Collections.Generic;
using System.Text.Json;

namespace Satou.Desktop;

/// <summary>
/// C16-G10.1: strictly read-only, local-only Gesture status projection.
/// Parsing a status is NOT permission to open a camera or control input.
/// This code never launches processes or sends events back to Python.
/// </summary>
internal sealed record GestureStatusView(
    string Phase, string Reason, bool CameraMayBeActive)
{
    internal string Caption => Phase switch
    {
        "prearm" => "Gesture: stabilisasi",
        "waiting_hand" => "Gesture: menunggu tangan",
        "armed" => "Gesture: siap",
        "moving" => "Gesture: cursor bergerak",
        "paused" => "Gesture: jeda",
        "stopped" => "Gesture: dihentikan",
        _ => "Gesture: nonaktif"
    };
}

internal static class GestureStatusPolicy
{
    private static readonly HashSet<string> Phases = new(StringComparer.Ordinal)
    {
        "off", "prearm", "waiting_hand", "armed", "moving", "paused", "stopped"
    };

    // Exactly the known server-side constant reasons. No private text, titles,
    // coordinates, paths or model responses can be accepted as a status reason.
    private static readonly HashSet<string> Reasons = new(StringComparer.Ordinal)
    {
        "idle", "waiting_stability", "waiting_open_hand", "anchor_ready",
        "bounded_motion", "tracking_paused", "gesture_not_open",
        "emergency_f12", "manual_pointer_takeover", "mouse_button_held",
        "user_stop", "window_closed", "move_limit", "frame_limit",
        "session_limit", "hand_not_found", "tracking_lost",
        "startup_unstable", "camera_read_failed", "camera_unavailable",
        "lease_revoked", "desktop_input_busy_or_unavailable",
        "consent_denied", "cursor_unavailable", "cursor_move_failed",
        "cursor_postcheck_failed", "session_runtime_failed",
        "invalid_transition", "authorization_missing", "invalid_event",
        "cleanup_failed", "operator_stop"
    };

    internal static bool TryParse(string? json, out GestureStatusView? value)
    {
        value = null;
        if (string.IsNullOrWhiteSpace(json) || json.Length > 640)
            return false;
        try
        {
            using var doc = JsonDocument.Parse(json);
            var root = doc.RootElement;
            if (root.ValueKind != JsonValueKind.Object)
                return false;
            int count = 0;
            foreach (var prop in root.EnumerateObject())
            {
                count++;
                if (prop.Name is not (
                    "phase" or "reason" or "ready_for_gesture"
                    or "camera_may_be_active"
                    or "cursor_can_move_after_new_frame"))
                    return false;
            }
            if (count != 5)
                return false;
            if (!root.TryGetProperty("phase", out var phaseNode) ||
                !root.TryGetProperty("reason", out var reasonNode) ||
                !root.TryGetProperty("ready_for_gesture", out var readyNode) ||
                !root.TryGetProperty("camera_may_be_active", out var cameraNode) ||
                !root.TryGetProperty("cursor_can_move_after_new_frame", out var moveNode))
                return false;
            if (phaseNode.ValueKind != JsonValueKind.String ||
                reasonNode.ValueKind != JsonValueKind.String ||
                readyNode.ValueKind is not (JsonValueKind.True or JsonValueKind.False) ||
                cameraNode.ValueKind is not (JsonValueKind.True or JsonValueKind.False) ||
                moveNode.ValueKind is not (JsonValueKind.True or JsonValueKind.False))
                return false;

            string? phase = phaseNode.GetString();
            string? reason = reasonNode.GetString();
            if (phase is null || reason is null ||
                !Phases.Contains(phase) || !Reasons.Contains(reason))
                return false;
            bool ready = readyNode.GetBoolean();
            bool camera = cameraNode.GetBoolean();
            bool move = moveNode.GetBoolean();

            // STOPPED is allowed to report camera MAY STILL be active until
            // Python has finished cleanup. It must never advertise movement.
            bool active = phase is "armed" or "moving";
            if (ready != active || move != active)
                return false;
            if (phase == "off" && (camera || reason != "idle"))
                return false;
            if (phase is "prearm" or "waiting_hand" or "armed"
                    or "moving" or "paused")
            {
                if (!camera)
                    return false;
            }

            value = new GestureStatusView(phase, reason, camera);
            return true;
        }
        catch (JsonException)
        {
            return false;
        }
    }
}
