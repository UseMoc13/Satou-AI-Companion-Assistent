using System;
namespace Satou.Desktop;
public sealed partial class AvatarForm
{
    private readonly CapriSfxPlayer capriSfx=new();
    private string SfxBlock(bool preview)
    {
        var c=AieLocalContext();
        if(closing||!MoodSessionActive||managedPack!="capri-desktop"||pendingCharacterSwitch!=null)return "SESSION";
        if(!voiceReady)return "VOICE_NOT_READY";
        // Desktop SFX use their own local SoundPlayer stream. Do not suppress
        // physical/transform feedback just because Capri is speaking or a
        // living dialogue is playing; these cues must remain independent of TTS.
        if(c.GestureActive||c.DesktopTaskActive)return "TASK_OR_GESTURE";
        if(c.FocusMode)return "FOCUS_MODE";
        if(CompanionWindowSurfaces.ForegroundIsFullscreen())return "FULLSCREEN";
        if(preview?settingsPanel?.Visible!=true:settingsPanel?.Visible==true)return "SETTINGS";
        return "";
    }
    private string lastSfxAttempt="No event yet";
    private string ReportSfx(string id,bool preview,string result)
    {
        if(!CapriSfxPreferences.Catalog.ContainsKey(id))return "INVALID";
        lastSfxAttempt=(preview?"Preview":"Event")+" · "+id+" · "+result;
        Program.LogDesktopLifecycle("sfx_"+id+"_"+result);
        Program.LogDesktopLifecycle("sfx_source_"+(preview?"preview":"event")+"_"+id+"_"+result);
        return result;
    }
    private void TickCapriSfx()
    {
        long now=Environment.TickCount64;
        capriSfx.Tick(now,capriSfx.Active&&SfxBlock(sfxPreview).Length!=0);
        if(!capriSfx.Active || now<sfxNextConfigCheck)return;
        sfxNextConfigCheck=now+250;
        try
        {
            var root=FindProjectRoot();
            if(string.IsNullOrWhiteSpace(root)||!capriSfx.StillAllowed(CapriSfxPreferences.Load(root)))
                capriSfx.Stop();
        }
        catch(Exception){capriSfx.Stop();}
    }
    private bool sfxPreview;
    private long sfxNextConfigCheck;
    private string PlayCapriSfx(string id,bool preview=false)
    {
        if(!CapriSfxPreferences.Catalog.ContainsKey(id))return "INVALID";
        string block=SfxBlock(preview);
        if(block.Length!=0)return ReportSfx(id,preview,"BLOCKED · "+block);
        try
        {
            var root=FindProjectRoot();if(string.IsNullOrWhiteSpace(root))return ReportSfx(id,preview,"ROOT_UNAVAILABLE");
            var p=CapriSfxPreferences.Load(root);
            string result=capriSfx.Play(root,p,id,Environment.TickCount64,preview);
            if(result.StartsWith("Playing · ",StringComparison.Ordinal) || result.StartsWith("PREPARING · ",StringComparison.Ordinal))
            {sfxPreview=preview;sfxNextConfigCheck=Environment.TickCount64+250;}
            return ReportSfx(id,preview,result);
        }
        catch(Exception){return ReportSfx(id,preview,"INVALID_CONFIG · SFX OFF");}
    }
    private string SfxCommand(string command)
    {
        if(command=="sfx-stop"){capriSfx.Stop();return "STOPPED";}
        if(command=="sfx-status")return lastSfxAttempt+"\r\nPlayer · "+capriSfx.Status;
        if(command.StartsWith("sfx-preview:",StringComparison.Ordinal))return PlayCapriSfx(command[12..],true);
        return "INVALID";
    }
}
