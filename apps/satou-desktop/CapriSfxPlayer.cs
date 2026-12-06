using System;
using System.IO;
using System.Media;
using System.Collections.Generic;
using System.Threading;
namespace Satou.Desktop;

// Separate WinForms process / private PCM stream. Never touch Python mixer or TTS cancel token.
internal sealed class CapriSfxPlayer:IDisposable
{
    private SoundPlayer? player;
    private MemoryStream? buffer;
    private readonly Dictionary<string,long> last=new();
    private string previous="",activeEvent="",activeId="";
    private CapriSfxEvent? activeSettings;
    private int activeMaster;
    private Thread? playbackThread;
    private (string root,CapriSfxPreferences prefs,string id,long queuedAt)? pendingArrival;
    internal bool StillAllowed(CapriSfxPreferences p)
    {
        if(!Active)return true;
        return p.Volume==activeMaster && p.Events.TryGetValue(activeId,out var e) &&
            e==activeSettings && p.Volume>0 && e.Volume>0 && e.Sound!="none" &&
            (activeEvent=="preview" || p.Allows(activeId));
    }
    private readonly Random rng=new();
    internal bool Active=>player!=null;
    internal string Status{get;private set;}="Idle";
    internal void Stop()
    {
        var current=player;
        player=null;buffer=null;playbackThread=null;
        activeEvent=activeId="";activeSettings=null;pendingArrival=null;
        try{current?.Stop();}catch(Exception){}
        // PlaySync runs on a dedicated background thread. Stop interrupts it;
        // the worker owns disposal so its stream cannot be freed mid-playback.
        Status="Stopped";
    }
    internal void Tick(long now,bool blocked)
    {
        // Playback completion is owned by the PlaySync worker. Never stop from
        // a duration estimate: scheduler/device latency can otherwise truncate
        // short cues or cut off the tail before the device finishes rendering.
        if(blocked)
        {
            if(Active){Stop();Status="Stopped · priority";}
            pendingArrival=null;
            return;
        }
        // Keep departure and arrival cues in order. A short teleport must not
        // cut off vanish merely because appear was requested before its tail.
        if(!Active && pendingArrival is { } pending)
        {
            pendingArrival=null;
            Program.LogDesktopLifecycle("sfx_queue_release_"+pending.id);
            Status=Play(pending.root,pending.prefs,pending.id,now);
        }
    }
    internal string Play(string root,CapriSfxPreferences p,string id,long now,bool preview=false)
    {
        if(!CapriSfxPreferences.Catalog.ContainsKey(id))return "INVALID";
        var e=p.Events[id];
        if(!preview&&!p.Enabled)return "MASTER_OFF";
        if(!preview&&!p.Groups[CapriSfxPreferences.Catalog[id]])return "CATEGORY_OFF";
        if(!preview&&!e.Enabled)return "EVENT_OFF";
        if(p.Volume==0||e.Volume==0||e.Sound=="none")return "SILENT";
        Tick(now,false);
        if(!preview&&last.TryGetValue(id,out var at)&&now-at<e.Cooldown)return "COOLDOWN";
        // Arrival may replace only its own short departure cue, never a
        // preview, other effect or speech. Fast teleport may shorten vanish.
        if(Active&&preview&&activeEvent=="preview")Stop();
        if(Active&&!preview&&id is ("avatar-appear" or "teleport-appear" or "mode-appear" or "possession-appear") &&
            activeEvent==id.Replace("-appear","-vanish",StringComparison.Ordinal))
        {
            pendingArrival=(root,p,id,now);
            Program.LogDesktopLifecycle("sfx_queued_"+id+"_after_"+activeId);
            return "QUEUED · after departure";
        }
        if(Active)return "BUSY";
        string cue=e.Sound;
        if(cue=="random-blip")
        {
            do{cue="capri_blip_"+rng.Next(1,5);}while(cue==previous);
        }
        try
        {
            string path=CapriSfxPreferences.AssetPath(root,cue);
            if(!CapriHeadPatPreferences.SafePath(path))return "UNSAFE";
            if(!File.Exists(path))return "MISSING_WAV · "+cue;
            using var f=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.Read);
            if(f.Length is <46 or >441044)return "INVALID WAV";
            using var r=new BinaryReader(f);
            // Only canonical 44-byte mono 44.1kHz PCM16 output of the import script.
            if(r.ReadUInt32()!=0x46464952 || r.ReadUInt32()!=f.Length-8 || r.ReadUInt32()!=0x45564157 ||
               r.ReadUInt32()!=0x20746d66 || r.ReadUInt32()!=16 || r.ReadUInt16()!=1 || r.ReadUInt16()!=1 ||
               r.ReadUInt32()!=44100 || r.ReadUInt32()!=88200 || r.ReadUInt16()!=2 || r.ReadUInt16()!=16 ||
               r.ReadUInt32()!=0x61746164)return "INVALID WAV";
            uint count=r.ReadUInt32();
            if(count!=f.Length-44||count%2!=0)return "INVALID WAV";
            f.Position=0;byte[] raw=r.ReadBytes((int)f.Length);
            double gain=p.Volume*e.Volume/10000.0;
            for(int i=44;i<raw.Length;i+=2)
            {
                short sample=unchecked((short)(raw[i]|raw[i+1]<<8));
                short scaled=(short)Math.Round(sample*gain);
                raw[i]=(byte)scaled;raw[i+1]=(byte)(scaled>>8);
            }
            buffer=new MemoryStream(raw,false);
            var playback=new SoundPlayer(buffer);
            playback.Load();
            player=playback;
            Program.LogDesktopLifecycle("sfx_loaded_"+id+"_cue_"+cue);
            if(!preview)last[id]=now;
            activeEvent=preview?"preview":id;
            activeId=id;activeSettings=e;activeMaster=p.Volume;
            previous=cue;
            // PlaySync runs on a private worker: the UI stays responsive, the
            // PCM stream remains alive, and completion/device errors are observable.
            playbackThread=new Thread(()=>
            {
                try
                {
                    Program.LogDesktopLifecycle("sfx_play_begin_"+id+"_cue_"+cue);
                    playback.PlaySync();
                    Program.LogDesktopLifecycle("sfx_play_end_"+id+"_cue_"+cue);
                    if(ReferenceEquals(player,playback))Status="Finished · "+cue;
                }
                catch(Exception ex)
                {
                    Program.LogDesktopLifecycle("sfx_play_fail_"+id+"_"+ex.GetType().Name);
                    if(ReferenceEquals(player,playback))Status="Playback failed · "+ex.GetType().Name;
                }
                finally
                {
                    try{playback.Dispose();}catch(Exception){}
                    if(ReferenceEquals(player,playback))
                    {
                        player=null;buffer=null;playbackThread=null;
                    }
                }
            }){IsBackground=true,Name="Capri-SFX-"+id};
            playbackThread.Start();
            return Status="Playing · "+cue;
        }
        catch(Exception){Stop();return Status="Unavailable · import WAV / audio device";}
    }
    public void Dispose()=>Stop();
}
