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
        if(!MoodSessionActive) { mischief.SetEnabled(false,now); actualMischiefAuto=false; StopMischiefAvatarTeleport(); }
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
        if(command=="mischief-actual-chase") return QueueMischiefAvatarTeleport(CapriMischiefEvent.CursorChase);
        if(command=="mischief-actual-auto-status") return actualMischiefAuto?"ON":"OFF";
        if(command=="mischief-actual-auto-on") { if(!MoodSessionActive) return "CAPRI_INACTIVE"; actualMischiefAuto=true; return "ON"; }
        if(command=="mischief-actual-auto-off") { actualMischiefAuto=false; StopMischiefAvatarTeleport(); return "OFF"; }
        if(command=="mischief-actual-status") return actualMischiefStatus;
        if(command=="mischief-visual-status") return mischiefCueStatus+(mischiefCue is {IsDisposed:false} activeCue ? " · paint="+activeCue.PaintCount : "");
        if(command=="mischief-visual-stop") { StopMischiefCue(); return "STOPPED"; }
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
        return mischief.Snapshot().Replace("Mischief shadow:","Mischief:").Replace("tanpa efek / aksi desktop","cursor AIE-06B fixed face anchor; kandidat lain shadow; tanpa aksi desktop")+"\r\nActual="+actualMischiefStatus+" · auto movement="+(actualMischiefAuto?"ON":"OFF")+"\r\nVisual="+mischiefCueStatus+(settingsPanel?.Visible==true?" · otomatis dijeda selama Settings terbuka":"");
    }
    private void TickMischief(long now)
    {
        if(!mischief.Enabled) return;
        if(!MoodSessionActive) { mischief.SetEnabled(false,now); actualMischiefAuto=false; StopMischiefAvatarTeleport(); return; }
        if(actualMischiefBodyRoute>=0 || actualMotionStarted>=0 || actualMischiefTimer!=null) return;
        if(now<nextMischiefSample) return;
        nextMischiefSample=now+250;
        var current=CurrentMischiefMode();
        bool eligible=MischiefCueEligible(now,current) && settingsPanel?.Visible!=true && MischiefQuietDesktop();
        int before=mischief.Selections;
        // Cursor events use the explicit session opt-in; other events remain shadow.
        mischief.Tick(now,current,eligible,
            mischiefRandom.Next((mischief.Tuning.MaxSeconds-mischief.Tuning.MinSeconds)*1000+1),
            mischiefRandom.Next(12));
        if(mischief.Selections!=before && CapriMischiefCursorPolicy.Supports(current,mischief.Active))
        {
            if(actualMischiefAuto) StartActualMischief(current,mischief.Active,false);
            else StartMischiefCue(current,mischief.Active,false);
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
    private bool actualMischiefAuto, actualMischiefManual=true;
    private long actualMotionStarted=-1;
    private CapriMischiefEvent actualMotionKind;
    private CapriMischiefMode actualMotionMode;
    private Point actualFaceDestination;
    private Rectangle actualFaceAnchor;
    private CapriLiveFaceOverlay? actualFaceProjection;
    private string actualMischiefStatus="idle";

    private void StopMischiefAvatarTeleport()
    {
        bool owned=actualMischiefBodyRoute>=0 || actualMotionStarted>=0;
        bool wasChase=actualMotionStarted>=0 && actualMotionMode==CapriMischiefMode.Body;
        actualMotionStarted=-1;
        var projection=actualFaceProjection;
        actualFaceProjection=null;
        if(projection!=null) projection.Dispose();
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
            !CapriMischiefMotionPolicy.AutoAllowed(mischief.Enabled && actualMischiefAuto,settingsPanel?.Visible==true,MischiefQuietDesktop(),mischief.Active==actualMotionKind && Environment.TickCount64<mischief.ActiveUntil)) return "AUTO_GUARD";
        if(CompanionWindowSurfaces.ForegroundIsFullscreen()) return "FULLSCREEN";
        if(chatPanel?.Visible==true || capriComposer?.Visible==true || capriAnswerBox?.Visible==true || radialMenu?.Visible==true) return "LOCAL_UI_BUSY";
        if(CurrentMischiefMode()!=expected || expected==CapriMischiefMode.None) return "MODE_CHANGED_OR_HIDDEN";
        var local=AieLocalContext();
        if(local.FocusMode || stayTeleport || (actualMotionKind==CapriMischiefEvent.CursorChase && stayWalking)) return "MOTION_LOCK";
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
    private string QueueMischiefAvatarTeleport(CapriMischiefEvent kind=CapriMischiefEvent.CursorTeleport)
    {
        var expected=CurrentMischiefMode();
        // The button itself may be releasing a mouse click; check input again
        // at dispatch. Keep the selected representation fixed.
        string block=MischiefPreviewBlock();
        if(block.Length!=0) return block;
        if(expected==CapriMischiefMode.None) return "MODE_CHANGED_OR_HIDDEN";
        if(!CapriMischiefCursorPolicy.Supports(expected,kind)) return "UNSUPPORTED";
        StopMischiefCue();
        var timer=new System.Windows.Forms.Timer {Interval=CapriMischiefLandingPolicy.PreviewDelayMs};
        actualMischiefTimer=timer;
        actualMischiefStatus="waiting · move mouse outside Settings";
        timer.Tick+=(_,_)=>{
            if(actualMischiefTimer!=timer) return;
            actualMischiefTimer=null;
            timer.Stop(); timer.Dispose();
            StartActualMischief(expected,kind,true);
        };
        timer.Start();
        return "QUEUED";
    }
    private Rectangle ActualDockBounds()=>dock is {Visible:true,IsDisposed:false} ? dock.Bounds : Rectangle.Empty;
    private Rectangle ActualSettingsBounds()=>settingsPanel is {Visible:true,IsDisposed:false} ? settingsPanel.Bounds : Rectangle.Empty;
    private void StartActualMischief(CapriMischiefMode expected,CapriMischiefEvent kind,bool manual)
    {
        actualMischiefManual=manual;
        actualMotionKind=kind;
        actualMotionMode=expected;
        try
        {
            string guard=ActualMischiefBlock(expected);
            if(guard.Length!=0) { actualMischiefStatus="blocked · "+guard; return; }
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
                UpdateAnimationCadence();
            }
            else if(expected==CapriMischiefMode.Body)
            {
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
    }
    private void EndActualMotion(string reason)
    {
        StopMischiefAvatarTeleport();
        actualMischiefStatus=reason;
    }
    private void TickActualBodyChase(long now)
    {
        if(actualMotionStarted<0 || actualMotionMode!=CapriMischiefMode.Body) return;
        string block=ActualMischiefBlock(CapriMischiefMode.Body);
        if(block.Length!=0 || scenePose!="idle" || microGlitchStartedAt>=0)
        { EndActualMotion("cancelled · "+(block.Length!=0?block:"POSE_BUSY")); return; }
        if(now-actualMotionStarted>=CapriMischiefMotionPolicy.ChaseMs)
        { EndActualMotion("body chase completed"); return; }
        Point pointer=Cursor.Position;
        var work=Screen.FromPoint(pointer).WorkingArea;
        if(!work.Contains(Bounds) || !CapriMischiefLandingPolicy.TryLanding(work,Size,pointer,ActualDockBounds(),ActualSettingsBounds(),out var at))
        { EndActualMotion("cancelled · NO_SAFE_LANDING"); return; }
        var next=CapriMischiefMotionPolicy.Step(Location,at,12);
        if(!CapriMischiefMotionPolicy.Safe(work,new Rectangle(next,Size),pointer,ActualDockBounds(),ActualSettingsBounds()))
        { EndActualMotion("cancelled · PATH_BLOCKED"); return; }
        Location=next;
    }
    // Only the detached projection owns a temporary location. The live face
    // remains at its configured bounds even during cancellation or rendering failure.
    private byte ActualMischiefFaceAlpha(long now,byte normal,Bitmap image,Bitmap lips)
    {
        if(actualMotionStarted<0 || actualMotionMode!=CapriMischiefMode.Face) return normal;
        string block=ActualMischiefBlock(CapriMischiefMode.Face);
        if(block.Length!=0 || liveFace==null || liveFace.IsDisposed || liveFace.Bounds!=actualFaceAnchor)
        { EndActualMotion("cancelled · "+(block.Length!=0?block:"ANCHOR_CHANGED")); return normal; }
        long elapsed=now-actualMotionStarted;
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
            if(!actualFaceProjection.Present(image,lips,Math.Min(normal,echoAlpha)))
            { EndActualMotion("failed · PROJECTION_RENDER"); return normal; }
            return Math.Min(normal,homeAlpha);
        }
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or System.ComponentModel.Win32Exception
            or ExternalException or OutOfMemoryException)
        { EndActualMotion("failed · "+ex.GetType().Name); return normal; }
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
