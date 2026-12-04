using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;

namespace Satou.Desktop;

// Local, data-only visual packs; no executable assets, remote access or tool grants.
internal static class AvatarPackStore
{
    internal static bool Expected(Exception e) => e is IOException or UnauthorizedAccessException
        or InvalidDataException or ArgumentException or JsonException or InvalidOperationException
        or KeyNotFoundException
        or System.Runtime.InteropServices.ExternalException or OutOfMemoryException;

    internal static void CheckNoLinks(string path)
    {
        for (var dir = new DirectoryInfo(Path.GetFullPath(path)); dir != null; dir = dir.Parent)
            if (dir.Exists && (dir.Attributes & FileAttributes.ReparsePoint) != 0)
                throw new InvalidDataException("linked_directory");
    }

    private static string Root(string root) => Path.Combine(root, "workspace", "avatar", "packs");

    // CapriCore is an installed view of a read-only upstream catalog stored
    // alongside the user's original Capri Desktop art. No extra copy of
    // licensed artwork or second manifest is written into the workspace.
    internal const string CorePackId = "capri-core";
    internal static string CoreArtFolder(string root) =>
        Path.Combine(Root(root), "capri-desktop", "third_party",
            "CapriCore", "assets", "capri");
    internal static bool CoreAvailable(string? root)
    {
        if (string.IsNullOrWhiteSpace(root)) return false;
        try
        {
            var core = CoreArtFolder(root);
            CheckNoLinks(core);
            var manifest = Path.Combine(core, "sprites", "v1", "runtime-sprite-set.json");
            if (!File.Exists(manifest) ||
                (File.GetAttributes(manifest) & FileAttributes.ReparsePoint) != 0 ||
                new FileInfo(manifest).Length > 85_000) return false;
            using var doc = JsonDocument.Parse(File.ReadAllText(manifest),
                new JsonDocumentOptions { MaxDepth = 12 });
            return doc.RootElement.GetProperty("schemaVersion").GetInt32() == 2 &&
                File.Exists(Path.Combine(core, "sprites", "v1", "capri-neutral.png"));
        }
        catch (Exception e) when (Expected(e)) { return false; }
    }

    internal static string Folder(string root, string id)
    {
        if (!AvatarPreferences.ValidPackId(id) || id == "default")
            throw new InvalidDataException("invalid_pack_id");
        return Path.Combine(Root(root), id);
    }

    internal static string[] List(string? root)
    {
        if (root == null) return Array.Empty<string>();
        try
        {
            var folder = Root(root);
            CheckNoLinks(folder);
            if (!Directory.Exists(folder)) return Array.Empty<string>();
            var ids = Directory.EnumerateDirectories(folder)
                .Where(p => (File.GetAttributes(p) & FileAttributes.ReparsePoint) == 0)
                .Select(p => Path.GetFileName(p)!)
                .Where(id => id != "default" && id != CorePackId &&
                    AvatarPreferences.ValidPackId(id))
                .Where(id => File.Exists(Path.Combine(folder, id, "manifest.json")))
                .OrderBy(id => id, StringComparer.Ordinal).Take(99).ToList();
            if (CoreAvailable(root)) ids.Add(CorePackId);
            return ids.OrderBy(id => id, StringComparer.Ordinal).Take(100).ToArray();
        }
        catch (Exception e) when (Expected(e)) { return Array.Empty<string>(); }
    }

    internal static bool TryLoad(string root, string id, out SpriteAssets? assets, out string status)
    {
        assets = null;
        status = "Invalid model";
        try { return SpriteAssets.TryLoadFolder(Folder(root, id), id, out assets, out status); }
        catch (Exception e) when (Expected(e)) { return false; }
    }

    internal static string Import(string root, string source)
    {
        source = Path.GetFullPath(source);
        CheckNoLinks(source);
        var id = new DirectoryInfo(source).Name.ToLowerInvariant();
        if (id == CorePackId)
            throw new InvalidDataException("reserved_core_pack_id");
        var target = Folder(root, id);
        CheckNoLinks(Root(root));
        if (Directory.Exists(target) || File.Exists(target)) throw new IOException("duplicate_pack");
        Directory.CreateDirectory(Root(root));
        var temp = Path.Combine(Root(root), ".import-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(temp);
        try
        {
            // Copy only bounded, named data files. Validate the staged copy, never
            // load executable files, and never recursively import another folder.
            var manifest = Path.Combine(source, "manifest.json");
            Copy(manifest, Path.Combine(temp, "manifest.json"), 16384);
            using var doc = JsonDocument.Parse(File.ReadAllText(Path.Combine(temp, "manifest.json")),
                new JsonDocumentOptions { MaxDepth = 8 });
            var animations = doc.RootElement.GetProperty("animations");
            var names = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var entry in animations.EnumerateObject())
            {
                var name = entry.Value.GetProperty("file").GetString();
                if (name == null || !System.Text.RegularExpressions.Regex.IsMatch(name,
                    @"\A[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\.png\z"))
                    throw new InvalidDataException("invalid_file");
                if (names.Add(name))
                {
                    if (names.Count > 5) throw new InvalidDataException("too_many_files");
                    Copy(Path.Combine(source, name), Path.Combine(temp, name), 16L * 1024 * 1024);
                }
            }
            foreach (var name in new[] { "LICENSE.md", "LICENSE.txt", "LICENSE", "CREDITS.txt", "NOTICE.txt" })
                if (File.Exists(Path.Combine(source, name)))
                    Copy(Path.Combine(source, name), Path.Combine(temp, name), 256 * 1024);
            if (!SpriteAssets.TryLoadFolder(temp, id, out var loaded, out _))
                throw new InvalidDataException("invalid_pack");
            loaded?.Dispose();
            Directory.Move(temp, target);
            return id;
        }
        finally
        {
            if (Directory.Exists(temp)) Directory.Delete(temp, recursive: true);
        }
    }

    private static void Copy(string source, string target, long limit)
    {
        var info = new FileInfo(source);
        if (!info.Exists || (info.Attributes & FileAttributes.ReparsePoint) != 0 ||
            info.Length <= 0 || info.Length > limit)
            throw new InvalidDataException("invalid_pack_file");
        using var input = File.OpenRead(source);
        using var output = new FileStream(target, FileMode.CreateNew, FileAccess.Write);
        var buffer = new byte[8192];
        long size = 0;
        int count;
        while ((count = input.Read(buffer, 0, buffer.Length)) > 0)
        {
            size += count;
            if (size > limit) throw new InvalidDataException("pack_file_too_large");
            output.Write(buffer, 0, count);
        }
    }

    internal static void Archive(string root, string id)
    {
        if (id == CorePackId)
            throw new InvalidDataException("managed_core_pack_cannot_archive");
        if (id == "capri-desktop" && CoreAvailable(root))
            throw new InvalidDataException("desktop_pack_contains_imported_core_art");
        var folder = Folder(root, id);
        CheckNoLinks(folder);
        var archive = Path.Combine(root, "workspace", "avatar", "removed-packs");
        CheckNoLinks(archive);
        Directory.CreateDirectory(archive);
        Directory.Move(folder, Path.Combine(archive, id + "-" + Guid.NewGuid().ToString("N")));
    }
}
