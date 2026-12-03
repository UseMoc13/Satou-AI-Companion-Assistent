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

    internal CapriMusicPanel(Func<Form?> dock,Func<DockPreferences> preferences,Func<bool> allowed)
    {
        this.dock=dock;this.preferences=preferences;this.allowed=allowed;
        var grid=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=4,RowCount=4,Padding=new Padding(6)};
        for(int i=0;i<4;i++)grid.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,25));
        grid.RowStyles.Add(new RowStyle(SizeType.Absolute,26));grid.RowStyles.Add(new RowStyle(SizeType.Absolute,24));
        grid.RowStyles.Add(new RowStyle(SizeType.Percent,100));grid.RowStyles.Add(new RowStyle(SizeType.Absolute,22));
        grid.Controls.Add(title,0,0);grid.SetColumnSpan(title,3);grid.Controls.Add(close,3,0);
        grid.Controls.Add(detail,0,1);grid.SetColumnSpan(detail,4);
        grid.Controls.Add(previous,0,2);grid.Controls.Add(play,1,2);grid.SetColumnSpan(play,2);grid.Controls.Add(next,3,2);
        grid.Controls.Add(progress,0,3);grid.SetColumnSpan(progress,4);
        panel.Controls.Add(grid);
        mini.Controls.Add(miniButton);miniButton.Click+=(_,_)=>Toggle();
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
        if(expanded&&panel.Visible){Collapse();return;}
        expanded=manualOpen=true;suppressed="";mini.Hide();
        nextPoll=0;Tick(false);
    }
    internal void Tick(bool toolsVisible)
    {
        if(disposed)return;
        toolsOpen=toolsVisible;
        var p=preferences();
        if(!p.Modular||!p.MusicEnabled)
        {
            expanded=manualOpen=false;source=suppressed="";selected=null;manager=null;panel.Hide();mini.Hide();detail.Text="";progress.Text="";return;
        }
        if(!allowed()||toolsOpen){HideTemporarily();return;}
        if(!p.MusicShowTitle)detail.Text="Media lokal";
        if(selected!=null&&!Permits(selected.SourceAppUserModelId,p))
        {selected=null;panel.Hide();}
        if(expanded&&panel.Visible)Position(p);
        if(mini.Visible)ShowMini(p);
        if(busy||commandBusy||Environment.TickCount64<nextPoll)return;
        nextPoll=Environment.TickCount64+1500;
        _=PollAsync();
    }
    private bool Position(DockPreferences p)
    {
        if(disposed||dock() is not {IsDisposed:false,Visible:true} owner||!allowed()||toolsOpen)
        {panel.Hide();return false;}
        if(lastTheme!=p.Theme){panel.ApplyPalette(DockVisualStyle.ForTheme(p.Theme));lastTheme=p.Theme;}
        return panel.PlaceAbove(owner,new Size(Math.Max(340,owner.Width),132));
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
                selected=null;mini.Hide();
                if(source.Length>0){expanded=manualOpen=false;source=suppressed="";panel.Hide();return;}
                if(expanded)
                {title.Text="MUSIC";detail.Text="Tidak ada sesi media yang didukung.";progress.Text="";previous.Enabled=play.Enabled=next.Enabled=false;ShowPanel(p);}
                else panel.Hide();
                return;
            }
            string id=chosen.SourceAppUserModelId;
            var info=chosen.GetPlaybackInfo();
            bool playing=info.PlaybackStatus==Playback.Playing;
            if(id!=source)
            {
                source=id;suppressed="";
                if(playing&&p.MusicAutoExpand)expanded=true;
            }
            if(playing)manualOpen=false;
            if(!playing&&p.MusicCollapsePaused&&!manualOpen){panel.Hide();selected=chosen;ShowMini(p);return;}
            if(playing&&p.MusicAutoExpand&&suppressed!=source)expanded=true;
            selected=chosen;
            if(!expanded){panel.Hide();ShowMini(p);return;}
            mini.Hide();
            title.Text="MUSIC  /  "+Kind(id);
            string caption=playing?"Playing":"Paused";
            if(p.MusicShowTitle)
            {
                var props=await chosen.TryGetMediaPropertiesAsync();
                if(disposed||!allowed()||toolsOpen||!preferences().MusicEnabled||
                    !Permits(id,preferences())||!expanded||suppressed==id)return;
                if(preferences().MusicShowTitle)
                {
                    var track=Clean(props?.Title);var artist=Clean(props?.Artist);
                    if(track.Length>0)caption=track+(artist.Length>0?" · "+artist:"");
                }
            }
            detail.Text=caption;
            var timeline=chosen.GetTimelineProperties();
            var total=timeline.EndTime-timeline.StartTime;
            var pos=timeline.Position-timeline.StartTime;
            progress.Text=total>TimeSpan.Zero&&pos>=TimeSpan.Zero&&pos<=total
                ?$"{pos:mm\\:ss} / {total:mm\\:ss}":"";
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
        if(disposed||selected==null||!p.MusicEnabled||!allowed()||toolsOpen||
            dock() is not {IsDisposed:false,Visible:true} owner||
            !Permits(selected.SourceAppUserModelId,p))
        {mini.Hide();return;}
        if(miniTheme!=p.Theme){mini.ApplyPalette(DockVisualStyle.ForTheme(p.Theme));miniTheme=p.Theme;}
        if(mini.PlaceAbove(owner,new Size(118,30))&&!mini.Visible)mini.Show(owner);
    }
    private void ShowPanel(DockPreferences p)
    {
        if(!expanded||!p.MusicEnabled||!Position(p)||dock() is not Form owner)return;
        if(!panel.Visible)panel.Show(owner); // passive: no Activate()
    }
    private async Task ControlAsync(string action)
    {
        if(disposed||commandBusy||busy||!expanded||!panel.Visible||!allowed()||
            selected is not Session session||!Permits(session.SourceAppUserModelId,preferences()))return;
        // Only the displayed session is targeted, with fresh capability checks.
        commandBusy=true;
        try
        {
            var matches=manager?.GetSessions().Where(s=>s.SourceAppUserModelId==session.SourceAppUserModelId).ToList();
            if(matches?.Count!=1||!allowed()||!Permits(session.SourceAppUserModelId,preferences()))return;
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
