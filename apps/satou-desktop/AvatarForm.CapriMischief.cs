using System;
using System.Drawing;
using System.Runtime.InteropServices;
using System.Windows.Forms;

namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    private readonly CapriMischiefScheduler mischief=new();
    private readonly Random mischiefRandom=new();
    private bool mischiefMoodBias=true;
    private CapriMischiefProfiles? mischiefProfiles;
    private CapriMischiefProfiles MischiefProfiles=>mischiefProfiles ??= CapriMischiefProfiles.Load(FindProjectRoot());
    private CapriMischiefEffectProfile activeMischiefProfile=CapriMischiefEffectProfile.Default;
    private long MischiefElapsed(long now)=>activeMischiefProfile.Elapsed(now-actualMotionStarted);
    private Color MischiefAccent()=>activeMischiefProfile.Accent switch
    { 1=>Color.MediumSpringGreen,2=>Color.DeepSkyBlue,_=>Color.FromArgb(255,55,157) };
    private CapriMood? EffectiveMischiefMood() =>
        CapriMischiefMoodPolicy.Resolve(MoodSessionActive,mischiefMoodBias,moodEngine.AmbientInfluence,moodEngine.Dominant);
    private string MischiefMoodStatus() =>
        $"Mood engine={(moodEngine.Enabled?"ON":"OFF")} · Ambient={(moodEngine.AmbientInfluence?"ON":"OFF")}\r\n"+
        $"Mischief mood bias={(mischiefMoodBias?"ON":"OFF")} · Profil efektif={EffectiveMischiefMood()?.ToString() ?? "Base weights (no mood)"}\r\n"+
        $"Profil pilihan terakhir={mischief.LastSelectionMood?.ToString() ?? "Base / none"} · Kandidat={mischief.LastChoice}";
    private long nextMischiefSample=-1;
    private CapriMischiefCursorCue? mischiefCue;
    private string mischiefCueStatus="idle";
    private System.Windows.Forms.Timer? mischiefWatchdog;
    private long mischiefWatchStarted=-1;
    private bool mischiefCueManual;
    private CapriMischiefMode mischiefCueMode,pendingMischiefMode;
    private int mischiefWatchCancels;
    private int MischiefOwners()=>CapriMischiefLifecyclePolicy.Owners(
        mischiefCue is {IsDisposed:false},actualMischiefTimer!=null,actualMotionStarted>=0,actualMischiefBodyRoute>=0);
    private int MischiefSurfaces()=>(actualFaceProjection is {IsDisposed:false}?1:0)+
        (bodyPeekProjection is {IsDisposed:false}?1:0)+illusionSurfaces.Count;
    private void StopMischiefWatchdog()
    {
        var timer=mischiefWatchdog;
        mischiefWatchdog=null; mischiefWatchStarted=-1;
        if(timer!=null) {timer.Stop();timer.Dispose();}
    }
    private void ReleaseMischiefWatchdog()
    { if(MischiefOwners()==0) StopMischiefWatchdog(); }
    private void ArmMischiefWatchdog()
    {
        if(MischiefOwners()==0) {StopMischiefWatchdog();return;}
        mischiefWatchStarted=Environment.TickCount64;
        if(mischiefWatchdog!=null) return;
        var timer=new System.Windows.Forms.Timer {Interval=CapriMischiefLifecyclePolicy.WatchIntervalMs};
        mischiefWatchdog=timer;
        timer.Tick+=(_,_)=>{if(mischiefWatchdog==timer) WatchMischief();};
        timer.Start();
    }
    private string MischiefHealth()
    {
        string issue=mischief.LifecycleIssue();
        if(issue.Length==0) issue=CapriMischiefLifecyclePolicy.ResourceIssue(
            mischiefCue is {IsDisposed:false},actualMischiefTimer!=null,actualMotionStarted>=0,
            actualMischiefBodyRoute>=0,MischiefSurfaces(),mischiefWatchdog!=null);
        if(issue.Length==0 && !MoodSessionActive && (mischief.Enabled || actualMischiefAuto || MischiefOwners()!=0))
            issue="inactive-session";
        return $"Lifecycle: {(issue.Length==0?"OK":issue)}\r\n"+
            $"Owners={MischiefOwners()} · Surfaces={MischiefSurfaces()} · Watchdog={(mischiefWatchdog!=null?"ON":"OFF")}\r\n"+
            $"Countdown={(actualMischiefTimer!=null?"ON":"OFF")} · Motion={(actualMotionStarted>=0?"ON":"OFF")} · Route={(actualMischiefBodyRoute>=0?"ON":"OFF")}\r\n"+
            $"Watchdog cancellations={mischiefWatchCancels} · Master={(mischief.Enabled?"ON":"OFF")} · Actual={(actualMischiefAuto?"ON":"OFF")}\r\n"+
            $"Last result={actualMischiefStatus} · Cue={mischiefCueStatus}";
    }
    private void WatchMischief()
    {
        if(MischiefOwners()==0) {StopMischiefWatchdog();return;}
        long now=Environment.TickCount64;
        bool cue=mischiefCue is {IsDisposed:false},pending=actualMischiefTimer!=null;
        bool manual=cue?mischiefCueManual:pending||actualMischiefManual;
        var mode=cue?mischiefCueMode:pending?pendingMischiefMode:actualMotionMode;
        bool route=actualMischiefBodyRoute>=0;
        if(route && sceneTeleportStartedAt!=actualMischiefBodyRoute)
        {EndActualMotion("body route ended");return;}
        var context=AieLocalContext();
        bool safe=!context.VoiceBusy && !context.GestureActive && !context.DesktopTaskActive &&
            !context.Dragging && !closing;
        string block=CapriMischiefLifecyclePolicy.WatchBlock(now,mischiefWatchStarted,
            MoodSessionActive && pendingCharacterSwitch==null,manual,settingsPanel?.Visible==true,
            (cue && manual)||CurrentMischiefMode()==mode,safe,
            mischief.Enabled && mischief.Active!=CapriMischiefEvent.None && now<mischief.ActiveUntil,pending);
        if(block.Length==0 && MischiefOwners()>1) block="MULTIPLE_OWNERS";
        if(block.Length==0 && !cue && !pending) block=ActualMischiefBlock(mode,route);
        if(block.Length==0 && cue && !manual && (!MischiefCueEligible(now,mode) || !MischiefQuietDesktop())) block="ACTIVITY_CHANGED";
        if(block.Length==0 && cue && manual && MischiefPreviewBlock().Length!=0) block="PREVIEW_CHANGED";
        if(block.Length==0) return;
        if(mischiefWatchCancels<int.MaxValue) mischiefWatchCancels++;
        StopMischiefCue();
        if(mischief.Enabled && mischief.Active!=CapriMischiefEvent.None) mischief.Cancel(now,"watchdog");
        actualMischiefStatus="cancelled · "+block;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct MischiefLastInput { internal uint Size, Tick; }
    [DllImport("user32.dll",EntryPoint="GetLastInputInfo")]
    [return:MarshalAs(UnmanagedType.Bool)]
    private static extern bool MischiefGetLastInput(ref MischiefLastInput info);

    // Read only elapsed time since the last input, not keys, pointer coordinates,
    // app content or interaction history. Native failure blocks the shadow lease.
    private bool MischiefQuietDesktop(int? idleMs=null)
    {
        try
        {
            var info=new MischiefLastInput {Size=(uint)Marshal.SizeOf<MischiefLastInput>()};
            return CapriMischiefScheduler.InputQuiet(MischiefGetLastInput(ref info),
                unchecked((uint)Environment.TickCount),info.Tick,idleMs??mischief.Tuning.IdleSeconds*1000) &&
                !CompanionWindowSurfaces.ForegroundIsFullscreen();
        }
        catch(Exception ex) when(ex is DllNotFoundException or EntryPointNotFoundException
            or System.ComponentModel.Win32Exception or ArgumentException or InvalidOperationException)
        { return false; }
    }

    private string MischiefCommand(string command)
    {
        long now=Environment.TickCount64;
        if(!MoodSessionActive) { mischief.SetEnabled(false,now); actualMischiefAuto=false; StopMischiefCue(); }
        if(command.StartsWith("mischief-profile-",StringComparison.Ordinal))
        {
            if(!MoodSessionActive || pendingCharacterSwitch!=null) return "CAPRI_INACTIVE";
            string[] fields=command.Split(':');
            if(fields.Length<3 || !Enum.TryParse<CapriMischiefMode>(fields[1],out var mode) ||
                !Enum.TryParse<CapriMischiefEvent>(fields[2],out var kind) ||
                !CapriMischiefScheduler.Supports(mode,kind)) return "UNSUPPORTED";
            if(fields[0]=="mischief-profile-get" && fields.Length==3)
                return MischiefProfiles.Get(mode,kind).Format();
            if(fields[0]=="mischief-profile-save" && fields.Length==4)
            {
                if(!CapriMischiefEffectProfile.TryParse(fields[3],out var profile)) return "INVALID";
                var updated=MischiefProfiles.With(mode,kind,profile);
                if(!updated.Save(FindProjectRoot())) return "SAVE_FAILED";
                StopMischiefCue();
                mischiefProfiles=updated;
                mischief.Cancel(now,"effect-profile-changed");
                return "SAVED";
            }
            if(fields[0]=="mischief-profile-preview" && fields.Length==3)
            {
                if(CurrentMischiefMode()!=mode) return "MODE_CHANGED_OR_HIDDEN";
                return QueueMischiefAvatarTeleport(kind);
            }
            return "INVALID";
        }
        if(command=="mischief-health") return MischiefHealth();
        if(command=="mischief-mood-status") return MischiefMoodStatus();
        if(command=="mischief-mood-on" || command=="mischief-mood-off")
        {
            if(!MoodSessionActive || pendingCharacterSwitch!=null) return "CAPRI_INACTIVE";
            mischiefMoodBias=command=="mischief-mood-on";
            return MischiefMoodStatus();
        }
        if(command.StartsWith("mischief-mood-preview:",StringComparison.Ordinal))
        {
            string[] fields=command["mischief-mood-preview:".Length..].Split(':');
            if(fields.Length!=2 || !Enum.TryParse<CapriMischiefMode>(fields[0],out var mode) ||
                mode is not (CapriMischiefMode.Body or CapriMischiefMode.Face)) return "INVALID";
            CapriMood? profile=null;
            if(fields[1]!="Uniform")
            {
                if(!Enum.TryParse<CapriMood>(fields[1],out var mood) || !Enum.IsDefined(mood)) return "INVALID";
                profile=mood;
            }
            return CapriMischiefScheduler.MoodProfile(mode,mischief.Tuning,profile,MischiefProfiles);
        }
        if(command=="mischief-tuning") return mischief.Tuning.Format();
        if(command.StartsWith("mischief-tuning-save:",StringComparison.Ordinal))
        {
            if(!MoodSessionActive || pendingCharacterSwitch!=null) return "BUSY";
            if(!CapriMischiefTuning.TryParse(command["mischief-tuning-save:".Length..],out var tuning)) return "INVALID";
            var result=mischief.SaveConfiguration(FindProjectRoot(),tuning,now);
            if(result=="SAVED") StopMischiefCue();
            return result;
        }
        if(command.StartsWith("mischief-preview:",StringComparison.Ordinal))
        {
            if(!MoodSessionActive || pendingCharacterSwitch!=null) return "BUSY";
            string[] fields=command["mischief-preview:".Length..].Split(':');
            if(fields.Length!=2 || !Enum.TryParse<CapriMischiefMode>(fields[0],out var mode) ||
                !Enum.TryParse<CapriMischiefEvent>(fields[1],out var kind)) return "INVALID";
            if(CapriMischiefScheduler.Supports(mode,kind) && mischief.Tuning.Allows(kind) && MischiefProfiles.Get(mode,kind).Weight==0) return "PROFILE_DISABLED";
            return CapriMischiefScheduler.Preview(mischief.Tuning,mode,kind);
        }
        if(command.StartsWith("mischief-visual:",StringComparison.Ordinal))
        {
            string[] fields=command["mischief-visual:".Length..].Split(':');
            if(fields.Length!=2 || !Enum.TryParse<CapriMischiefMode>(fields[0],out var mode) ||
                !Enum.TryParse<CapriMischiefEvent>(fields[1],out var kind)) return "INVALID";
            if(!CapriMischiefScheduler.Supports(mode,kind)) return "UNSUPPORTED";
            if(!CapriMischiefCursorPolicy.Supports(mode,kind)) return "NOT_IMPLEMENTED";
            string block=MischiefPreviewBlock();
            if(block.Length!=0) return block;
            return StartMischiefCue(mode,kind,true) ? "VISUAL_STARTED" : "RENDER_FAILED";
        }
        if(command=="mischief-actual-teleport") return QueueMischiefAvatarTeleport();
        if(command=="mischief-actual-chase") return QueueMischiefAvatarTeleport(CapriMischiefEvent.CursorChase);
        if(command=="mischief-peek-screen") return QueueMischiefAvatarTeleport(CapriMischiefEvent.Peek,CapriPeekKind.Screen);
        if(command=="mischief-peek-window") return QueueMischiefAvatarTeleport(CapriMischiefEvent.Peek,CapriPeekKind.Window);
        if(command=="mischief-peek-hide") return QueueMischiefAvatarTeleport(CapriMischiefEvent.Peek,CapriPeekKind.Hide);
        if(command=="mischief-fake-cursor") return QueueMischiefAvatarTeleport(CapriMischiefEvent.FakeCursor);
        if(command=="mischief-clone") return QueueMischiefAvatarTeleport(CapriMischiefEvent.Clone);
        if(command=="mischief-glitch") return QueueMischiefAvatarTeleport(CapriMischiefEvent.Glitch);
        if(command=="mischief-hop") return QueueMischiefAvatarTeleport(CapriMischiefEvent.Hop);
        if(command=="mischief-pose") return QueueMischiefAvatarTeleport(CapriMischiefEvent.Pose);
        if(command=="mischief-explore") return QueueMischiefAvatarTeleport(CapriMischiefEvent.Explore);
        if(command=="mischief-actual-auto-status") return actualMischiefAuto?"ON":"OFF";
        if(command=="mischief-actual-auto-on") { if(!MoodSessionActive) return "CAPRI_INACTIVE"; actualMischiefAuto=true; return "ON"; }
        if(command=="mischief-actual-auto-off") { actualMischiefAuto=false; StopMischiefCue(); return "OFF"; }
        if(command=="mischief-actual-status") return actualMischiefStatus;
        if(command=="mischief-visual-status") return mischiefCueStatus+(mischiefCue is {IsDisposed:false} activeCue ? " · paint="+activeCue.PaintCount : "");
        if(command=="mischief-visual-stop") { StopMischiefCue(); if(mischief.Enabled && mischief.Active!=CapriMischiefEvent.None) mischief.Cancel(now,"manual-stop"); return "STOPPED"; }
        switch(command)
        {
            case "mischief-enable":
                if(MoodSessionActive && pendingCharacterSwitch==null)
                    mischief.SetEnabled(true,now);
                break;
            case "mischief-disable": mischief.SetEnabled(false,now); actualMischiefAuto=false; StopMischiefCue(); break;
            case "mischief-cancel": mischief.Cancel(now); StopMischiefCue(); break;
            case "mischief-status": break;
            default: return "Perintah mischief tidak dikenal.";
        }
        return mischief.Snapshot().Replace("Mischief shadow:","Mischief:").Replace("tanpa efek / aksi desktop","cursor + Peek & Hide + illusions + exploration + profiles AIE-06H; tanpa aksi desktop")+"\r\nActual="+actualMischiefStatus+" · auto movement="+(actualMischiefAuto?"ON":"OFF")+"\r\n"+MischiefMoodStatus()+"\r\nVisual="+mischiefCueStatus+(settingsPanel?.Visible==true?" · otomatis dijeda selama Settings terbuka":"");
    }
    private void TickMischief(long now)
    {
        if(!MoodSessionActive) { if(mischief.Enabled || actualMischiefAuto || MischiefOwners()!=0) {mischief.SetEnabled(false,now);actualMischiefAuto=false;StopMischiefCue();} return; }
        if(!mischief.Enabled || MischiefOwners()!=0) return;
        if(now<nextMischiefSample) return;
        nextMischiefSample=now+250;
        var current=CurrentMischiefMode();
        bool eligible=MischiefCueEligible(now,current) && settingsPanel?.Visible!=true && MischiefQuietDesktop();
        int before=mischief.Selections;
        // Read the existing local mood; never feed scheduler outcomes back into mood.
        var mood=EffectiveMischiefMood();
        int total=CapriMischiefScheduler.MoodTotal(current,mischief.Tuning,mood,MischiefProfiles);
        mischief.Tick(now,current,eligible,
            mischiefRandom.Next((mischief.Tuning.MaxSeconds-mischief.Tuning.MinSeconds)*1000+1),
            mischiefRandom.Next(Math.Max(1,total)),mood,MischiefProfiles);
        if(mischief.Selections!=before && mischief.Active==CapriMischiefEvent.Peek)
            StartActualMischief(current,mischief.Active,false,(CapriPeekKind)mischiefRandom.Next(3));
        else if(mischief.Selections!=before && CapriMischiefIllusionPolicy.Supports(current,mischief.Active))
            StartActualMischief(current,mischief.Active,false);
        else if(mischief.Selections!=before && CapriMischiefExplorePolicy.Supports(current,mischief.Active))
        {
            if(!CapriMischiefExplorePolicy.NeedsMovement(current,mischief.Active) || actualMischiefAuto)
                StartActualMischief(current,mischief.Active,false);
            else
            {
                actualMischiefStatus="blocked · ACTUAL_MOVEMENT_OFF";
                mischief.Cancel(now,"movement-opt-in-required");
            }
        }
        else if(mischief.Selections!=before && CapriMischiefCursorPolicy.Supports(current,mischief.Active))
        {
            if(actualMischiefAuto) StartActualMischief(current,mischief.Active,false);
            else if(!StartMischiefCue(current,mischief.Active,false) && mischief.Active!=CapriMischiefEvent.None) mischief.Cancel(now,"cue-blocked");
        }
    }
    private CapriMischiefMode CurrentMischiefMode()
    {
        return exclusiveFace ?
            (liveFace is {Visible:true,IsDisposed:false} && possessionTarget==IntPtr.Zero &&
             !possessionFallback ? CapriMischiefMode.Face : CapriMischiefMode.None) :
            (Visible && !restVisualSuppressed ? CapriMischiefMode.Body : CapriMischiefMode.None);
    }
    private bool MischiefCueEligible(long now,CapriMischiefMode current)
    {
        bool faceBusy=exclusiveFace && (modeReturning || !modeBodyCleared ||
            now-modeStartedAt<modeOptions.TotalMs || possessionSelectAt>=0 ||
            possessionReleaseAt>=0 || possessionFxStarted>=0 || modeTravel!=null ||
            possessionTravel!=null);
        var local=AieLocalContext();
        local=local with {
            CapriActive=MoodSessionActive && pendingCharacterSwitch==null &&
                current!=CapriMischiefMode.None,
            Transitioning=local.Transitioning || faceBusy
        };
        return livingVoiceId==null && !AcePriority(now) && CapriInteractionPolicy.CanPresent(CapriInteractionEvent.VisualMischief,local) &&
            chatPanel?.Visible!=true &&
            capriComposer?.Visible!=true && capriAnswerBox?.Visible!=true &&
            radialMenu?.Visible!=true && Control.MouseButtons==MouseButtons.None &&
            !headPatPulse.Active && !patEscape && !patVoiceOwned &&
            !aieProbe.Active && !behavior.IsCapriPlayfulActive(now) &&
            scenePose=="idle" && microGlitchStartedAt<0 &&
            !stayTeleport && !closing && !CompanionWindowSurfaces.ForegroundIsFullscreen();
    }

    private void StopMischiefCue()
    {
        StopMischiefAvatarTeleport();
        var cue=mischiefCue;
        mischiefCue=null;
        if(cue!=null && !mischiefCueManual && mischief.Active!=CapriMischiefEvent.None) mischief.Cancel(Environment.TickCount64,"cue-stopped");
        if(cue!=null && !cue.IsDisposed) cue.Dispose();
        mischiefCueStatus="idle";
        ReleaseMischiefWatchdog();
    }
    private string MischiefPreviewBlock()
    {
        var local=AieLocalContext();
        return CapriMischiefCursorPolicy.PreviewBlock(MoodSessionActive && pendingCharacterSwitch==null,
            settingsPanel is {Visible:true,IsDisposed:false},local.VoiceBusy,
            local.GestureActive,local.DesktopTaskActive,local.Dragging);
    }
    private bool StartMischiefCue(CapriMischiefMode mode,CapriMischiefEvent kind,bool preview)
    {
        var actual=CurrentMischiefMode();
        bool Allowed() => preview ? MischiefPreviewBlock().Length==0 :
            CurrentMischiefMode()==actual && actual!=CapriMischiefMode.None &&
            CapriMischiefCursorPolicy.MayContinue(MischiefCueEligible(Environment.TickCount64,actual),
                false,settingsPanel?.Visible==true,mischief.Enabled,mischief.Active==kind,
                MischiefQuietDesktop());
        if(!CapriMischiefCursorPolicy.Supports(mode,kind) || !Allowed()) return false;
        StopMischiefCue();
        try
        {
            var cue=new CapriMischiefCursorCue(mode,kind,Allowed,MischiefProfiles.Get(mode,kind));
            mischiefCue=cue;
            mischiefCueManual=preview; mischiefCueMode=actual;
            cue.Disposed+=(_,_)=>{
                if(mischiefCue==cue) { mischiefCue=null; mischiefCueStatus=cue.EndReason+" · paint="+cue.PaintCount; if(!preview && mischief.Active==kind) mischief.Cancel(Environment.TickCount64,"cue-ended"); ReleaseMischiefWatchdog(); }
            };
            mischiefCueStatus=preview?"preview":"automatic";
            if(preview && settingsPanel is {Visible:true,IsDisposed:false} owner) cue.Show(owner);
            else cue.Show();
            cue.Update();
            ArmMischiefWatchdog();
            return !cue.IsDisposed;
        }
        catch(Exception ex) when(ex is InvalidOperationException or ArgumentException or System.ComponentModel.Win32Exception)
        { StopMischiefCue(); mischiefCueStatus="render-failed: "+ex.GetType().Name; return false; }
    }

    private System.Windows.Forms.Timer? actualMischiefTimer;
    private long actualMischiefBodyRoute=-1;
    private bool actualMischiefAuto, actualMischiefManual=true;
    private long actualMotionStarted=-1;
    private CapriMischiefEvent actualMotionKind;
    private CapriMischiefMode actualMotionMode;
    private Point actualFaceDestination;
    private Rectangle actualFaceAnchor;
    private CapriLiveFaceOverlay? actualFaceProjection;
    private CapriMischiefPeekOverlay? bodyPeekProjection;
    private readonly System.Collections.Generic.List<CapriMischiefPeekOverlay> illusionSurfaces=new();
    private Rectangle[] illusionTargets=Array.Empty<Rectangle>();
    private Rectangle illusionHome,exploreHome;
    private Point exploreTarget,exploreLast;
    private Rectangle exploreWork;
    private string explorePoseClip="";
    private CapriPeekKind actualPeekKind;
    private CapriPeekEdge actualPeekEdge;
    private Rectangle actualPeekHome,actualPeekTarget,actualPeekWindowBounds;
    private IntPtr actualPeekWindow;
    private uint actualPeekPid,actualPeekThread;
    private string actualMischiefStatus="idle";

    private void StopMischiefAvatarTeleport()
    {
        bool owned=actualMischiefBodyRoute>=0 || actualMotionStarted>=0;
        bool wasChase=actualMotionStarted>=0 && actualMotionMode==CapriMischiefMode.Body;
        actualMotionStarted=-1;
        var projection=actualFaceProjection;
        actualFaceProjection=null;
        if(projection!=null) projection.Dispose();
        var bodyProjection=bodyPeekProjection;
        bodyPeekProjection=null;
        if(bodyProjection!=null) bodyProjection.Dispose();
        actualPeekWindow=IntPtr.Zero;
        foreach(var surface in illusionSurfaces) surface.Dispose();
        illusionSurfaces.Clear();
        illusionTargets=Array.Empty<Rectangle>();
        explorePoseClip="";
        if(wasChase && !closing) Invalidate();
        if(owned) actualMischiefStatus="cancelled";
        if(wasChase && !closing) UpdateAnimationCadence();
        if(owned && !actualMischiefManual) mischief.Cancel(Environment.TickCount64,"actual-ended");
        var pending=actualMischiefTimer;
        actualMischiefTimer=null;
        if(pending!=null)
        {
            pending.Stop(); pending.Dispose();
            actualMischiefStatus="cancelled";
        }
        if(actualMischiefBodyRoute>=0)
        {
            long route=actualMischiefBodyRoute;
            actualMischiefBodyRoute=-1;
            if(sceneTeleportStartedAt==route)
            {
                CancelSceneTeleport();
                if(CapriPhysicsActive && !dragging && !closing) capriGravity.LockFloating();
                actualMischiefStatus="cancelled";
            }
        }
        ReleaseMischiefWatchdog();
    }
    private string ActualMischiefBlock(CapriMischiefMode expected,bool routeActive=false)
    {
        var context=AieLocalContext();
        if(actualMischiefManual)
        {
            string preview=MischiefPreviewBlock();
            if(preview.Length!=0) return preview;
        }
        else if(!MoodSessionActive || pendingCharacterSwitch!=null || context.VoiceBusy || context.GestureActive || context.DesktopTaskActive || context.Dragging ||
            !CapriMischiefMotionPolicy.AutoAllowed(mischief.Enabled && (actualMischiefAuto || actualMotionKind==CapriMischiefEvent.Peek || CapriMischiefIllusionPolicy.IsIllusion(actualMotionKind) || (CapriMischiefExplorePolicy.Supports(expected,actualMotionKind) && !CapriMischiefExplorePolicy.NeedsMovement(expected,actualMotionKind))),settingsPanel?.Visible==true,MischiefQuietDesktop(),mischief.Active==actualMotionKind && Environment.TickCount64<mischief.ActiveUntil)) return "AUTO_GUARD";
        if(CompanionWindowSurfaces.ForegroundIsFullscreen()) return "FULLSCREEN";
        if(chatPanel?.Visible==true || capriComposer?.Visible==true || capriAnswerBox?.Visible==true || radialMenu?.Visible==true) return "LOCAL_UI_BUSY";
        if(CurrentMischiefMode()!=expected || expected==CapriMischiefMode.None) return "MODE_CHANGED_OR_HIDDEN";
        var local=AieLocalContext();
        if(local.FocusMode || stayTeleport || ((actualMotionKind==CapriMischiefEvent.CursorChase || CapriMischiefExplorePolicy.NeedsMovement(expected,actualMotionKind)) && stayWalking)) return "MOTION_LOCK";
        if(local.Transitioning && !routeActive || transit.Active || dockExit.Active || walk.Active) return "TRANSITION";
        if(local.Falling && !routeActive) return "FALLING";
        if(Control.MouseButtons!=MouseButtons.None) return "MOUSE_DOWN";
        if(headPatPulse.Active || patEscape || patVoiceOwned || aieProbe.Active ||
            behavior.IsCapriPlayfulActive(Environment.TickCount64)) return "INTERACTION_BUSY";
        if(expected==CapriMischiefMode.Face && (modeReturning || !modeBodyCleared ||
            Environment.TickCount64-modeStartedAt<modeOptions.TotalMs || possessionSelectAt>=0 ||
            possessionReleaseAt>=0 || possessionFxStarted>=0 || modeTravel!=null ||
            possessionTravel!=null)) return "FACE_TRANSITION";
        if(expected==CapriMischiefMode.Body && !routeActive && scenePose!="idle" &&
            !(sceneSeated && scenePose is ("perch" or "laydown"))) return "POSE_BUSY";
        return "";
    }
    private string QueueMischiefAvatarTeleport(CapriMischiefEvent kind=CapriMischiefEvent.CursorTeleport,CapriPeekKind peek=CapriPeekKind.Screen)
    {
        var expected=CurrentMischiefMode();
        // The button itself may be releasing a mouse click; check input again
        // at dispatch. Keep the selected representation fixed.
        string block=MischiefPreviewBlock();
        if(block.Length!=0) return block;
        if(expected==CapriMischiefMode.None) return "MODE_CHANGED_OR_HIDDEN";
        if(!(kind==CapriMischiefEvent.Peek ? CapriMischiefPeekPolicy.Supports(expected) : (CapriMischiefCursorPolicy.Supports(expected,kind) || CapriMischiefIllusionPolicy.Supports(expected,kind) || CapriMischiefExplorePolicy.Supports(expected,kind)))) return "UNSUPPORTED";
        StopMischiefCue();
        var timer=new System.Windows.Forms.Timer {Interval=CapriMischiefLandingPolicy.PreviewDelayMs};
        actualMischiefTimer=timer;
        pendingMischiefMode=expected;
        actualMischiefStatus=kind==CapriMischiefEvent.Peek ? "waiting · "+peek : "waiting · move mouse outside Settings";
        timer.Tick+=(_,_)=>{
            if(actualMischiefTimer!=timer) return;
            actualMischiefTimer=null;
            timer.Stop(); timer.Dispose();
            StartActualMischief(expected,kind,true,peek);
        };
        timer.Start();
        ArmMischiefWatchdog();
        return "QUEUED";
    }
    private Rectangle ActualDockBounds()=>dock is {Visible:true,IsDisposed:false} ? dock.Bounds : Rectangle.Empty;
    private Rectangle ActualSettingsBounds()=>settingsPanel is {Visible:true,IsDisposed:false} ? settingsPanel.Bounds : Rectangle.Empty;
    private void StartActualMischief(CapriMischiefMode expected,CapriMischiefEvent kind,bool manual,CapriPeekKind peek=CapriPeekKind.Screen)
    {
        actualMischiefManual=manual;
        actualMotionKind=kind;
        actualMotionMode=expected;
        activeMischiefProfile=MischiefProfiles.Get(expected,kind);
        try
        {
            string guard=ActualMischiefBlock(expected);
            if(guard.Length!=0) { actualMischiefStatus="blocked · "+guard; return; }
            if(kind==CapriMischiefEvent.Peek) { StartMischiefPeek(expected,peek); return; }
            if(CapriMischiefIllusionPolicy.Supports(expected,kind)) { StartMischiefIllusion(expected,kind); return; }
            if(CapriMischiefExplorePolicy.Supports(expected,kind)) { StartMischiefExplore(expected,kind); return; }
            Point pointer=Cursor.Position;
            var work=Screen.FromPoint(pointer).WorkingArea;
            var size=expected==CapriMischiefMode.Face ? liveFace!.Size : Size;
            if(!CapriMischiefLandingPolicy.TryLanding(work,size,pointer,ActualDockBounds(),ActualSettingsBounds(),out var at,expected==CapriMischiefMode.Face ? liveFace!.Bounds : Rectangle.Empty))
            { actualMischiefStatus="blocked · NO_SAFE_LANDING"; return; }
            if(kind==CapriMischiefEvent.CursorChase)
            {
                if(expected!=CapriMischiefMode.Body || scenePose!="idle" || !CapriPhysicsActive)
                { actualMischiefStatus="blocked · CHASE_REQUIRES_FLOATING_BODY"; return; }
                if(!CapriMischiefMotionPolicy.Safe(work,Bounds,pointer,ActualDockBounds(),ActualSettingsBounds()))
                { actualMischiefStatus="blocked · CHASE_SOURCE_UNSAFE"; return; }
                capriGravity.LockFloating();
                actualMotionStarted=Environment.TickCount64;
                actualMischiefStatus="body chase started";
                if(!manual)PlayCapriSfx("cursor-chase");
                UpdateAnimationCadence();
            }
            else if(expected==CapriMischiefMode.Body)
            {
                if(sceneTeleportStartedAt>=0) {actualMischiefStatus="blocked · LEGACY_ROUTE_BUSY";return;}
                BeginRandomSceneTeleport(ambient:false,fixedDestination:at,fixedPose:"floating");
                actualMischiefBodyRoute=sceneTeleportStartedAt;
                actualMischiefStatus=actualMischiefBodyRoute>=0 ? "body route started" : "blocked · BODY_ROUTE_UNAVAILABLE";
            }
            else
            {
                actualFaceAnchor=liveFace!.Bounds;
                if(!CapriMischiefMotionPolicy.ProjectionAllowed(actualFaceAnchor,new Rectangle(at,size)))
                { actualMischiefStatus="blocked · PROJECTION_OVERLAPS_ANCHOR"; return; }
                actualFaceDestination=at;
                actualMotionStarted=Environment.TickCount64;
                actualMischiefStatus="face projection started · anchor fixed";
            }
        }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or System.ComponentModel.Win32Exception)
        { StopMischiefAvatarTeleport(); actualMischiefStatus="failed · "+ex.GetType().Name; }
        finally
        {
            if(MischiefOwners()>0) ArmMischiefWatchdog();
            else {ReleaseMischiefWatchdog(); if(!manual && mischief.Active==kind) mischief.Cancel(Environment.TickCount64,"dispatch-blocked");}
        }
    }
    private void EndActualMotion(string reason)
    {
        string exitCue="";
        if(!actualMischiefManual && illusionSurfaces.Count>0 &&
            reason=="illusion completed · home unchanged")
            exitCue=actualMotionKind==CapriMischiefEvent.Clone?"clone-vanish":
                actualMotionKind==CapriMischiefEvent.FakeCursor?"fake-cursor-vanish":"";
        StopMischiefAvatarTeleport();
        if(exitCue.Length>0)PlayCapriSfx(exitCue);
        actualMischiefStatus=reason;
    }
    private void TickActualBodyChase(long now)
    {
        if(actualMotionStarted<0 || actualMotionMode!=CapriMischiefMode.Body) return;
        if(actualMotionKind==CapriMischiefEvent.Peek) { TickMischiefBodyPeek(now); return; }
        if(CapriMischiefIllusionPolicy.IsIllusion(actualMotionKind)) { TickMischiefIllusion(now,CapriMischiefMode.Body,null,null); return; }
        if(CapriMischiefExplorePolicy.Supports(CapriMischiefMode.Body,actualMotionKind)) { TickMischiefExploreBody(now); return; }
        string block=ActualMischiefBlock(CapriMischiefMode.Body);
        if(block.Length!=0 || scenePose!="idle" || microGlitchStartedAt>=0)
        { EndActualMotion("cancelled · "+(block.Length!=0?block:"POSE_BUSY")); return; }
        if(MischiefElapsed(now)>=CapriMischiefMotionPolicy.ChaseMs)
        { EndActualMotion("body chase completed"); return; }
        Point pointer=Cursor.Position;
        var work=Screen.FromPoint(pointer).WorkingArea;
        if(!work.Contains(Bounds) || !CapriMischiefLandingPolicy.TryLanding(work,Size,pointer,ActualDockBounds(),ActualSettingsBounds(),out var at))
        { EndActualMotion("cancelled · NO_SAFE_LANDING"); return; }
        var next=CapriMischiefMotionPolicy.Step(Location,at,activeMischiefProfile.Step);
        if(!CapriMischiefMotionPolicy.Safe(work,new Rectangle(next,Size),pointer,ActualDockBounds(),ActualSettingsBounds()))
        { EndActualMotion("cancelled · PATH_BLOCKED"); return; }
        Location=next;
    }
    // Only the detached projection owns a temporary location. The live face
    // remains at its configured bounds even during cancellation or rendering failure.
    private byte ActualMischiefFaceAlpha(long now,byte normal,Bitmap image,Bitmap lips)
    {
        if(actualMotionStarted<0 || actualMotionMode!=CapriMischiefMode.Face) return normal;
        if(actualMotionKind==CapriMischiefEvent.Peek) return TickMischiefFacePeek(now,normal,image,lips);
        if(CapriMischiefIllusionPolicy.IsIllusion(actualMotionKind)) { TickMischiefIllusion(now,CapriMischiefMode.Face,image,lips); return normal; }
        if(actualMotionKind==CapriMischiefEvent.Explore) { TickMischiefExploreFace(now,image,lips); return normal; }
        string block=ActualMischiefBlock(CapriMischiefMode.Face);
        if(block.Length!=0 || liveFace==null || liveFace.IsDisposed || liveFace.Bounds!=actualFaceAnchor)
        { EndActualMotion("cancelled · "+(block.Length!=0?block:"ANCHOR_CHANGED")); return normal; }
        long elapsed=MischiefElapsed(now);
        if(elapsed>=CapriMischiefMotionPolicy.ProjectionMs)
        { EndActualMotion("face projection completed · anchor unchanged"); return normal; }
        var target=new Rectangle(actualFaceDestination,actualFaceAnchor.Size);
        if(!CapriMischiefMotionPolicy.ProjectionAllowed(actualFaceAnchor,target) ||
            !CapriMischiefMotionPolicy.Safe(Screen.FromRectangle(target).WorkingArea,target,Cursor.Position,ActualDockBounds(),ActualSettingsBounds()))
        { EndActualMotion("cancelled · PROJECTION_UNSAFE"); return normal; }
        var (homeAlpha,echoAlpha)=CapriMischiefMotionPolicy.ProjectionAlpha(elapsed);
        try
        {
            if(actualFaceProjection==null)
            {
                actualFaceProjection=new CapriLiveFaceOverlay(target,true);
                if(!actualFaceProjection.Present(image,lips,0))
                { EndActualMotion("failed · PROJECTION_RENDER"); return normal; }
                if(actualMischiefManual && settingsPanel is {Visible:true,IsDisposed:false} owner)
                    actualFaceProjection.Show(owner);
                else actualFaceProjection.Show(this);
            }
            if(!actualFaceProjection.Present(image,lips,Math.Min(normal,activeMischiefProfile.Alpha(echoAlpha))))
            { EndActualMotion("failed · PROJECTION_RENDER"); return normal; }
            return Math.Min(normal,(byte)(255-activeMischiefProfile.Alpha((byte)(255-homeAlpha))));
        }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or System.ComponentModel.Win32Exception
            or ExternalException or OutOfMemoryException)
        { EndActualMotion("failed · "+ex.GetType().Name); return normal; }
    }
    private void StartMischiefPeek(CapriMischiefMode mode,CapriPeekKind kind)
    {
        if(!CapriMischiefPeekPolicy.Supports(mode) ||
            (mode==CapriMischiefMode.Body && (scenePose!="idle" || desktopAnimations==null)))
        { actualMischiefStatus="blocked · PEEK_REQUIRES_IDLE_AVATAR"; return; }
        actualPeekKind=kind;
        actualPeekHome=mode==CapriMischiefMode.Face ? liveFace!.Bounds : Bounds;
        var screen=Screen.FromRectangle(actualPeekHome);
        var work=screen.WorkingArea;
        actualPeekWindow=IntPtr.Zero;
        if(kind!=CapriPeekKind.Hide)
        {
            Rectangle edgeArea=work;
            if(kind==CapriPeekKind.Window)
            {
                if(!CompanionWindowSurfaces.TryFindVisibleWindow(screen,actualPeekHome.Size,
                    Math.Min(avatarHeight,actualPeekHome.Height),out actualPeekWindow,out _,actualPeekHome.Location) ||
                    !CompanionWindowSurfaces.TryPossessionTarget(actualPeekWindow,out actualPeekPid,out actualPeekThread,out actualPeekWindowBounds) ||
                    CompanionWindowSurfaces.AttachedWindowFillsDisplay(actualPeekWindow))
                { actualMischiefStatus="blocked · NO_SAFE_WINDOW"; return; }
                edgeArea=actualPeekWindowBounds;
            }
            if(!CapriMischiefPeekPolicy.TryTarget(work,edgeArea,actualPeekHome.Size,actualPeekHome,
                ActualDockBounds(),ActualSettingsBounds(),Cursor.Position,mischiefRandom.Next(4),
                out actualPeekTarget,out actualPeekEdge))
            { actualMischiefStatus="blocked · NO_SAFE_PEEK_EDGE"; return; }
        }
        actualMotionStarted=Environment.TickCount64;
        actualMischiefStatus="peek started · "+mode+" / "+kind;
        if(!actualMischiefManual)PlayCapriSfx("peek");
        if(mode==CapriMischiefMode.Body) { UpdateAnimationCadence(); Invalidate(); }
    }
    private string PeekRuntimeBlock(CapriMischiefMode mode,long now)
    {
        string block=ActualMischiefBlock(mode);
        if(block.Length!=0) return block;
        if(MischiefElapsed(now)>=CapriMischiefPeekPolicy.DurationMs) return "COMPLETE";
        Rectangle current=mode==CapriMischiefMode.Face ? liveFace!.Bounds : Bounds;
        if(current!=actualPeekHome) return "ANCHOR_CHANGED";
        if(mode==CapriMischiefMode.Body && (scenePose!="idle" || microGlitchStartedAt>=0)) return "POSE_BUSY";
        if(actualPeekKind==CapriPeekKind.Hide) return "";
        if(actualPeekWindow!=IntPtr.Zero &&
            (!CompanionWindowSurfaces.TryPossessionTarget(actualPeekWindow,out uint pid,out uint thread,out var rect) ||
             pid!=actualPeekPid || thread!=actualPeekThread || rect!=actualPeekWindowBounds ||
             CompanionWindowSurfaces.AttachedWindowFillsDisplay(actualPeekWindow))) return "WINDOW_CHANGED";
        return CapriMischiefMotionPolicy.Safe(Screen.FromRectangle(actualPeekTarget).WorkingArea,actualPeekTarget,
            Cursor.Position,ActualDockBounds(),ActualSettingsBounds()) ? "" : "PEEK_UNSAFE";
    }
    private void FinishMischiefPeek(string block) =>
        EndActualMotion(block=="COMPLETE" ? "peek completed · home unchanged" : "cancelled · "+block);
    private void TickMischiefBodyPeek(long now)
    {
        string block=PeekRuntimeBlock(CapriMischiefMode.Body,now);
        if(block.Length!=0) { FinishMischiefPeek(block); return; }
        if(actualPeekKind==CapriPeekKind.Hide) { Invalidate(); return; }
        try
        {
            bool fresh=bodyPeekProjection==null;
            if(fresh) bodyPeekProjection=new CapriMischiefPeekOverlay(actualPeekTarget);
            var clip=CapriMischiefPeekPolicy.Clip(actualPeekTarget.Size,actualPeekEdge,MischiefElapsed(now));
            if(!bodyPeekProjection!.Present(clip,g=>desktopAnimations!=null && desktopAnimations.DrawStanding(g,
                behaviorPreferences.CapriDesktopPose,"idle","idle",behaviorPreferences.EnableBlink,
                MischiefElapsed(now),-1,avatarHeight,actualPeekTarget.Width,actualPeekTarget.Height,-1,null,
                flipHorizontal:AvatarWalkController.FlipStanding(lastFacingDirection)),activeMischiefProfile.Alpha(255)))
            { EndActualMotion("failed · BODY_PEEK_RENDER"); return; }
            if(fresh)
            {
                if(actualMischiefManual && settingsPanel is {Visible:true,IsDisposed:false} owner) bodyPeekProjection.Show(owner);
                else bodyPeekProjection.Show(this);
            }
        }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or ExternalException or
            System.ComponentModel.Win32Exception or OutOfMemoryException)
        { EndActualMotion("failed · "+ex.GetType().Name); }
    }
    private void ApplyMischiefBodyHide(Graphics g,long now)
    {
        if(actualMotionStarted<0 || actualMotionMode!=CapriMischiefMode.Body ||
            actualMotionKind!=CapriMischiefEvent.Peek || actualPeekKind!=CapriPeekKind.Hide) return;
        int height=(int)Math.Round(Height*((byte)(255-activeMischiefProfile.Alpha((byte)(255-CapriMischiefPeekPolicy.HomeAlpha(MischiefElapsed(now)))))/255.0));
        g.SetClip(new Rectangle(0,0,Width,height),System.Drawing.Drawing2D.CombineMode.Intersect);
    }
    private byte TickMischiefFacePeek(long now,byte normal,Bitmap image,Bitmap lips)
    {
        string block=PeekRuntimeBlock(CapriMischiefMode.Face,now);
        if(block.Length!=0) { FinishMischiefPeek(block); return normal; }
        if(actualPeekKind==CapriPeekKind.Hide)
            return Math.Min(normal,(byte)(255-activeMischiefProfile.Alpha((byte)(255-CapriMischiefPeekPolicy.HomeAlpha(MischiefElapsed(now))))));
        try
        {
            bool fresh=actualFaceProjection==null;
            if(fresh) actualFaceProjection=new CapriLiveFaceOverlay(actualPeekTarget,true);
            var clip=CapriMischiefPeekPolicy.Clip(actualPeekTarget.Size,actualPeekEdge,MischiefElapsed(now));
            if(!actualFaceProjection!.Present(image,lips,activeMischiefProfile.Alpha(normal),visibleFragments:new[]{clip}))
            { EndActualMotion("failed · FACE_PEEK_RENDER"); return normal; }
            if(fresh)
            {
                if(actualMischiefManual && settingsPanel is {Visible:true,IsDisposed:false} owner) actualFaceProjection.Show(owner);
                else actualFaceProjection.Show(this);
            }
            return normal; // primary Face stays visible at its fixed anchor during edge projections
        }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or ExternalException or
            System.ComponentModel.Win32Exception or OutOfMemoryException)
        { EndActualMotion("failed · "+ex.GetType().Name); return normal; }
    }
    private void StartMischiefIllusion(CapriMischiefMode mode,CapriMischiefEvent kind)
    {
        if(mode==CapriMischiefMode.Body && (scenePose!="idle" || desktopAnimations==null))
        { actualMischiefStatus="blocked · ILLUSION_REQUIRES_IDLE_BODY"; return; }
        illusionHome=mode==CapriMischiefMode.Face ? liveFace!.Bounds : Bounds;
        var work=Screen.FromRectangle(illusionHome).WorkingArea;
        var pointer=Cursor.Position;
        var dockRect=ActualDockBounds();
        var settings=ActualSettingsBounds();
        if(kind==CapriMischiefEvent.Glitch)
            illusionTargets=new[]{illusionHome};
        else if(kind==CapriMischiefEvent.Clone)
            illusionTargets=CapriMischiefIllusionPolicy.CloneTargets(work,illusionHome,dockRect,settings,pointer,mischiefRandom.Next(4),activeMischiefProfile.Count);
        else if(CapriMischiefLandingPolicy.TryLanding(work,new Size(112,80),pointer,dockRect,settings,out var at,illusionHome))
            illusionTargets=new[]{new Rectangle(at,new Size(112,80))};
        else illusionTargets=Array.Empty<Rectangle>();
        if(illusionTargets.Length==0)
        { actualMischiefStatus="blocked · NO_SAFE_ILLUSION_TARGET"; return; }
        foreach(var target in illusionTargets)
            if(!CapriMischiefIllusionPolicy.SafeTarget(kind,work,illusionHome,target,pointer,dockRect,settings))
            { illusionTargets=Array.Empty<Rectangle>(); actualMischiefStatus="blocked · ILLUSION_UNSAFE"; return; }
        actualMotionStarted=Environment.TickCount64;
        actualMischiefStatus="illusion started · "+kind+" · "+illusionTargets.Length+" surface(s)";
        if(mode==CapriMischiefMode.Body) UpdateAnimationCadence();
    }
    private void TickMischiefIllusion(long now,CapriMischiefMode mode,Bitmap? image,Bitmap? lips)
    {
        string block=ActualMischiefBlock(mode);
        if(block.Length!=0) { EndActualMotion("cancelled · "+block); return; }
        long elapsed=MischiefElapsed(now);
        if(elapsed>=CapriMischiefIllusionPolicy.DurationMs)
        { EndActualMotion("illusion completed · home unchanged"); return; }
        Rectangle current=mode==CapriMischiefMode.Face ? liveFace!.Bounds : Bounds;
        if(current!=illusionHome || (mode==CapriMischiefMode.Body && (scenePose!="idle" || microGlitchStartedAt>=0)))
        { EndActualMotion("cancelled · HOME_OR_POSE_CHANGED"); return; }
        var work=Screen.FromRectangle(current).WorkingArea;
        foreach(var target in illusionTargets)
            if(!CapriMischiefIllusionPolicy.SafeTarget(actualMotionKind,work,current,target,Cursor.Position,ActualDockBounds(),ActualSettingsBounds()))
            { EndActualMotion("cancelled · ILLUSION_UNSAFE"); return; }
        try
        {
            bool fresh=illusionSurfaces.Count==0;
            if(fresh)
                foreach(var target in illusionTargets) illusionSurfaces.Add(new CapriMischiefPeekOverlay(target));
            byte alpha=CapriMischiefIllusionPolicy.Alpha(elapsed);
            for(int i=0;i<illusionSurfaces.Count;i++)
            {
                var surface=illusionSurfaces[i];
                var size=surface.Size;
                bool DrawArt(Graphics g)
                {
                    if(mode==CapriMischiefMode.Face)
                    {
                        if(image==null || lips==null) return false;
                        g.DrawImage(image,new Rectangle(Point.Empty,size));
                        g.DrawImage(lips,new Rectangle(Point.Empty,size));
                        return true;
                    }
                    return desktopAnimations!=null && desktopAnimations.DrawStanding(g,
                        behaviorPreferences.CapriDesktopPose,"idle","idle",behaviorPreferences.EnableBlink,
                        elapsed,-1,avatarHeight,size.Width,size.Height,-1,null,
                        flipHorizontal:AvatarWalkController.FlipStanding(lastFacingDirection));
                }
                bool Draw(Graphics g)
                {
                    if(actualMotionKind==CapriMischiefEvent.FakeCursor)
                    {
                        var p=CapriMischiefIllusionPolicy.FakeOffset(elapsed);
                        var points=new[]{p,new Point(p.X,p.Y+24),new Point(p.X+7,p.Y+17),
                            new Point(p.X+13,p.Y+26),new Point(p.X+17,p.Y+23),
                            new Point(p.X+11,p.Y+14),new Point(p.X+23,p.Y+14)};
                        using var fill=new SolidBrush(Color.FromArgb(245,MischiefAccent()));
                        using var outline=new Pen(Color.White,1.5f);
                        g.FillPolygon(fill,points); g.DrawPolygon(outline,points);
                        using var font=new Font("Segoe UI",8,FontStyle.Bold);
                        g.DrawString("CAPRI",font,fill,4,58);
                        return true;
                    }
                    if(actualMotionKind==CapriMischiefEvent.Clone) return DrawArt(g);
                    // Subtle displaced avatar bands. The primary avatar remains visible.
                    bool ok=true;
                    for(int band=0;band<3;band++)
                    {
                        int h=Math.Max(1,size.Height/9), y=size.Height*(band+2)/5;
                        var state=g.Save();
                        try
                        {
                            g.SetClip(new Rectangle(0,y,size.Width,h),System.Drawing.Drawing2D.CombineMode.Intersect);
                            g.TranslateTransform(CapriMischiefIllusionPolicy.BandOffset(band,elapsed)*activeMischiefProfile.Strength/100.0f,0);
                            ok &= DrawArt(g);
                            using var tint=new SolidBrush(Color.FromArgb(40,MischiefAccent()));
                            g.FillRectangle(tint,0,y,size.Width,h);
                        }
                        finally { g.Restore(state); }
                    }
                    return ok;
                }
                if(!surface.Present(new Rectangle(Point.Empty,size),Draw,
                    activeMischiefProfile.Alpha(actualMotionKind==CapriMischiefEvent.Clone ? (byte)Math.Min(210,(int)alpha) : alpha)))
                { EndActualMotion("failed · ILLUSION_RENDER"); return; }
                if(fresh)
                {
                    if(actualMischiefManual && settingsPanel is {Visible:true,IsDisposed:false} owner) surface.Show(owner);
                    else surface.Show(this);
                }
            }
            if(fresh && !actualMischiefManual)
            {
                string cue=actualMotionKind==CapriMischiefEvent.Clone?"clone-appear":
                    actualMotionKind==CapriMischiefEvent.FakeCursor?"fake-cursor-appear":"glitch";
                PlayCapriSfx(cue);
            }
        }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or ExternalException or
            System.ComponentModel.Win32Exception or OutOfMemoryException)
        { EndActualMotion("failed · "+ex.GetType().Name); }
    }
    private void StartMischiefExplore(CapriMischiefMode mode,CapriMischiefEvent kind)
    {
        exploreHome=mode==CapriMischiefMode.Face ? liveFace!.Bounds : Bounds;
        exploreWork=Screen.FromRectangle(exploreHome).WorkingArea;
        exploreLast=exploreHome.Location;
        exploreTarget=exploreLast;
        var pointer=Cursor.Position;
        var dockRect=ActualDockBounds();
        var settings=ActualSettingsBounds();
        if(mode==CapriMischiefMode.Face)
        {
            illusionTargets=CapriMischiefIllusionPolicy.CloneTargets(exploreWork,exploreHome,dockRect,settings,pointer,mischiefRandom.Next(4),activeMischiefProfile.Count);
            if(illusionTargets.Length==0)
            { actualMischiefStatus="blocked · NO_SAFE_EXPLORATION"; return; }
        }
        else
        {
            if(scenePose!="idle" || desktopAnimations==null ||
                !CapriMischiefMotionPolicy.Safe(exploreWork,exploreHome,pointer,dockRect,settings))
            { actualMischiefStatus="blocked · IDLE_BODY_OR_SAFE_HOME_REQUIRED"; return; }
            if(kind==CapriMischiefEvent.Pose)
            {
                var clips=new System.Collections.Generic.List<string>();
                foreach(string clip in new[]{"dance","idle_blink_glitch","wake"})
                    if(desktopAnimations.HasClip(clip)) clips.Add(clip);
                if(clips.Count==0) { actualMischiefStatus="blocked · NO_POSE_ART"; return; }
                explorePoseClip=clips[mischiefRandom.Next(clips.Count)];
            }
            else
            {
                if(!CapriPhysicsActive || (!actualMischiefManual && !actualMischiefAuto))
                { actualMischiefStatus="blocked · FLOATING_BODY_OR_PERMISSION_REQUIRED"; return; }
                if(kind==CapriMischiefEvent.Hop)
                {
                    var peak=new Rectangle(CapriMischiefExplorePolicy.Hop(exploreLast,CapriMischiefExplorePolicy.HopMs/2,activeMischiefProfile.Scale(CapriMischiefExplorePolicy.HopHeight)),Size);
                    if(!CapriMischiefExplorePolicy.PathSafe(exploreWork,exploreHome,peak,pointer,dockRect,settings))
                    { actualMischiefStatus="blocked · HOP_PATH_UNSAFE"; return; }
                }
                else if(!CapriMischiefExplorePolicy.TryTravel(exploreWork,exploreHome,pointer,dockRect,settings,mischiefRandom.Next(4),out exploreTarget,activeMischiefProfile.Scale(CapriMischiefExplorePolicy.MoveDistance)))
                { actualMischiefStatus="blocked · NO_SAFE_EXPLORATION"; return; }
                capriGravity.LockFloating();
            }
        }
        actualMotionStarted=Environment.TickCount64;
        actualMischiefStatus="exploration started · "+mode+" / "+kind+(explorePoseClip.Length>0?" / "+explorePoseClip:"");
        if(!actualMischiefManual)PlayCapriSfx("explore");
        if(mode==CapriMischiefMode.Body) { UpdateAnimationCadence(); Invalidate(); }
    }
    private void TickMischiefExploreBody(long now)
    {
        string block=ActualMischiefBlock(CapriMischiefMode.Body);
        if(block.Length!=0 || scenePose!="idle" || microGlitchStartedAt>=0 ||
            Location!=exploreLast || Size!=exploreHome.Size || Screen.FromRectangle(Bounds).WorkingArea!=exploreWork)
        { EndActualMotion("cancelled · "+(block.Length!=0?block:"BODY_CHANGED")); return; }
        long elapsed=MischiefElapsed(now);
        int duration=actualMotionKind==CapriMischiefEvent.Hop ? CapriMischiefExplorePolicy.HopMs :
            actualMotionKind==CapriMischiefEvent.Pose ? CapriMischiefExplorePolicy.PoseMs : CapriMischiefExplorePolicy.MoveMs;
        var next=actualMotionKind==CapriMischiefEvent.Hop ? CapriMischiefExplorePolicy.Hop(exploreHome.Location,elapsed,activeMischiefProfile.Scale(CapriMischiefExplorePolicy.HopHeight)) :
            actualMotionKind==CapriMischiefEvent.Explore ? CapriMischiefExplorePolicy.Travel(exploreHome.Location,exploreTarget,elapsed) : Location;
        if(!CapriMischiefExplorePolicy.PathSafe(exploreWork,Bounds,new Rectangle(next,Size),Cursor.Position,ActualDockBounds(),ActualSettingsBounds()))
        { EndActualMotion("cancelled · PATH_UNSAFE"); return; }
        if(actualMotionKind!=CapriMischiefEvent.Pose) { Location=next; exploreLast=next; }
        if(elapsed>=duration) { EndActualMotion("exploration completed · "+actualMotionKind); return; }
        Invalidate();
    }
    private bool DrawMischiefExplorePose(Graphics g,long now)
    {
        if(actualMotionStarted<0 || actualMotionMode!=CapriMischiefMode.Body ||
            actualMotionKind!=CapriMischiefEvent.Pose || desktopAnimations==null || explorePoseClip.Length==0) return false;
        return desktopAnimations.Draw(g,explorePoseClip,MischiefElapsed(now),
            avatarHeight,Width,Height,flipHorizontal:AvatarWalkController.FlipStanding(lastFacingDirection));
    }
    private void TickMischiefExploreFace(long now,Bitmap image,Bitmap lips)
    {
        string block=ActualMischiefBlock(CapriMischiefMode.Face);
        if(block.Length!=0 || liveFace==null || liveFace.IsDisposed || liveFace.Bounds!=exploreHome ||
            Screen.FromRectangle(exploreHome).WorkingArea!=exploreWork)
        { EndActualMotion("cancelled · "+(block.Length!=0?block:"ANCHOR_CHANGED")); return; }
        long elapsed=MischiefElapsed(now);
        if(elapsed>=CapriMischiefExplorePolicy.EchoMs)
        { EndActualMotion("face exploration completed · anchor unchanged"); return; }
        foreach(var target in illusionTargets)
            if(!CapriMischiefMotionPolicy.ProjectionAllowed(exploreHome,target) ||
                !CapriMischiefMotionPolicy.Safe(exploreWork,target,Cursor.Position,ActualDockBounds(),ActualSettingsBounds()))
            { EndActualMotion("cancelled · EXPLORATION_UNSAFE"); return; }
        try
        {
            bool fresh=illusionSurfaces.Count==0;
            if(fresh)
                foreach(var target in illusionTargets) illusionSurfaces.Add(new CapriMischiefPeekOverlay(target));
            for(int i=0;i<illusionSurfaces.Count;i++)
            {
                var surface=illusionSurfaces[i];
                byte alpha=activeMischiefProfile.Alpha(CapriMischiefExplorePolicy.EchoAlpha(elapsed,i,illusionSurfaces.Count));
                var rect=new Rectangle(Point.Empty,surface.Size);
                if(!surface.Present(rect,g=>{g.DrawImage(image,rect);g.DrawImage(lips,rect);return true;},alpha))
                { EndActualMotion("failed · EXPLORATION_RENDER"); return; }
                if(fresh)
                {
                    if(actualMischiefManual && settingsPanel is {Visible:true,IsDisposed:false} owner) surface.Show(owner);
                    else surface.Show(this);
                }
            }
        }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or ExternalException or
            System.ComponentModel.Win32Exception or OutOfMemoryException)
        { EndActualMotion("failed · "+ex.GetType().Name); }
    }
    // Called before the existing body route advances. Never restore an old
    // position over user movement, and never cancel a route we do not own.
    private void GuardMischiefAvatarRoute()
    {
        TickActualBodyChase(Environment.TickCount64);
        if(actualMischiefBodyRoute<0) return;
        if(sceneTeleportStartedAt!=actualMischiefBodyRoute)
        { EndActualMotion("body route ended"); return; }
        string block=ActualMischiefBlock(CapriMischiefMode.Body,true);
        var destination=new Rectangle(sceneTeleportDestination,Size);
        var work=Screen.FromRectangle(destination).WorkingArea;
        var pointer=Cursor.Position;
        var avoid=new Rectangle(pointer.X-CapriMischiefLandingPolicy.PointerGap,
            pointer.Y-CapriMischiefLandingPolicy.PointerGap,65,65);
        if(block.Length==0 && (!work.Contains(destination) || destination.IntersectsWith(avoid) ||
            (dock is {Visible:true} && destination.IntersectsWith(dock.Bounds)) ||
            (settingsPanel is {Visible:true} && destination.IntersectsWith(settingsPanel.Bounds))))
            block="LANDING_CHANGED";
        if(block.Length!=0)
        {
            StopMischiefAvatarTeleport();
            actualMischiefStatus="cancelled · "+block;
        }
    }
}
