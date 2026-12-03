using System;
using System.Windows.Forms;

namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    private DesktopShortcutWindow? desktopShortcuts;
    private void StartDesktopShortcuts()
    {
        try
        {
            var map=KeyboardShortcuts.Load(FindProjectRoot(),out var status);
            desktopShortcuts=new DesktopShortcutWindow(map,OnDesktopShortcut);
            Program.LogDesktopLifecycle("keyboard_shortcuts_"+(status=="Custom"?"custom":"default"));
        }
        catch(Exception){Program.LogDesktopLifecycle("keyboard_shortcuts_unavailable");}
    }
    private void OnDesktopShortcut(string action)
    {
        if(closing)return;
        if(action=="dock-toggle")
        {
            if(dock is not {IsDisposed:false})return;
            if(dock.Visible){dock.CloseDockInput();dock.Hide();dockTools?.Hide();dockMusic?.HideTemporarily();}
            else {dock.Show();RefreshDock();}
            return;
        }
        // Stops must remain available while a control session is active.
        if(action=="gesture-stop-extra"){gestureProcess.RequestShutdown();return;}
        if(action=="pc-stop"){StopPcSession();return;}
        if(pendingCharacterSwitch!=null||settingsPanel?.Visible==true)return;
        var local=AieLocalContext();
        if(local.GestureActive||local.DesktopTaskActive||local.VoiceBusy||dragging||
            CompanionWindowSurfaces.ForegroundIsFullscreen())return;
        if(action is "chat" or "capri-chat")
        {
            if(chatPanel==null||chatPanel.IsDisposed||!chatPanel.CanSwitchCharacter||
                (action=="capri-chat"&&characterName!="Capri"))return;
            dock?.CloseDockInput();
            capriAnswerBox?.Hide();capriComposer?.Hide();capriHoverBar?.Hide();
            chatPanel.ShowChatNear((Form?)dock??this,owner:dock);
            if(action=="capri-chat")chatPanel.TryPrefillCapriAddress();
            return;
        }
        switch(action)
        {
            case "all-chat":OpenAllChatPanel();break;
            case "quick-input":if(characterName=="Capri")OpenCapriQuickInput();break;
            case "tools":OpenCapriSlash();break;
            case "settings":ShowSettingsPanel();break;
            case "recall":RecallAvatar();break;
            case "hide":QuickRecallHide();break;
            case "body-face":
                if(characterName!="Capri")break;
                if(exclusiveFace)RequestBodyMode();
                else if(Visible)ShowLiveFace(CapriFacePreferences.Load(FindProjectRoot()).Payload);
                break;
            case "gesture-start":
                if(characterName=="Capri" && chatPanel is {IsDisposed:false})
                {
                    chatPanel.ShowChatNear((Form?)dock??this,owner:dock);
                    StartCapriGestureFromPalette();
                }
                break;
        }
    }
}
