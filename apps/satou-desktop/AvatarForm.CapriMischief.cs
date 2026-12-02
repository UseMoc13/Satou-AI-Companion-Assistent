using System;
using System.Drawing;
using System.Runtime.InteropServices;
using System.Windows.Forms;

namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    private readonly CapriMischiefScheduler mischief=new();
    private readonly Random mischiefRandom=new();
    private long nextMischiefSample=-1;
    private CapriMischiefCursorCue? mischiefCue;
    private string mischiefCueStatus="idle";

    [StructLayout(LayoutKind.Sequential)]
    private struct MischiefLastInput { internal uint Size, Tick; }
    [DllImport("user32.dll",EntryPoint="GetLastInputInfo")]
    [return:MarshalAs(UnmanagedType.Bool)]
    private static extern bool MischiefGetLastInput(ref MischiefLastInput info);

    // Read only elapsed time since the last input, not keys, pointer coordinates,
    // app content or interaction history. Native failure blocks the shadow lease.
    private bool MischiefQuietDesktop()
    {
        try
        {
            var info=new MischiefLastInput {Size=(uint)Marshal.SizeOf<MischiefLastInput>()};
            return CapriMischiefScheduler.InputQuiet(MischiefGetLastInput(ref info),
                unchecked((uint)Environment.TickCount),info.Tick,mischief.Tuning.IdleSeconds*1000) &&
                !CompanionWindowSurfaces.ForegroundIsFullscreen();
        }
        catch(Exception ex) when(ex is DllNotFoundException or EntryPointNotFoundException
            or System.ComponentModel.Win32Exception or ArgumentException or InvalidOperationException)
        { return false; }
    }

    private string MischiefCommand(string command)
    {
        long now=Environment.TickCount64;
        if(!MoodSessionActive) mischief.SetEnabled(false,now);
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
        if(command=="mischief-actual-status") return actualMischiefStatus;
        if(command=="mischief-visual-status") return mischiefCueStatus+(mischiefCue is {IsDisposed:false} activeCue ? " · paint="+activeCue.PaintCount : "");
        if(command=="mischief-visual-stop") { StopMischiefCue(); return "STOPPED"; }
        switch(command)
        {
            case "mischief-enable":
                if(MoodSessionActive && pendingCharacterSwitch==null)
                    mischief.SetEnabled(true,now);
                break;
            case "mischief-disable": mischief.SetEnabled(false,now); StopMischiefCue(); break;
            case "mischief-cancel": mischief.Cancel(now); StopMischiefCue(); break;
            case "mischief-status": break;
            default: return "Perintah mischief tidak dikenal.";
        }
        return mischief.Snapshot().Replace("Mischief shadow:","Mischief:").Replace("tanpa efek / aksi desktop","cursor cue AIE-06B1.1; kandidat lain shadow; tanpa aksi desktop")+"\r\nVisual="+mischiefCueStatus+(settingsPanel?.Visible==true?" · otomatis dijeda selama Settings terbuka":"");
    }
    private void TickMischief(long now)
    {
        if(!mischief.Enabled) return;
        if(!MoodSessionActive) { mischief.SetEnabled(false,now); return; }
        if(now<nextMischiefSample) return;
        nextMischiefSample=now+250;
        var current=CurrentMischiefMode();
        bool eligible=MischiefCueEligible(now,current) && settingsPanel?.Visible!=true && MischiefQuietDesktop();
        int before=mischief.Selections;
        // Only a bounded visual cue is dispatched; other events remain shadow.
        mischief.Tick(now,current,eligible,
            mischiefRandom.Next((mischief.Tuning.MaxSeconds-mischief.Tuning.MinSeconds)*1000+1),
            mischiefRandom.Next(12));
        if(mischief.Selections!=before && CapriMischiefCursorPolicy.Supports(current,mischief.Active))
            StartMischiefCue(current,mischief.Active,false);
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
        return CapriInteractionPolicy.CanPresent(CapriInteractionEvent.VisualMischief,local) &&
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
        if(cue!=null && !cue.IsDisposed) cue.Dispose();
        mischiefCueStatus="idle";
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
            var cue=new CapriMischiefCursorCue(mode,kind,Allowed);
            mischiefCue=cue;
            cue.Disposed+=(_,_)=>{
                if(mischiefCue==cue) { mischiefCue=null; mischiefCueStatus=cue.EndReason+" · paint="+cue.PaintCount; }
            };
            mischiefCueStatus=preview?"preview":"automatic";
            if(preview && settingsPanel is {Visible:true,IsDisposed:false} owner) cue.Show(owner);
            else cue.Show();
            cue.Update();
            return !cue.IsDisposed;
        }
        catch(Exception ex) when(ex is InvalidOperationException or ArgumentException or System.ComponentModel.Win32Exception)
        { StopMischiefCue(); mischiefCueStatus="render-failed: "+ex.GetType().Name; return false; }
    }

    private System.Windows.Forms.Timer? actualMischiefTimer;
    private long actualMischiefBodyRoute=-1;
    private string actualMischiefStatus="idle";

    private void StopMischiefAvatarTeleport()
    {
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
    }
    private string ActualMischiefBlock(CapriMischiefMode expected,bool routeActive=false)
    {
        string preview=MischiefPreviewBlock();
        if(preview.Length!=0) return preview;
        if(CurrentMischiefMode()!=expected || expected==CapriMischiefMode.None) return "MODE_CHANGED_OR_HIDDEN";
        var local=AieLocalContext();
        if(local.FocusMode || stayTeleport) return "MOTION_LOCK";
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
    private string QueueMischiefAvatarTeleport()
    {
        var expected=CurrentMischiefMode();
        // The button itself may be releasing a mouse click; check input again
        // at dispatch. Keep the selected representation fixed.
        string block=MischiefPreviewBlock();
        if(block.Length!=0) return block;
        if(expected==CapriMischiefMode.None) return "MODE_CHANGED_OR_HIDDEN";
        StopMischiefCue();
        var timer=new System.Windows.Forms.Timer {Interval=CapriMischiefLandingPolicy.PreviewDelayMs};
        actualMischiefTimer=timer;
        actualMischiefStatus="waiting · move mouse outside Settings";
        timer.Tick+=(_,_)=>{
            if(actualMischiefTimer!=timer) return;
            actualMischiefTimer=null;
            timer.Stop(); timer.Dispose();
            try
            {
                string guard=ActualMischiefBlock(expected);
                if(guard.Length!=0) { actualMischiefStatus="blocked · "+guard; return; }
                Point pointer=Cursor.Position;
                var work=Screen.FromPoint(pointer).WorkingArea;
                var size=expected==CapriMischiefMode.Face ? liveFace!.Size : Size;
                var dockRect=dock is {Visible:true,IsDisposed:false} ? dock.Bounds : Rectangle.Empty;
                var settingsRect=settingsPanel is {Visible:true,IsDisposed:false} ? settingsPanel.Bounds : Rectangle.Empty;
                if(!CapriMischiefLandingPolicy.TryLanding(work,size,pointer,dockRect,settingsRect,out var at))
                { actualMischiefStatus="blocked · NO_SAFE_LANDING"; return; }
                if(expected==CapriMischiefMode.Body)
                {
                    BeginRandomSceneTeleport(ambient:false,fixedDestination:at,fixedPose:"floating");
                    actualMischiefBodyRoute=sceneTeleportStartedAt;
                    actualMischiefStatus=actualMischiefBodyRoute>=0 ? "body route started" : "blocked · BODY_ROUTE_UNAVAILABLE";
                }
                else
                {
                    // Standalone floating face already has its own live renderer.
                    // Do not replace it, reparent it, or enter possessed mode.
                    liveFace!.Location=at;
                    actualMischiefStatus="face relocated";
                }
            }
            catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or System.ComponentModel.Win32Exception)
            { actualMischiefStatus="failed · "+ex.GetType().Name; }
        };
        timer.Start();
        return "QUEUED";
    }
    // Called before the existing body route advances. Never restore an old
    // position over user movement, and never cancel a route we do not own.
    private void GuardMischiefAvatarRoute()
    {
        if(actualMischiefBodyRoute<0) return;
        if(sceneTeleportStartedAt!=actualMischiefBodyRoute)
        { actualMischiefBodyRoute=-1; actualMischiefStatus="body route ended"; return; }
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
