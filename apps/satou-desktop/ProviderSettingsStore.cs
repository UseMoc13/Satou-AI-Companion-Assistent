using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;

namespace Satou.Desktop;

/// <summary>
/// Explicit local owner action only. Secret *values* are never read into
/// WinForms controls: only key-present booleans are exposed. The existing
/// gitignored .env remains the source for the Python owner on NEXT restart.
/// This is masking, NOT encryption-at-rest. No network or process launch.
/// </summary>
internal static class ProviderSettingsStore
{
    internal static readonly string[] SecretKeys = {
        "GROQ_API_KEY", "GEMINI_API_KEY", "SERPAPI_KEY",
        "TAVILY_API_KEY", "SUPERAPI_API_KEY"
    };
    private static readonly HashSet<string> Secrets =
        new(SecretKeys, StringComparer.Ordinal);
    private static readonly Regex ValidKeyValue = new(
        @"^[A-Za-z0-9_./+=:\-]{8,256}$",
        RegexOptions.Compiled | RegexOptions.CultureInvariant);
    private const long MaxFileLength = 256 * 1024;

    private static string? EnvFile(string? root)
    {
        if (string.IsNullOrWhiteSpace(root) || !Directory.Exists(root))
            return null;
        return Path.Combine(root, ".env");
    }

    private static List<string>? SafeRead(string? root)
    {
        string? path = EnvFile(root);
        if (path is null) return null;
        if (!File.Exists(path)) return new List<string>();
        if ((File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0 ||
            new FileInfo(path).Length > MaxFileLength) return null;
        return File.ReadAllLines(path).ToList();
    }

    internal static Dictionary<string, bool> Presence(string? root)
    {
        var result = SecretKeys.ToDictionary(key => key, _ => false,
            StringComparer.Ordinal);
        try
        {
            foreach (string line in SafeRead(root) ?? new List<string>())
            {
                int eq = line.IndexOf('=');
                if (eq < 0) continue;
                string key = line[..eq].Trim();
                if (!Secrets.Contains(key)) continue;
                string value = line[(eq + 1)..].Trim().Trim('"', '\'');
                result[key] = value.Length > 0;
            }
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException
                                   or ArgumentException)
        {
            // Presence is best-effort, never disclose the .env content.
        }
        return result;
    }

    internal static string Route(string? root)
    {
        try
        {
            foreach (string line in SafeRead(root) ?? new List<string>())
            {
                if (!line.StartsWith("SATOU_CAPRI_CHAT_ROUTE=", StringComparison.Ordinal))
                    continue;
                string value = line["SATOU_CAPRI_CHAT_ROUTE=".Length..].Trim();
                if (value is "legacy" or "local" or "cloud" or "auto")
                    return value;
            }
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException
                                   or ArgumentException) { }
        return "legacy";
    }

    internal static string SearchProvider(string? root)
    {
        try
        {
            foreach (string line in SafeRead(root) ?? new List<string>())
            {
                if (!line.StartsWith("SATOU_SEARCH_PROVIDER=", StringComparison.Ordinal))
                    continue;
                var value = line["SATOU_SEARCH_PROVIDER=".Length..].Trim();
                if (value is "tavily" or "serpapi" or "google_legacy" or "brave")
                    return value;
            }
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException
                                   or ArgumentException) { }
        return "serpapi";
    }

    internal static bool TrySave(string? root, string route,
        IReadOnlyDictionary<string, string> replacements,
        IReadOnlyCollection<string> removals, out string message,
        string searchProvider = "")
    {
        message = "Tidak dapat menyimpan pengaturan provider.";
        if (route is not ("legacy" or "local" or "cloud" or "auto") ||
            (searchProvider != "" &&
             searchProvider is not ("tavily" or "serpapi" or "google_legacy" or "brave")) ||
            replacements.Keys.Any(key => !Secrets.Contains(key)) ||
            removals.Any(key => !Secrets.Contains(key)) ||
            removals.Any(replacements.ContainsKey))
            return false;
        // Reject comments/newlines/Unicode control chars and shell/dotenv
        // injection. No secret values are ever included in diagnostics.
        if (replacements.Values.Any(value => value is null ||
            !ValidKeyValue.IsMatch(value))) return false;

        string? path = EnvFile(root);
        string? temp = null;
        if (path is null) return false;
        try
        {
            var lines = SafeRead(root);
            if (lines is null) return false;
            var updates = new Dictionary<string, string>(StringComparer.Ordinal) {
                ["SATOU_CAPRI_CHAT_ROUTE"] = route,
            };
            // Legacy preserves the existing feature gate exactly. Explicit
            // cloud/auto only lets an owner ASK for fresh consent after restart.
            if (route != "legacy")
                updates["SATOU_GROQ_CHAT_ENABLED"] =
                    route is "cloud" or "auto" ? "true" : "false";
            // Search is independent from cloud-chat routing. Existing tool
            // and per-query authorization must still be granted separately.
            if (searchProvider != "")
                updates["SATOU_SEARCH_PROVIDER"] = searchProvider;
            foreach (var (key, value) in replacements) updates[key] = value;
            foreach (var key in removals) updates[key] = "";

            var seen = new HashSet<string>(StringComparer.Ordinal);
            for (int i = 0; i < lines.Count; i++)
            {
                int eq = lines[i].IndexOf('=');
                if (eq < 0) continue;
                string name = lines[i][..eq].Trim();
                if (!updates.ContainsKey(name)) continue;
                if (!seen.Add(name))
                {
                    lines.RemoveAt(i--); // only duplicate edited keys
                    continue;
                }
                lines[i] = name + "=" + updates[name];
            }
            foreach (var (key, value) in updates)
                if (!seen.Contains(key)) lines.Add(key + "=" + value);

            temp = Path.Combine(root!, ".env.providers-" +
                Guid.NewGuid().ToString("N") + ".tmp");
            // Keep UTF-8/no BOM for Python dotenv. .env stays on disk in
            // plaintext (same as original app); never upload or git-add it.
            File.WriteAllLines(temp, lines, new UTF8Encoding(false));
            File.Move(temp, path, overwrite: true);
            message = "Provider tersimpan secara lokal di .env. Restart Satou "
                    + "untuk menerapkan. Key tidak ditampilkan kembali.";
            return true;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException
                                   or ArgumentException)
        {
            return false;
        }
        finally
        {
            if (temp != null)
            {
                try { if (File.Exists(temp)) File.Delete(temp); }
                catch (IOException) { }
                catch (UnauthorizedAccessException) { }
            }
        }
    }
}
