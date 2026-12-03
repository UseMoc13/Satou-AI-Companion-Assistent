using System;
using System.Drawing;
using System.Linq;
using System.Threading.Tasks;
using System.Windows.Forms;
using Windows.Media.Control;
using Session=Windows.Media.Control.GlobalSystemMediaTransportControlsSession;
using Manager=Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager;
using Playback=Windows.Media.Control.GlobalSystemMediaTransportControlsSessionPlaybackStatus;

namespace Satou.Desktop;

// Local Windows GSMTC session only. No browser DOM, capture, audio recording,
// network transport, global media keystrokes, logging or memory writes.
internal sealed class CapriMusicPanel:IDisposable
{
    private readonly Func<Form?> dock;
    private readonly Func<DockPreferences> preferences;
    private readonly Func<bool> allowed;
    private readonly Func<bool> controlAllowed;
    private readonly Func<Form?> chatTarget;
    private Form? attachmentParent;
    private int attachmentOffset;
    internal Form? AttachmentParent=>attachmentParent;
    private CapriChatPlacement.DockSide? attachedSide=CapriChatPlacement.DockSide.Above;
    private double fraction;
    private DockVisualStyle musicPalette=DockVisualStyle.ForTheme("dark");
    private readonly Panel meter=new(){Dock=DockStyle.Fill,Margin=new Padding(4,4,4,4)};
    private readonly Label artist=new(){Dock=DockStyle.Fill,AutoEllipsis=true,TextAlign=ContentAlignment.MiddleLeft};
    private bool positioned, draggingPanel, movedPanel;
    private Point dragOrigin, panelOrigin;
    private bool manualHidden, lastPlaying;
    internal Form Surface=>panel;
    internal Form? VisibleSurface => panel is {Visible:true,IsDisposed:false}?panel:null;
    private readonly CapriDockModuleForm panel=new(true);
    private readonly CapriDockModuleForm mini=new(true);
    private readonly Button miniButton=new(){Text="♫   Music   ⌃",Dock=DockStyle.Fill,AccessibleName="Expand Music"};
    private readonly Label title=new(){Dock=DockStyle.Fill,AutoEllipsis=true,TextAlign=ContentAlignment.MiddleLeft};
    private readonly Label detail=new(){Dock=DockStyle.Fill,AutoEllipsis=true,TextAlign=ContentAlignment.MiddleLeft};
    private readonly Label progress=new(){Dock=DockStyle.Fill,TextAlign=ContentAlignment.MiddleLeft};
    private readonly Button previous=new(){Text="|◀",Dock=DockStyle.Fill,AccessibleName="Previous"};
    private readonly Button play=new(){Text="▶",Dock=DockStyle.Fill,AccessibleName="Play/Pause"};
    private readonly Button next=new(){Text="▶|",Dock=DockStyle.Fill,AccessibleName="Next"};
    private readonly Button close=new(){Text="⌄",Dock=DockStyle.Fill,AccessibleName="Kecilkan Music"};
    private Manager? manager;
    private Session? selected;
    private string source="";
    private string suppressed="";
    private bool expanded,manualOpen,disposed,busy,commandBusy,toolsOpen;
    private long nextPoll;
    private string? lastTheme,miniTheme;

    internal CapriMusicPanel(Func<Form?> dock,Func<DockPreferences> preferences,Func<bool> allowed,
        Func<bool> controlAllowed,Func<Form?> chatTarget,Action surfaceChanged)
    {
        this.dock=dock;this.preferences=preferences;this.allowed=allowed;
        this.controlAllowed=controlAllowed;this.chatTarget=chatTarget;
        panel.Move+=(_,_)=>surfaceChanged();
        panel.Resize+=(_,_)=>surfaceChanged();
        panel.VisibleChanged+=(_,_)=>surfaceChanged();
        panel.UseMusicChrome();
        var grid=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=5,RowCount=6,Padding=new Padding(8,4,8,5)};
        for(int i=0;i<5;i++)grid.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,20));
        foreach(int h in new[]{25,27,20,10,19})grid.RowStyles.Add(new RowStyle(SizeType.Absolute,h));
        grid.RowStyles.Add(new RowStyle(SizeType.Percent,100));
        title.Text="MUSIC";title.Font=new Font("Segoe UI",9,FontStyle.Bold);
        detail.Font=new Font("Segoe UI",11,FontStyle.Bold);
        artist.Font=new Font("Segoe UI",9);
        close.Margin=new Padding(10,2,2,2);
        progress.Font=new Font("Segoe UI",8);
        progress.TextAlign=ContentAlignment.MiddleRight;
        grid.Controls.Add(title,0,0);grid.SetColumnSpan(title,4);grid.Controls.Add(close,4,0);
        grid.Controls.Add(detail,0,1);grid.SetColumnSpan(detail,5);
        grid.Controls.Add(artist,0,2);grid.SetColumnSpan(artist,5);
        grid.Controls.Add(meter,0,3);grid.SetColumnSpan(meter,5);
        grid.Controls.Add(progress,0,4);grid.SetColumnSpan(progress,5);
        grid.Controls.Add(previous,1,5);grid.Controls.Add(play,2,5);grid.Controls.Add(next,3,5);
        foreach(var button in new[]{previous,play,next})
        {button.Margin=new Padding(3,1,3,1);button.Font=new Font("Segoe UI",12,FontStyle.Bold);}
        meter.Paint+=(_,e)=>{
            var r=meter.ClientRectangle;
            if(r.Width<1||r.Height<1)return;
            using var rail=new SolidBrush(musicPalette.ButtonFill);
            using var fill=new SolidBrush(musicPalette.RailPrimary);
            e.Graphics.FillRectangle(rail,r);
            e.Graphics.FillRectangle(fill,new Rectangle(0,0,(int)Math.Round(r.Width*fraction),r.Height));
        };
        panel.Controls.Add(grid);
        title.Cursor=Cursors.SizeAll;
        title.AccessibleName="Music overlay; tahan dan geser untuk memindahkan";
        title.MouseDown+=(_,e)=>{
            if(e.Button!=MouseButtons.Left)return;
            draggingPanel=true;movedPanel=false;
            dragOrigin=Control.MousePosition;panelOrigin=panel.Location;
            title.Capture=true;
        };
        title.MouseMove+=(_,_)=>{
            if(!draggingPanel||!title.Capture||(Control.MouseButtons&MouseButtons.Left)==0)return;
            var mouse=Control.MousePosition;
            var work=Screen.FromPoint(mouse).WorkingArea;
            var nextLocation=new Point(
                Math.Clamp(panelOrigin.X+mouse.X-dragOrigin.X,work.Left,Math.Max(work.Left,work.Right-panel.Width)),
                Math.Clamp(panelOrigin.Y+mouse.Y-dragOrigin.Y,work.Top,Math.Max(work.Top,work.Bottom-panel.Height)));
            if(nextLocation==panel.Location)return;
            movedPanel=true;attachedSide=null;attachmentParent=null;panel.Location=nextLocation;
        };
        title.MouseUp+=(_,e)=>{if(e.Button==MouseButtons.Left){title.Capture=false;FinishPanelDrag();}};
        title.MouseCaptureChanged+=(_,_)=>{if(!title.Capture)FinishPanelDrag();};
        mini.Controls.Add(miniButton);miniButton.Click+=(_,_)=>OpenMusic();
        close.Click+=(_,_)=>Collapse();
        panel.KeyDown+=(_,e)=>{if(e.KeyCode==Keys.Escape)Collapse();};
        previous.Click+=async (_,_)=>await ControlAsync("previous");
        play.Click+=async (_,_)=>await ControlAsync("toggle");
        next.Click+=async (_,_)=>await ControlAsync("next");
    }
    private static string Kind(string id)
    {
        // App identity only. Browser sessions do not reliably reveal website.
        var s=id.ToLowerInvariant();
        if(s=="spotify.exe"||s=="spotify"||s.StartsWith("spotifyab.spotifymusic_"))return "Spotify";
        if(s=="chrome.exe"||s=="chrome"||s=="msedge.exe"||s=="msedge"||
           s=="firefox.exe"||s=="firefox"||s=="opera.exe"||s=="brave.exe"||
           s.StartsWith("mozilla.firefox")||s.StartsWith("microsoft.microsoftedge_")||
           s.StartsWith("chrome.")||s.StartsWith("microsoftedge."))return "Browser media";
        return "";
    }
    private bool Permits(string id,DockPreferences p)
    {
        var k=Kind(id);
        return p.MusicEnabled&&(k=="Spotify"?p.MusicSpotify:k=="Browser media"&&p.MusicBrowser);
    }
    private static string Clean(string? text)=>new string((text??"").Where(c=>!char.IsControl(c)).Take(110).ToArray()).Trim();
    private void Collapse(){expanded=manualOpen=false;suppressed=source;panel.Hide();ShowMini(preferences());}
    internal void HideTemporarily(){panel.Hide();mini.Hide();}
    internal void Toggle()
    {
        if(disposed||!preferences().MusicEnabled)return;
        if(expanded||mini.Visible)
        {
            manualHidden=true;expanded=manualOpen=false;suppressed=source;
            panel.Hide();mini.Hide();return;
        }
        OpenMusic();
    }
    private void OpenMusic()
    {
        if(disposed||!preferences().MusicEnabled)return;
        manualHidden=false;expanded=manualOpen=true;suppressed="";mini.Hide();
        if(selected==null)
        {
            title.Text="MUSIC";detail.Text="Tidak ada sesi media yang didukung.";
            progress.Text="";artist.Text="";fraction=0;meter.Invalidate();previous.Enabled=play.Enabled=next.Enabled=false;
        }
        ShowPanel(preferences());
        nextPoll=0;Tick(false);
    }
    private void FinishPanelDrag()
    {
        if(!draggingPanel)return;
        draggingPanel=false;
        if(!movedPanel||dock() is not {Visible:true,IsDisposed:false} owner)return;
        movedPanel=false;
        foreach(var target in new[]{chatTarget(),owner})
        {
            if(target is not {Visible:true,IsDisposed:false})continue;
            var side=CapriChatPlacement.DetectDockSnap(target.Bounds,panel.Bounds,
                Screen.FromControl(target).Bounds,Math.Max(12,24*target.DeviceDpi/96));
            if(side is not { } edge)continue;
            attachmentParent=target;attachedSide=edge;
            attachmentOffset=CapriChatPlacement.AttachmentOffset(target.Bounds,panel.Bounds,edge);
            break;
        }
        if(attachedSide!=null)Position(preferences());
    }
    internal void Tick(bool toolsVisible)
    {
        if(disposed)return;
        toolsOpen=toolsVisible;
        var p=preferences();
        if(!p.Modular||!p.MusicEnabled)
        {
            expanded=manualOpen=manualHidden=lastPlaying=false;source=suppressed="";selected=null;manager=null;panel.Hide();mini.Hide();detail.Text="";progress.Text="";return;
        }
        if(!allowed()||toolsOpen){HideTemporarily();return;}
        if(!p.MusicShowTitle){detail.Text="Media lokal";artist.Text="";}
        if(selected!=null&&!Permits(selected.SourceAppUserModelId,p))
        {selected=null;panel.Hide();}
        if(expanded&&panel.Visible)Position(p);
        if(mini.Visible)ShowMini(p);
        if(busy||commandBusy||Environment.TickCount64<nextPoll)return;
        nextPoll=Environment.TickCount64+1500;
        _=PollAsync();
    }
    internal void FollowDock()
    {
        if(!disposed&&panel.Visible&&attachedSide!=null&&!draggingPanel)
            Position(preferences());
    }
    private bool Position(DockPreferences p)
    {
        if(disposed||dock() is not {IsDisposed:false,Visible:true} owner||!allowed()||toolsOpen)
        {panel.Hide();return false;}
        if(lastTheme!=p.Theme){musicPalette=DockVisualStyle.ForTheme(p.Theme);panel.ApplyPalette(musicPalette);lastTheme=p.Theme;meter.Invalidate();}
        if(panel.TopMost!=owner.TopMost)panel.TopMost=owner.TopMost;
        if(draggingPanel)return true;
        var work=Screen.FromControl(owner).WorkingArea;
        if(!positioned)
        {
            panel.Size=new Size(Math.Min(Math.Max(340,owner.Width),work.Width),168);
            attachmentParent=owner;attachmentOffset=(owner.Width-panel.Width)/2;
            // Choose an initial clear stack once; never reselect its edge
            // during movement. A visible Chatbox can support the music.
            if(chatTarget() is {Visible:true,IsDisposed:false} chat&&
                new Rectangle(CapriChatPlacement.AttachedLocation(owner.Bounds,panel.Size,
                    CapriChatPlacement.DockSide.Above,attachmentOffset),panel.Size).IntersectsWith(chat.Bounds))
            {
                attachmentParent=chat;attachmentOffset=(chat.Width-panel.Width)/2;
            }
            positioned=true;
        }
        if(attachedSide is { } side&&attachmentParent is {Visible:true,IsDisposed:false} parent)
        {
            var at=CapriChatPlacement.AttachedLocation(parent.Bounds,panel.Size,side,attachmentOffset);
            if(panel.Location!=at)panel.Location=at;
        }
        return true;
    }
    private async Task PollAsync()
    {
        busy=true;
        try
        {
            manager??=await Manager.RequestAsync();
            if(disposed||!allowed()||toolsOpen)return;
            var p=preferences();
            if(!p.MusicEnabled||!p.Modular)return;
            var sessions=manager.GetSessions().Where(s=>Permits(s.SourceAppUserModelId,p)).ToList();
            var current=manager.GetCurrentSession();
            bool Playing(Session s)=>s.GetPlaybackInfo().PlaybackStatus==Playback.Playing;
            bool Paused(Session s)=>s.GetPlaybackInfo().PlaybackStatus==Playback.Paused;
            Session? chosen=current!=null&&Permits(current.SourceAppUserModelId,p)&&Playing(current)
                ?current:sessions.FirstOrDefault(Playing);
            chosen??=sessions.FirstOrDefault(s=>s.SourceAppUserModelId==source&&Paused(s));
            chosen??=expanded?sessions.FirstOrDefault(Paused):null;
            if(chosen==null)
            {
                selected=null;mini.Hide();lastPlaying=false;
                source=suppressed="";
                if(!manualOpen)expanded=false;
                if(expanded&&!manualHidden)
                {title.Text="MUSIC";detail.Text="Tidak ada sesi media yang didukung.";progress.Text="";artist.Text="";fraction=0;meter.Invalidate();previous.Enabled=play.Enabled=next.Enabled=false;ShowPanel(p);}
                else panel.Hide();
                return;
            }
            string id=chosen.SourceAppUserModelId;
            var info=chosen.GetPlaybackInfo();
            bool playing=info.PlaybackStatus==Playback.Playing;
            bool newPlayback=playing&&(id!=source||!lastPlaying);
            if(id!=source){source=id;suppressed="";}
            if(newPlayback){manualHidden=false;suppressed="";}
            lastPlaying=playing;
            selected=chosen;
            if(manualHidden){panel.Hide();mini.Hide();return;}
            if(!playing&&p.MusicCollapsePaused&&!manualOpen){expanded=false;panel.Hide();ShowMini(p);return;}
            if(playing&&p.MusicAutoExpand&&suppressed!=source)expanded=true;
            if(!expanded){panel.Hide();ShowMini(p);return;}
            mini.Hide();
            title.Text="MUSIC  /  "+Kind(id);
            string caption=playing?"Playing":"Paused";
            string artistCaption=Kind(id);
            if(p.MusicShowTitle)
            {
                var props=await chosen.TryGetMediaPropertiesAsync();
                if(disposed||!allowed()||toolsOpen||!preferences().MusicEnabled||
                    !Permits(id,preferences())||!expanded||manualHidden||suppressed==id)return;
                if(preferences().MusicShowTitle)
                {
                    var track=Clean(props?.Title);var artist=Clean(props?.Artist);
                    if(track.Length>0)caption=track;
                    if(artist.Length>0)artistCaption=artist;
                }
            }
            detail.Text=caption;
            artist.Text=artistCaption;
            var timeline=chosen.GetTimelineProperties();
            var total=timeline.EndTime-timeline.StartTime;
            var pos=timeline.Position-timeline.StartTime;
            progress.Text=total>TimeSpan.Zero&&pos>=TimeSpan.Zero&&pos<=total
                ?$"{pos:mm\\:ss} / {total:mm\\:ss}":"";
            fraction=total>TimeSpan.Zero?Math.Clamp(pos.TotalSeconds/total.TotalSeconds,0,1):0;
            meter.Invalidate();
            play.Text=playing?"Ⅱ":"▶";
            var controls=info.Controls;
            // GSMTC can report multiple sessions with the same app identity.
            // Never silently route a command to a different tab/session.
            bool unique=sessions.Count(s=>s.SourceAppUserModelId==id)==1;
            previous.Enabled=unique&&controls.IsPreviousEnabled;
            next.Enabled=unique&&controls.IsNextEnabled;
            play.Enabled=unique&&controls.IsPlayPauseToggleEnabled;
            if(!unique)progress.Text="Beberapa sesi dari app yang sama · kontrol dinonaktifkan.";
            ShowPanel(preferences());
        }
        catch(Exception)
        {
            if(!disposed){selected=null;manager=null;HideTemporarily();nextPoll=Environment.TickCount64+5000;}
        }
        finally{busy=false;}
    }
    private void ShowMini(DockPreferences p)
    {
        if(disposed||manualHidden||selected==null||!p.MusicEnabled||!allowed()||toolsOpen||
            dock() is not {IsDisposed:false,Visible:true} owner||
            !Permits(selected.SourceAppUserModelId,p))
        {mini.Hide();return;}
        if(miniTheme!=p.Theme){mini.ApplyPalette(DockVisualStyle.ForTheme(p.Theme));miniTheme=p.Theme;}
        var miniAt=CapriChatPlacement.AttachedLocation(owner.Bounds,new Size(118,30),
            CapriChatPlacement.DockSide.Above,(owner.Width-118)/2);
        var miniBounds=new Rectangle(miniAt,new Size(118,30));
        if(mini.Bounds!=miniBounds)mini.Bounds=miniBounds;
        if(mini.TopMost!=owner.TopMost)mini.TopMost=owner.TopMost;
        if(!mini.Visible)mini.Show(owner);
    }
    private void ShowPanel(DockPreferences p)
    {
        if(!expanded||manualHidden||!p.MusicEnabled||!Position(p)||dock() is not Form owner)return;
        if(!panel.Visible)panel.Show(owner); // passive: no Activate()
    }
    private async Task ControlAsync(string action)
    {
        if(disposed||commandBusy||busy||!expanded||!panel.Visible||!allowed()||!controlAllowed()||
            selected is not Session session||!Permits(session.SourceAppUserModelId,preferences()))return;
        // Only the displayed session is targeted, with fresh capability checks.
        commandBusy=true;
        try
        {
            var matches=manager?.GetSessions().Where(s=>s.SourceAppUserModelId==session.SourceAppUserModelId).ToList();
            if(matches?.Count!=1||!allowed()||!controlAllowed()||!Permits(session.SourceAppUserModelId,preferences()))return;
            // Keep the exact object displayed, never substitute another session.
            var active=session;
            var controls=active.GetPlaybackInfo().Controls;
            bool ok=action switch
            {
                "previous" when controls.IsPreviousEnabled=>await active.TrySkipPreviousAsync(),
                "next" when controls.IsNextEnabled=>await active.TrySkipNextAsync(),
                "toggle" when controls.IsPlayPauseToggleEnabled=>await active.TryTogglePlayPauseAsync(),
                _=>false
            };
            if(!ok&&!disposed)progress.Text="Kontrol tidak tersedia.";
        }
        catch(Exception){if(!disposed)progress.Text="Kontrol tidak tersedia.";}
        finally{commandBusy=false;nextPoll=0;}
    }
    public void Dispose()
    {
        disposed=true;selected=null;manager=null;panel.Dispose();mini.Dispose();
    }
}
