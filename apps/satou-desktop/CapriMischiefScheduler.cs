using System;
using System.Globalization;
using System.IO;
using System.Text;

namespace Satou.Desktop;

internal enum CapriMischiefMode { None, Body, Face }
internal enum CapriMischiefEvent { None, CursorTeleport, CursorChase, Peek, FakeCursor, Hop, Pose, Clone, Glitch, Explore }

internal readonly record struct CapriMischiefTuning(int MinSeconds,int MaxSeconds,int CooldownSeconds,int IdleSeconds,int Mask)
{
    internal static CapriMischiefTuning Default => new(15,30,30,5,63);
    internal bool Valid => MinSeconds is >=5 and <=120 && MaxSeconds>=MinSeconds && MaxSeconds<=120 &&
        CooldownSeconds is >=5 and <=120 && IdleSeconds is >=5 and <=30 && Mask is >=0 and <=511;
    internal bool Allows(CapriMischiefEvent kind) => (int)kind is >=1 and <=9 && (Mask & (1<<((int)kind-1)))!=0;
    internal string Format()=>FormattableString.Invariant($"{MinSeconds},{MaxSeconds},{CooldownSeconds},{IdleSeconds},{Mask}");
    internal static bool TryParse(string text,out CapriMischiefTuning value)
    {
        value=Default;
        if(text.Length is <1 or >48) return false;
        var parts=text.Split(',');
        if(parts.Length!=5) return false;
        var numbers=new int[5];
        for(int i=0;i<5;i++)
            if(!int.TryParse(parts[i],NumberStyles.None,CultureInfo.InvariantCulture,out numbers[i])) return false;
        var parsed=new CapriMischiefTuning(numbers[0],numbers[1],numbers[2],numbers[3],numbers[4]);
        if(!parsed.Valid) return false;
        value=parsed; return true;
    }
    internal static string PathFor(string root)=>Path.Combine(root,"workspace","avatar","capri-mischief-v1.txt");
    internal static CapriMischiefTuning Load(string? root)
    {
        if(string.IsNullOrWhiteSpace(root)) return Default;
        try
        {
            string path=PathFor(root);
            if(!CapriHeadPatPreferences.SafePath(path)) return Default;
            using var stream=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.Read);
            if(stream.Length is <1 or >48) return Default;
            var bytes=new byte[(int)stream.Length];
            stream.ReadExactly(bytes);
            return TryParse(Encoding.ASCII.GetString(bytes),out var parsed)?parsed:Default;
        }
        catch(Exception ex) when(ex is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException)
        { return Default; }
    }
    internal static bool Save(string? root,CapriMischiefTuning value) =>
        !string.IsNullOrWhiteSpace(root) && value.Valid && CapriHeadPatPreferences.SaveText(PathFor(root),value.Format());
}

// AIE-06A shadow scheduler: selections are diagnostics only. No dispatcher,
// animation, input injection, model calls, or permission changes.
internal sealed class CapriMischiefScheduler
{
    internal const int WaitMinMs=15000, WaitMaxMs=30000, LeaseMs=3000,
        CooldownMs=30000, IdleMs=5000;
    private static readonly CapriMischiefEvent[] BodyEvents={
        CapriMischiefEvent.CursorTeleport,CapriMischiefEvent.CursorChase,
        CapriMischiefEvent.Hop,CapriMischiefEvent.Pose,CapriMischiefEvent.Peek,
        CapriMischiefEvent.FakeCursor,CapriMischiefEvent.Clone,CapriMischiefEvent.Glitch,CapriMischiefEvent.Explore
    };
    private static readonly CapriMischiefEvent[] FaceEvents={
        CapriMischiefEvent.CursorTeleport,CapriMischiefEvent.Peek,CapriMischiefEvent.FakeCursor,
        CapriMischiefEvent.Clone,CapriMischiefEvent.Glitch,CapriMischiefEvent.Explore
    };
    internal bool Enabled {get;private set;}
    internal CapriMischiefTuning Tuning {get;private set;}=CapriMischiefTuning.Default;
    internal CapriMischiefEvent Active {get;private set;}
    internal CapriMischiefEvent LastChoice {get;private set;}
    internal CapriMood? LastSelectionMood {get;private set;}
    internal int Selections {get;private set;}
    internal string Reason {get;private set;}="off";
    internal long DueAt {get;private set;}=-1;
    internal long ActiveUntil {get;private set;}=-1;
    internal long CooldownUntil {get;private set;}=-1;
    private long lastTick=-1;
    private CapriMischiefMode mode;
    internal static bool InputQuiet(bool available,uint now,uint last,int idleMs=IdleMs)
    {
        uint elapsed=unchecked(now-last);
        // Reject implausible future/stale timestamps instead of treating them
        // as quiet. The ordinary 32-bit tick wrap remains supported.
        return available && idleMs is >=5000 and <=30000 && elapsed>=idleMs && elapsed<=int.MaxValue;
    }
    private static CapriMischiefEvent[] Choices(CapriMischiefMode mode) =>
        mode switch { CapriMischiefMode.Body=>BodyEvents,
            CapriMischiefMode.Face=>FaceEvents,_=>Array.Empty<CapriMischiefEvent>() };
    internal static CapriMischiefEvent Choose(CapriMischiefMode mode,int roll) =>
        Choose(mode,roll,CapriMischiefTuning.Default);
    internal static CapriMischiefEvent Choose(CapriMischiefMode mode,int roll,CapriMischiefTuning tuning)
    {
        if(!tuning.Valid) return CapriMischiefEvent.None;
        var choices=Choices(mode);
        int count=0;
        foreach(var kind in choices) if(tuning.Allows(kind)) count++;
        if(count==0) return CapriMischiefEvent.None;
        int index=Math.Max(0,roll)%count;
        foreach(var kind in choices)
            if(tuning.Allows(kind) && index--==0) return kind;
        return CapriMischiefEvent.None;
    }
    internal static bool Supports(CapriMischiefMode mode,CapriMischiefEvent kind) =>
        Array.IndexOf(Choices(mode),kind)>=0;
    // Weight only already enabled, representation-compatible events.
    internal static int MoodTotal(CapriMischiefMode mode,CapriMischiefTuning tuning,CapriMood? mood,CapriMischiefProfiles? profiles=null)
    {
        if(!tuning.Valid) return 0;
        int total=0;
        foreach(var kind in Choices(mode))
            if(tuning.Allows(kind)) total+=CapriMischiefProfiles.SelectionWeight(profiles,mode,kind,mood);
        return total;
    }
    internal static CapriMischiefEvent ChooseMood(CapriMischiefMode mode,int roll,CapriMischiefTuning tuning,CapriMood? mood,CapriMischiefProfiles? profiles=null)
    {
        if(profiles==null && (!mood.HasValue || !Enum.IsDefined(mood.Value))) return Choose(mode,roll,tuning);
        int total=MoodTotal(mode,tuning,mood,profiles);
        if(total<=0) return CapriMischiefEvent.None;
        int index=Math.Max(0,roll)%total;
        foreach(var kind in Choices(mode))
        {
            if(!tuning.Allows(kind)) continue;
            int weight=CapriMischiefProfiles.SelectionWeight(profiles,mode,kind,mood);
            if(index<weight) return kind;
            index-=weight;
        }
        return CapriMischiefEvent.None;
    }
    internal static string MoodProfile(CapriMischiefMode mode,CapriMischiefTuning tuning,CapriMood? mood,CapriMischiefProfiles? profiles=null)
    {
        int total=MoodTotal(mode,tuning,mood,profiles);
        if(total==0) return "Tidak ada kandidat aktif untuk mode ini.";
        var result=new StringBuilder();
        result.AppendLine($"Mode={mode} · Profil={mood?.ToString() ?? "Uniform"}");
        result.AppendLine("Bobot relatif kandidat tersimpan (sebelum guard runtime):");
        foreach(var kind in Choices(mode))
        {
            if(!tuning.Allows(kind)) continue;
            int weight=CapriMischiefProfiles.SelectionWeight(profiles,mode,kind,mood);
            result.AppendLine(FormattableString.Invariant($"{kind}: {weight}/{total} ({100.0*weight/total:0.0}%)"));
        }
        int min=tuning.MinSeconds*1000,span=(tuning.MaxSeconds-tuning.MinSeconds)*1000;
        double low=(min+CapriMischiefMoodPolicy.WaitOffset(mood,0,span))/1000.0;
        double high=(min+CapriMischiefMoodPolicy.WaitOffset(mood,span,span))/1000.0;
        result.AppendLine(FormattableString.Invariant($"Jeda profil: {low:0.##}–{high:0.##} detik (di luar idle/cooldown)."));
        result.Append("Izin dan guard tetap berlaku.");
        return result.ToString();
    }
    // Preview is intentionally isolated from live scheduler and native effects.
    internal static string Preview(CapriMischiefTuning tuning,CapriMischiefMode mode,CapriMischiefEvent kind)
    {
        if(!tuning.Valid) return "INVALID";
        if(!Supports(mode,kind)) return "UNSUPPORTED";
        if(!tuning.Allows(kind)) return "DISABLED";
        var isolated=new CapriMischiefScheduler();
        isolated.Configure(tuning with {Mask=1<<((int)kind-1)},0);
        isolated.SetEnabled(true,0);
        isolated.Tick(0,mode,true,0,0);
        isolated.Tick(tuning.MinSeconds*1000L,mode,true,0,0);
        return isolated.Active==kind ? "PREVIEW_OK" : "INVALID";
    }
    internal bool Configure(CapriMischiefTuning tuning,long now)
    {
        if(!tuning.Valid || now<0 || now<lastTick) return false;
        if(tuning==Tuning) return true;
        Tuning=tuning;
        if(Enabled) Cancel(now,"settings-changed");
        return true;
    }
    internal string SaveConfiguration(string? root,CapriMischiefTuning tuning,long now)
    {
        if(!tuning.Valid || now<0 || now<lastTick) return "INVALID";
        if(!CapriMischiefTuning.Save(root,tuning)) return "SAVE_FAILED";
        return Configure(tuning,now) ? "SAVED" : "INVALID";
    }
    private static long Add(long now,int ms) => now>long.MaxValue-ms ? long.MaxValue : now+ms;
    internal void SetEnabled(bool enabled,long now)
    {
        if(Enabled==enabled) return;
        Enabled=enabled;
        Active=LastChoice=CapriMischiefEvent.None;
        LastSelectionMood=null;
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
        CooldownUntil=Math.Max(CooldownUntil,Add(now,Tuning.CooldownSeconds*1000));
        Reason=reason;
    }
    internal void Tick(long now,CapriMischiefMode current,bool eligible,int waitRoll,int eventRoll,CapriMood? mood=null,CapriMischiefProfiles? profiles=null)
    {
        if(!Enabled || now<0 || now<lastTick) return;
        lastTick=now;
        if(current!=mode)
        {
            if(Active!=CapriMischiefEvent.None) Cancel(now,"mode-change");
            DueAt=-1; mode=current;
        }
        if(!eligible || MoodTotal(current,Tuning,mood,profiles)==0)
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
            DueAt=Add(now,Tuning.MinSeconds*1000+CapriMischiefMoodPolicy.WaitOffset(mood,waitRoll,(Tuning.MaxSeconds-Tuning.MinSeconds)*1000));
            Reason="waiting"; return;
        }
        if(now<DueAt) return;
        Active=LastChoice=ChooseMood(current,eventRoll,Tuning,mood,profiles);
        LastSelectionMood=mood.HasValue && Enum.IsDefined(mood.Value)?mood:null;
        ActiveUntil=Add(now,LeaseMs); DueAt=-1;
        if(Selections<int.MaxValue) Selections++;
        Reason="shadow-selected";
    }
    internal string LifecycleIssue()
    {
        if(!Tuning.Valid) return "invalid-tuning";
        if(!Enabled && (Active!=CapriMischiefEvent.None || DueAt!=-1 || ActiveUntil!=-1 || CooldownUntil!=-1)) return "disabled-scheduler-state";
        if((Active==CapriMischiefEvent.None)!=(ActiveUntil<0)) return "lease-state";
        if(Active!=CapriMischiefEvent.None && (!Supports(mode,Active) || !Tuning.Allows(Active) || DueAt>=0)) return "invalid-active-candidate";
        if(Selections<0) return "selection-count";
        return "";
    }
    internal string Snapshot() => $"Mischief shadow: {(Enabled?"ON":"OFF")} · {Reason}\r\n"+
        $"Mode={mode} · Kandidat={Active} · Terakhir={LastChoice}\r\n"+
        $"Jumlah pilihan={Selections} · tanpa efek / aksi desktop\r\n"+
        $"Jeda={Tuning.MinSeconds}–{Tuning.MaxSeconds}s · Cooldown={Tuning.CooldownSeconds}s · Idle={Tuning.IdleSeconds}s";
}


// Pure policy for the initial native cue batch; actual avatar relocation is
// deliberately not part of this surface.
internal static class CapriMischiefCursorPolicy
{
    internal const int DurationMs = 1800;
    internal static bool Supports(CapriMischiefMode mode, CapriMischiefEvent kind) =>
        (kind == CapriMischiefEvent.CursorTeleport || kind == CapriMischiefEvent.CursorChase) &&
        CapriMischiefScheduler.Supports(mode, kind);
    // Explicit preview is an isolated visual demo, not an automatic scene.
    internal static string PreviewBlock(bool session, bool settingsOpen, bool voiceBusy,
        bool gestureActive, bool desktopTaskActive, bool dragging) =>
        !session ? "CAPRI_INACTIVE" : !settingsOpen ? "SETTINGS_CLOSED" :
        voiceBusy ? "VOICE_BUSY" : gestureActive ? "GESTURE_ACTIVE" :
        desktopTaskActive ? "DESKTOP_TASK_ACTIVE" : dragging ? "DRAGGING" : "";
    internal static bool WithinLease(long elapsed) => elapsed >= 0 && elapsed < DurationMs;
    internal static int ClampOrigin(int coordinate, int start, int end, int size) =>
        Math.Clamp(coordinate, start, Math.Max(start, end-size));
    internal static bool MayContinue(bool eligible, bool preview, bool settingsOpen,
        bool enabled, bool leaseMatches, bool quiet) =>
        eligible && (preview ? settingsOpen : !settingsOpen && enabled && leaseMatches && quiet);
}


// Actual avatar landing, distinct from the detached visual cue.
internal static class CapriMischiefLandingPolicy
{
    internal const int PreviewDelayMs=1500;
    internal const int PointerGap=32;
    internal static bool TryLanding(System.Drawing.Rectangle work,System.Drawing.Size size,
        System.Drawing.Point pointer,System.Drawing.Rectangle dock,System.Drawing.Rectangle settings,
        out System.Drawing.Point result,System.Drawing.Rectangle anchor=default)
    {
        result=System.Drawing.Point.Empty;
        if(size.Width<=0 || size.Height<=0 || size.Width>work.Width || size.Height>work.Height ||
            !work.Contains(pointer) || settings.Contains(pointer)) return false;
        var avoid=new System.Drawing.Rectangle(pointer.X-PointerGap,pointer.Y-PointerGap,PointerGap*2+1,PointerGap*2+1);
        var candidates=new[]{
            new System.Drawing.Point(pointer.X+PointerGap+1,pointer.Y-size.Height/2),
            new System.Drawing.Point(pointer.X-PointerGap-size.Width,pointer.Y-size.Height/2),
            new System.Drawing.Point(pointer.X-size.Width/2,pointer.Y-PointerGap-size.Height),
            new System.Drawing.Point(pointer.X-size.Width/2,pointer.Y+PointerGap+1)};
        foreach(var p in candidates)
        {
            var at=new System.Drawing.Point(Math.Clamp(p.X,work.Left,work.Right-size.Width),
                Math.Clamp(p.Y,work.Top,work.Bottom-size.Height));
            var rect=new System.Drawing.Rectangle(at,size);
            if(work.Contains(rect) && !rect.IntersectsWith(avoid) &&
                !rect.IntersectsWith(dock) && !rect.IntersectsWith(settings) && !rect.IntersectsWith(anchor))
            {result=at;return true;}
        }
        return false;
    }
}


// Cursor motion is restricted to Capri's own surfaces. The real pointer is read-only.
internal static class CapriMischiefMotionPolicy
{
    internal const int FaceMs=600, ChaseMs=1800, TickMs=33;
    internal const int ProjectionMs=1500, ProjectionFadeMs=300;
    internal static (byte Home,byte Echo) ProjectionAlpha(long elapsed)
    {
        double t=Math.Clamp(Math.Min(elapsed,ProjectionMs-(double)elapsed)/ProjectionFadeMs,0,1);
        byte echo=(byte)Math.Round(255*t);
        return ((byte)(255-echo),echo);
    }
    internal static bool ProjectionAllowed(System.Drawing.Rectangle home,System.Drawing.Rectangle echo) =>
        home.Width>0 && home.Height>0 && echo.Size==home.Size && !home.IntersectsWith(echo);
    internal static byte FaceAlpha(long elapsed)
    {
        double t=Math.Clamp(elapsed/(double)FaceMs,0,1);
        return (byte)Math.Round(255*Math.Abs(2*t-1));
    }
    internal static bool Safe(System.Drawing.Rectangle work,System.Drawing.Rectangle avatar,
        System.Drawing.Point pointer,System.Drawing.Rectangle dock,System.Drawing.Rectangle settings)
    {
        int gap=CapriMischiefLandingPolicy.PointerGap;
        return avatar.Width>0 && avatar.Height>0 && work.Contains(avatar) &&
            !avatar.IntersectsWith(new System.Drawing.Rectangle(pointer.X-gap,pointer.Y-gap,2*gap+1,2*gap+1)) &&
            !avatar.IntersectsWith(dock) && !avatar.IntersectsWith(settings);
    }
    internal static System.Drawing.Point Step(System.Drawing.Point from,System.Drawing.Point to,int maxStep)
    {
        if(maxStep<=0) return from;
        double dx=(double)to.X-from.X,dy=(double)to.Y-from.Y;
        double distance=Math.Sqrt(dx*dx+dy*dy);
        if(distance<=maxStep) return to;
        return new System.Drawing.Point(from.X+(int)Math.Round(dx*maxStep/distance),
            from.Y+(int)Math.Round(dy*maxStep/distance));
    }
    internal static bool AutoAllowed(bool enabled,bool settingsOpen,bool quiet,bool leaseMatches) =>
        enabled && !settingsOpen && quiet && leaseMatches;
}


// AIE-06C: detached edge projection and local hide, never moves Face home.
internal enum CapriPeekKind { Screen, Window, Hide }
internal enum CapriPeekEdge { Left, Right, Top, Bottom }
internal static class CapriMischiefPeekPolicy
{
    internal const int DurationMs=2400, RevealMs=400;
    internal static bool Supports(CapriMischiefMode mode) =>
        mode is CapriMischiefMode.Body or CapriMischiefMode.Face;
    internal static double Reveal(long elapsed) =>
        Math.Clamp(Math.Min(elapsed,DurationMs-(double)elapsed)/RevealMs,0,1);
    internal static byte HomeAlpha(long elapsed) =>
        (byte)Math.Round(255*(1-Reveal(elapsed)));
    internal static System.Drawing.Rectangle Clip(System.Drawing.Size size,CapriPeekEdge edge,long elapsed)
    {
        double fraction=.65*Reveal(elapsed);
        int w=(int)Math.Round(size.Width*fraction),h=(int)Math.Round(size.Height*fraction);
        return edge switch {
            CapriPeekEdge.Left=>new(0,0,w,size.Height),
            CapriPeekEdge.Right=>new(size.Width-w,0,w,size.Height),
            CapriPeekEdge.Top=>new(0,0,size.Width,h),
            _=>new(0,size.Height-h,size.Width,h)
        };
    }
    internal static bool TryTarget(System.Drawing.Rectangle work,System.Drawing.Rectangle edgeArea,
        System.Drawing.Size size,System.Drawing.Rectangle home,System.Drawing.Rectangle dock,
        System.Drawing.Rectangle settings,System.Drawing.Point pointer,int roll,
        out System.Drawing.Rectangle target,out CapriPeekEdge edge)
    {
        target=System.Drawing.Rectangle.Empty; edge=CapriPeekEdge.Left;
        var area=System.Drawing.Rectangle.Intersect(work,edgeArea);
        if(size.Width<=0 || size.Height<=0 || area.Width<size.Width || area.Height<size.Height) return false;
        var options=new System.Drawing.Rectangle[]{
            new(area.Left,area.Top+(area.Height-size.Height)/2,size.Width,size.Height),
            new(area.Right-size.Width,area.Top+(area.Height-size.Height)/2,size.Width,size.Height),
            new(area.Left+(area.Width-size.Width)/2,area.Top,size.Width,size.Height),
            new(area.Left+(area.Width-size.Width)/2,area.Bottom-size.Height,size.Width,size.Height)};
        for(int i=0;i<4;i++)
        {
            int index=(Math.Max(0,roll)%4+i)%4;
            var candidate=options[index];
            if(!candidate.IntersectsWith(home) && CapriMischiefMotionPolicy.Safe(work,candidate,pointer,dock,settings))
            {target=candidate;edge=(CapriPeekEdge)index;return true;}
        }
        return false;
    }
}


// AIE-06D: independent, bounded visual illusions. Never writes pointer or anchor.
internal static class CapriMischiefIllusionPolicy
{
    internal const int DurationMs=2200, FadeMs=350, MaxClones=2;
    internal static bool IsIllusion(CapriMischiefEvent kind) =>
        kind is CapriMischiefEvent.FakeCursor or CapriMischiefEvent.Clone or CapriMischiefEvent.Glitch;
    internal static bool Supports(CapriMischiefMode mode,CapriMischiefEvent kind) =>
        (mode is CapriMischiefMode.Body or CapriMischiefMode.Face) && IsIllusion(kind);
    internal static byte Alpha(long elapsed) =>
        (byte)Math.Round(255*Math.Clamp(Math.Min(elapsed,DurationMs-(double)elapsed)/FadeMs,0,1));
    internal static System.Drawing.Point FakeOffset(long elapsed)
    {
        double t=Math.Clamp(elapsed/(double)DurationMs,0,1);
        return new(8+(int)Math.Round(64*t),20+(int)Math.Round(12*Math.Sin(t*2*Math.PI)));
    }
    internal static System.Drawing.Rectangle[] CloneTargets(System.Drawing.Rectangle work,
        System.Drawing.Rectangle home,System.Drawing.Rectangle dock,System.Drawing.Rectangle settings,
        System.Drawing.Point pointer,int roll,int limit=MaxClones)
    {
        var result=new System.Collections.Generic.List<System.Drawing.Rectangle>();
        for(int i=0;i<4 && result.Count<Math.Clamp(limit,1,MaxClones);i++)
        {
            if(!CapriMischiefPeekPolicy.TryTarget(work,work,home.Size,home,dock,settings,pointer,
                (Math.Max(0,roll)%4+i)%4,out var target,out _)) continue;
            if(result.Exists(r=>r.IntersectsWith(target))) continue;
            result.Add(target);
        }
        return result.ToArray();
    }
    internal static bool SafeTarget(CapriMischiefEvent kind,System.Drawing.Rectangle work,
        System.Drawing.Rectangle home,System.Drawing.Rectangle target,System.Drawing.Point pointer,
        System.Drawing.Rectangle dock,System.Drawing.Rectangle settings) =>
        IsIllusion(kind) && (kind==CapriMischiefEvent.Glitch ? target==home : !target.IntersectsWith(home)) &&
        CapriMischiefMotionPolicy.Safe(work,target,pointer,dock,settings);
    internal static int BandOffset(int band,long elapsed) =>
        (int)Math.Round(5*Math.Sin(Math.Clamp(elapsed,0,DurationMs)/280.0+band*1.7));
}


// AIE-06E: bounded local movement; Face exploration is projection only.
internal static class CapriMischiefExplorePolicy
{
    internal const int HopMs=900, MoveMs=1800, PoseMs=1800, EchoMs=2400;
    internal const int HopHeight=42, MoveDistance=96;
    internal static bool Supports(CapriMischiefMode mode,CapriMischiefEvent kind) =>
        mode==CapriMischiefMode.Body && kind is (CapriMischiefEvent.Hop or CapriMischiefEvent.Pose or CapriMischiefEvent.Explore) ||
        mode==CapriMischiefMode.Face && kind==CapriMischiefEvent.Explore;
    internal static bool NeedsMovement(CapriMischiefMode mode,CapriMischiefEvent kind) =>
        mode==CapriMischiefMode.Body && kind is (CapriMischiefEvent.Hop or CapriMischiefEvent.Explore);
    internal static System.Drawing.Point Hop(System.Drawing.Point origin,long elapsed,int height=HopHeight)
    {
        double t=Math.Clamp(elapsed/(double)HopMs,0,1);
        return new(origin.X,origin.Y-(int)Math.Round(Math.Clamp(height,1,HopHeight)*4*t*(1-t)));
    }
    internal static System.Drawing.Point Travel(System.Drawing.Point origin,System.Drawing.Point target,long elapsed)
    {
        double t=Math.Clamp(elapsed/(double)MoveMs,0,1);
        t=t*t*(3-2*t);
        return new(origin.X+(int)Math.Round((target.X-origin.X)*t),origin.Y+(int)Math.Round((target.Y-origin.Y)*t));
    }
    internal static bool PathSafe(System.Drawing.Rectangle work,System.Drawing.Rectangle from,System.Drawing.Rectangle to,
        System.Drawing.Point pointer,System.Drawing.Rectangle dock,System.Drawing.Rectangle settings) =>
        from.Size==to.Size && CapriMischiefMotionPolicy.Safe(work,System.Drawing.Rectangle.Union(from,to),pointer,dock,settings);
    internal static bool TryTravel(System.Drawing.Rectangle work,System.Drawing.Rectangle home,
        System.Drawing.Point pointer,System.Drawing.Rectangle dock,System.Drawing.Rectangle settings,int roll,out System.Drawing.Point target,int distance=MoveDistance)
    {
        target=home.Location;
        int d=Math.Clamp(distance,1,MoveDistance);
        var offsets=new System.Drawing.Point[]{new(d,0),new(-d,0),new(0,-d),new(0,d)};
        for(int i=0;i<4;i++)
        {
            var delta=offsets[(Math.Max(0,roll)%4+i)%4];
            var end=new System.Drawing.Rectangle(home.X+delta.X,home.Y+delta.Y,home.Width,home.Height);
            if(PathSafe(work,home,end,pointer,dock,settings)) {target=end.Location;return true;}
        }
        return false;
    }
    internal static byte EchoAlpha(long elapsed,int index,int count)
    {
        if(count<1 || index<0 || index>=count || elapsed<0 || elapsed>=EchoMs) return 0;
        int slot=EchoMs/count;
        long local=elapsed-index*slot;
        return (byte)Math.Round(210*Math.Clamp(Math.Min(local,slot-(double)local)/250,0,1));
    }
}


// AIE-06F local simulated mood biases selection only. All supported enabled
// effects retain nonzero weight; no mood creates permissions or alters leases.
internal static class CapriMischiefMoodPolicy
{
    internal static CapriMood? Resolve(bool sessionActive,bool sessionBias,bool ambientInfluence,CapriMood mood) =>
        sessionActive && sessionBias && ambientInfluence && Enum.IsDefined(mood) ? mood : null;
    internal static int Weight(CapriMood? mood,CapriMischiefEvent kind)
    {
        if((int)kind<1 || (int)kind>9) return 0;
        return mood switch
        {
            CapriMood.Happy => kind is CapriMischiefEvent.Hop or CapriMischiefEvent.Pose ? 5 :
                kind is CapriMischiefEvent.CursorTeleport or CapriMischiefEvent.Clone ? 3 : 2,
            CapriMood.Playful => kind is CapriMischiefEvent.FakeCursor or CapriMischiefEvent.Clone or CapriMischiefEvent.Glitch ? 5 :
                kind is CapriMischiefEvent.Peek or CapriMischiefEvent.CursorChase ? 4 : 2,
            CapriMood.Curious => kind is CapriMischiefEvent.Explore or CapriMischiefEvent.Peek ? 5 :
                kind is CapriMischiefEvent.CursorTeleport or CapriMischiefEvent.CursorChase ? 4 : 2,
            CapriMood.Focused => kind is CapriMischiefEvent.Pose or CapriMischiefEvent.Peek ? 4 : 1,
            CapriMood.Sleepy => kind==CapriMischiefEvent.Peek ? 5 : kind==CapriMischiefEvent.Pose ? 3 : 1,
            _ => 1
        };
    }
    internal static int WaitOffset(CapriMood? mood,int roll,int span)
    {
        int max=Math.Max(0,span);
        int value=Math.Clamp(roll,0,max);
        return mood switch
        {
            CapriMood.Playful => (int)(value*0.5),
            CapriMood.Happy or CapriMood.Curious => (int)(value*0.75),
            CapriMood.Focused => max/2+value/2,
            CapriMood.Sleepy => max-max/4+value/4,
            _ => value
        };
    }
}


// Independent profiles, versioned separately from the legacy event mask.
internal readonly record struct CapriMischiefEffectProfile(int Weight,int Duration,int Strength,int ChaseSpeed,int Count,int Accent,int Mood)
{
    internal static CapriMischiefEffectProfile Default=>new(100,100,100,100,2,0,100);
    internal bool Valid=>Weight is >=0 and <=200 && Duration is >=50 and <=120 &&
        Strength is >=25 and <=100 && ChaseSpeed is >=50 and <=150 && Count is >=1 and <=2 &&
        Accent is >=0 and <=2 && Mood is >=0 and <=100;
    internal string Format()=>FormattableString.Invariant($"{Weight},{Duration},{Strength},{ChaseSpeed},{Count},{Accent},{Mood}");
    internal static bool TryParse(string value,out CapriMischiefEffectProfile profile)
    {
        profile=Default;
        if(value.Length>64) return false;
        var parts=value.Split(',');
        if(parts.Length!=7) return false;
        var n=new int[7];
        for(int i=0;i<n.Length;i++)
            if(!int.TryParse(parts[i],NumberStyles.None,CultureInfo.InvariantCulture,out n[i])) return false;
        var candidate=new CapriMischiefEffectProfile(n[0],n[1],n[2],n[3],n[4],n[5],n[6]);
        if(!candidate.Valid) return false;
        profile=candidate; return true;
    }
    internal long Elapsed(long actual)=> (long)(Math.Clamp(actual,0,100000)*100.0/Duration);
    internal int Scale(int value)=>Math.Max(1,(int)Math.Round(value*Strength/100.0));
    internal byte Alpha(byte value)=>(byte)Math.Round(value*Strength/100.0);
    internal int Step=>Math.Clamp((12*ChaseSpeed+50)/100,6,18);
    internal int DurationMs(int baseline)=>(baseline*Duration+99)/100;
}
internal sealed class CapriMischiefProfiles
{
    private const int Slots=18;
    private readonly CapriMischiefEffectProfile[] values;
    private CapriMischiefProfiles(CapriMischiefEffectProfile[] values) { this.values=values; }
    internal static CapriMischiefProfiles Default
    {
        get { var values=new CapriMischiefEffectProfile[Slots]; Array.Fill(values,CapriMischiefEffectProfile.Default); return new(values); }
    }
    private static int Index(CapriMischiefMode mode,CapriMischiefEvent kind)=>
        CapriMischiefScheduler.Supports(mode,kind) ? (mode==CapriMischiefMode.Body?0:9)+(int)kind-1 : -1;
    internal CapriMischiefEffectProfile Get(CapriMischiefMode mode,CapriMischiefEvent kind)
    {
        int i=Index(mode,kind); return i<0?CapriMischiefEffectProfile.Default:values[i];
    }
    internal CapriMischiefProfiles With(CapriMischiefMode mode,CapriMischiefEvent kind,CapriMischiefEffectProfile profile)
    {
        int i=Index(mode,kind);
        if(i<0 || !profile.Valid) return this;
        var copy=(CapriMischiefEffectProfile[])values.Clone(); copy[i]=profile; return new(copy);
    }
    internal string Format()=>string.Join(";",Array.ConvertAll(values,v=>v.Format()));
    internal static bool TryParse(string text,out CapriMischiefProfiles profiles)
    {
        profiles=Default;
        if(text.Length is <1 or >2048) return false;
        var parts=text.Split(';');
        if(parts.Length!=Slots) return false;
        var parsed=new CapriMischiefEffectProfile[Slots];
        for(int i=0;i<Slots;i++)
            if(!CapriMischiefEffectProfile.TryParse(parts[i],out parsed[i])) return false;
        profiles=new(parsed); return true;
    }
    internal static string PathFor(string root)=>Path.Combine(root,"workspace","avatar","capri-mischief-profiles-v1.txt");
    internal static CapriMischiefProfiles Load(string? root)
    {
        if(string.IsNullOrWhiteSpace(root)) return Default;
        try
        {
            string path=PathFor(root);
            if(!CapriHeadPatPreferences.SafePath(path)) return Default;
            using var stream=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.Read);
            if(stream.Length is <1 or >2048) return Default;
            var bytes=new byte[(int)stream.Length]; stream.ReadExactly(bytes);
            return TryParse(Encoding.ASCII.GetString(bytes),out var parsed)?parsed:Default;
        }
        catch(Exception ex) when(ex is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException)
        { return Default; }
    }
    internal bool Save(string? root)=>!string.IsNullOrWhiteSpace(root) && CapriHeadPatPreferences.SaveText(PathFor(root),Format());
    internal static int SelectionWeight(CapriMischiefProfiles? profiles,CapriMischiefMode mode,CapriMischiefEvent kind,CapriMood? mood)
    {
        if(!CapriMischiefScheduler.Supports(mode,kind)) return 0;
        int basis=CapriMischiefMoodPolicy.Weight(mood,kind);
        if(profiles==null) return basis;
        var profile=profiles.Get(mode,kind);
        return (profile.Weight*(100+(basis-1)*profile.Mood)+50)/100;
    }
}


// AIE-06H: resource ownership and monotonic watchdog policy, independent of HWNDs.
internal static class CapriMischiefLifecyclePolicy
{
    internal const int WatchIntervalMs=100, PendingLimitMs=2500, ManualMotionLimitMs=3500;
    internal static int Owners(bool cue,bool pending,bool motion,bool route)=>
        (cue?1:0)+(pending?1:0)+(motion?1:0)+(route?1:0);
    internal static string ResourceIssue(bool cue,bool pending,bool motion,bool route,int surfaces,bool watchdog)
    {
        int owners=Owners(cue,pending,motion,route);
        if(owners>1) return "multiple-owners";
        if(surfaces<0 || surfaces>CapriMischiefIllusionPolicy.MaxClones) return "surface-limit";
        if(surfaces>0 && !motion) return "orphan-surface";
        if(owners==0 && watchdog) return "orphan-watchdog";
        if(owners>0 && !watchdog) return "missing-watchdog";
        return "";
    }
    internal static string WatchBlock(long now,long started,bool session,bool manual,bool settingsOpen,
        bool modeMatches,bool activitySafe,bool leaseMatches,bool pending)
    {
        if(!session) return "SESSION_INACTIVE";
        if(!modeMatches) return "MODE_CHANGED_OR_HIDDEN";
        if(!activitySafe) return "ACTIVITY_CHANGED";
        if(manual!=settingsOpen) return "SETTINGS_CONTEXT_CHANGED";
        if(!manual && !leaseMatches) return "LEASE_EXPIRED";
        if(started<0 || now<started) return "INVALID_CLOCK";
        if(now-started>=(pending?PendingLimitMs:ManualMotionLimitMs)) return "WATCHDOG_TIMEOUT";
        return "";
    }
}
