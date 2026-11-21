using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Linq;

namespace Satou.Desktop;

// Explicit, offline Windows renderer check. Does not open the avatar,
// start the voice process, modify source assets, or grant tool access.
internal static class CapriRenderCheck
{
    private const int Height = 320;
    private const int CanvasWidth = 440;
    private const int CanvasHeight = 330;

    private static (ulong Hash, int Pixels) Fingerprint(Bitmap bmp)
    {
        ulong hash = 14695981039346656037UL;
        int visible = 0;
        for (int y = 0; y < bmp.Height; y += 2)
        for (int x = 0; x < bmp.Width; x += 2)
        {
            var pixel = bmp.GetPixel(x, y);
            if (pixel.A > 16) visible++;
            hash = unchecked((hash ^ (uint)pixel.ToArgb()) * 1099511628211UL);
        }
        return (hash, visible);
    }

    private static (bool Drawn, ulong Hash, int Pixels) Render(
        Func<Graphics, bool> draw)
    {
        using var bmp = new Bitmap(CanvasWidth, CanvasHeight);
        using var graphics = Graphics.FromImage(bmp);
        graphics.Clear(Color.Transparent);
        graphics.InterpolationMode = InterpolationMode.HighQualityBicubic;
        bool drawn = draw(graphics);
        var sample = Fingerprint(bmp);
        return (drawn, sample.Hash, sample.Pixels);
    }

    internal static int Run(string root)
    {
        var lines = new List<string> { "Satou Capri renderer check · D3C6" };
        bool ok = true;
        string folder = Path.Combine(root, "workspace", "avatar", "packs",
            "capri-desktop", "third_party", "capri-desktop", "assets", "sprites");
        try
        {
            foreach (var name in new[] { "walk", "dangle", "perch", "laydown" })
            {
                string file = Path.Combine(folder, name + ".png");
                if (!File.Exists(file)) { lines.Add(name + ".png: MISSING"); continue; }
                using var f = File.OpenRead(file);
                byte[] header = new byte[24];
                if (f.Read(header, 0, header.Length) == header.Length)
                    lines.Add($"{name}.png: {BinaryPrimitives.ReadInt32BigEndian(header.AsSpan(16, 4))}x{BinaryPrimitives.ReadInt32BigEndian(header.AsSpan(20, 4))}, {f.Length} bytes");
            }
            if (!CapriDesktopAnimations.TryOpen(root, out var art) || art == null)
            {
                lines.Add("FAIL: required Capri Desktop sprite files are missing or invalid.");
                ok = false;
            }
            else
            {
                using (art)
                {
                    foreach (var clip in new[] { "walk", "dangle", "perch", "laydown" })
                    {
                        var hashes = new HashSet<ulong>();
                        bool rendered = true;
                        foreach (long age in new long[] { 0, 84, 167, 250, 333, 500, 750 })
                        {
                            var frame = Render(g => art.Draw(g, clip, age,
                                Height, CanvasWidth, CanvasHeight));
                            rendered &= frame.Drawn && frame.Pixels > 0;
                            hashes.Add(frame.Hash);
                        }
                        var a = Render(g => art.Draw(g, clip, 250,
                            Height, CanvasWidth, CanvasHeight, flipHorizontal: false));
                        var b = Render(g => art.Draw(g, clip, 250,
                            Height, CanvasWidth, CanvasHeight, flipHorizontal: true));
                        bool mirrored = a.Drawn && b.Drawn && a.Pixels > 0 &&
                            b.Pixels > 0 && a.Hash != b.Hash;
                        bool pass = rendered && hashes.Count > 1 && mirrored;
                        ok &= pass;
                        lines.Add($"{(pass ? "PASS" : "FAIL")} {clip}: rendered={rendered}, distinct sample frames={hashes.Count}, mirrored={mirrored}");
                    }
                    foreach (var family in new[] { CapriPoseFamily.Modern, CapriPoseFamily.Classic })
                    {
                        var a = Render(g => art.DrawStanding(g, family, "idle",
                            "idle", false, 250, -1, Height, CanvasWidth,
                            CanvasHeight, flipHorizontal: false));
                        var b = Render(g => art.DrawStanding(g, family, "idle",
                            "idle", false, 250, -1, Height, CanvasWidth,
                            CanvasHeight, flipHorizontal: true));
                        bool pass = a.Drawn && b.Drawn && a.Pixels > 0 &&
                            b.Pixels > 0 && a.Hash != b.Hash;
                        ok &= pass;
                        lines.Add($"{(pass ? "PASS" : "FAIL")} standing/{family}: mirrored={pass}");
                    }
                }
            }
        }
        catch (Exception ex)
        {
            ok = false;
            lines.Add("FAIL renderer: " + ex.GetType().Name + ": " + ex.Message);
        }

        lines.Add(ok ? "PASS: real bitmap renderer." : "FAIL: check sprite assets and renderer output.");
        string report = Path.Combine(root, "workspace", "avatar", "capri-render-check.txt");
        Directory.CreateDirectory(Path.GetDirectoryName(report)!);
        File.WriteAllLines(report, lines);
        try
        {
            using var output = new StreamWriter(Console.OpenStandardOutput());
            foreach (string line in lines) output.WriteLine(line);
        }
        catch (IOException) { } // WinExe may not have a connected console.
        return ok ? 0 : 1;
    }
}
