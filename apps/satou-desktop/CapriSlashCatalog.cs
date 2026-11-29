using System;
using System.Collections.Generic;
using System.Linq;

namespace Satou.Desktop;

/// <summary>
/// H36-C4 pure client-side slash discovery. This is not an instruction
/// parser, tool invocation, approval token, or model prompt. Callers must
/// supply only their already-validated, local allowlisted catalog entries.
/// </summary>
internal static class CapriSlashCatalog
{
    internal sealed record Entry(string Id, string Label, string Description, string Kind);

    internal static bool TryQuery(string? draft, out string term)
    {
        term = "";
        if (draft is null || draft.Length is < 1 or > 65 || draft[0] != '/' ||
            draft is "/tools" or "/tools --json")
            return false; // existing explicit catalog commands remain unchanged
        foreach (char c in draft.AsSpan(1))
        {
            if (!(c is >= 'a' and <= 'z' or >= 'A' and <= 'Z'
                  or >= '0' and <= '9' or '_' or '-'))
                return false;
        }
        term = draft[1..];
        return true;
    }

    internal static IReadOnlyList<Entry> Search(
        string? draft, IEnumerable<Entry> allowlisted)
    {
        if (!TryQuery(draft, out string query) || allowlisted is null)
            return Array.Empty<Entry>();
        return allowlisted
            .Where(item => item is not null &&
                           item.Kind is "tool" or "settings" &&
                           item.Id.Length is > 0 and <= 60 &&
                           item.Label.Length is > 0 and <= 90 &&
                           item.Description.Length <= 160 &&
                           !item.Id.Any(char.IsControl) &&
                           !item.Label.Any(char.IsControl) &&
                           !item.Description.Any(char.IsControl) &&
                           (query.Length == 0 ||
                            item.Id.Contains(query, StringComparison.OrdinalIgnoreCase) ||
                            item.Label.Contains(query, StringComparison.OrdinalIgnoreCase) ||
                            item.Description.Contains(query, StringComparison.OrdinalIgnoreCase)))
            .Take(10)
            .ToArray();
    }
}
