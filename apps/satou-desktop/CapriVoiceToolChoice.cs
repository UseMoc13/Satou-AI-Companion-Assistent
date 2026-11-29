using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;

namespace Satou.Desktop;

/// <summary>
/// H36-C5 fixed local voice tool choice vocabulary. The string in an
/// owner-produced packet is NOT an authorization or a model/tool command.
/// ChatPanel still requires the ordinary GUI preview and explicit consent.
/// </summary>
internal static class CapriVoiceToolChoice
{
    private static readonly HashSet<string> ReadOnly = new(StringComparer.Ordinal) {
        "system_status", "workspace_files", "agent_desktop_status",
        "agent_desktop_notepad_summary",
    };

    internal static bool IsLocalReadOnly(string? toolId) =>
        toolId is not null && ReadOnly.Contains(toolId);

    internal static bool IsSettingsOnly(string? toolId) =>
        toolId == "pc_control";

    internal static bool ValidPacket(string? requestId, string? stage,
                                     string? toolId)
    {
        if (requestId is null ||
            !Regex.IsMatch(requestId, @"\Avtool-[a-f0-9]{32}\z") ||
            stage is not ("choose" or "selected" or "off" or
                          "expired" or "unknown" or "blocked") ||
            toolId is null)
            return false;
        return stage == "selected"
            ? IsLocalReadOnly(toolId) || IsSettingsOnly(toolId)
            : toolId.Length == 0;
    }
}
