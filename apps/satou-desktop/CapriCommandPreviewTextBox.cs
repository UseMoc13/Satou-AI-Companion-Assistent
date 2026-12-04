using System;
using System.Collections.Generic;
using System.Drawing;
using System.Linq;
using System.Windows.Forms;

namespace Satou.Desktop;

// Visual only: the native Text is always exactly the owner's draft.
internal sealed class CapriCommandPreviewTextBox : TextBox
{
    internal CapriSlashCatalog.Entry? PreviewEntry { get; private set; }
    internal bool HasInlinePreview=>Focused && Enabled && SelectionLength==0 &&
        SelectionStart==TextLength && !Multiline && TextLength>0 &&
        CapriCommandSuggestionPolicy.PreviewSuffix(Text,PreviewEntry?.Id).Length>0;
    internal void SetPreview(CapriSlashCatalog.Entry? entry)
    {
        PreviewEntry=entry;
        Invalidate();
    }
    protected override void OnTextChanged(EventArgs e){base.OnTextChanged(e);Invalidate();}
    protected override void OnGotFocus(EventArgs e){base.OnGotFocus(e);Invalidate();}
    protected override void OnLostFocus(EventArgs e){base.OnLostFocus(e);Invalidate();}
    protected override void OnKeyUp(KeyEventArgs e){base.OnKeyUp(e);Invalidate();}
    protected override void OnMouseUp(MouseEventArgs e){base.OnMouseUp(e);Invalidate();}
    protected override void WndProc(ref Message m)
    {
        base.WndProc(ref m);
        if(m.Msg!=0x000f || !IsHandleCreated || IsDisposed || !HasInlinePreview)return;
        string suffix=CapriCommandSuggestionPolicy.PreviewSuffix(Text,PreviewEntry?.Id);
        Point last=GetPositionFromCharIndex(TextLength-1);
        if(last.X<0 || last.Y<0)return;
        using var graphics=Graphics.FromHwnd(Handle);
        var flags=TextFormatFlags.NoPadding|TextFormatFlags.NoPrefix|TextFormatFlags.SingleLine;
        int width=TextRenderer.MeasureText(graphics,Text[^1..],Font,Size.Empty,flags).Width;
        Point end=GetPositionFromCharIndex(TextLength);
        int x=end.X>last.X?end.X:last.X+Math.Max(1,width);
        int right=ClientSize.Width-2;
        if(x<0 || x>=right)return;
        Color ghost=Color.FromArgb((ForeColor.R+2*BackColor.R)/3,(ForeColor.G+2*BackColor.G)/3,(ForeColor.B+2*BackColor.B)/3);
        int height=Math.Min(ClientSize.Height-last.Y,Font.Height+3);
        if(height<=0)return;
        TextRenderer.DrawText(graphics,suffix,Font,new Rectangle(x,last.Y,right-x,height),
            ghost,flags|TextFormatFlags.EndEllipsis);
    }
}

// Enumerate only on explicit possession discovery; use existing bounded
// eligibility filter. No title/content/path/handle is included in UI rows.
internal static class CapriCommandDiscovery
{
    private static string[] Apps(string text)
    {
        if(!CapriCommandSuggestionPolicy.WantsPossessionTargets(text))return Array.Empty<string>();
        var windows=CompanionWindowSurfaces.AceWindows(out bool complete,includeMinimized:true);
        return complete?windows.Select(w=>w.App).Distinct(StringComparer.Ordinal).ToArray():Array.Empty<string>();
    }
    internal static IReadOnlyList<CapriSlashCatalog.Entry> Search(string text,string? root)=>
        CapriCommandSuggestionPolicy.Search(text,SettingsForm.ReadLaunchDiscovery(root),Apps(text));
    internal static bool TrySelect(string text,CapriSlashCatalog.Entry entry,string? root,out string draft)=>
        CapriCommandSuggestionPolicy.TrySelectDraft(text,entry,out draft,SettingsForm.ReadLaunchDiscovery(root),Apps(text));
}
