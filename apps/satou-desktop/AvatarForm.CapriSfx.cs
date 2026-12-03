using System;
namespace Satou.Desktop;
public sealed partial class AvatarForm
{
    private readonly CapriSfxPlayer capriSfx=new();
    private bool SfxBlocked(bool preview)
    {
        var c=AieLocalContext();
        return closing||!MoodSessionActive||managedPack!="capri-desktop"||pendingCharacterSwitch!=null||
            !voiceReady||c.VoiceBusy||livingVoiceId!=null||c.GestureActive||c.DesktopTaskActive||c.FocusMode||
            CompanionWindowSurfaces.ForegroundIsFullscreen()||
            (preview?settingsPanel?.Visible!=true:settingsPanel?.Visible==true);
    }
    private void TickCapriSfx()
    {
        if(capriSfx.Active)capriSfx.Tick(Environment.TickCount64,SfxBlocked(sfxPreview));
    }
    private bool sfxPreview;
    private string PlayCapriSfx(string id,bool preview=false)
    {
        if(SfxBlocked(preview))return "BLOCKED · priority";
        try
        {
            var root=FindProjectRoot();if(string.IsNullOrWhiteSpace(root))return "UNAVAILABLE";
            var p=CapriSfxPreferences.Load(root);
            if(!capriSfx.Active)sfxPreview=preview;
            return capriSfx.Play(root,p,id,Environment.TickCount64,preview);
        }
        catch(Exception){return "INVALID CONFIG · SFX OFF";}
    }
    private string SfxCommand(string command)
    {
        if(command=="sfx-stop"){capriSfx.Stop();return "STOPPED";}
        if(command=="sfx-status")return capriSfx.Status;
        if(command.StartsWith("sfx-preview:",StringComparison.Ordinal))return PlayCapriSfx(command[12..],true);
        return "INVALID";
    }
}
