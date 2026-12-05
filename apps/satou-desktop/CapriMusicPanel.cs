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
// network transport, global media keystrokes, metadata logging or memory writes.
// Only count/status/HRESULT diagnostics are written, never media titles or IDs.
internal sealed class CapriMusicPanel:IDisposable
{
    private readonly Func<Form?> dock;
    private readonly Func<DockPreferences> preferences;
    private readonly Func<bool> allowed;
    private readonly Func<bool> controlAllowed;
    private readonly Func<bool> captureActive;
    private long missingSessionSince=-1;
    private const long SessionGraceMs=4500;
    private void ReleasePanelCapture()
    {
        // Cancel capture before releasing HWND mouse capture: the change
        // event must not accidentally snap an interrupted drag.
        draggingPanel=false;movedPanel=false;
        if(title.Capture)title.Capture=false;
    }
    private readonly Func<Form?> chatTarget;
    private Form? attachmentParent;
    private int attachmentOffset;
    internal Form? AttachmentParent=>attachmentParent;
    private CapriChatPlacement.DockSide? attachedSide=CapriChatPlacement.DockSide.Above;
    private double fraction;
    private bool seekEnabled;
    private string pinnedSource="";
    private string[] sourceIds=Array.Empty<string>();
    private string diagnostic="Menunggu sesi Windows";
    private string lastDiagnostic="";
    private void ReportDiagnostic(string value)
    {
        diagnostic=value;
        if(lastDiagnostic==value)return;
        lastDiagnostic=value;
        Console.WriteLine("[DOCK-07] "+value);
    }
    private readonly Button sources=new(){Text="AUTO",Dock=DockStyle.Fill,AccessibleName="Ganti sumber media"};
    private readonly Button refresh=new(){Text="↻",Dock=DockStyle.Fill,AccessibleName="Refresh sesi media"};
    private readonly Label stateLabel=new(){Dock=DockStyle.Fill,AutoEllipsis=true,TextAlign=ContentAlignment.MiddleLeft};
    private readonly Panel cover=new(){Dock=DockStyle.Fill,Margin=new Padding(3,3,7,3)};
    private bool activePlayback;
    private long lastPlaybackAt=-1;
    // Independent of panel visibility/minimize. Expire a stale observation.
    internal bool IsPlaying=>!disposed&&lastPlaying&&selected!=null&&lastPlaybackAt>=0&&
        Environment.TickCount64-lastPlaybackAt<=4500&&preferences().MusicEnabled&&
        preferences().Modular;
    private void PaintGlyph(Button button,string glyph,PaintEventArgs e)
    {
        var g=e.Graphics;g.SmoothingMode=System.Drawing.Drawing2D.SmoothingMode.AntiAlias;
        float x=button.ClientSize.Width/2f,y=button.ClientSize.Height/2f;
        float r=Math.Min(7f,Math.Min(x,y)-3);
        if(r<=1)return;
        var color=button.Enabled?button.ForeColor:musicPalette.ContactMetal;
        using var pen=new Pen(color,1.7f){StartCap=System.Drawing.Drawing2D.LineCap.Round,EndCap=System.Drawing.Drawing2D.LineCap.Round};
        using var brush=new SolidBrush(color);
        if(glyph=="refresh"){
            // Match the arrow tip to the circular arc's endpoint and keep
            // the whole glyph inside the button, even at small DPI.
            float rr=Math.Min(r,5.5f);
            const float endAngle=315f;
            g.DrawArc(pen,x-rr,y-rr,2*rr,2*rr,35,280);
            double angle=endAngle*Math.PI/180;
            var tip=new PointF(x+rr*(float)Math.Cos(angle),y+rr*(float)Math.Sin(angle));
            float tx=-(float)Math.Sin(angle),ty=(float)Math.Cos(angle);
            float arm=Math.Min(3.5f,rr*.72f);
            g.DrawLines(pen,new[]{new PointF(tip.X-tx*arm-ty*arm*.7f,tip.Y-ty*arm+tx*arm*.7f),
                tip,new PointF(tip.X-tx*arm+ty*arm*.7f,tip.Y-ty*arm-tx*arm*.7f)});
        }else if(glyph=="close"){
            g.DrawLines(pen,new[]{new PointF(x-r,y-2),new PointF(x,y+3),new PointF(x+r,y-2)});
        }else if(glyph=="play"&&lastPlaying){
            g.FillRectangle(brush,x-4,y-r,3,2*r);g.FillRectangle(brush,x+1,y-r,3,2*r);
        }else{
            bool prev=glyph=="previous",nextGlyph=glyph=="next";
            float cx=x+(prev?2:nextGlyph?-2:0);
            g.FillPolygon(brush,new[]{new PointF(cx+(prev?r:-r),y-r),new PointF(cx+(prev?-r:r),y),new PointF(cx+(prev?r:-r),y+r)});
            if(prev||nextGlyph)g.DrawLine(pen,x+(prev?-r-2:r+2),y-r,x+(prev?-r-2:r+2),y+r);
        }
    }
    private DockVisualStyle musicPalette=DockVisualStyle.ForTheme("dark");
    private readonly Panel meter=new(){Dock=DockStyle.Fill,Margin=new Padding(4,4,4,4)};
    private readonly Label artist=new(){Dock=DockStyle.Fill,AutoEllipsis=true,TextAlign=ContentAlignment.MiddleLeft};
    private bool positioned, draggingPanel, movedPanel;
    private Point dragOrigin, panelOrigin;
    private bool manualHidden, lastPlaying;
    internal Form Surface=>panel;
    internal Form? VisibleSurface => panel is {Visible:true,IsDisposed:false}?panel:null;
    // Music-driven avatar poses are allowed only while the expanded panel is visible.
    // Collapsing to the mini chip or hiding the panel restores the normal avatar pose.
    internal bool IsExpandedSurfaceVisible => !disposed&&expanded&&!manualHidden&&
        panel is {Visible:true,IsDisposed:false};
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
    private bool playbackStarted, expandAfterPause;
    private bool expanded,manualOpen,disposed,busy,commandBusy,toolsOpen;
    private long nextPoll;
    private string? lastTheme,miniTheme;

    internal CapriMusicPanel(Func<Form?> dock,Func<DockPreferences> preferences,Func<bool> allowed,
        Func<bool> controlAllowed,Func<bool> captureActive,Func<Form?> chatTarget,Action surfaceChanged)
    {
        this.dock=dock;this.preferences=preferences;this.allowed=allowed;
        this.controlAllowed=controlAllowed;this.captureActive=captureActive;this.chatTarget=chatTarget;
        panel.Move+=(_,_)=>surfaceChanged();
        panel.Resize+=(_,_)=>surfaceChanged();
        panel.VisibleChanged+=(_,_)=>surfaceChanged();
        panel.UseMusicChrome();
        var grid=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=6,RowCount=7,Padding=new Padding(8,4,8,5)};
        for(int i=0;i<6;i++)grid.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100f/6));
        foreach(int h in new[]{28,30,24,19,14,20})grid.RowStyles.Add(new RowStyle(SizeType.Absolute,h));
        grid.RowStyles.Add(new RowStyle(SizeType.Percent,100));
        title.Text="MUSIC";title.Font=new Font("Segoe UI",9,FontStyle.Bold);
        detail.Font=new Font("Segoe UI",11,FontStyle.Bold);
        artist.Font=new Font("Segoe UI",9);
        close.Margin=new Padding(3,3,3,3);
        progress.Font=new Font("Segoe UI",8);
        progress.TextAlign=ContentAlignment.MiddleRight;
        grid.Controls.Add(title,0,0);grid.SetColumnSpan(title,3);
        grid.Controls.Add(sources,3,0);grid.Controls.Add(refresh,4,0);grid.Controls.Add(close,5,0);
        grid.Controls.Add(cover,0,1);grid.SetRowSpan(cover,3);
        grid.Controls.Add(detail,1,1);grid.SetColumnSpan(detail,5);
        grid.Controls.Add(artist,1,2);grid.SetColumnSpan(artist,5);
        grid.Controls.Add(stateLabel,1,3);grid.SetColumnSpan(stateLabel,5);
        stateLabel.Font=new Font("Segoe UI",8);
        grid.Controls.Add(meter,0,4);grid.SetColumnSpan(meter,6);
        grid.Controls.Add(progress,0,5);grid.SetColumnSpan(progress,6);
        grid.Controls.Add(previous,1,6);grid.Controls.Add(play,2,6);grid.SetColumnSpan(play,2);grid.Controls.Add(next,4,6);
        foreach(var button in new[]{previous,play,next})
        {button.Margin=new Padding(3,1,3,1);button.Font=new Font("Segoe UI",12,FontStyle.Bold);}
        sources.Font=new Font("Segoe UI",8,FontStyle.Bold);
        foreach(var b in new[]{sources,refresh,close})b.Margin=new Padding(3,3,3,3);
        foreach(var pair in new[]{(previous,"previous"),(play,"play"),(next,"next"),(refresh,"refresh"),(close,"close")})
        {
            var button=pair.Item1;var glyph=pair.Item2;
            button.Text="";button.Paint+=(_,e)=>PaintGlyph(button,glyph,e);
        }
        refresh.Font=new Font("Segoe UI",11,FontStyle.Bold);
        cover.Paint+=(_,e)=>{
            var r=cover.ClientRectangle;
            int side=Math.Max(1,Math.Min(r.Width,r.Height)-4);
            var tile=new Rectangle((r.Width-side)/2,(r.Height-side)/2,side,side);
            using var background=new SolidBrush(musicPalette.NamePlate);
            using var ink=new SolidBrush(musicPalette.RailPrimary);
            using var border=new Pen(musicPalette.ButtonBorder);
            e.Graphics.FillRectangle(background,tile);e.Graphics.DrawRectangle(border,tile);
            TextRenderer.DrawText(e.Graphics,"♫",detail.Font,tile,musicPalette.Text,
                TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter);
            if(activePlayback)
                for(int i=0;i<3;i++)e.Graphics.FillRectangle(ink,tile.Left+5+i*4,tile.Bottom-5-i*3,2,3+i*3);
        };
        sources.Click+=(_,_)=>{
            if(sourceIds.Length==0||busy||commandBusy)return;
            int index=Array.IndexOf(sourceIds,pinnedSource)+1;
            pinnedSource=index>=sourceIds.Length?"":sourceIds[index];
            sources.Text=pinnedSource.Length==0?"AUTO":"SRC";
            selected=null;previous.Enabled=play.Enabled=next.Enabled=false;seekEnabled=false;
            nextPoll=0;Tick(toolsOpen);
        };
        refresh.Click+=(_,_)=>{if(busy||commandBusy)return;manager=null;nextPoll=0;Tick(toolsOpen);};
        meter.AccessibleName="Posisi pemutaran; klik untuk seek jika didukung";
        meter.MouseClick+=async (_,e)=>{
            if(e.Button==MouseButtons.Left&&seekEnabled&&meter.Width>0)
                await ControlAsync("seek",(double)e.X/meter.Width);
        };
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
        panel.Deactivate+=(_,_)=>ReleasePanelCapture();
        previous.Click+=async (_,_)=>await ControlAsync("previous");
        play.Click+=async (_,_)=>await ControlAsync("toggle");
        next.Click+=async (_,_)=>await ControlAsync("next");
    }
    private static string Kind(string id)=>CapriMediaPolicy.Kind(id);
    private bool Permits(string id,DockPreferences p)=>CapriMediaPolicy.Permits(id,p);
    private static bool Playing(Session s)
    {
        try{return s.GetPlaybackInfo().PlaybackStatus==Playback.Playing;}catch{return false;}
    }
    private static bool Paused(Session s)
    {
        try{return s.GetPlaybackInfo().PlaybackStatus==Playback.Paused;}catch{return false;}
    }
    private void ClearMedia(string message)
    {
        selected=null;activePlayback=false;seekEnabled=false;fraction=0;
        previous.Enabled=play.Enabled=next.Enabled=false;meter.Cursor=Cursors.Default;
        title.Text="MUSIC";detail.Text=message;artist.Text="";
        progress.Text="";stateLabel.Text=diagnostic;cover.Invalidate();meter.Invalidate();
    }
    private static string Clean(string? text)=>new string((text??"").Where(c=>!char.IsControl(c)).Take(110).ToArray()).Trim();
    private void Collapse()
    {
        expanded = manualOpen = expandAfterPause = false;
        panel.Hide();
        ShowMini(preferences());
    }
    internal void HideTemporarily(){ReleasePanelCapture();if(panel.Visible)panel.Hide();if(mini.Visible)mini.Hide();}
    internal void Toggle()
    {
        if(disposed||!preferences().MusicEnabled)return;
        if(expanded||mini.Visible)
        {
            manualHidden=true;expanded=manualOpen=false;
            expandAfterPause=false;
            panel.Hide();mini.Hide();return;
        }
        OpenMusic();
    }
    private void OpenMusic()
    {
        if(disposed||!preferences().MusicEnabled)return;
        manualHidden=false;expanded=manualOpen=true;expandAfterPause=false;mini.Hide();
        if(selected==null)ClearMedia("Mencari media…");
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
        if(draggingPanel&&(Control.MouseButtons&MouseButtons.Left)==0)ReleasePanelCapture();
        var p=preferences();
        if(!p.Modular||!p.MusicEnabled)
        {
            missingSessionSince=-1;
            playbackStarted=expandAfterPause=false;
            expanded=manualOpen=manualHidden=lastPlaying=false;source=pinnedSource="";sourceIds=Array.Empty<string>();manager=null;ClearMedia("");panel.Hide();mini.Hide();return;
        }
        if(captureActive()){ReleasePanelCapture();return;}
        if(!allowed()||toolsOpen){lastPlaybackAt=-1;HideTemporarily();return;}
        if(!p.MusicShowTitle){detail.Text="Media lokal";artist.Text="";}
        if(selected!=null&&!Permits(selected.SourceAppUserModelId,p))
        {selected=null;panel.Hide();}
        if(expanded&&panel.Visible)Position(p);
        // Restore an already-open player immediately after a temporary
        // activity suspension, without waiting for a metadata round trip.
        if(expanded&&!manualHidden&&!panel.Visible&&(selected!=null||manualOpen))ShowPanel(p);
        if(mini.Visible&&missingSessionSince<0)ShowMini(p);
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
        if(captureActive())return false;
        if(disposed||dock() is not {IsDisposed:false,Visible:true} owner||!allowed()||toolsOpen)
        {panel.Hide();return false;}
        if(lastTheme!=p.Theme){
            musicPalette=DockVisualStyle.ForTheme(p.Theme);panel.ApplyPalette(musicPalette);
            play.BackColor=musicPalette.ButtonHover;play.ForeColor=musicPalette.Text;
            play.FlatAppearance.BorderColor=musicPalette.RailPrimary;
            play.FlatAppearance.MouseOverBackColor=musicPalette.NamePlate;
            lastTheme=p.Theme;meter.Invalidate();cover.Invalidate();
        }
        if(panel.TopMost!=owner.TopMost)panel.TopMost=owner.TopMost;
        if(draggingPanel)return true;
        var work=Screen.FromControl(owner).WorkingArea;
        if(!positioned)
        {
            panel.Size=new Size(Math.Min(Math.Max(360,owner.Width),work.Width),204);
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
            if(disposed||captureActive()||!allowed()||toolsOpen)return;
            var p=preferences();
            if(!p.MusicEnabled||!p.Modular)return;
            var all=manager.GetSessions().ToList();
            var sessions=all.Where(s=>Permits(s.SourceAppUserModelId,p)).ToList();
            var current=manager.GetCurrentSession();
            // Current session may be exposed before it appears in enumeration.
            if(current!=null&&Permits(current.SourceAppUserModelId,p)&&
                !sessions.Any(s=>s.SourceAppUserModelId==current.SourceAppUserModelId))
                sessions.Add(current);
            sourceIds=sessions.GroupBy(s=>s.SourceAppUserModelId).Where(g=>g.Count()==1)
                .Select(g=>g.Key).OrderBy(x=>x,StringComparer.Ordinal).ToArray();
            if(!sourceIds.Contains(pinnedSource))pinnedSource="";
            sources.Enabled=sourceIds.Length>0;
            sources.Text=pinnedSource.Length==0?"AUTO":"SRC";
            ReportDiagnostic(sessions.Count>0?$"Windows: {all.Count} sesi, {sessions.Count} didukung":
                all.Count==0?"Windows: 0 sesi · cek media controls":$"Windows: {all.Count} sesi · semua terfilter");
            Session? chosen=pinnedSource.Length>0?sessions.FirstOrDefault(s=>s.SourceAppUserModelId==pinnedSource):null;
            chosen??=current!=null&&Permits(current.SourceAppUserModelId,p)&&Playing(current)
                ?current:sessions.FirstOrDefault(Playing);
            chosen??=sessions.FirstOrDefault(s=>s.SourceAppUserModelId==source&&Paused(s));
            chosen??=expanded?sessions.FirstOrDefault(Paused)??sessions.FirstOrDefault():null;
            if(chosen==null)
            {
                // A temporary GSMTC gap must not destroy the visible
                // overlay or its seat/attachment. Transport stays disabled.
                if(missingSessionSince<0)missingSessionSince=Environment.TickCount64;
                if(Environment.TickCount64-missingSessionSince<SessionGraceMs)
                {
                    selected=null;seekEnabled=false;
                    previous.Enabled=play.Enabled=next.Enabled=false;
                    stateLabel.Text="Menunggu sesi media…";
                    return;
                }
                selected=null;mini.Hide();lastPlaying=false;
                source="";
                playbackStarted=expandAfterPause=false;
                if(!manualOpen)expanded=false;
                if(expanded&&!manualHidden)
                {ClearMedia("Belum ada media");ShowPanel(p);}
                else panel.Hide();
                return;
            }
            missingSessionSince=-1;
            string id=chosen.SourceAppUserModelId;
            var info=chosen.GetPlaybackInfo();
            bool playing=info.PlaybackStatus==Playback.Playing;
            // Source and metadata can change between tracks in one playback run.
            bool firstPlayback = playing && !playbackStarted;
            if (playing) playbackStarted = true;
            if (firstPlayback) manualHidden = false;
            source = id;
            lastPlaying=playing;
            lastPlaybackAt=Environment.TickCount64;
            selected=chosen;play.Invalidate();
            if(manualHidden){panel.Hide();mini.Hide();return;}
            if (!playing && p.MusicCollapsePaused && !manualOpen)
            {
                if (expanded) expandAfterPause = true;
                expanded = false;
                panel.Hide();
                ShowMini(p);
                return;
            }
            if (playing)
            {
                if (expandAfterPause || (firstPlayback && p.MusicAutoExpand))
                    expanded = true;
                expandAfterPause = false;
            }
            if(!expanded){panel.Hide();ShowMini(p);return;}
            mini.Hide();
            title.Text="NOW PLAYING";
            activePlayback=playing;cover.Invalidate();
            stateLabel.Text=(playing?"● PLAYING":Paused(chosen)?"Ⅱ PAUSED":"○ READY")+"  ·  "+Kind(id)+"  ·  "+sessions.Count+" sesi";
            string caption=playing?"Playing":"Paused";
            string artistCaption=Kind(id);
            if(p.MusicShowTitle)
            {
                GlobalSystemMediaTransportControlsSessionMediaProperties? props=null;
                try{props=await chosen.TryGetMediaPropertiesAsync();}catch{ /* metadata optional */ }
                if(disposed||captureActive()||!allowed()||toolsOpen||!preferences().MusicEnabled||
                    !Permits(id,preferences())||!expanded||manualHidden)return;
                if(preferences().MusicShowTitle)
                {
                    var track=Clean(props?.Title);var artist=Clean(props?.Artist);
                    if(track.Length>0)caption=track;
                    if(artist.Length>0)artistCaption=artist;
                }
            }
            if(!preferences().MusicShowTitle){caption="Media lokal";artistCaption="";}
            detail.Text=caption;
            artist.Text=artistCaption;
            TimeSpan total=TimeSpan.Zero,pos=TimeSpan.Zero;
            try{
                var timeline=chosen.GetTimelineProperties();
                total=timeline.EndTime-timeline.StartTime;
                pos=timeline.Position-timeline.StartTime;
                if(playing&&info.PlaybackRate is double rate&&rate>0&&rate<=4)
                    pos+=TimeSpan.FromSeconds(Math.Clamp((DateTimeOffset.UtcNow-timeline.LastUpdatedTime).TotalSeconds,0,30)*rate);
                if(total>TimeSpan.Zero)pos=TimeSpan.FromTicks(Math.Clamp(pos.Ticks,0,total.Ticks));
            }catch{ /* live/unknown timeline */ }
            progress.Text=total>TimeSpan.Zero&&pos>=TimeSpan.Zero&&pos<=total
                ?$"{pos:mm\\:ss} / {total:mm\\:ss}":"";
            fraction=total>TimeSpan.Zero?Math.Clamp(pos.TotalSeconds/total.TotalSeconds,0,1):0;
            meter.Invalidate();
            play.Invalidate();
            var controls=info.Controls;
            // GSMTC can report multiple sessions with the same app identity.
            // Never silently route a command to a different tab/session.
            bool unique=sessions.Count(s=>s.SourceAppUserModelId==id)==1;
            previous.Enabled=unique&&controls.IsPreviousEnabled;
            next.Enabled=unique&&controls.IsNextEnabled;
            play.Enabled=unique&&(controls.IsPlayPauseToggleEnabled||(playing?controls.IsPauseEnabled:controls.IsPlayEnabled));
            seekEnabled=unique&&controls.IsPlaybackPositionEnabled&&total>TimeSpan.Zero;
            meter.Cursor=seekEnabled?Cursors.Hand:Cursors.Default;
            if(!unique)progress.Text="Beberapa sesi dari app yang sama · kontrol dinonaktifkan.";
            if(!playing&&total==TimeSpan.Zero&&unique)progress.Text="Durasi tidak tersedia";
            ShowPanel(preferences());
        }
        catch(Exception ex)
        {
            if(!disposed){
                manager=null;sourceIds=Array.Empty<string>();sources.Enabled=false;
                if(captureActive())return;
                ReportDiagnostic($"Windows media API gagal (0x{ex.HResult:X8}) · coba refresh");
                if(missingSessionSince<0)missingSessionSince=Environment.TickCount64;
                ClearMedia("Media belum tersedia");
                if(expanded&&!manualHidden&&allowed()&&!toolsOpen)ShowPanel(preferences());
                if(mini.Visible&&Environment.TickCount64-missingSessionSince>=SessionGraceMs)mini.Hide();
                nextPoll=Environment.TickCount64+1500;
            }
        }
        finally{busy=false;}
    }
    private void ShowMini(DockPreferences p)
    {
        if(captureActive())return;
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
        miniButton.Text=lastPlaying?"♫  ▶  Music  ⌃":"♫  Music  ⌃";
        if(!mini.Visible)mini.Show(owner);
    }
    private void ShowPanel(DockPreferences p)
    {
        if(!expanded||manualHidden||!p.MusicEnabled||!Position(p)||dock() is not Form owner)return;
        if(!panel.Visible)panel.Show(owner); // passive: no Activate()
    }
    private async Task ControlAsync(string action,double seekFraction=0)
    {
        if(disposed||commandBusy||busy||captureActive()||!expanded||!panel.Visible||!allowed()||!controlAllowed()||
            selected is not Session session||!Permits(session.SourceAppUserModelId,preferences()))return;
        // Only the displayed session is targeted, with fresh capability checks.
        commandBusy=true;
        try
        {
            var matches=manager?.GetSessions().Where(s=>s.SourceAppUserModelId==session.SourceAppUserModelId).ToList();
            if(matches?.Count!=1||captureActive()||!allowed()||!controlAllowed()||!Permits(session.SourceAppUserModelId,preferences()))return;
            // Keep the exact object displayed, never substitute another session.
            var active=session;
            var controls=active.GetPlaybackInfo().Controls;
            long target=-1;
            if(action=="seek"&&controls.IsPlaybackPositionEnabled)
            {
                var timeline=active.GetTimelineProperties();
                target=CapriMediaPolicy.SeekTicks(timeline.StartTime.Ticks,timeline.EndTime.Ticks,seekFraction);
                if(target<timeline.MinSeekTime.Ticks||target>timeline.MaxSeekTime.Ticks)target=-1;
            }
            bool ok=action switch
            {
                "previous" when controls.IsPreviousEnabled=>await active.TrySkipPreviousAsync(),
                "next" when controls.IsNextEnabled=>await active.TrySkipNextAsync(),
                "toggle" when controls.IsPlayPauseToggleEnabled=>await active.TryTogglePlayPauseAsync(),
                "toggle" when Playing(active)&&controls.IsPauseEnabled=>await active.TryPauseAsync(),
                "toggle" when !Playing(active)&&controls.IsPlayEnabled=>await active.TryPlayAsync(),
                "seek" when target>=0&&controls.IsPlaybackPositionEnabled=>await active.TryChangePlaybackPositionAsync(target),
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
