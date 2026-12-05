using System;
using System.Drawing;
using System.Linq;
using System.Windows.Forms;

namespace Satou.Desktop;

public sealed partial class AvatarForm
{
    private CapriDockModuleForm? dockTools;
    private CapriMusicPanel? dockMusic;
    private CapriMusicNotes? musicNotes;
    private string musicEnjoymentMode="";
    private long musicEnjoymentStarted;
    private string CurrentMusicEnjoyment()
    {
        bool blocked=closing||exclusiveFace||!Visible||Opacity<.1||!companionEnabled||
            packId!="capri-desktop"||desktopAnimations==null||motionMode=="static"||
            voicePhase!="idle"||dragging||walk.Active||walkSettleStartedAt>=0||
            capriGravity.Falling||transit.Active||dockExit.Active||sceneTeleportStartedAt>=0||
            restOcclusionPaused||restVisualSuppressed||settingsPanel?.Visible==true||
            DockToolsOwnsSurface||headPatPulse.Active||headPatPressAt>=0||
            MischiefOwners()!=0||AcePriority(Environment.TickCount64)||
            behavior.IsCapriPlayfulActive(Environment.TickCount64);
        return CapriMusicEnjoymentPolicy.Mode(dockPrefs.MusicAvatarEnjoyment,
            dockMusic?.IsExpandedSurfaceVisible==true&&dockMusic.IsPlaying,blocked,sceneSeated,scenePose,
            CapriPhysicsActive&&capriGravity.Floating,
            desktopAnimations?.HasClip("perch_music")==true);
    }
    private void TickMusicEnjoyment()
    {
        string mode=CurrentMusicEnjoyment();
        if(mode.Length>0)
        {
            // Playback owns the cosmetic animation, even if a glitch was
            // already running when playback began.
            microGlitchStartedAt=restBlinkStartedAt=-1;
            microGlitchClip="";
            nextMicroGlitchAt=nextIdleGlitchAt=nextRestBlinkAt=long.MaxValue;
        }
        if(mode==musicEnjoymentMode)return;
        musicEnjoymentMode=mode;musicEnjoymentStarted=Environment.TickCount64;
        UpdateAnimationCadence();Invalidate();
    }
    private void DrawMusicNotes(Graphics g,long now,string mode)
    {
        if(!dockPrefs.MusicAvatarNotes||mode.Length==0||musicNotes==null)return;
        var body=HoverVisualBounds();
        if(body==Bounds||body.IsEmpty)
            body=new Rectangle(Left+Width/3,Top+Math.Max(0,Height-avatarHeight-7),Width/3,avatarHeight);
        body.Offset(-Left,-Top);
        try{musicNotes.Draw(g,body,ClientSize,Math.Max(0,now-musicEnjoymentStarted));}
        catch(Exception ex) when(ex is ArgumentException or InvalidOperationException or
            OutOfMemoryException or System.Runtime.InteropServices.ExternalException)
        {
            // Optional art may fail independently; body and voice remain live.
            musicNotes.Dispose();musicNotes=null;
        }
    }
    private string? dockToolsTheme;
    private bool openingDockTools;
    private bool DockToolsOwnsSurface =>
        openingDockTools ||
        dockTools is {Visible:true,IsDisposed:false} ||
        (capriCommandPresets is {IsDisposed:false} presets &&
            (presets.Visible || presets.EditorOpen));
    private long lastNativeCaptureSeen=-1;
    private bool ScreenCaptureOwnsSurface
    {
        get
        {
            if(cuiScreenId!=null&&Environment.TickCount64<cuiScreenExpires)return true;
            long now=Environment.TickCount64;
            if(CompanionWindowSurfaces.ForegroundIsScreenCapture())
            {lastNativeCaptureSeen=now;return true;}
            // Snipping foreground can briefly disappear during transition.
            return lastNativeCaptureSeen>=0&&now-lastNativeCaptureSeen<650;
        }
    }
    private long musicFullscreenSince=-1;
    private bool CanKeepMusicOverlay()
    {
        if(!CanUseDockModules(true,true,checkFullscreen:false)){musicFullscreenSince=-1;return false;}
        if(!CompanionWindowSurfaces.ForegroundCoversPhysicalDisplay())
        {musicFullscreenSince=-1;return true;}
        long now=Environment.TickCount64;
        if(musicFullscreenSince<0)musicFullscreenSince=now;
        return now-musicFullscreenSince<600;
    }
    private void StartDockModules()
    {
        dockMusic=new CapriMusicPanel(()=>dock,()=>dockPrefs,
            CanKeepMusicOverlay,CanShowDockModules,()=>ScreenCaptureOwnsSurface,
            ()=>chatPanel is {Visible:true,IsDisposed:false}&&
                chatPanel.AttachmentParent!=dockMusic?.Surface?chatPanel:null,
            ()=>{chatPanel?.FollowDockAttachment();FollowDockSeat();TickMusicEnjoyment();});
        chatPanel?.BindMusicSnapTarget(()=>dockMusic?.AttachmentParent==chatPanel?null:dockMusic?.VisibleSurface);
        dock?.BindDockInput(SubmitDockInline,FindProjectRoot());
    }
    private bool CanShowDockModules()=>CanUseDockModules(false);
    private bool CanUseDockModules(bool allowVoiceBusy,bool allowAvatarDrag=false,bool checkFullscreen=true)
    {
        if(closing||characterName!="Capri"||packId!="capri-desktop"||
            dock is not {Visible:true,IsDisposed:false}||!dockPrefs.Modular||dockPrefs.Collapsed||
            settingsPanel?.Visible==true||pendingCharacterSwitch!=null||(!allowAvatarDrag&&dragging))return false;
        var local=AieLocalContext();
        return (allowVoiceBusy||!local.VoiceBusy)&&!local.GestureActive&&!local.DesktopTaskActive&&
            (!checkFullscreen||!CompanionWindowSurfaces.ForegroundIsFullscreen());
    }
    private void TickDockModules()
    {
        bool available=CanShowDockModules();
        if(!available)dockTools?.Hide();
        // Presets are dock-owned and must survive Capri being hovered or
        // dragged while seated. Other activity/permission gates still close it.
        if(!CanKeepCommandPresets())capriCommandPresets?.Hide();
        // Keep the selected input layout during ordinary replies. Other
        // desktop/gesture/modal activities still close it and preserve drafts.
        if(!CanUseDockModules(true)||chatPanel?.Visible==true)dock?.CloseDockInput();
        dock?.SetDockInputAvailable(available&&chatPanel is {IsDisposed:false,Visible:false}&&chatPanel.CanSwitchCharacter);
        if(dockTools is {Visible:true}&&dock!=null)
        {
            if(dockToolsTheme!=dockPrefs.Theme)
            {dockTools.ApplyPalette(DockVisualStyle.ForTheme(dockPrefs.Theme));dockToolsTheme=dockPrefs.Theme;}
            if(!dockTools.PlaceAbove(dock,new Size(354,232)))dockTools.Hide();
        }
        if(capriCommandPresets is {Visible:true}&&dock!=null)
        {
            if(capriCommandPresetsTheme!=dockPrefs.Theme)
            {
                capriCommandPresets.ApplyPalette(dockPrefs.Theme);
                capriCommandPresetsTheme=dockPrefs.Theme;
            }
            if(!capriCommandPresets.PlaceAboveDock(dock,TopMost))
                capriCommandPresets.Hide();
        }
        dockMusic?.Tick(dockTools?.Visible==true||capriCommandPresets?.Visible==true);
        TickMusicEnjoyment();
    }
    private void DisposeDockModules()
    {
        dockTools?.Dispose();dockTools=null;
        capriCommandPresets?.Dispose();capriCommandPresets=null;
        dockMusic?.Dispose();dockMusic=null;
        musicNotes?.Dispose();musicNotes=null;musicEnjoymentMode="";
    }
    private void OnDockModuleAction(string action)
    {
        if(closing||characterName!="Capri"||pendingCharacterSwitch!=null)return;
        if(dock==null)return;
        if(!CanShowDockModules())return;
        switch(action)
        {
            case "chat":
            case "capri-chat":
                dockTools?.Hide();
                capriCommandPresets?.Hide();
                if(dock.InlineChatMode)ShowDockInput(action=="capri-chat");
                else if (chatPanel is { IsDisposed: false, CanSwitchCharacter: true } panel)
                {
                    OpenDockChat();
                    if (panel.Visible)
                    {
                        if (action == "capri-chat") panel.TryPrefillCapriAddress();
                        else panel.ClearUnusedDockAddress();
                    }
                }
                break;
            case "command-presets":
                dock.CloseDockInput();
                dockTools?.Hide();
                ToggleCapriCommandPresets();
                break;
            case "tools":
                dock.CloseDockInput();
                capriCommandPresets?.Hide();
                ToggleDockTools();
                break;
            case "music-toggle":
                dockTools?.Hide();
                capriCommandPresets?.Hide();
                dockMusic?.Toggle();
                break;
        }
    }
    // Only the two explicit local UI surfaces are seat targets, never a
    // desktop tool dialog, settings window, or arbitrary own-process HWND.
    private Form? dockSeatOverlay;
    private Form? DockSeatSupport => dockSeatOverlay ?? dock;
    private System.Collections.Generic.IEnumerable<Form> DockOverlaySeats()
    {
        if(DockToolsOwnsSurface)yield break;
        if(chatPanel is {Visible:true,IsDisposed:false})yield return chatPanel;
        if(dockMusic?.VisibleSurface is Form music)yield return music;
    }
    private bool TryOverlaySeatOnRelease(Point pointer,long now)
    {
        var screen=Screen.FromPoint(pointer);
        int center=Left+Width/2,feet=Top+Height-7;
        var body=CapriLandingGeometry.VisibleBody(Bounds,avatarHeight);
        var candidates=DockOverlaySeats().Where(f=>f.Bounds.IntersectsWith(screen.Bounds))
            .Select(f=>(Surface:f,Distance:CompanionScenePolicy.DropLedgeDistance(f.Bounds,center,feet,pointer)))
            .Where(x=>x.Distance!=int.MaxValue&&
                Math.Min(body.Right,x.Surface.Right)-Math.Max(body.Left,x.Surface.Left)>=8)
            .OrderBy(x=>x.Distance);
        foreach(var item in candidates)
        {
            if(!CapriLandingGeometry.TrySeat(item.Surface.Bounds,screen.Bounds,Size,
                PoseHeight("perch"),center,out Point placement))continue;
            capriGravity.Land();
            SetScenePose("perch",seated:true,target:placement,onDock:true);
            if(!sceneSeated||scenePose!="perch")return false;
            SetOverlaySeat(item.Surface,now);
            return true;
        }
        return false;
    }
    private void SetOverlaySeat(Form surface,long now)
    {
        dockSeatOverlay=surface;
        dockSeatLocalX=CapriDockSeatPolicy.LocalCenterX(surface.Bounds,Location,Width);
        dockSeatPreviousBounds=surface.Bounds;
        dockSeatLastMovedAt=-1;
        MarkPhysicsSeat(now);
        nextSurfaceCheck=now+140;
        EnsureTopmost(force:true);
    }
    private void ShowDockInput(bool addressed)
    {
        if(dock==null||chatPanel is not {IsDisposed:false}||!chatPanel.CanSwitchCharacter)return;
        dockTools?.Hide();capriCommandPresets?.Hide();chatPanel.Hide();capriComposer?.Hide();capriAnswerBox?.Hide();capriHoverBar?.Hide();
        dock.SetDockInputAvailable(true);
        dock.OpenDockInput(addressed);
    }
    private bool SubmitDockInline(string text)
    {
        if(!CanShowDockModules()||chatPanel is not {IsDisposed:false,Visible:false}||
            !chatPanel.CanSwitchCharacter)return false;
        return SubmitCapriQuick(text,true);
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
                var b=new CapriDockToolTile(entry.Item1,entry.Item2){Dock=DockStyle.Fill,Margin=new Padding(4)};
                b.Click+=(_,_)=>{panel.Hide();OpenDockTool(entry.Item2);};
                grid.Controls.Add(b,i%3,1+i/3);
            }
            panel.Controls.Add(grid);
            panel.Deactivate+=(_,_)=>panel.Hide();
            panel.VisibleChanged+=(_,_)=>{
                if(panel.Visible||closing||IsDisposed||!IsHandleCreated)return;
                // Let the popup's own Hide/Deactivate finish before restoring
                // the avatar z-order, once rather than on every panel tick.
                BeginInvoke((Action)(()=>{
                    if(!closing&&!IsDisposed&&!DockToolsOwnsSurface)
                        EnsureTopmost(force:true);
                }));
            };
            dockTools=panel;
        }
        openingDockTools=true;
        try
        {
            // The hover strip and answer popup must not compete with the
            // interactive grid. This does not stop the avatar or its animation.
            capriHoverBar?.Hide();capriComposer?.Hide();capriAnswerBox?.Hide();
            dockMusic?.HideTemporarily();
            dockTools.ApplyPalette(DockVisualStyle.ForTheme(dockPrefs.Theme));dockToolsTheme=dockPrefs.Theme;
            if(dockTools.PlaceAbove(dock,new Size(354,232)))
            {dockTools.Show(dock);dockTools.Activate();}
        }
        finally{openingDockTools=false;}
    }
    private void OpenDockTool(string action)
    {
        if(!CanShowDockModules()||dock==null)return;
        if(action=="pc")
        {
            if(MessageBox.Show(dock,"Mulai sesi PC read-only? Tidak memberi izin klik atau ketik; setiap tool tetap membutuhkan izin sendiri.",
                "Capri · Persetujuan PC",MessageBoxButtons.YesNo,MessageBoxIcon.Question,MessageBoxDefaultButton.Button2)==DialogResult.Yes&&CanShowDockModules())
                ShowSurfaceHint(StartPcSession(true));
            return;
        }
        if(action is "gesture" or "dictation")
        {
            var root=FindProjectRoot();
            var stored=CapriGesturePreferences.Load(root);
            if(action=="dictation")
            {
                stored=stored with{DictationEnabled=true};
                if(!stored.Valid){ShowSettingsPanel();ShowSurfaceHint("Atur pose Dikte yang valid terlebih dahulu di Settings Gesture.");return;}
            }
            string result=CapriGestureStartFlow.PromptAndStart(dock,stored,SettingsVisualTheme.ForPack(packId),save:null,
                start:(prefs,consent)=>CanShowDockModules()?StartGestureWithMicConsent(root,prefs,consent):"Aktivitas berubah; sesi dibatalkan.");
            ShowSurfaceHint(result);return;
        }
        string query="";
        if(action=="find")
        {
            using var dialog=new Form{Text="Capri · Text Finder",FormBorderStyle=FormBorderStyle.FixedDialog,
                StartPosition=FormStartPosition.CenterParent,ClientSize=new Size(320,112),MinimizeBox=false,MaximizeBox=false,ShowInTaskbar=false};
            var input=new TextBox{Left=12,Top=12,Width=294,MaxLength=80};
            var ok=new Button{Text="Cari",Left=214,Top=48,Width=92,DialogResult=DialogResult.OK};
            var cancel=new Button{Text="Batal",Left=116,Top=48,Width=92,DialogResult=DialogResult.Cancel};
            dialog.Controls.AddRange(new Control[]{input,ok,cancel});dialog.AcceptButton=ok;dialog.CancelButton=cancel;
            if(dialog.ShowDialog(dock)!=DialogResult.OK)return;
            query=input.Text.Trim();
            if(query.Length<2)return;
        }
        if(!CanShowDockModules())return;
        string command=action switch{"screen"=>"capri, screenshot layar ini","ocr"=>"capri, baca teks di layar",
            "find"=>"capri, cari tulisan "+query,_=>""};
        var intent=CapriScreenCommandPolicy.Parse(command);
        if(intent==null||intent.Action=="help"){ShowSurfaceHint("Target tool tidak valid.");return;}
        ShowSurfaceHint(RunCapriScreenIntent(intent,dock,false));
    }
}
