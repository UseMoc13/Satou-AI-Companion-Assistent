using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;

namespace Satou.Desktop;

// Capri G19–G22 saved pose-to-action profile. Saving never starts camera,
// input, Mic, keyboard, cloud or tools. A separately consented next session
// may use only the explicitly runtime-allowlisted mouse/scroll/XBUTTON actions.
// Existing G15 hold/scroll toggles remain in CapriGesturePreferences.
internal sealed record CapriGesturePoseMapping(
    string PoseId,
    string ActionId = "none",
    bool Enabled = false,
    int TriggerMs = 300,
    int HoldStartMs = 400,
    int MaxHoldMs = 3000,
    int CooldownMs = 500,
    int RepeatMs = 350,
    bool MoveCursor = false)
{
    // G19.2.5: two independent draft execution modes. Public init-only
    // properties (rather than new primary constructor parameters) preserve
    // the legacy v1 JSON profile: missing flags retain these defaults when
    // deserialized, without changing or resetting any saved pose/action.
    public bool TriggerEnabled { get; init; } = true;
    public bool HoldEnabled { get; init; } = false;

    internal bool Valid =>
        PoseId != null && ActionId != null &&
        CapriGestureMappingPreferences.PoseIds.Contains(PoseId,
            StringComparer.Ordinal) &&
        CapriGestureMappingPreferences.ActionIds.Contains(ActionId,
            StringComparer.Ordinal) &&
        TriggerMs is >= 20 and <= 1500 &&
        HoldStartMs is >= 20 and <= 1500 &&
        MaxHoldMs is >= 500 and <= 15000 &&
        CooldownMs is >= 20 and <= 2000 &&
        RepeatMs is >= 150 and <= 2000 &&
        // An enabled draft must have at least one mode selected. When
        // disabled, both can be unchecked while the user is editing.
        (!Enabled || TriggerEnabled || HoldEnabled) &&
        // G24.1: only a trigger-only Capri status ping is eligible.
        // Never borrow mouse, keyboard, microphone or cursor permission.
        (!Enabled || ActionId != "capri_status_ping" ||
         (TriggerEnabled && !HoldEnabled && !MoveCursor)) &&
        // G22.1: navigation is a single XBUTTON tap, never hold/drag.
        (!Enabled || ActionId is not ("forward" or "backward") ||
         (TriggerEnabled && !HoldEnabled && !MoveCursor)) &&
        // Scroll must never implicitly move a cursor, even in a future
        // action dispatcher: reject contradictory drafts today.
        (ActionId is not ("scroll_universal" or "scroll_up" or "scroll_down")
         || !MoveCursor) &&
        // Neutral and open palm are protected release states; they can
        // NEVER be user-mapped to Windows or voice actions.
        (PoseId is not ("neutral_none" or "open_palm") ||
         (ActionId == "pause_release" && Enabled && !MoveCursor &&
          TriggerEnabled && !HoldEnabled)) &&
        (PoseId != "cursor_only" ||
         ActionId is ("none" or "cursor_move" or "pause_release"));
}

internal sealed record CapriGestureMappingPreferences(
    int SchemaVersion,
    List<CapriGesturePoseMapping> Poses)
{
    // No mapping is active by default. The explicitly stored
    // RuntimeEnabled flag opt-ins to a *next* separately consented session.
    internal const bool RuntimeDispatcherEnabled = false;
    internal const int CurrentVersion = 1;

    // Approved G14 mouse/scroll, G19.5 middle tap, G21.2 bounded drag and
    // G22.1 one-shot foreground XBUTTON navigation. Never keyboard or Mic.
    // All actions require separate G20.2 user consent on the NEXT session.
    internal static readonly string[] RuntimeActionIds = {
        "none", "cursor_move", "pause_release", "left_click",
        "right_click", "left_hold", "right_hold", "drag", "middle_click",
        "scroll_universal", "scroll_up", "scroll_down",
        "forward", "backward", "capri_status_ping"
    };

    public bool RuntimeEnabled { get; init; } = false;

    internal bool RuntimeSupported => Valid &&
        Poses.All(row => !row.Enabled ||
            (RuntimeActionIds.Contains(row.ActionId, StringComparer.Ordinal) &&
             (row.ActionId != "middle_click" ||
              (row.TriggerEnabled && !row.HoldEnabled)) &&
             (row.ActionId is not ("forward" or "backward") ||
              (row.TriggerEnabled && !row.HoldEnabled && !row.MoveCursor)) &&
             // Keep v1 saved *drafts* loadable for editing; only allow
             // ACTIVE drag on the trusted G20.2 session when explicitly
             // Hold-only with pointer movement. Python verifies again.
             (row.ActionId != "drag" ||
              (!row.TriggerEnabled && row.HoldEnabled && row.MoveCursor))) &&
             (row.ActionId != "capri_status_ping" ||
              (row.TriggerEnabled && !row.HoldEnabled && !row.MoveCursor)));

    // G21.3: ID order is STABLE, preserving all older v1 saved pose names
    // and index positions. Four new patterns are appended, never inserted
    // among the original 13 rows.
    internal static readonly string[] LegacyPoseIds = {
        "neutral_none", "open_palm", "fist", "thumb_index",
        "peace", "index_only", "thumb_only", "ring_only",
        "shaka", "ok", "horns", "ily", "cursor_only"
    };
    internal static readonly string[] AddedPoseIds = {
        "middle_only", "pinky_only", "thumb_index_middle",
        "index_middle_ring"
    };
    internal static readonly string[] PoseIds =
        LegacyPoseIds.Concat(AddedPoseIds).ToArray();

    // Emoji are DISPLAY LABELS ONLY: never persist an emoji/name as a
    // PoseId or send display text to Python's runtime action dispatcher.
    // The four newer combinations have no exact single Unicode emoji;
    // the names spell out the precise finger arrangement.
    internal static readonly string[] PoseNames = {
        "❔ Tidak terdeteksi · lepas", "🖐️ Telapak terbuka · lepas",
        "✊ Kepalan", "🤏 Jempol + telunjuk", "✌️ Peace",
        "☝️ Telunjuk", "👍 Jempol", "🖐️4️⃣ Jari manis",
        "🤙 Shaka", "👌 OK", "🤘 Horns", "🤟 I Love You",
        "🖱️ Cursor saja", "🖕 Jari tengah", "🖐️5️⃣ Jari kelingking",
        "👍3️⃣ Jempol + telunjuk + tengah",
        "✌️3️⃣ Telunjuk + tengah + manis"
    };

    internal static readonly string[] ActionIds = {
        "none", "cursor_move", "pause_release",
        "left_click", "right_click", "left_hold", "right_hold",
        "drag", "scroll_universal", "scroll_up", "scroll_down",
        "middle_click", "forward", "backward",
        "keyboard_slot_1", "keyboard_slot_2", "keyboard_slot_3",
        "keyboard_slot_4", "keyboard_slot_5", "capri_status_ping"
    };

    internal static readonly string[] ActionNames = {
        "Tidak ada aksi", "Cursor saja", "Berhenti / release",
        "Klik kiri", "Klik kanan", "Tahan klik kiri", "Tahan klik kanan",
        "Drag kiri", "Scroll 4 arah", "Scroll ke atas", "Scroll ke bawah",
        "Klik tengah (roda)", "Forward", "Backward",
        "Keyboard slot 1", "Keyboard slot 2", "Keyboard slot 3",
        "Keyboard slot 4", "Keyboard slot 5",
        "Ping Capri · aksi lokal, tanpa mouse"
    };

    internal static CapriGestureMappingPreferences Default =>
        new(CurrentVersion, PoseIds.Select(id => id switch {
            "neutral_none" or "open_palm" =>
                new CapriGesturePoseMapping(id, "pause_release", Enabled: true),
            "fist" => new CapriGesturePoseMapping(
                id, "scroll_universal", Enabled: true),
            "index_only" or "thumb_only" or "cursor_only" =>
                new CapriGesturePoseMapping(id, "cursor_move",
                    Enabled: true, MoveCursor: true),
            _ => new CapriGesturePoseMapping(id)
        }).ToList());

    internal bool Valid
    {
        get
        {
            if (SchemaVersion != CurrentVersion || Poses is null ||
                Poses.Count != PoseIds.Length ||
                Poses.Any(p => p is null || !p.Valid))
                return false;
            var names = new HashSet<string>(Poses.Select(p => p.PoseId),
                StringComparer.Ordinal);
            return names.Count == PoseIds.Length &&
                   PoseIds.All(names.Contains);
        }
    }

    internal static string PathFor(string root) =>
        Path.Combine(root, "workspace", "avatar",
                     "capri-gesture-mapping-v1.json");

    private static bool SafeLocation(string root, string path)
    {
        foreach (string candidate in new[] {
            root, Path.Combine(root, "workspace"),
            Path.Combine(root, "workspace", "avatar"), path
        })
        {
            if ((File.Exists(candidate) || Directory.Exists(candidate)) &&
                (File.GetAttributes(candidate) & FileAttributes.ReparsePoint) != 0)
                return false;
        }
        return true;
    }

    private static bool NoDuplicateKeys(JsonElement element)
    {
        if (element.ValueKind == JsonValueKind.Object)
        {
            var seen = new HashSet<string>(StringComparer.Ordinal);
            foreach (var item in element.EnumerateObject())
                if (!seen.Add(item.Name) || !NoDuplicateKeys(item.Value))
                    return false;
        }
        else if (element.ValueKind == JsonValueKind.Array)
            foreach (var item in element.EnumerateArray())
                if (!NoDuplicateKeys(item)) return false;
        return true;
    }

    internal static CapriGestureMappingPreferences Load(string? root) =>
        TryLoad(root, out var loaded) ? loaded : Default;

    // G21.3: accept only the EXACT complete old v1 13-pose catalogue.
    // Append four explicitly disabled rows in memory. Never overwrite the
    // owner's file on Load/Start; Save remains a separate human action.
    // Partial/truncated/untrusted row sets still fail closed.
    private static CapriGestureMappingPreferences? UpgradeLegacy(
        CapriGestureMappingPreferences candidate)
    {
        if (candidate.Valid) return candidate;
        if (candidate.SchemaVersion != CurrentVersion ||
            candidate.Poses is null ||
            candidate.Poses.Count != LegacyPoseIds.Length ||
            candidate.Poses.Any(p => p is null || !p.Valid))
            return null;
        var existing = new HashSet<string>(
            candidate.Poses.Select(p => p.PoseId), StringComparer.Ordinal);
        if (!existing.SetEquals(LegacyPoseIds))
            return null;
        var expanded = new List<CapriGesturePoseMapping>(candidate.Poses);
        expanded.AddRange(AddedPoseIds.Select(
            id => new CapriGesturePoseMapping(id)));
        var upgraded = candidate with { Poses = expanded };
        return upgraded.Valid ? upgraded : null;
    }

    // Startup must distinguish a missing optional draft (legacy G15)
    // from a malformed/existing profile (BLOCK before camera). Load() keeps
    // safe UI defaults; TryLoad() exposes the fail-closed result.
    internal static bool TryLoad(
        string? root, out CapriGestureMappingPreferences profile)
    {
        profile = Default;
        if (string.IsNullOrWhiteSpace(root)) return false;
        try
        {
            string path = PathFor(root);
            if (!SafeLocation(root, path) || !File.Exists(path) ||
                new FileInfo(path).Length > 16384)
                return false;
            string raw = File.ReadAllText(path);
            using var doc = JsonDocument.Parse(raw,
                new JsonDocumentOptions { MaxDepth = 8 });
            if (doc.RootElement.ValueKind != JsonValueKind.Object ||
                !NoDuplicateKeys(doc.RootElement))
                return false;
            var candidate =
                JsonSerializer.Deserialize<CapriGestureMappingPreferences>(raw);
            if (candidate is null || candidate.Poses is null) return false;
            // G23.3m: silently DISABLE obsolete mic mapping rows only
            // in memory. Keep the owner file intact until explicit Save.
            // Never transfer their pose or consent into Gesture Control.
            if (candidate.Poses.Any(p => p != null &&
                    p.ActionId == "capri_mic_hold"))
                candidate = candidate with {
                    Poses = candidate.Poses.Select(p =>
                        p is { ActionId: "capri_mic_hold" } ? p with {
                            ActionId = "none", Enabled = false,
                            TriggerEnabled = true, HoldEnabled = false,
                            MoveCursor = false
                        } : p).ToList()
                };
            var upgraded = UpgradeLegacy(candidate);
            if (upgraded is null) return false;
            profile = upgraded;
            return true;
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException
                                   or JsonException or ArgumentException
                                   or NotSupportedException)
        {
            return false;
        }
    }

    internal static bool Save(string? root, CapriGestureMappingPreferences value)
    {
        if (string.IsNullOrWhiteSpace(root) || value is null || !value.Valid)
            return false;
        string? tmp = null;
        try
        {
            string directory = Path.Combine(root, "workspace", "avatar");
            string path = PathFor(root);
            if (!SafeLocation(root, path)) return false;
            Directory.CreateDirectory(directory);
            string raw = JsonSerializer.Serialize(value);
            if (raw.Length > 16384) return false;
            tmp = Path.Combine(directory, ".capri-mapping-" +
                Guid.NewGuid().ToString("N") + ".tmp");
            File.WriteAllText(tmp, raw);
            File.Move(tmp, path, true);
            return true;
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException
                                   or ArgumentException or JsonException)
        {
            return false;
        }
        finally
        {
            if (tmp != null)
                try { File.Delete(tmp); }
                catch (IOException) { }
                catch (UnauthorizedAccessException) { }
        }
    }
}
