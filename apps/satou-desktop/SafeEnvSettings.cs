using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;

namespace Satou.Desktop;

/// <summary>
/// Explicit allowlist for non-secret runtime knobs. Never expose .env raw text
/// or allow changing cloud/tool permissions from desktop UI.
/// Changes take effect only when the Python process is restarted.
/// </summary>
internal static class SafeEnvSettings
{
    internal static readonly IReadOnlyDictionary<string, string> Defaults =
        new Dictionary<string, string>(StringComparer.Ordinal) {
            ["SATOU_MODEL_CHAT"] = "qwen3.5:2b",
            ["SATOU_MODEL_FAST"] = "qwen3.5:0.8b",
            ["SATOU_MODEL_VISION"] = "qwen3.5:2b",
            ["SATOU_STT_MODEL"] = "base",
            ["SATOU_TTS_BACKEND"] = "auto",
            ["SATOU_LLM_STREAMING"] = "true",
            ["SATOU_VOICE_CONCISE"] = "false",
            ["SATOU_NUM_CTX"] = "4096",
        };

    private static readonly Regex ModelName = new(
        @"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,95}$",
        RegexOptions.CultureInvariant | RegexOptions.Compiled);

    private static bool IsValid(string key, string value)
    {
        if (!Defaults.ContainsKey(key) || string.IsNullOrEmpty(value) || value.Length > 96)
            return false;
        return key switch {
            "SATOU_MODEL_CHAT" or "SATOU_MODEL_FAST" or "SATOU_MODEL_VISION"
                => ModelName.IsMatch(value),
            "SATOU_STT_MODEL" => value is "tiny" or "base" or "small" or "medium",
            "SATOU_TTS_BACKEND" => value is "auto" or "supertonic" or "piper" or "windows",
            "SATOU_LLM_STREAMING" or "SATOU_VOICE_CONCISE"
                => value is "true" or "false",
            "SATOU_NUM_CTX" => int.TryParse(value, out var n) && n is >= 1024 and <= 32768,
            _ => false,
        };
    }

    private static string PathOf(string root) => Path.Combine(root, ".env");

    public static Dictionary<string, string> Read(string? root)
    {
        var result = Defaults.ToDictionary(x => x.Key, x => x.Value, StringComparer.Ordinal);
        if (string.IsNullOrWhiteSpace(root)) return result;
        try
        {
            var path = PathOf(root);
            if (!File.Exists(path) || (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0
                || new FileInfo(path).Length > 256 * 1024) return result;
            foreach (var line in File.ReadAllLines(path))
            {
                var i = line.IndexOf('=');
                if (i <= 0) continue;
                var key = line[..i].Trim();
                if (!Defaults.ContainsKey(key)) continue;
                var value = line[(i + 1)..].Trim().Trim('"', '\'');
                if (IsValid(key, value)) result[key] = value;
            }
        }
        catch (Exception exc) when (exc is IOException or UnauthorizedAccessException
                                   or ArgumentException)
        {
            // Never expose secret-bearing raw .env content in exception/UI.
        }
        return result;
    }

    public static bool TrySave(string? root, IDictionary<string, string> updates,
                               out string error)
    {
        error = "Tidak dapat mengubah konfigurasi.";
        if (string.IsNullOrWhiteSpace(root)) return false;
        foreach (var (key, value) in updates)
        {
            if (!IsValid(key, value))
            {
                error = "Pilihan tidak valid: " + key;
                return false;
            }
        }

        var path = PathOf(root);
        string? tmp = null;
        try
        {
            if (File.Exists(path))
            {
                if ((File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0 ||
                    new FileInfo(path).Length > 256 * 1024)
                    return false;
            }
            var lines = File.Exists(path)
                ? File.ReadAllLines(path).ToList()
                : new List<string>();
            var seen = new HashSet<string>(StringComparer.Ordinal);
            for (var i = 0; i < lines.Count; i++)
            {
                var eq = lines[i].IndexOf('=');
                if (eq <= 0) continue;
                var key = lines[i][..eq].Trim();
                if (!updates.ContainsKey(key)) continue;
                if (!seen.Add(key))
                {
                    error = "Ada kunci konfigurasi duplikat: " + key;
                    return false;
                }
                lines[i] = key + "=" + updates[key];
            }
            foreach (var (key, value) in updates)
            {
                if (!seen.Contains(key)) lines.Add(key + "=" + value);
            }
            tmp = Path.Combine(root, ".env.satou-" +
                Guid.NewGuid().ToString("N") + ".tmp");
            // Only selected allowlisted lines are edited. Existing secret
            // values are preserved verbatim, never surfaced in GUI.
            File.WriteAllLines(tmp, lines);
            File.Move(tmp, path, overwrite: true);
            error = "Pengaturan tersimpan. Restart Satou untuk menerapkan.";
            return true;
        }
        catch (Exception exc) when (exc is IOException or UnauthorizedAccessException
                                   or ArgumentException)
        {
            return false;
        }
        finally
        {
            if (tmp != null)
            {
                try { if (File.Exists(tmp)) File.Delete(tmp); }
                catch (IOException) { }
                catch (UnauthorizedAccessException) { }
            }
        }
    }
}
