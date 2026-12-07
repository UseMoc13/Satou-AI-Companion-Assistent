using System;
using System.IO;
using System.Media;
using System.Collections.Generic;
using System.Linq;
using System.Diagnostics;
using System.Threading;

namespace Satou.Desktop;

// Dedicated worker for SFX preparation and playback. Never touches Python mixer or TTS cancel token.
internal sealed class CapriSfxPlayer : IDisposable
{
    private readonly object gate = new();
    private readonly Dictionary<string, byte[]> pcmCache = new(StringComparer.OrdinalIgnoreCase);
    private readonly Queue<string> cacheOrder = new();
    private const int CacheLimit = 24;

    private SoundPlayer? player;
    private MemoryStream? buffer;
    private readonly Dictionary<string, long> last = new();
    private string previous = "", activeEvent = "", activeId = "";
    private CapriSfxEvent? activeSettings;
    private int activeMaster;
    private Thread? playbackThread;
    private int preparing;
    private int generation;
    private bool disposed;
    private readonly Queue<(string root, CapriSfxPreferences prefs, string id, long queuedAt)> pendingCues = new();
    private const int PendingCueLimit = 4;
    private bool releasingPendingCue;
    private readonly Random rng = new();

    internal bool Active
    {
        get { lock (gate) return player != null || preparing != 0; }
    }

    internal string Status { get; private set; } = "Idle";

    internal bool StillAllowed(CapriSfxPreferences p)
    {
        lock (gate)
        {
            if (player == null && preparing == 0) return true;
            return p.Volume == activeMaster &&
                p.Events.TryGetValue(activeId, out var e) &&
                e == activeSettings && p.Volume > 0 && e.Volume > 0 &&
                e.Sound != "none" &&
                (activeEvent == "preview" || p.Allows(activeId));
        }
    }

    internal void Stop()
    {
        SoundPlayer? current;
        lock (gate)
        {
            generation++;
            current = player;
            player = null;
            buffer = null;
            playbackThread = null;
            preparing = 0;
            activeEvent = activeId = "";
            activeSettings = null;
            pendingCues.Clear();
            Status = "Stopped";
        }
        try { current?.Stop(); } catch (Exception) { }
        // The worker owns stream/player disposal so Stop cannot free a stream mid-playback.
    }

    internal void Tick(long now, bool blocked)
    {
        if (blocked)
        {
            if (Active) { Stop(); Status = "Stopped · priority"; }
            lock (gate) pendingCues.Clear();
            return;
        }

        (string root, CapriSfxPreferences prefs, string id, long queuedAt)? pending = null;
        lock (gate)
        {
            if (!releasingPendingCue && player == null && preparing == 0 &&
                pendingCues.Count > 0)
            {
                pending = pendingCues.Dequeue();
                releasingPendingCue = true;
            }
        }
        if (pending is { } next)
        {
            try
            {
                Program.LogDesktopLifecycle("sfx_queue_release_" + next.id +
                    "_wait_ms_" + Math.Max(0, now - next.queuedAt));
                Status = Play(next.root, next.prefs, next.id, now);
            }
            finally
            {
                lock (gate) releasingPendingCue = false;
            }
        }
    }

    internal string Play(string root, CapriSfxPreferences p, string id, long now, bool preview = false)
    {
        if (!CapriSfxPreferences.Catalog.ContainsKey(id)) return "INVALID";
        var e = p.Events[id];
        if (!preview && !p.Enabled) return "MASTER_OFF";
        if (!preview && !p.Groups[CapriSfxPreferences.Catalog[id]]) return "CATEGORY_OFF";
        if (!preview && !e.Enabled) return "EVENT_OFF";
        if (p.Volume == 0 || e.Volume == 0 || e.Sound == "none") return "SILENT";

        Tick(now, false);
        string cue = e.Sound;
        if (cue == "random-blip")
        {
            lock (gate)
            {
                do { cue = "capri_blip_" + rng.Next(1, 5); } while (cue == previous);
            }
        }

        int ticket;
        lock (gate)
        {
            if (disposed) return "DISPOSED";
            if (!preview && last.TryGetValue(id, out var at) && now - at < e.Cooldown)
                return "COOLDOWN";

            if (player != null || preparing != 0)
            {
                bool pairedArrival = !preview &&
                    id is ("avatar-appear" or "teleport-appear" or "mode-appear" or "possession-appear") &&
                    activeEvent == id.Replace("-appear", "-vanish", StringComparison.Ordinal);
                bool seatedLandingCue = !preview && id is ("sit" or "lay") &&
                    activeEvent == "teleport-vanish";
                bool teleportArrivalAfterLanding = !preview && id == "teleport-appear" &&
                    activeEvent is ("sit" or "lay");
                if (pairedArrival || seatedLandingCue || teleportArrivalAfterLanding)
                {
                    if (pendingCues.Count >= PendingCueLimit)
                    {
                        Program.LogDesktopLifecycle("sfx_queue_full_drop_" + id);
                        return "QUEUE_FULL";
                    }
                    if (!pendingCues.Any(item => item.id == id))
                        pendingCues.Enqueue((root, p, id, now));
                    Program.LogDesktopLifecycle("sfx_queued_" + id + "_after_" + activeId);
                    return "QUEUED · after " + activeId;
                }
                if (preview && activeEvent == "preview" && player != null)
                {
                    try { player.Stop(); } catch (Exception) { }
                }
                else return "BUSY";
            }

            generation++;
            ticket = generation;
            preparing = 1;
            activeEvent = preview ? "preview" : id;
            activeId = id;
            activeSettings = e;
            activeMaster = p.Volume;
            Status = "Preparing · " + cue;
            if (!preview) last[id] = now;
        }

        var worker = new Thread(() => PrepareAndPlay(root, p, id, cue, preview, ticket))
        {
            IsBackground = true,
            Name = "Capri-SFX-Prepare-" + id
        };
        lock (gate) playbackThread = worker;
        worker.Start();
        return "PREPARING · " + cue;
    }

    private void PrepareAndPlay(string root, CapriSfxPreferences prefs, string id,
        string cue, bool preview, int ticket)
    {
        var total = Stopwatch.StartNew();
        SoundPlayer? playback = null;
        MemoryStream? stream = null;
        try
        {
            string path = CapriSfxPreferences.AssetPath(root, cue);
            if (!CapriHeadPatPreferences.SafePath(path))
            {
                FinishPreparation(ticket, "UNSAFE");
                return;
            }
            if (!File.Exists(path))
            {
                FinishPreparation(ticket, "MISSING_WAV · " + cue);
                return;
            }

            var fileInfo = new FileInfo(path);
            string cacheKey = string.Join("|", path, fileInfo.Length,
                fileInfo.LastWriteTimeUtc.Ticks, prefs.Volume * prefs.Events[id].Volume / 10000);
            byte[] raw;
            var cacheWatch = Stopwatch.StartNew();
            lock (gate)
            {
                if (pcmCache.TryGetValue(cacheKey, out var cached))
                    raw = cached;
                else raw = Array.Empty<byte>();
            }
            long cacheLookupMs = cacheWatch.ElapsedMilliseconds;

            if (raw.Length == 0)
            {
                var readWatch = Stopwatch.StartNew();
                raw = ReadAndProcessWav(path, prefs.Volume * prefs.Events[id].Volume / 10000.0);
                long readMs = readWatch.ElapsedMilliseconds;
                if (raw == null)
                {
                    FinishPreparation(ticket, "INVALID WAV");
                    return;
                }
                lock (gate)
                {
                    if (!disposed && ticket == generation)
                    {
                        pcmCache[cacheKey] = raw;
                        cacheOrder.Enqueue(cacheKey);
                        while (cacheOrder.Count > CacheLimit)
                        {
                            string oldest = cacheOrder.Dequeue();
                            pcmCache.Remove(oldest);
                        }
                    }
                }
                Program.LogDesktopLifecycle("sfx_prepare_read_ms_" + id + "_" + readMs);
            }

            stream = new MemoryStream(raw, false);
            playback = new SoundPlayer(stream);
            var loadWatch = Stopwatch.StartNew();
            playback.Load();
            long loadMs = loadWatch.ElapsedMilliseconds;
            Program.LogDesktopLifecycle("sfx_prepare_cache_ms_" + id + "_" + cacheLookupMs);
            Program.LogDesktopLifecycle("sfx_prepare_load_ms_" + id + "_" + loadMs);

            lock (gate)
            {
                if (disposed || ticket != generation)
                {
                    playback.Dispose();
                    stream.Dispose();
                    return;
                }
                buffer = stream;
                player = playback;
                preparing = 0;
                previous = cue;
                Status = "Playing · " + cue;
            }

            Program.LogDesktopLifecycle("sfx_loaded_" + id + "_cue_" + cue);
            Program.LogDesktopLifecycle("sfx_prepare_total_ms_" + id + "_" + total.ElapsedMilliseconds);
            Program.LogDesktopLifecycle("sfx_play_begin_" + id + "_cue_" + cue);
            playback.PlaySync();
            Program.LogDesktopLifecycle("sfx_play_end_" + id + "_cue_" + cue);

            lock (gate)
            {
                if (ticket == generation && ReferenceEquals(player, playback))
                    Status = "Finished · " + cue;
            }
        }
        catch (Exception ex)
        {
            Program.LogDesktopLifecycle("sfx_play_fail_" + id + "_" + ex.GetType().Name);
            lock (gate)
            {
                if (ticket == generation)
                    Status = "Playback failed · " + ex.GetType().Name;
            }
        }
        finally
        {
            try { playback?.Dispose(); } catch (Exception) { }
            try { stream?.Dispose(); } catch (Exception) { }
            lock (gate)
            {
                if (ticket == generation)
                {
                    player = null;
                    buffer = null;
                    playbackThread = null;
                    preparing = 0;
                    activeEvent = activeId = "";
                    activeSettings = null;
                }
            }
        }
    }

    private static byte[]? ReadAndProcessWav(string path, double gain)
    {
        using var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read);
        if (file.Length is < 46 or > 441044) return null;
        using var reader = new BinaryReader(file);
        if (reader.ReadUInt32() != 0x46464952 || reader.ReadUInt32() != file.Length - 8 ||
            reader.ReadUInt32() != 0x45564157 || reader.ReadUInt32() != 0x20746d66 ||
            reader.ReadUInt32() != 16 || reader.ReadUInt16() != 1 || reader.ReadUInt16() != 1 ||
            reader.ReadUInt32() != 44100 || reader.ReadUInt32() != 88200 ||
            reader.ReadUInt16() != 2 || reader.ReadUInt16() != 16 ||
            reader.ReadUInt32() != 0x61746164) return null;

        uint count = reader.ReadUInt32();
        if (count != file.Length - 44 || count % 2 != 0) return null;
        file.Position = 0;
        byte[] raw = reader.ReadBytes((int)file.Length);
        for (int i = 44; i < raw.Length; i += 2)
        {
            short sample = unchecked((short)(raw[i] | raw[i + 1] << 8));
            short scaled = (short)Math.Round(sample * gain);
            raw[i] = (byte)scaled;
            raw[i + 1] = (byte)(scaled >> 8);
        }
        return raw;
    }

    private void FinishPreparation(int ticket, string result)
    {
        lock (gate)
        {
            if (ticket != generation) return;
            preparing = 0;
            playbackThread = null;
            activeEvent = activeId = "";
            activeSettings = null;
            Status = result;
        }
        Program.LogDesktopLifecycle("sfx_prepare_result_" + result.Replace(' ', '_'));
    }

    public void Dispose()
    {
        lock (gate) disposed = true;
        Stop();
        lock (gate) pcmCache.Clear();
    }
}
