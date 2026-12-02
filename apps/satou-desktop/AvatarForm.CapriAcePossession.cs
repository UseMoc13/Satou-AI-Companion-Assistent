using System;
using System.Linq;

namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    private CapriAceWindow[] aceWindowList=Array.Empty<CapriAceWindow>();
    private long aceWindowListAt=-1,acePossessionDeadline=-1;
    private CapriAceWindow? acePossessionPending,acePossessionAttaching;
    private string acePossessionStatus="IDLE";
    private string AceWindowList()
    {
        aceWindowList=CompanionWindowSurfaces.AceWindows(out bool complete);
        aceWindowListAt=Environment.TickCount64;
        if(aceWindowList.Length==0)return "Tidak ada jendela yang memenuhi syarat.";
        return (complete?"TARGET LIST":"TARGET LIST · terbatas")+" (60 detik)\r\n"+
            string.Join("\r\n",aceWindowList.Select((w,i)=>$"{i+1}. {w.App} · {w.Bounds.Width}×{w.Bounds.Height} · ({w.Bounds.X},{w.Bounds.Y})"))+
            "\r\nPilih: Capri, rasuki nomor 1.";
    }
    private void CancelAcePossession(string reason)
    {
        if(acePossessionPending.HasValue || acePossessionAttaching.HasValue)
            acePossessionStatus="CANCELLED · "+reason;
        if(acePossessionPending.HasValue || acePossessionAttaching.HasValue) acePriorityUntil=-1;
        acePossessionPending=acePossessionAttaching=null;acePossessionDeadline=-1;
    }
    private void AbortAcePossession(string reason)
    {
        var owned=acePossessionAttaching;
        CancelAcePossession(reason);
        if(owned.HasValue && possessionTarget==owned.Value.Handle &&
            possessionPid==owned.Value.Pid && possessionThread==owned.Value.Thread &&
            possessionEntering && liveFace is {IsDisposed:false})
            ReleasePossessionToFace("entry-cancelled");
    }
    private string ExecuteAcePossession(string wire,string source)
    {
        string Finish(string result){aceLastResult=wire+" · "+source+" · "+result;return result;}
        if(!CapriAcePossessionPolicy.TryWire(wire))return Finish("INVALID");
        if(!MoodSessionActive || closing || pendingCharacterSwitch!=null)return Finish("BLOCKED · CAPRI_INACTIVE");
        if(!aceEnabled)return Finish("BLOCKED · CONTROL_OFF");
        if(wire=="possess-list")return AceWindowList();
        if(wire=="possess-active")return ExecuteAvatarCommand("possess",source);
        if(acePossessionPending.HasValue || acePossessionAttaching.HasValue)return Finish("BLOCKED · SELECTION_ACTIVE");
        var mode=AceMode();
        if(mode==CapriAvatarCommandMode.Possessed)return Finish("BLOCKED · lepaskan possession dahulu; transfer di ACE-04B.");
        if(mode is not (CapriAvatarCommandMode.Body or CapriAvatarCommandMode.Face) || AceBusy() || aceBodyPlan!=null)
            return Finish("BLOCKED · MODE_OR_ACTIVITY");
        CapriAceWindow candidate;
        if(wire.StartsWith("possess-index:",StringComparison.Ordinal))
        {
            int index=int.Parse(wire[14..])-1;
            if(!CapriAcePossessionPolicy.ListFresh(Environment.TickCount64,aceWindowListAt) || index>=aceWindowList.Length)
                return Finish("BLOCKED · daftar kedaluwarsa/tidak valid. Minta daftar jendela lagi.");
            candidate=aceWindowList[index];
        }
        else
        {
            var list=CompanionWindowSurfaces.AceWindows(out bool complete);
            var matches=CapriAcePossessionPolicy.Matches(list,wire[12..]);
            if(!complete || matches.Length!=1)
            {
                aceWindowList=list;aceWindowListAt=Environment.TickCount64;
                if(matches.Length==0 && complete)return Finish("NOT_FOUND · aplikasi belum terbuka atau tidak eligible.");
                return Finish("AMBIGUOUS · pilih nomor dari daftar lokal.\r\n"+
                    string.Join("\r\n",list.Select((w,i)=>$"{i+1}. {w.App} · {w.Bounds.Width}×{w.Bounds.Height} · ({w.Bounds.X},{w.Bounds.Y})")));
            }
            candidate=list[matches[0]];
        }
        if(!CompanionWindowSurfaces.TryAceWindow(candidate.Handle,out var current) || !CapriAcePossessionPolicy.Same(candidate,current))
            return Finish("BLOCKED · TARGET_CHANGED");
        ClearAceFace("POSSESSION_SELECTION");mischief.Cancel(Environment.TickCount64,"ace-possession");StopMischiefCue();
        if(mode==CapriAvatarCommandMode.Body)
        {
            ShowLiveFace(CapriFacePreferences.Load(FindProjectRoot()).Payload);
            if(!exclusiveFace)return Finish("NOT_STARTED · transformasi Face gagal.");
        }
        acePossessionPending=current;acePossessionDeadline=Environment.TickCount64+CapriAcePossessionPolicy.SelectionTimeoutMs;
        acePossessionStatus="PENDING · "+current.App+" · tunggu Face siap / tampilkan target.";
        acePriorityUntil=acePossessionDeadline;
        return Finish(acePossessionStatus);
    }
    private void TickAcePossession()
    {
        if(!acePossessionPending.HasValue && !acePossessionAttaching.HasValue)return;
        long now=Environment.TickCount64;
        if(!aceEnabled || !MoodSessionActive || closing || pendingCharacterSwitch!=null || now>=acePossessionDeadline)
        {CancelAcePossession("SESSION_OR_TIMEOUT");return;}
        if(acePossessionAttaching is { } attached)
        {
            if(possessionTarget!=attached.Handle || possessionPid!=attached.Pid || possessionThread!=attached.Thread)
            {CancelAcePossession("TARGET_LOST");return;}
            if(!possessionEntering && possessionFxStarted<0 && possessionTravel==null && liveFace is {Visible:true,IsDisposed:false})
            {
                acePossessionStatus="ATTACHED · "+attached.App;aceLastResult=acePossessionStatus;
                acePossessionAttaching=null;acePossessionDeadline=-1;acePriorityUntil=now+1000;
            }
            return;
        }
        var context=AieLocalContext();
        if(context.VoiceBusy || context.GestureActive || context.DesktopTaskActive || context.Dragging || context.FocusMode ||
            headPatPulse.Active || patEscape || modeReturning || !exclusiveFace || liveFace==null ||
            CompanionWindowSurfaces.ForegroundIsFullscreen())
        {CancelAcePossession("ACTIVITY_CHANGED");return;}
        var target=acePossessionPending!.Value;
        if(!CompanionWindowSurfaces.TryAceWindow(target.Handle,out var current) || !CapriAcePossessionPolicy.Same(target,current))
        {CancelAcePossession("TARGET_CHANGED");return;}
        if(!modeBodyCleared || now-modeStartedAt<modeOptions.TotalMs || !liveFace.Visible)return;
        if(possessionTarget!=IntPtr.Zero || possessionSelectAt>=0 || possessionReleaseAt>=0 || possessionFxStarted>=0)
        {CancelAcePossession("OTHER_POSSESSION");return;}
        if(!CanShowLiveFace()) {CancelAcePossession("BUSY");return;}
        if(!PossessionBounds(current.Bounds,out var destination))
        {CancelAcePossession("NO_SAFE_BOUNDS");return;}
        if(CompanionWindowSurfaces.RestOcclusionRects(current.Handle,destination).Length!=0)
        {acePossessionStatus="WAITING · tampilkan "+current.App+" agar target tidak tertutup.";return;}
        acePossessionPending=null;acePossessionAttaching=current;
        acePossessionDeadline=now+CapriAcePossessionPolicy.SelectionTimeoutMs;
        acePriorityUntil=acePossessionDeadline;
        acePossessionStatus="ATTACHING · "+current.App;
        AttachPossession(current.Handle,current.Pid,current.Thread,destination,now);
    }
}
