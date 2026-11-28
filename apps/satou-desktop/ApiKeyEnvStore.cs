using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;

namespace Satou.Desktop;

/// <summary>
/// Narrow, explicit GUI-only API credential editor. Values are never loaded
/// back into controls or returned by the read/status API. Keys are stored in
/// the owner's gitignored .env, retaining all unrelated lines verbatim.
/// The Python owner reads the .env itself; no secret is transmitted over IPC.
/// </summary>
internal static class ApiKeyEnvStore
{
    internal static readonly string[] Keys = {
        "GROQ_API_KEY", "TAVILY_API_KEY", "SERPAPI_KEY", "GEMINI_API_KEY"
    };

    internal static IReadOnlyDictionary<string, bool> ReadConfigured(string? root)
    {
        var found = Keys.ToDictionary(k => k, _ => false, StringComparer.Ordinal);
        if (string.IsNullOrWhiteSpace(root)) return found;
        try
        {
            string path = Path.Combine(root, ".env");
            if (!File.Exists(path) ||
                (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0 ||
                new FileInfo(path).Length > 256 * 1024) return found;
            foreach (var line in File.ReadLines(path))
            {
                int equal = line.IndexOf('=');
                if (equal < 1) continue;
                string key = line[..equal].Trim();
                if (!found.ContainsKey(key)) continue;
                string value = line[(equal + 1)..].Trim().Trim('"', '\'');
                found[key] = ValidKeyValue(value);
            }
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException
                                   or ArgumentException)
        {
            // Never return the key or an exception string to GUI or logs.
        }
        return found;
    }

    private static bool ValidKeyValue(string value) =>
        value.Length >= 8 && value.Length <= 512 &&
        value.All(c => (c >= 'A' && c <= 'Z') ||
                       (c >= 'a' && c <= 'z') ||
                       (c >= '0' && c <= '9') ||
                       c is '_' or '-' or '.' or ':' or '+');

    public static bool TrySave(string? root, IDictionary<string, string> updates,
                               out string message)
    {
        message = "Penyimpanan API key gagal; periksa akses folder lokal.";
        if (string.IsNullOrWhiteSpace(root) || updates.Count == 0 ||
            updates.Keys.Any(k => !Keys.Contains(k, StringComparer.Ordinal)) ||
            updates.Values.Any(v => v is null || (v.Length != 0 && !ValidKeyValue(v))))
            return false;
        string file = Path.Combine(root, ".env");
        string? temp = null;
        try
        {
            if (File.Exists(file) &&
                ((File.GetAttributes(file) & FileAttributes.ReparsePoint) != 0 ||
                 new FileInfo(file).Length > 256 * 1024))
                return false;
            var lines = File.Exists(file)
                ? File.ReadAllLines(file).ToList() : new List<string>();
            var seen = new HashSet<string>(StringComparer.Ordinal);
            for (int i = 0; i < lines.Count; i++)
            {
                int eq = lines[i].IndexOf('=');
                if (eq < 1) continue;
                string key = lines[i][..eq].Trim();
                if (!updates.ContainsKey(key)) continue;
                if (!seen.Add(key))
                {
                    // Duplicate allowlisted key: remove only the duplicate.
                    lines.RemoveAt(i--);
                    continue;
                }
                lines[i] = key + "=" + updates[key];
            }
            foreach (var (key, value) in updates)
                if (!seen.Contains(key)) lines.Add(key + "=" + value);
            temp = Path.Combine(root, ".env.satou-keys-" +
                Guid.NewGuid().ToString("N") + ".tmp");
            File.WriteAllLines(temp, lines);
            File.Move(temp, file, overwrite: true);
            message = "API key berhasil disimpan di .env lokal (gitignored). " +
                      "Nilai tidak akan ditampilkan kembali.";
            return true;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException
                                   or ArgumentException)
        {
            return false;
        }
        finally
        {
            if (temp is not null)
            {
                try { if (File.Exists(temp)) File.Delete(temp); }
                catch (IOException) { }
                catch (UnauthorizedAccessException) { }
            }
        }
    }
}
