import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/"apps/satou-desktop"
def read(name):return (ROOT/name).read_text(encoding="utf-8-sig")
class ModularDockTests(unittest.TestCase):
    def test_modular_layout_and_legacy(self):
        s=read("DockLayout.cs")
        self.assertIn("bool modular=false",s)
        self.assertIn("Scale(chat),Scale(mic),Scale(tools),Scale(music)",s)
        self.assertEqual(s.count("if(modular)chat=Next"),2)
    def test_music_above_not_resize(self):
        s=read("CapriDockPanelPlacement.cs")
        self.assertIn("dock.Top-wanted.Height-6",s)
        self.assertIn("dock.Top-work.Top<wanted.Height+6",s)
        self.assertNotIn("dock.Bounds=",s)
    def test_media_is_session_targeted(self):
        s=read("CapriMusicPanel.cs")
        for x in ("Manager.RequestAsync()","GetSessions()","TryTogglePlayPauseAsync()","TrySkipNextAsync()","TrySkipPreviousAsync()"):
            self.assertIn(x,s)
        self.assertNotIn("SendKeys",s)
        self.assertNotIn("HttpClient",s)
        self.assertNotIn("Activate()",s.replace("// passive: no Activate()",""))
    def test_manual_collapse_does_not_pause(self):
        s=read("CapriMusicPanel.cs")
        body=s.split("private void Collapse()",1)[1].split("internal void HideTemporarily",1)[0]
        self.assertIn("suppressed=source",body)
        self.assertNotIn("Try",body)
        self.assertIn("suppressed!=source",s)
    def test_tools_preserve_permissions(self):
        s=read("AvatarForm.CapriDockModules.cs")
        self.assertIn("CapriGestureStartFlow.PromptAndStart",s)
        self.assertIn("StartPcSession(true)",s)
        self.assertIn("RunCapriScreenIntent(intent,dock,false)",s)
        self.assertNotIn("WriteGuiPacket",s)
    def test_settings_and_lifecycle(self):
        s=read("AvatarForm.cs")
        self.assertIn("StartDockModules();",s)
        self.assertIn("DisposeDockModules();",s)
        p=read("DockPreferences.cs")
        for key in ("Modular","MusicEnabled","MusicAutoExpand","MusicSpotify","MusicBrowser","MusicCollapsePaused","MusicShowTitle"):
            self.assertIn("bool "+key,p)
            self.assertIn(key,read("SettingsForm.cs"))
    def test_output_path_compatibility(self):
        s=read("Satou.Desktop.csproj")
        self.assertIn("net10.0-windows10.0.19041.0",s)
        self.assertIn("AppendTargetFrameworkToOutputPath>false",s)
        self.assertIn("net10.0-windows",s)

    def test_five_buttons_inline_and_mini(self):
        s=read("CompanionDock.cs")
        self.assertIn("BindDockInput",s)
        self.assertIn("submitDockInput(text)",s)
        self.assertNotIn('micButton=new',s)
        self.assertNotIn('musicButton=new',s)
        self.assertIn("ShowMini",read("CapriMusicPanel.cs"))
        self.assertIn("CapriDockToolTile",read("AvatarForm.CapriDockModules.cs"))
    def test_low_opacity(self):
        self.assertIn("OpacityPercent is >= 5 and <= 100",read("DockPreferences.cs"))

    def test_cloud_route_result_guards_stale_settings_controls(self):
        s=read("SettingsForm.cs")
        body=s.split("internal void ApplyCloudRouteResult(bool active, string reason)",1)[1].split("// H36-C6D:",1)[0]
        self.assertIn("if (IsDisposed || Disposing ||",body)
        self.assertIn("cloudRouteStatus is not { IsDisposed: false, Disposing: false } status",body)
        self.assertIn('reason is ("enabled" or "disabled" or "already_off")',body)
        self.assertIn("cloudRoutePicker is { IsDisposed: false, Disposing: false } picker",body)
        self.assertIn("if (index < picker.Items.Count)",body)
        self.assertLess(body.index("if (index < picker.Items.Count)"),body.index("picker.SelectedIndex = index"))
        self.assertNotIn("cloudRoutePicker.SelectedIndex =",body)
        avatar=read("AvatarForm.cs").split('if (packetType == "groq.control.result")',1)[1].split('if (packetType == "chat.backend")',1)[0]
        self.assertLess(avatar.index("groqModeActive = active;"),avatar.index("settingsPanel?.ApplyCloudRouteResult(active, reason);"))

    def test_dock_chat_modes_and_mouse_mapping(self):
        s=read("CompanionDock.cs")
        self.assertIn('if(e.Button==MouseButtons.Left)moduleAction?.Invoke("chat")',s)
        self.assertIn('else if(e.Button==MouseButtons.Right)moduleAction?.Invoke("capri-chat")',s)
        self.assertNotIn("chatButton.Click+=",s)
        self.assertIn("chatButton.ClientRectangle.Contains(e.Location)",s)
        self.assertIn("SetInlineChatMode(!InlineChatMode);",s)
        toggle=s.split("name.MouseClick+=",1)[1].split("dockInput.KeyDown+=",1)[0]
        self.assertNotIn("moduleAction",toggle)
        self.assertNotIn("OpenDockInput",toggle)
        self.assertNotIn("CloseDockInput",toggle)
        mode=s.split("internal void SetInlineChatMode",1)[1].split("private void UpdateChatHints",1)[0]
        self.assertNotIn("OpenDockInput",mode)
        self.assertNotIn("CloseDockInput",mode)
        self.assertIn("name.SetChatMode(InlineChatMode)",s)
        self.assertIn("palette.RailPrimary",s)
        self.assertNotIn("name.Visible=false",s)
        self.assertIn("geometry.Input",s)
        self.assertIn('if(addressed&&dockInput.TextLength==0)dockInput.Text="capri, "',s)
        m=read("AvatarForm.CapriDockModules.cs")
        self.assertIn('if(dock.InlineChatMode)ShowDockInput(action=="capri-chat")',m)
        self.assertIn("OnDesktopShortcut(action);",m)
        self.assertIn("chatPanel.ClearUnusedDockAddress();",m)
        self.assertNotIn('case "name-chat-',m)
        self.assertIn("if (!Modular && e.Button == MouseButtons.Right) chat();",s)
    def test_dock_input_only_retains_history_without_passive_preview(self):
        c=read("ChatPanel.cs")
        self.assertIn("turn.SuppressPassivePreview",c)
        self.assertIn("SuppressPassivePreview = suppressNextDockPreview",c)
        self.assertIn("finally{suppressNextDockPreview=false;}",c)
        self.assertIn("try{return TrySubmitQuick(question);}",c)
        self.assertIn("return SubmitCapriQuick(text,true);",read("AvatarForm.CapriDockModules.cs"))
        self.assertIn("chatPanel.TrySubmitDockQuick(message)",read("AvatarForm.cs"))
        g=read("DockLayout.cs")
        self.assertIn("editor=Rectangle.FromLTRB(name.Left,name.Top,menu.Right,menu.Bottom);",g)
        self.assertIn("Scale(editor)",g)

    def test_inline_layout_stays_during_normal_reply(self):
        s=read("CompanionDock.cs")
        self.assertIn('if(submitDockInput(text)){dockInput.Clear();inputDraft="";}',s)
        self.assertIn("if(!inputOpen||!dockInput.Enabled||submitDockInput==null)return;",s)
        m=read("AvatarForm.CapriDockModules.cs")
        self.assertIn("CanUseDockModules(true)",m)
        self.assertIn("dock?.SetDockInputAvailable(available",m)
        self.assertIn("dock.OpenDockInput(addressed);",m)

    def test_minimal_editor_cancel_and_no_hover_tooltips(self):
        s=read("CompanionDock.cs")
        g=read("DockLayout.cs")
        self.assertNotIn("dockSend",s)
        self.assertIn("name=chat=summon=tools=menu=Rectangle.Empty;",g)
        self.assertIn("int h = 38, x = margin;",g)
        self.assertIn("11.5f*geometry.FontScale",s)
        self.assertIn("r.Width,h",s)
        self.assertIn("collapse.SetCancelMode(!geometry.Input.IsEmpty)",s)
        self.assertIn("if(inputOpen)CloseDockInput();else ChangeCollapsed();",s)
        self.assertIn("if(inputOpen)CloseDockInput();else ChangeCompact();",s)
        self.assertIn("if(cancelMode)",s)
        self.assertIn("ToolTip tips = new() { Active = false }",s)
        self.assertIn("Keys.Enter",s)
        self.assertIn("Keys.Escape",s)
        self.assertIn("inputDraft=clear?",s)

    def test_chat_snap_lifecycle_and_draft_preservation(self):
        c=read("ChatPanel.cs")
        a=read("AvatarForm.cs")
        self.assertIn("CapriChatPlacement.DetectDockSnap",c)
        self.assertIn("CapriChatPlacement.AttachedLocation",c)
        self.assertIn("dockSnapSide=null;",c)
        self.assertIn("MarkDockDrag(nextLocation)",c)
        self.assertIn("if(!dockDragMoved)return;",c)
        self.assertIn("capriHeaderTitle.MouseCaptureChanged",c)
        self.assertIn("compactDragHandle.MouseCaptureChanged",c)
        self.assertIn("chatPanel?.BindDockSnapTarget(dock);",a)
        self.assertIn("dock.Move += (_, _) => {FollowDockSeat();chatPanel?.FollowDockAttachment();};",a)
        self.assertIn("dock.Resize += (_, _) => {FollowDockSeat();chatPanel?.FollowDockAttachment();};",a)
        plain=c.split("internal void ClearUnusedDockAddress()",1)[1].split("internal bool TryPrefillDockTool",1)[0]
        self.assertIn('input.Text.Trim().Equals("capri,",StringComparison.OrdinalIgnoreCase)',plain)
        self.assertNotIn("TrySubmit",plain)
        self.assertNotIn("SendCurrent",plain)

    def test_inline_switch_preserves_native_shell(self):
        s=read("CompanionDock.cs")
        g=read("DockLayout.cs")
        self.assertIn("editor=Rectangle.FromLTRB(name.Left,name.Top,menu.Right,menu.Bottom);",g)
        self.assertNotIn("inline ? 44",g)
        self.assertIn("if(Size!=geometry.Size)Size=geometry.Size;",s)
        self.assertIn("shellRegionSize!=ClientSize",s)
        self.assertIn("if(Location!=clamped)Location=clamped;",s)
        self.assertIn("LayoutDock(Location,false);Activate();",s)
        self.assertIn('inputOpen=false;dockInput.Text="";\n        LayoutDock(Location,false);',s)

    def test_tools_popup_owns_surface_without_avatar_z_order_fight(self):
        a=read("AvatarForm.cs")
        m=read("AvatarForm.CapriDockModules.cs")
        repair=a.split("private void EnsureTopmost(bool force = false)",1)[1].split("private static void ReassertCapriOverlay",1)[0]
        self.assertLess(repair.index("if(DockToolsOwnsSurface)return;"),repair.index("SetWindowPos(Handle"))
        self.assertIn("!exclusiveFace && !DockToolsOwnsSurface && CapriUiOverlayPolicy.CanShowPassiveAnswer",a)
        self.assertIn("!exclusiveFace && !DockToolsOwnsSurface && CapriUiOverlayPolicy.CanKeepQuickInput",a)
        self.assertIn('bool eligible = packId == "capri-desktop" && Visible && !DockToolsOwnsSurface',a)
        self.assertIn("private bool DockToolsOwnsSurface => openingDockTools ||",m)
        self.assertIn("finally{openingDockTools=false;}",m)
        self.assertIn("panel.VisibleChanged+=",m)
        self.assertIn("if(!closing&&!IsDisposed&&!DockToolsOwnsSurface)",m)
        self.assertIn("EnsureTopmost(force:true);",m)

    def test_music_right_click_and_manual_visibility(self):
        s=read("CompanionDock.cs")
        m=read("CapriMusicPanel.cs")
        self.assertIn('if(e.Button==MouseButtons.Left)moduleAction?.Invoke("tools")',s)
        self.assertIn('else if(e.Button==MouseButtons.Right)moduleAction?.Invoke("music-toggle")',s)
        self.assertNotIn("toolsButton.Click+=",s)
        self.assertIn('case "music-toggle":dockTools?.Hide();dockMusic?.Toggle();break;',read("AvatarForm.CapriDockModules.cs"))
        self.assertIn("manualHidden=true;expanded=manualOpen=false",m)
        self.assertIn("bool newPlayback=playing&&(id!=source||!lastPlaying);",m)
        self.assertIn("if(newPlayback){manualHidden=false;suppressed=",m)
        self.assertIn("if(manualHidden){panel.Hide();mini.Hide();return;}",m)
    def test_music_overlay_drag_snap_and_passive_position(self):
        m=read("CapriMusicPanel.cs")
        self.assertIn("title.MouseDown+=",m)
        self.assertIn("title.MouseCaptureChanged+=",m)
        self.assertIn("movedPanel=true;attachedSide=null;attachmentParent=null;panel.Location=nextLocation;",m)
        self.assertIn("CapriChatPlacement.DetectDockSnap",m)
        self.assertIn("CapriChatPlacement.AttachedLocation",m)
        self.assertIn("if(draggingPanel)return true;",m)
        self.assertIn("if(panel.Location!=at)panel.Location=at;",m)
        self.assertIn("IntersectsWith(chat.Bounds)",m)
    def test_overlay_seating_uses_only_visible_local_surfaces(self):
        a=read("AvatarForm.cs")
        m=read("AvatarForm.CapriDockModules.cs")
        self.assertIn("DockSeatSupport => dockSeatOverlay ?? dock",m)
        self.assertIn("if(chatPanel is {Visible:true,IsDisposed:false})yield return chatPanel;",m)
        self.assertIn("if(dockMusic?.VisibleSurface is Form music)yield return music;",m)
        self.assertIn("if(TryOverlaySeatOnRelease(pointer,now))return true;",a)
        self.assertIn("foreach(var overlay in DockOverlaySeats())",a)
        self.assertIn("SetOverlaySeat(overlay,now)",a)
        self.assertIn("if(overlay.IsDisposed||!overlay.Visible){FloatAfterObstruction(now);return;}",a)
        self.assertIn("DockSeatSupport is not { Visible: true, IsDisposed: false } seatSupport",a)
        self.assertIn("()=>CanUseDockModules(true,true),CanShowDockModules",m)

    def test_fixed_parent_stack_and_taskbar_snap(self):
        c=read("ChatPanel.cs")
        m=read("CapriMusicPanel.cs")
        a=read("AvatarForm.CapriDockModules.cs")
        d=read("CompanionDock.cs")
        self.assertIn("AttachmentOffset(target.Bounds,Bounds,edge)",c)
        self.assertIn("AttachmentOffset(target.Bounds,panel.Bounds,edge)",m)
        self.assertIn("chatPanel.AttachmentParent!=dockMusic?.Surface",a)
        self.assertIn("dockMusic?.AttachmentParent==chatPanel?null",a)
        self.assertIn("CapriChatPlacement.SnapTaskbar",d)
        self.assertIn("Array.ConvertAll(Screen.AllScreens,screen=>screen.Bounds)",d)
        self.assertNotIn("foreach(var alternative",c.split("internal void FollowDockAttachment()",1)[1].split("private Rectangle resizeStartBounds",1)[0])
        self.assertNotIn("foreach(var candidate",m.split("private bool Position(DockPreferences p)",1)[1].split("private async Task PollAsync",1)[0])

    def test_themed_music_progress_and_metadata(self):
        m=read("CapriMusicPanel.cs")
        self.assertIn("panel.UseMusicChrome()",m)
        self.assertIn("artist.Text=artistCaption",m)
        self.assertIn("Math.Clamp(pos.TotalSeconds/total.TotalSeconds,0,1)",m)
        self.assertIn("musicPalette.RailPrimary",m)
        self.assertIn("if(!p.MusicShowTitle){detail.Text=",m)
        self.assertIn("artist.Text=",m)
