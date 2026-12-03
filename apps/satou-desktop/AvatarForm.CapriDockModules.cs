using System;
using System.Drawing;
using System.Linq;
using System.Windows.Forms;

namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    private CapriDockModuleForm? dockTools;
    private CapriMusicPanel? dockMusic;
    private string? dockToolsTheme;
    private void StartDockModules()
    {
        dockMusic=new CapriMusicPanel(()=>dock,()=>dockPrefs,CanShowDockModules);
    }
    private bool CanShowDockModules()
    {
        if(closing||characterName!="Capri"||packId!="capri-desktop"||
            dock is not {Visible:true,IsDisposed:false}||!dockPrefs.Modular||dockPrefs.Collapsed||
            settingsPanel?.Visible==true||pendingCharacterSwitch!=null||dragging)return false;
        var local=AieLocalContext();
        return !local.VoiceBusy&&!local.GestureActive&&!local.DesktopTaskActive&&
            !CompanionWindowSurfaces.ForegroundIsFullscreen();
    }
    private void TickDockModules()
    {
        if(!CanShowDockModules())dockTools?.Hide();
        if(dockTools is {Visible:true}&&dock!=null)
        {
            if(dockToolsTheme!=dockPrefs.Theme)
            {dockTools.ApplyPalette(DockVisualStyle.ForTheme(dockPrefs.Theme));dockToolsTheme=dockPrefs.Theme;}
            dockTools.PlaceAbove(dock,new Size(324,164));
        }
        dockMusic?.Tick(dockTools?.Visible==true);
    }
    private void DisposeDockModules()
    {
        dockTools?.Dispose();dockTools=null;
        dockMusic?.Dispose();dockMusic=null;
    }
    private void OnDockModuleAction(string action)
    {
        if(closing||characterName!="Capri"||pendingCharacterSwitch!=null)return;
        if(action=="mic")
        {
            var context=AieLocalContext();
            if(settingsPanel?.Visible==true||context.GestureActive||context.DesktopTaskActive||
                CompanionWindowSurfaces.ForegroundIsFullscreen())return;
            ToggleCapriMicrophone();return;
        }
        if(!CanShowDockModules())return;
        switch(action)
        {
            case "chat":dockTools?.Hide();OpenDockChat();break;
            case "capri-chat":dockTools?.Hide();OnDesktopShortcut("capri-chat");break;
            case "tools":ToggleDockTools();break;
            case "music":dockTools?.Hide();dockMusic?.Toggle();break;
        }
    }
    private void ToggleDockTools()
    {
        if(dock==null)return;
        if(dockTools is {Visible:true}){dockTools.Hide();return;}
        if(dockTools==null||dockTools.IsDisposed)
        {
            var panel=new CapriDockModuleForm(false);
            var grid=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=3,RowCount=3,Padding=new Padding(5)};
            for(int i=0;i<3;i++)grid.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100f/3));
            grid.RowStyles.Add(new RowStyle(SizeType.Absolute,28));
            grid.RowStyles.Add(new RowStyle(SizeType.Percent,50));grid.RowStyles.Add(new RowStyle(SizeType.Percent,50));
            var title=new Label{Text="CAPRI  /  DESKTOP TOOLS",Dock=DockStyle.Fill,TextAlign=ContentAlignment.MiddleLeft};
            grid.Controls.Add(title,0,0);grid.SetColumnSpan(title,2);
            var close=new Button{Text="×",Dock=DockStyle.Fill,AccessibleName="Tutup Tools"};
            close.Click+=(_,_)=>panel.Hide();grid.Controls.Add(close,2,0);
            var entries=new[]{("Gesture","gesture"),("PC Control","pc"),("Dikte","dictation"),
                ("Screenshot","screen"),("OCR","ocr"),("Text Finder","find")};
            for(int i=0;i<entries.Length;i++)
            {
                var entry=entries[i];
                var b=new Button{Text=entry.Item1,Dock=DockStyle.Fill,Margin=new Padding(3)};
                b.Click+=(_,_)=>{panel.Hide();OpenDockTool(entry.Item2);};
                grid.Controls.Add(b,i%3,1+i/3);
            }
            panel.Controls.Add(grid);
            panel.Deactivate+=(_,_)=>panel.Hide();
            dockTools=panel;
        }
        dockMusic?.HideTemporarily();
        dockTools.ApplyPalette(DockVisualStyle.ForTheme(dockPrefs.Theme));dockToolsTheme=dockPrefs.Theme;
        if(dockTools.PlaceAbove(dock,new Size(324,164)))
        {dockTools.Show(dock);dockTools.Activate();}
    }
    private void OpenDockTool(string action)
    {
        if(!CanShowDockModules()||chatPanel is not {IsDisposed:false}||dock==null)return;
        if(action=="pc"){OpenPcControlFromChat();return;}
        if(action=="dictation")
        {
            // Dictation is a gesture configuration, not a separate recorder.
            ShowSettingsPanel();ShowSurfaceHint("Dikte: Settings > Capri Gesture, aktifkan Dikte lalu Start dengan izin Mic.");
            return;
        }
        capriComposer?.Hide();capriHoverBar?.Hide();capriAnswerBox?.Hide();
        chatPanel.ShowChatNear(dock,owner:dock);
        if(action=="gesture"){StartCapriGestureFromPalette();return;}
        string draft=action switch{
            "screen"=>"capri, screenshot layar ini",
            "ocr"=>"capri, baca teks di layar",
            "find"=>"capri, cari tulisan ",
            _=>""};
        if(draft.Length>0)chatPanel.TryPrefillDockTool(draft);
    }
}
