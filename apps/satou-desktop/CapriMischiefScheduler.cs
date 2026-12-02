using System;

namespace Satou.Desktop;

internal enum CapriMischiefMode { None, Body, Face }
internal enum CapriMischiefEvent { None, CursorTeleport, CursorChase, Peek, FakeCursor, Hop, Pose }

// AIE-06A shadow scheduler: selections are diagnostics only. No dispatcher,
// animation, input injection, model calls, or permission changes.
internal sealed class CapriMischiefScheduler
{
    internal const int WaitMinMs=15000, WaitMaxMs=30000, LeaseMs=3000,
        CooldownMs=30000, IdleMs=5000;
    private static readonly CapriMischiefEvent[] BodyEvents={
        CapriMischiefEvent.CursorTeleport,CapriMischiefEvent.CursorChase,
        CapriMischiefEvent.Hop,CapriMischiefEvent.Pose
    };
    private static readonly CapriMischiefEvent[] FaceEvents={
        CapriMischiefEvent.CursorTeleport,CapriMischiefEvent.Peek,CapriMischiefEvent.FakeCursor
    };
    internal bool Enabled {get;private set;}
    internal CapriMischiefEvent Active {get;private set;}
    internal CapriMischiefEvent LastChoice {get;private set;}
    internal int Selections {get;private set;}
    internal string Reason {get;private set;}="off";
    internal long DueAt {get;private set;}=-1;
    internal long ActiveUntil {get;private set;}=-1;
    internal long CooldownUntil {get;private set;}=-1;
    private long lastTick=-1;
    private CapriMischiefMode mode;
    internal static bool InputQuiet(bool available,uint now,uint last)
    {
        uint elapsed=unchecked(now-last);
        // Reject implausible future/stale timestamps instead of treating them
        // as quiet. The ordinary 32-bit tick wrap remains supported.
        return available && elapsed>=IdleMs && elapsed<=int.MaxValue;
    }
    internal static CapriMischiefEvent Choose(CapriMischiefMode mode,int roll)
    {
        var choices=mode switch { CapriMischiefMode.Body=>BodyEvents,
            CapriMischiefMode.Face=>FaceEvents,_=>Array.Empty<CapriMischiefEvent>() };
        return choices.Length==0 ? CapriMischiefEvent.None : choices[Math.Max(0,roll)%choices.Length];
    }
    private static long Add(long now,int ms) => now>long.MaxValue-ms ? long.MaxValue : now+ms;
    internal void SetEnabled(bool enabled,long now)
    {
        if(Enabled==enabled) return;
        Enabled=enabled;
        Active=LastChoice=CapriMischiefEvent.None;
        DueAt=ActiveUntil=CooldownUntil=-1;
        Selections=0; mode=CapriMischiefMode.None; lastTick=Math.Max(0,now);
        Reason=enabled?"waiting":"off";
    }
    internal void Cancel(long now,string reason="cancel")
    {
        if(!Enabled) return;
        now=Math.Max(lastTick,now);
        lastTick=now;
        Active=CapriMischiefEvent.None; ActiveUntil=DueAt=-1;
        CooldownUntil=Math.Max(CooldownUntil,Add(now,CooldownMs));
        Reason=reason;
    }
    internal void Tick(long now,CapriMischiefMode current,bool eligible,int waitRoll,int eventRoll)
    {
        if(!Enabled || now<0 || now<lastTick) return;
        lastTick=now;
        if(current!=mode)
        {
            if(Active!=CapriMischiefEvent.None) Cancel(now,"mode-change");
            DueAt=-1; mode=current;
        }
        if(!eligible || Choose(current,0)==CapriMischiefEvent.None)
        {
            if(Active!=CapriMischiefEvent.None) Cancel(now,"blocked");
            DueAt=-1; Reason="blocked"; return;
        }
        if(Active!=CapriMischiefEvent.None)
        {
            if(now<ActiveUntil) return;
            Cancel(now,"complete");
        }
        if(now<CooldownUntil) { Reason="cooldown"; return; }
        if(DueAt<0)
        {
            DueAt=Add(now,WaitMinMs+Math.Clamp(waitRoll,0,WaitMaxMs-WaitMinMs));
            Reason="waiting"; return;
        }
        if(now<DueAt) return;
        Active=LastChoice=Choose(current,eventRoll);
        ActiveUntil=Add(now,LeaseMs); DueAt=-1;
        if(Selections<int.MaxValue) Selections++;
        Reason="shadow-selected";
    }
    internal string Snapshot() => $"Mischief shadow: {(Enabled?"ON":"OFF")} · {Reason}\r\n"+
        $"Mode={mode} · Kandidat={Active} · Terakhir={LastChoice}\r\n"+
        $"Jumlah pilihan={Selections} · tanpa efek / aksi desktop";
}
