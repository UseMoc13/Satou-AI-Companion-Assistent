using System;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace Satou.Desktop;

internal sealed record CapriCommandApprovalPrompt(
    string ApprovalId,
    string Token,
    string CommandRequestId,
    string ToolId,
    string ScopeKind,
    string ScopeKey,
    string ApprovalMode,
    int ExpiresIn);

/// <summary>
/// CTR-02C3 authenticated decision packet for the managed local approval UI.
/// This is transport authentication only; Python still matches its pending
/// owner-side request and issues the durable ledger handle.
/// </summary>
internal static class CapriCommandApprovalWireCtr02
{
    private static readonly Regex Nonce = new("^[a-f0-9]{64}$", RegexOptions.CultureInvariant);
    private static readonly Regex ApprovalId = new("^capproval-[a-f0-9]{32}$", RegexOptions.CultureInvariant);
    private static readonly Regex Token = new("^[a-f0-9]{32}$", RegexOptions.CultureInvariant);
    private static readonly Regex RequestId = new("^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$", RegexOptions.CultureInvariant);
    private static readonly Regex ToolId = new("^[a-z][a-z0-9_]{1,79}$", RegexOptions.CultureInvariant);
    private static readonly Regex ScopeKind = new("^[a-z][a-z0-9_]{0,47}$", RegexOptions.CultureInvariant);
    private static readonly Regex ScopeKey = new("^[a-z0-9][a-z0-9:._/-]{0,159}$", RegexOptions.CultureInvariant);

    internal static bool TryReadPrompt(JsonElement root, out CapriCommandApprovalPrompt? prompt)
    {
        prompt = null;
        if (root.ValueKind != JsonValueKind.Object ||
            !HasExactProperties(root, "version", "type", "request_id", "payload") ||
            !root.TryGetProperty("version", out var version) ||
            version.ValueKind != JsonValueKind.Number || !version.TryGetInt32(out int versionNumber) ||
            versionNumber != 1 ||
            !root.TryGetProperty("type", out var type) ||
            type.ValueKind != JsonValueKind.String ||
            type.GetString() != "capri.command.approval.prompt" ||
            !root.TryGetProperty("request_id", out var approvalId) ||
            approvalId.ValueKind != JsonValueKind.String ||
            !ApprovalId.IsMatch(approvalId.GetString() ?? "") ||
            !root.TryGetProperty("payload", out var payload) ||
            payload.ValueKind != JsonValueKind.Object ||
            !HasExactProperties(payload, "token", "command_request_id", "tool_id", "scope_kind",
                "scope_key", "approval_mode", "expires_in", "character"))
            return false;

        string token = ReadString(payload, "token");
        string request = ReadString(payload, "command_request_id");
        string tool = ReadString(payload, "tool_id");
        string scopeKind = ReadString(payload, "scope_kind");
        string scopeKey = ReadString(payload, "scope_key");
        string mode = ReadString(payload, "approval_mode");
        string character = ReadString(payload, "character");
        if (!Token.IsMatch(token) || !RequestId.IsMatch(request) || !ToolId.IsMatch(tool) ||
            !ScopeKind.IsMatch(scopeKind) || !ScopeKey.IsMatch(scopeKey) ||
            scopeKey.Contains("..", StringComparison.Ordinal) ||
            scopeKey.Contains("//", StringComparison.Ordinal) ||
            mode is not ("one_shot" or "plan" or "fresh") || character != "capri" ||
            !payload.TryGetProperty("expires_in", out var ttl) ||
            ttl.ValueKind != JsonValueKind.Number || !ttl.TryGetInt32(out int seconds) ||
            seconds is < 1 or > 120)
            return false;

        prompt = new CapriCommandApprovalPrompt(
            approvalId.GetString()!, token, request, tool, scopeKind, scopeKey, mode, seconds);
        return true;
    }

    internal static string? Decision(string? nonce, string? approvalId,
        string? token, bool accepted)
    {
        if (nonce == null || !Nonce.IsMatch(nonce) ||
            approvalId == null || !ApprovalId.IsMatch(approvalId) ||
            token == null || !Token.IsMatch(token))
            return null;

        string packet = JsonSerializer.Serialize(new {
            version = 1,
            type = "capri.command.approval.decision",
            request_id = approvalId,
            payload = new {
                nonce,
                token,
                accepted,
                character = "capri",
            }
        });
        return Encoding.UTF8.GetByteCount(packet) <= 2048 ? packet : null;
    }

    private static string ReadString(JsonElement payload, string name) =>
        payload.TryGetProperty(name, out var value) &&
        value.ValueKind == JsonValueKind.String
            ? value.GetString() ?? "" : "";

    private static bool HasExactProperties(JsonElement value, params string[] names) =>
        value.EnumerateObject().Select(p => p.Name).OrderBy(x => x, StringComparer.Ordinal)
            .SequenceEqual(names.OrderBy(x => x, StringComparer.Ordinal), StringComparer.Ordinal);
}
