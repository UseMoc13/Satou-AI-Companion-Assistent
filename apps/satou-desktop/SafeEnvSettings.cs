using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;

namespace Satou.Desktop;

/// <summary>
/// Explicit allowlist for non-secret runtime knobs. Never expose .env raw text
/// or grant cloud/tool authority from a saved flag. A Groq preference flag
/// can be saved, but owner-side confirmation and consent are still mandatory.
/// Ordinary settings take effect when the Python process is restarted.
/// </summary>
internal static class SafeEnvSettings
{
    internal const string CapriCudaPythonKey = "SATOU_SUPERTONIC_CUDA_PYTHON";

    internal static readonly IReadOnlyDictionary<string, string> Defaults =
        new Dictionary<string, string>(StringComparer.Ordinal) {
            ["SATOU_ASSISTANT_ENABLED"] = "true",
            ["SATOU_COMPANION_ENABLED"] = "true",
            // Cloud still needs explicit owner click and Python acceptance.
            ["SATOU_GROQ_CHAT_ENABLED"] = "false",
            ["SATOU_GROQ_MEMORY_CONTEXT_ENABLED"] = "false",
            // UI preference only; never a consent receipt or a cloud grant.
            ["SATOU_CAPRI_PROVIDER_PREFERENCE"] = "groq",
            // Explicit owner approval for resuming typed Groq across restarts.
            // This is independent of route preference and can be revoked.
            ["SATOU_CAPRI_GROQ_REMEMBERED_CONSENT"] = "false",
            ["SATOU_CAPRI_GROQ_VOICE_TRANSCRIPT_ENABLED"] = "false",
            // H36-C6D.1: explicit planner/voice feature preferences, never consent.
            ["SATOU_CAPRI_GROQ_PLANNER_SHADOW"] = "false",
            ["SATOU_CAPRI_GROQ_REVIEWED_SHADOW"] = "false",
            ["SATOU_CAPRI_GROQ_GUI_PLANNER"] = "false",
            ["SATOU_CAPRI_VOICE_TOOL_SELECTION"] = "false",
            ["SATOU_CAPRI_NATURAL_INTENT_SHADOW"] = "false",
            ["SATOU_CAPRI_LOCAL_TOOL_MODE"] = "off",
            ["SATOU_CAPRI_LOCAL_TOOL_TERMS"] = "off",
            ["SATOU_CAPRI_LOCAL_TOOL_SYSTEM"] = "false",
            ["SATOU_CAPRI_LOCAL_TOOL_AGENT"] = "false",
            ["SATOU_CAPRI_LOCAL_TOOL_NOTEPAD"] = "false",
            ["SATOU_CAPRI_LOCAL_TOOL_INVENTORY"] = "off",
            ["SATOU_CAPRI_SUITE_DISCOVERY"] = "off",
            ["SATOU_CAPRI_SUITE_OBSERVE"] = "off",
            ["SATOU_CAPRI_SUITE_WINDOWS"] = "off",
            ["SATOU_CAPRI_SUITE_INTERACTION"] = "off",
            ["SATOU_CAPRI_SUITE_CLIPBOARD"] = "off",
            ["SATOU_CAPRI_SUITE_NOTIFICATIONS"] = "off",
            ["SATOU_CAPRI_SUITE_CAPTURE"] = "off",
            // Legacy S9 capabilities, not per-operation approval.
            ["SATOU_SCREEN_CAPTURE_ENABLED"] = "false",
            ["SATOU_SCREEN_OCR_ENABLED"] = "false",
            ["SATOU_WINDOW_INSPECTION_ENABLED"] = "false",
            ["SATOU_SCREEN_SEARCH_MODE"] = "fallback",
            ["SATOU_CAPRI_SUITE_PHYSICAL"] = "off",
            ["SATOU_CAPRI_SUITE_ORCHESTRATION"] = "off",
            ["SATOU_CAPRI_SUITE_VOICE"] = "off",
            ["SATOU_CAPRI_SUITE_BROWSER"] = "off",
            ["SATOU_CAPRI_ADAPTIVE_ROUTE"] = "off",
            ["SATOU_CAPRI_SUITE_APP_LAUNCH"] = "off",
            ["SATOU_CAPRI_SUITE_REGISTERED_WINDOW"] = "off",
            ["SATOU_CAPRI_SUITE_TASK_PLAN"] = "off",
            ["SATOU_CAPRI_INTENT_REVIEW"] = "off",
            ["SATOU_CAPRI_CONTEXT_ROUTE"] = "off",
            ["SATOU_CAPRI_APP_SLOT_1"] = "off",
            ["SATOU_CAPRI_APP_SLOT_2"] = "off",
            ["SATOU_CAPRI_APP_SLOT_3"] = "off",
            ["SATOU_CAPRI_APP_SLOT_4"] = "off",
            ["SATOU_CAPRI_APP_SLOT_5"] = "off",
            ["SATOU_CAPRI_APP_SLOT_6"] = "off",
            ["SATOU_CAPRI_APP_SLOT_7"] = "off",
            ["SATOU_CAPRI_APP_SLOT_8"] = "off",
            ["SATOU_CAPRI_BROWSER_FIREFOX_RECEIPT"] = "off",
            ["SATOU_CAPRI_BROWSER_CHROME_RECEIPT"] = "off",
            ["SATOU_CAPRI_BROWSER_MSEDGE_RECEIPT"] = "off",
            // C6D explicit, scoped, revocable and versioned cloud-tool terms.
            // No blanket approval or sensitive/OS-control permissions.
            ["SATOU_CAPRI_CLOUD_TOOL_TERMS"] = "off",
            ["SATOU_CAPRI_CLOUD_TOOL_SYSTEM_STATUS"] = "false",
            ["SATOU_CAPRI_CLOUD_TOOL_AGENT_STATUS"] = "false",
            ["SATOU_DIALOGUE_TONE_SATOU"] = "normal",
            ["SATOU_DIALOGUE_TONE_CAPRI"] = "normal",
            ["SATOU_MODEL_CHAT"] = "qwen3.5:4b-q4_K_M",
            ["SATOU_MODEL_CHAT_SATOU"] = "",
            ["SATOU_MODEL_CHAT_CAPRI"] = "",
            ["SATOU_MODEL_FAST"] = "qwen3.5:0.8b",
            ["SATOU_MODEL_VISION"] = "qwen3.5:2b",
            ["SATOU_STT_MODEL"] = "small",
            ["SATOU_TTS_BACKEND"] = "supertonic",
            ["SATOU_LLM_STREAMING"] = "true",
            ["SATOU_VOICE_CONCISE"] = "false",
            ["SATOU_NUM_CTX"] = "4096",
            ["SATOU_MODEL_EMBED"] = "embeddinggemma",
            ["SATOU_LANGUAGE"] = "id",
            ["SATOU_STT_BEAM"] = "5",
            ["SATOU_STT_LANGUAGE_MODE"] = "fixed",
            // Auto-stop is experimental; manual GUI Mic is the safe default.
            ["SATOU_MIC_AUTO_STOP_EXPERIMENTAL"] = "false",
            ["SATOU_VOICE_WARMUP"] = "true",
            ["SATOU_TTS_CHUNKED"] = "true",
            ["SATOU_SUPERTONIC_SPEED"] = "1.05",
            // Capri-only voice tempo, no cloud or expression asset permissions.
            ["SATOU_CAPRI_EMOTIONAL_VOICE_MODE"] = "subtle",
            ["SATOU_CAPRI_CHAT_SPEECH_MODE"] = "full",
            ["SATOU_CAPRI_EXPLANATION_BUTTONS"] = "true",
            ["SATOU_CAPRI_SUGGESTION_BUTTONS"] = "false",
            // NE1F14-A: preference-only controls. No web provider call is
            // activated by these values until the separately tested B gate.
            ["SATOU_CAPRI_WEB_SEARCH_MODE"] = "ask_first",
            ["SATOU_CAPRI_WEB_CHOICE_BUTTONS"] = "true",
            ["SATOU_CAPRI_LOCAL_TTS_SMOOTH"] = "false",
            // Local Qwen technical reply style only; no provider changes.
            ["SATOU_CAPRI_TECHNICAL_STYLE"] = "adaptive",
            ["SATOU_CAPRI_TECHNICAL_DEPTH"] = "auto",
            ["SATOU_SUPERTONIC_STEPS"] = "8",
            ["SATOU_SUPERTONIC_IDLE_SECONDS"] = "0",
            ["SATOU_WHISPER_IDLE_SECONDS"] = "0",
            ["SATOU_SUPERTONIC_VOICE"] = "F1",
            ["SATOU_SUPERTONIC_LANGUAGE"] = "auto",
            ["SATOU_SUPERTONIC_VOLUME_GAIN"] = "1.0",
            ["SATOU_PIPER_SPEED"] = "1.0",
            ["SATOU_SUPERTONIC_LIVE_STREAM"] = "false",
            [CapriCudaPythonKey] = "",
            ["SATOU_MAX_TOKENS"] = "128",
            ["SATOU_VOICE_MAX_TOKENS"] = "256",
            ["SATOU_VOICE_CONCISE_MAX_TOKENS"] = "160",
            ["SATOU_OLLAMA_KEEP_ALIVE"] = "30m",
            ["SATOU_PROFILE"] = "true",
            // New structured-memory modes; not a cloud or tool permission.
            ["SATOU_MEMORY_SUGGEST_ENABLED"] = "false",
            ["SATOU_MEMORY_CONVERSATIONAL_ENABLED"] = "false",
            ["SATOU_MEMORY_AUTO_SAVE_ENABLED"] = "false",
            // All new modes replace the older direct-write capture mechanism.
            ["SATOU_COMPANION_AUTO_CAPTURE"] = "false",
            // Local aggregate-only topic engagement; no perception inference.
            ["SATOU_TOPIC_TRACKING_ENABLED"] = "false",
            ["SATOU_TOPIC_CATEGORIES"] = "projects,studies,work,coding,games",
            ["SATOU_TOPIC_RETENTION_DAYS"] = "7",
            ["SATOU_PERCEPTION_ENABLED"] = "false",
            ["SATOU_PERCEPTION_RETENTION_DAYS"] = "3",
            ["SATOU_INITIATIVE_MODE"] = "off",
            ["SATOU_TTS_CHUNK_CHARS"] = "145",
        };

    static SafeEnvSettings()
    {
        if (Defaults is Dictionary<string, string> defaults)
        {
            foreach (var item in CapriCommandGrantCatalog.Items)
                defaults[item.Key] = "off";
        }
    }

    private static readonly Regex ModelName = new(
        @"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,95}$",
        RegexOptions.CultureInvariant | RegexOptions.Compiled);

    private static readonly Regex KeepAlive = new(
        @"^(?:0|-1|[1-9][0-9]{0,3}[smh])$",
        RegexOptions.CultureInvariant | RegexOptions.Compiled);

    private static bool IsNumber(string value, int min, int max) =>
        int.TryParse(value, NumberStyles.Integer,
                     CultureInfo.InvariantCulture, out var number)
        && number >= min && number <= max;

    private static bool IsDecimal(string value, double min, double max) =>
        double.TryParse(value, NumberStyles.Float,
                        CultureInfo.InvariantCulture, out var number)
        && double.IsFinite(number) && number >= min && number <= max;

    private static bool IsValid(string key, string value)
    {
        if (key == CapriCudaPythonKey)
            return value == "" || IsCapriCudaPythonPath(value);
        if (key.StartsWith("SATOU_CAPRI_COMMAND_", StringComparison.Ordinal))
            return value is "off" or CapriCommandGrantCatalog.Version;
        if (!Defaults.ContainsKey(key) || value is null || value.Length > (key.StartsWith("SATOU_CAPRI_APP_SLOT_", StringComparison.Ordinal) ? 160 : 96))
            return false;
        if (value.Length == 0)
            return key is "SATOU_MODEL_CHAT_SATOU" or "SATOU_MODEL_CHAT_CAPRI";
        return key switch {
            "SATOU_CAPRI_CLOUD_TOOL_TERMS" => value is "off" or "h36-c6d-v1",
            "SATOU_CAPRI_LOCAL_TOOL_MODE" => value is "off" or "suggest" or "auto",
            "SATOU_CAPRI_LOCAL_TOOL_TERMS" => value is "off" or "h36-c7b-v1",
            "SATOU_CAPRI_LOCAL_TOOL_INVENTORY" => value is "off" or "h36-d2-v1",
            "SATOU_CAPRI_SUITE_BROWSER" => value is "off" or "h41-browser-v1",
            "SATOU_CAPRI_ADAPTIVE_ROUTE" => value is "off" or "h40-adaptive-v1",
            "SATOU_CAPRI_SUITE_APP_LAUNCH" => value is "off" or "ciae-app-v1",
            "SATOU_CAPRI_SUITE_REGISTERED_WINDOW" => value is "off" or "ciae-window-v1",
            "SATOU_CAPRI_SUITE_TASK_PLAN" => value is "off" or "ciae-plan-v1",
            "SATOU_CAPRI_INTENT_REVIEW" => value is "off" or "ciae-review-v1",
            "SATOU_CAPRI_CONTEXT_ROUTE" => value is "off" or "ciae-context-v1",
            _ when key.StartsWith("SATOU_CAPRI_APP_SLOT_", StringComparison.Ordinal)
                => value == "off" || Regex.IsMatch(value, @"\Aciae-app-v1:[a-z0-9][a-z0-9 _-]{0,79}:[0-9a-f]{64}\z"),
            "SATOU_CAPRI_BROWSER_FIREFOX_RECEIPT" or "SATOU_CAPRI_BROWSER_CHROME_RECEIPT"
              or "SATOU_CAPRI_BROWSER_MSEDGE_RECEIPT"
                => value == "off" || Regex.IsMatch(value, @"\Ah41-explicit-v1:[0-9a-f]{64}\z"),
            "SATOU_CAPRI_SUITE_DISCOVERY"
              or "SATOU_CAPRI_SUITE_OBSERVE"
              or "SATOU_CAPRI_SUITE_WINDOWS"
              or "SATOU_CAPRI_SUITE_INTERACTION"
              or "SATOU_CAPRI_SUITE_CLIPBOARD"
              or "SATOU_CAPRI_SUITE_NOTIFICATIONS"
              or "SATOU_CAPRI_SUITE_CAPTURE"
              or "SATOU_CAPRI_SUITE_PHYSICAL"
              or "SATOU_CAPRI_SUITE_ORCHESTRATION"
              or "SATOU_CAPRI_SUITE_VOICE"
                => value is "off" or "h36-suite-v1",
            "SATOU_CAPRI_LOCAL_TOOL_SYSTEM" or "SATOU_CAPRI_LOCAL_TOOL_AGENT"
              or "SATOU_CAPRI_LOCAL_TOOL_NOTEPAD" => value is "true" or "false",
            "SATOU_CAPRI_GROQ_PLANNER_SHADOW"
              or "SATOU_CAPRI_GROQ_REVIEWED_SHADOW"
              or "SATOU_CAPRI_GROQ_GUI_PLANNER"
              or "SATOU_CAPRI_VOICE_TOOL_SELECTION"
              or "SATOU_CAPRI_NATURAL_INTENT_SHADOW"
                => value is "true" or "false",
            "SATOU_SCREEN_CAPTURE_ENABLED" or "SATOU_SCREEN_OCR_ENABLED"
              or "SATOU_WINDOW_INSPECTION_ENABLED" => value is "true" or "false",
            "SATOU_SCREEN_SEARCH_MODE" => value is "fallback" or "combined",
            "SATOU_CAPRI_CLOUD_TOOL_SYSTEM_STATUS" or "SATOU_CAPRI_CLOUD_TOOL_AGENT_STATUS"
                => value is "true" or "false",
            "SATOU_MODEL_CHAT" or "SATOU_MODEL_FAST" or "SATOU_MODEL_VISION"
              or "SATOU_MODEL_EMBED" or "SATOU_MODEL_CHAT_SATOU" or "SATOU_MODEL_CHAT_CAPRI"
                => ModelName.IsMatch(value),
            "SATOU_STT_MODEL" => value is "tiny" or "base" or "small" or "medium",
            "SATOU_TTS_BACKEND" => value is "auto" or "supertonic" or "piper" or "windows",
            "SATOU_LLM_STREAMING" or "SATOU_VOICE_CONCISE"
              or "SATOU_ASSISTANT_ENABLED" or "SATOU_COMPANION_ENABLED"
              or "SATOU_GROQ_CHAT_ENABLED" or "SATOU_CAPRI_GROQ_REMEMBERED_CONSENT"
              or "SATOU_CAPRI_GROQ_VOICE_TRANSCRIPT_ENABLED"
              or "SATOU_GROQ_MEMORY_CONTEXT_ENABLED"
              or "SATOU_VOICE_WARMUP" or "SATOU_TTS_CHUNKED"
              or "SATOU_SUPERTONIC_LIVE_STREAM" or "SATOU_CAPRI_LOCAL_TTS_SMOOTH" or "SATOU_PROFILE"
              or "SATOU_MIC_AUTO_STOP_EXPERIMENTAL"
              or "SATOU_MEMORY_SUGGEST_ENABLED" or "SATOU_MEMORY_CONVERSATIONAL_ENABLED"
              or "SATOU_MEMORY_AUTO_SAVE_ENABLED" or "SATOU_COMPANION_AUTO_CAPTURE"
              or "SATOU_TOPIC_TRACKING_ENABLED"
              or "SATOU_PERCEPTION_ENABLED"
                => value is "true" or "false",
            "SATOU_TOPIC_RETENTION_DAYS" or "SATOU_PERCEPTION_RETENTION_DAYS"
                => value is "1" or "3" or "7",
            "SATOU_TOPIC_CATEGORIES" => TopicCategoriesValid(value),
            "SATOU_INITIATIVE_MODE" => value is "off" or "gentle" or "balanced",
            "SATOU_CAPRI_PROVIDER_PREFERENCE" => value is "local" or "groq",
            "SATOU_DIALOGUE_TONE_SATOU" or "SATOU_DIALOGUE_TONE_CAPRI"
                => value is "formal" or "normal" or "santai" or "tegas" or "playful" or "sarkastis",
            "SATOU_LANGUAGE" => value is "id" or "en",
            "SATOU_STT_LANGUAGE_MODE" => value is "fixed" or "auto",
            "SATOU_CAPRI_EMOTIONAL_VOICE_MODE" => value is "off" or "subtle" or "expressive",
            "SATOU_CAPRI_CHAT_SPEECH_MODE" => value is "full" or "smart_summary" or "chat_only" or "guided",
            "SATOU_CAPRI_EXPLANATION_BUTTONS" or "SATOU_CAPRI_SUGGESTION_BUTTONS"
              or "SATOU_CAPRI_WEB_CHOICE_BUTTONS"
                => value is "true" or "false",
            "SATOU_CAPRI_WEB_SEARCH_MODE"
                => value is "off" or "manual" or "ask_first" or "automatic",
            "SATOU_CAPRI_TECHNICAL_STYLE" => value is "off" or "adaptive",
            "SATOU_CAPRI_TECHNICAL_DEPTH" => value is "auto" or "focused" or "extended",
            "SATOU_SUPERTONIC_VOICE" => value is "F1" or "F2" or "F3" or "F4" or "F5",
            "SATOU_SUPERTONIC_LANGUAGE" => value is "auto" or "id" or "en" or "na",
            "SATOU_NUM_CTX" => IsNumber(value, 1024, 32768),
            "SATOU_STT_BEAM" => IsNumber(value, 1, 10),
            "SATOU_SUPERTONIC_STEPS" => IsNumber(value, 1, 32),
            "SATOU_SUPERTONIC_IDLE_SECONDS" or "SATOU_WHISPER_IDLE_SECONDS"
                => value == "0" || IsNumber(value, 30, 3600),
            "SATOU_SUPERTONIC_SPEED" => IsDecimal(value, 0.7, 1.5),
            "SATOU_SUPERTONIC_VOLUME_GAIN" => IsDecimal(value, 0.1, 2.0),
            "SATOU_PIPER_SPEED" => IsDecimal(value, 0.7, 1.5),
            "SATOU_MAX_TOKENS" or "SATOU_VOICE_MAX_TOKENS"
              or "SATOU_VOICE_CONCISE_MAX_TOKENS" => IsNumber(value, 32, 4096),
            "SATOU_TTS_CHUNK_CHARS" => IsNumber(value, 40, 1000),
            "SATOU_OLLAMA_KEEP_ALIVE" => KeepAlive.IsMatch(value),
            _ => false,
        };
    }

    internal static bool IsCapriCudaPythonPath(string? value) =>
        value is { Length: >= 13 and <= 260 }
        && char.IsAsciiLetter(value[0]) && value[1] == ':' && value[2] is ('\\' or '/')
        && value == value.Trim() && !value.Any(char.IsControl)
        && value[2..].IndexOfAny([':', '\'', '"', '<', '>', '|', '?', '*']) < 0
        && !value.Contains("${", StringComparison.Ordinal)
        && Path.GetFileName(value).Equals("python.exe", StringComparison.OrdinalIgnoreCase);

    private static string FormatValue(string key, string value) =>
        key == CapriCudaPythonKey && value.Length > 0
            ? "\"" + value.Replace('\\', '/') + "\""
            : value;

    private static bool TopicCategoriesValid(string value)
    {
        var allowed = new HashSet<string>(StringComparer.Ordinal)
            { "projects", "studies", "work", "coding", "games" };
        var parts = value.Split(',', StringSplitOptions.None);
        return parts.Length >= 1 && parts.Length <= 5 &&
               parts.All(p => allowed.Contains(p)) &&
               parts.Distinct(StringComparer.Ordinal).Count() == parts.Length;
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
                    // Older .env files can contain repeated allowlisted keys.
                    // Keep the first occurrence, write the user's validated
                    // value there, and remove only later copies of that SAME
                    // key. Never normalize unrelated/secret entries.
                    lines.RemoveAt(i--);
                    continue;
                }
                lines[i] = key + "=" + FormatValue(key, updates[key]);
            }
            foreach (var (key, value) in updates)
            {
                if (!seen.Contains(key)) lines.Add(key + "=" + FormatValue(key, value));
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
