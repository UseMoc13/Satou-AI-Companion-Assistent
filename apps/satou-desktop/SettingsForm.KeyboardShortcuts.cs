using System;
using System.Collections.Generic;
using System.Linq;
using System.Windows.Forms;

namespace Satou.Desktop;

internal sealed partial class SettingsForm
{
    private Panel BuildKeyboardShortcuts()
    {
        var page=NewPage("Keyboard Shortcuts");
        var panel=Stack(page);
        panel.Controls.Add(TextLine("KEYBOARD SHORTCUTS · GLOBAL",44,true));
        panel.Controls.Add(TextLine("Klik keybind, lalu tekan tombol atau kombinasi langsung. F1–F24 kecuali F12; NumPad 0–9 dan operator (NumLock ON); huruf/angka utama perlu Ctrl atau Alt. Gunakan OFF untuk menonaktifkan. ESC membatalkan capture; ESC, F12 dan Ctrl+C tetap dilindungi. Simpan dan restart seluruh launcher.",128));
        var values=KeyboardShortcuts.Load(projectRoot,out string source);
        var status=TextLine(source,60);
        panel.Controls.Add(status);
        var names=new Dictionary<string,string>{
            ["mic"]="Voice · Record / ulang",["confirm"]="Voice · Konfirmasi",["edit"]="Voice · Edit terminal",
            ["cancel-extra"]="Voice · STOP tambahan",["gesture-stop-extra"]="Gesture · STOP tambahan",
            ["chat"]="Open Chat",["capri-chat"]="Open Chat + capri, ",
            ["all-chat"]="All Chat",["quick-input"]="Avatar · Quick Input",
            ["tools"]="Chat · Tool Palette",["settings"]="Settings",
            ["recall"]="Avatar · Panggil / recall",["hide"]="Avatar · Hide",["body-face"]="Capri · Body / Floating Face",
            ["gesture-start"]="Gesture · Buka persetujuan Start",["pc-stop"]="PC Control · STOP",["dock-toggle"]="Dock · Hide / Show"};
        var fields=new Dictionary<string,Button>();
        var draft=new Dictionary<string,string>(values,StringComparer.Ordinal);
        void SetDraft(string id,string value)
        {
            draft[id]=value;fields[id].Text=value.Length==0?"OFF  ·  klik untuk atur":value+"  ·  Ubah";
        }
        foreach(var entry in values)
        {
            string id=entry.Key;
            panel.Controls.Add(TextLine(names[id],29,true));
            var row=new FlowLayoutPanel{Width=564,Height=52,WrapContents=false,Margin=new Padding(0)};
            var input=MakeButton("",(_,_)=>{
                using var capture=new KeyboardCaptureDialog(draft[id],Surface,Foreground,Border,
                    candidate=>draft.Any(x=>x.Key!=id&&x.Value.Length>0&&x.Value==candidate));
                if(capture.ShowCapture(this)==DialogResult.OK)
                {
                    SetDraft(id,capture.Value);
                    status.Text="Draft diubah. Klik Simpan untuk menerapkan.";
                }
            });
            input.Width=380;input.AccessibleName=names[id]+" · rekam keybind";
            fields[id]=input;SetDraft(id,entry.Value);
            var clear=MakeButton("OFF",(_,_)=>{SetDraft(id,"");status.Text="Draft OFF. Klik Simpan untuk menerapkan.";});
            clear.Width=140;clear.AccessibleName=names[id]+" · nonaktifkan";
            row.Controls.Add(input);row.Controls.Add(clear);panel.Controls.Add(row);
        }
        panel.Controls.Add(MakeButton("Simpan mapping · restart diperlukan",(_,_)=>{
            status.Text=KeyboardShortcuts.Save(projectRoot,draft,out var error)?
                "Tersimpan. Restart seluruh launcher untuk menerapkan.":error;
        }));
        panel.Controls.Add(MakeButton("Reset ke default (draft)",(_,_)=>{
            foreach(var entry in KeyboardShortcuts.Defaults())SetDraft(entry.Key,entry.Value);
            status.Text="Default di editor. Klik Simpan untuk menerapkan.";
        }));
        return page;
    }
}
