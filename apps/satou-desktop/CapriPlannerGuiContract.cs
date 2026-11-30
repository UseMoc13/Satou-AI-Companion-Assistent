using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;
using System.Text.Json;

namespace Satou.Desktop;

/// <summary>
/// H36-C6C: closed GUI intent/response vocabulary. The actual canonical
/// sentence to be uploaded comes from Python's reviewed source only; never
/// from a free-form Chat prompt. No authorization or PC action lives here.
/// </summary>
internal static class CapriPlannerGuiContract
{
    private static readonly IReadOnlyDictionary<string, string> Choices =
        new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
        {
            ["/plan system"] = "system",
            ["/plan cek status komputer"] = "system",
            ["/plan capri, tolong cek status komputer?"] = "system",
            ["/plan agent"] = "agent",
            ["/plan cek status agent desktop"] = "agent",
            ["/plan notepad"] = "notepad",
            ["/plan hitung elemen ui notepad"] = "notepad",
            ["/plan pc_settings"] = "pc_settings",
            ["/plan buka pengaturan pc control"] = "pc_settings",
        };

    private static readonly IReadOnlyDictionary<string, string> Expected =
        new Dictionary<string, string>(StringComparer.Ordinal)
        {
            ["system"] = "system_status",
            ["agent"] = "agent_desktop_status",
            ["notepad"] = "agent_desktop_notepad_summary",
            ["pc_settings"] = "pc_control",
        };

    // Must match source-owned canonical descriptions on the Python side.
    // Mismatch FAILS CLOSED before a user could approve cloud transmission.
    private static readonly IReadOnlyDictionary<string, string> Canonical =
        new Dictionary<string, string>(StringComparer.Ordinal)
        {
            ["system"] = "A person asked to check local operating system and Python version status. Suggest a relevant local tool only; do not execute.",
            ["agent"] = "A person asked to check Agent Desktop readiness status. Suggest a relevant local tool only; do not inspect any computer.",
            ["notepad"] = "A person asked for the count of Notepad accessibility UI elements, not their text. Suggest a relevant local tool only; do not inspect.",
            ["pc_settings"] = "A person asked to open PC Control settings for a later separately authorized Notepad focus. Suggest settings navigation only, not a focus action.",
        };

    internal const string Usage = "Gunakan /plan system | /plan agent | /plan notepad | /plan pc_settings. Permintaan di luar daftar tidak dikirim ke Groq.";

    internal static bool IsPlanSyntax(string? text) =>
        text is not null && (text.Equals("/plan", StringComparison.OrdinalIgnoreCase) ||
                             text.StartsWith("/plan ", StringComparison.OrdinalIgnoreCase));

    internal static bool TryIntent(string? command, out string intent)
    {
        intent = "";
        if (command is null || command.Length > 100 ||
            command != command.Trim() ||
            command.IndexOfAny(new[] { '\r', '\n', '\t' }) >= 0)
            return false;
        if (!Choices.TryGetValue(command, out var value)) return false;
        intent = value;
        return true;
    }

    internal static string ExpectedTool(string intent) =>
        Expected.TryGetValue(intent, out var tool) ? tool : "";

    internal static bool IsExpectedTool(string? intent, string? tool) =>
        intent is not null && tool is not null && ExpectedTool(intent) == tool;

    internal static bool IsValidReview(string? id, string? state,
                                       string? intent, string? token,
                                       string? canonical)
    {
        if (!ValidId(id) || state is not ("ready" or "off" or "busy" or "invalid") ||
            intent is null || token is null || canonical is null)
            return false;
        if (state != "ready")
            return intent.Length == 0 && token.Length == 0 && canonical.Length == 0;
        return Expected.ContainsKey(intent) &&
            Regex.IsMatch(token, @"\A[a-f0-9]{32}\z") &&
            Canonical.TryGetValue(intent, out var known) &&
            canonical == known;
    }

    internal static bool IsValidProposal(string? id, string? stage,
                                         string? tool)
    {
        if (!ValidId(id) || stage is not ("suggested" or "no_proposal" or
                                         "rejected" or "error" or "cancelled")
            || tool is null)
            return false;
        return stage == "suggested"
            ? Expected.Values.Contains(tool)
            : tool.Length == 0;
    }

    // H36-C6D: read-only results are never model text and only have
    // two tightly bounded, non-private schemas. No filenames/UI strings.
    internal static bool IsValidAutoResult(string? requestId, string? tool,
                                           JsonElement data)
    {
        if (!ValidId(requestId) ||
            tool is not ("system_status" or "agent_desktop_status") ||
            data.ValueKind != JsonValueKind.Object)
            return false;
        if (tool == "system_status")
        {
            var fields = new[] { "os", "release", "python", "architecture" };
            if (data.EnumerateObject().Count() != fields.Length ||
                data.EnumerateObject().Any(p => !fields.Contains(p.Name)))
                return false;
            return fields.All(name =>
                data.TryGetProperty(name, out var item) &&
                item.ValueKind == JsonValueKind.String &&
                Regex.IsMatch(item.GetString() ?? "",
                    @"\A[A-Za-z0-9._ -]{1,48}\z"));
        }
        if (data.EnumerateObject().Count() != 2 ||
            data.EnumerateObject().Any(p => p.Name is not ("ready" or "reason")) ||
            !data.TryGetProperty("ready", out var ready) ||
            ready.ValueKind is not (JsonValueKind.True or JsonValueKind.False) ||
            !data.TryGetProperty("reason", out var reason) ||
            reason.ValueKind != JsonValueKind.String)
            return false;
        return Regex.IsMatch(reason.GetString() ?? "", @"\A[a-z_]{1,60}\z");
    }

    internal static bool ValidId(string? id) =>
        id is not null && Regex.IsMatch(id, @"\Aplan-[a-f0-9]{32}\z");
}
