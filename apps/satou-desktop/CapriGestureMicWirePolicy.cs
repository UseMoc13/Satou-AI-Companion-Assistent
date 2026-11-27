using System;
using System.Collections.Generic;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace Satou.Desktop;

/// <summary>
/// G23.1 proposed strict local IPC grammar for a future gesture Mic owner.
///
/// PURE VALIDATION ONLY. No caller in Capri currently transmits these
/// messages. It grants no recording or F9 permission; actual Mic action
/// remains disabled in C# and Python mapping runtime allowlists.
/// </summary>
internal static class CapriGestureMicWirePolicy
{
    private const int MaxBytes = 512;
    private static readonly Regex SessionPattern =
        new(@"\A[a-f0-9]{32}\z", RegexOptions.CultureInvariant);
    private static readonly Regex RequestPattern =
        new(@"\Agmic-[a-f0-9]{32}\z", RegexOptions.CultureInvariant);
    private static readonly Regex OwnerPattern =
        new(@"\Agown-[a-f0-9]{32}\z", RegexOptions.CultureInvariant);

    private static bool HasExactProperties(JsonElement value,
        params string[] names)
    {
        if (value.ValueKind != JsonValueKind.Object) return false;
        var expected = new HashSet<string>(names, StringComparer.Ordinal);
        var observed = new HashSet<string>(StringComparer.Ordinal);
        foreach (var prop in value.EnumerateObject())
        {
            if (!observed.Add(prop.Name) || !expected.Contains(prop.Name))
                return false; // also reject duplicate JSON keys
        }
        return observed.SetEquals(expected);
    }

    private static string? ReadString(JsonElement value, string name)
    {
        return value.TryGetProperty(name, out var prop) &&
            prop.ValueKind == JsonValueKind.String ?
            prop.GetString() : null;
    }

    internal static CapriGestureMicWireRequest? ParseProposedRequest(
        string? raw)
    {
        if (raw is null || Encoding.UTF8.GetByteCount(raw) > MaxBytes)
            return null;
        try
        {
            using var document = JsonDocument.Parse(raw);
            JsonElement body = document.RootElement;
            if (!HasExactProperties(body,
                    "version", "type", "request_id", "payload") ||
                !body.TryGetProperty("version", out var version) ||
                version.ValueKind != JsonValueKind.Number ||
                !version.TryGetInt32(out int v) || v != 1 ||
                ReadString(body, "type") != "gesture.mic.request")
                return null;
            string? request = ReadString(body, "request_id");
            if (request is null || !RequestPattern.IsMatch(request))
                return null;
            if (!body.TryGetProperty("payload", out var payload) ||
                !HasExactProperties(payload,
                    "action", "session_id", "owner_token", "character") ||
                ReadString(payload, "character") != "capri")
                return null;
            string? action = ReadString(payload, "action");
            string? session = ReadString(payload, "session_id");
            string? owner = ReadString(payload, "owner_token");
            if (session is null || !SessionPattern.IsMatch(session) ||
                action is not ("start" or "submit" or "cancel") ||
                owner is null)
                return null;
            if (action == "start" ? owner.Length != 0 :
                !OwnerPattern.IsMatch(owner))
                return null;
            return new CapriGestureMicWireRequest(
                action, session, request, owner);
        }
        catch (JsonException)
        {
            return null;
        }
    }
}

internal sealed record CapriGestureMicWireRequest(
    string Action, string SessionId, string RequestId, string OwnerToken);
