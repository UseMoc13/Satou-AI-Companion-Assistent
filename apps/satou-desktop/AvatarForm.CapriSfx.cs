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
        if(c.VoiceBusy||livingVoiceId!=null)return "VOICE_BUSY";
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
        return result;
    }
    private void TickCapriSfx()
    {
        if(capriSfx.Active)capriSfx.Tick(Environment.TickCount64,SfxBlock(sfxPreview).Length!=0);
    }
    private bool sfxPreview;
    private string PlayCapriSfx(string id,bool preview=false)
    {
        if(!CapriSfxPreferences.Catalog.ContainsKey(id))return "INVALID";
        string block=SfxBlock(preview);
        if(block.Length!=0)return ReportSfx(id,preview,"BLOCKED · "+block);
        try
        {
            var root=FindProjectRoot();if(string.IsNullOrWhiteSpace(root))return ReportSfx(id,preview,"ROOT_UNAVAILABLE");
            var p=CapriSfxPreferences.Load(root);
            if(!capriSfx.Active)sfxPreview=preview;
            return ReportSfx(id,preview,capriSfx.Play(root,p,id,Environment.TickCount64,preview));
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
