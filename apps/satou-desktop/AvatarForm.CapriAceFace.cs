using System;

namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    private CapriLiveEyeFrames? aceFaceCache,aceFaceWink;
    private int aceFaceOffset,aceFaceBaseEye,aceFaceBaseMouth,aceFaceEye,aceFaceMouth;
    private bool aceFaceFlip,aceFacePanel,aceFaceDirty,aceFacePresented;
    private long aceFaceStart=-1;
    private CapriAceFaceCommand aceFaceCommand;
    private string aceFaceId="";
    private bool AceFaceSafe()
    {
        return aceEnabled && MoodSessionActive && !closing && pendingCharacterSwitch==null &&
            AceMode()==CapriAvatarCommandMode.Face && !AceBusy() &&
            voicePhase=="idle" && !patEscape && patHintUntil<=Environment.TickCount64 &&
            livePatPressAt<0;
    }
    private CapriAceFaceFrame AceFaceFrame(long now)=>aceFaceCache==null?default:
        new CapriAceFaceFrame(aceFaceCommand.Effect,now-aceFaceStart,aceFaceCommand.Duration);
    private void ClearAceFace(string reason)
    {
        if(aceFaceCache==null && aceFaceWink==null)return;
        aceFaceCache?.Dispose();aceFaceCache=null;aceFaceWink?.Dispose();aceFaceWink=null;
        aceFaceDirty=true;aceFaceStart=-1;
        aceLastResult=aceFaceId+" · "+reason;
        aceFaceId="";aceFacePresented=false;
    }
    private void TickAceFace(long now)
    {
        if(aceFaceCache==null)return;
        if(!AceFaceSafe()){ClearAceFace("INTERRUPTED");return;}
        if(!AceFaceFrame(now).Active)ClearAceFace(aceFacePresented?"COMPLETED":"NOT_PRESENTED");
    }
    private string ExecuteAceFace(CapriAceFaceCommand cmd,string source)
    {
        string block=CapriAceFacePolicy.Block(aceEnabled,MoodSessionActive && pendingCharacterSwitch==null && !closing,
            AceMode()==CapriAvatarCommandMode.Face,AceFaceSafe());
        if(block.Length>0)return "BLOCKED · "+block;
        if(cmd.Id=="face-reset"){ClearAceFace("RESET");acePriorityUntil=-1;if(source!="living")PlayCapriSfx("face-reset");return "RESET · ekspresi asli dipulihkan.";}
        if(liveFace==null)return "BLOCKED · FACE_UNAVAILABLE";
        var pair=CapriAceFacePolicy.Pair(cmd,aceFaceBaseEye,aceFaceBaseMouth,aceFaceFlip);
        if(!CapriFaceExpressionPolicy.TryPair(pair.Eye,pair.Mouth,out _,out _))return "INVALID · aset.";
        var cache=CapriLiveEyeFrames.TryCreate(FindProjectRoot(),pair.Eye,pair.Mouth,aceFaceOffset,aceFaceFlip,aceFacePanel,false,false,"off",liveFace.Size,exact:true);
        if(cache==null)return "NOT_STARTED · aset wajah.";
        CapriLiveEyeFrames? wink=null;
        if(cmd.Effect=="wink")
        {
            wink=CapriLiveEyeFrames.TryCreate(FindProjectRoot(),CapriFaceExpressionPolicy.BlinkEye,pair.Mouth,aceFaceOffset,aceFaceFlip,aceFacePanel,false,false,"off",liveFace.Size,exact:true);
            if(wink==null){cache.Dispose();return "NOT_STARTED · aset wink.";}
        }
        ClearAceFace("REPLACED");
        mischief.Cancel(Environment.TickCount64,"face-command");StopMischiefCue();
        aceFaceCache=cache;aceFaceWink=wink;aceFaceCommand=cmd;aceFaceId=cmd.Id;
        aceFaceEye=pair.Eye;aceFaceMouth=pair.Mouth;aceFaceStart=Environment.TickCount64;
        aceFaceDirty=true;aceFacePresented=false;acePriorityUntil=aceFaceStart+cmd.Duration+250;
        aceLastResult=cmd.Id+" · "+source+" · STARTED";
        if(source!="living")PlayCapriSfx(cmd.Id);
        return aceLastResult;
    }
}
