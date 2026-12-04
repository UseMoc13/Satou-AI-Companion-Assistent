using System;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace Satou.Desktop;

/// <summary>
/// H36-C2 local WinForms-to-Python bounded session event factory.
/// The nonce is a per-voice-launch capability for the existing PRIVATE stdio
/// channel; it is not a model credential, persisted setting or PC action grant.
/// </summary>
internal static class CapriPcSessionWire
{
    private static readonly Regex Hex32 = new("^[a-f0-9]{32}$", RegexOptions.CultureInvariant);
    private static readonly Regex Hex64 = new("^[a-f0-9]{64}$", RegexOptions.CultureInvariant);

    internal static string? Packet(string? nonce, string? sessionId,
        string action, long generation, long sequence, bool confirmed)
    {
        if (nonce == null || !Hex64.IsMatch(nonce) ||
            sessionId == null || !Hex32.IsMatch(sessionId) ||
            action is not ("start" or "pause" or "resume" or "stop" or "heartbeat") ||
            generation < 1 || generation > 9007199254740991L ||
            sequence < 1 || sequence > 9007199254740991L ||
            (action is "start" or "resume") != confirmed)
            return null;

        var packet = JsonSerializer.Serialize(new {
            version = 1, type = "pc.session",
            request_id = "pc-" + Guid.NewGuid().ToString("N"),
            payload = new {
                action, session_id = sessionId, generation, sequence,
                confirmed, character = "capri", nonce
            }
        });
        return System.Text.Encoding.UTF8.GetByteCount(packet) <= 512
            ? packet : null;
    }
}
