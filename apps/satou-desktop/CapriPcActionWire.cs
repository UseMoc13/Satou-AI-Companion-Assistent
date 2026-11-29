using System;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace Satou.Desktop;

/// <summary>
/// H36-C3B: local, nonce-bound, one-shot Notepad focus messages.
/// Never called by chat, model or voice routing. Same managed child pipe as C2.
/// </summary>
internal static class CapriPcActionWire
{
    private static readonly Regex Nonce = new("^[a-f0-9]{64}$", RegexOptions.CultureInvariant);
    private static readonly Regex Hex32 = new("^[a-f0-9]{32}$", RegexOptions.CultureInvariant);
    private static readonly Regex RequestId = new("^pca-[a-f0-9]{32}$", RegexOptions.CultureInvariant);

    internal const string Action = "focus_notepad";
    internal const string Description =
        "Fokuskan satu jendela Notepad yang sudah terbuka (tanpa mengetik atau klik).";

    internal static string? Prepare(string? nonce, string? sessionId, long generation,
                                    out string? requestId)
    {
        requestId = null;
        if (!ValidSession(nonce, sessionId, generation)) return null;
        string id = "pca-" + Guid.NewGuid().ToString("N");
        var packet = JsonSerializer.Serialize(new {
            version = 1, type = "pc.action.prepare", request_id = id,
            payload = new {
                character = "capri", nonce, session_id = sessionId, generation,
                action = Action, arguments = new { }
            }
        });
        if (Encoding.UTF8.GetByteCount(packet) > 512) return null;
        requestId = id;
        return packet;
    }

    internal static string? Decision(string? nonce, string? sessionId, long generation,
                                     string? requestId, string? token, bool accepted)
    {
        if (!ValidSession(nonce, sessionId, generation) ||
            requestId == null || !RequestId.IsMatch(requestId) ||
            token == null || !Hex32.IsMatch(token))
            return null;
        var packet = JsonSerializer.Serialize(new {
            version = 1, type = "pc.action.decision", request_id = requestId,
            payload = new {
                character = "capri", nonce, session_id = sessionId, generation,
                token, accepted
            }
        });
        return Encoding.UTF8.GetByteCount(packet) <= 512 ? packet : null;
    }

    private static bool ValidSession(string? nonce, string? sessionId, long generation) =>
        nonce != null && Nonce.IsMatch(nonce) &&
        sessionId != null && Hex32.IsMatch(sessionId) &&
        generation >= 1 && generation <= 9007199254740991L;
}
