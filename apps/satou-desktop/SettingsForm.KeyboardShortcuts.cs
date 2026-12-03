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
        panel.Controls.Add(TextLine("Ketik nama tombol (jangan tekan kombinasi saat mengedit). F1–F24 kecuali F12, atau Ctrl/Alt/Shift + tombol fungsi. Huruf/angka perlu Ctrl atau Alt. Kosong = OFF. ESC, F12 dan Ctrl+C tetap tersedia. Simpan dan restart seluruh launcher.",128));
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
        var fields=new Dictionary<string,TextBox>();
        foreach(var entry in values)
        {
            panel.Controls.Add(TextLine(names[entry.Key],29,true));
            var input=new TextBox{Width=300,MaxLength=40,Text=entry.Value,BackColor=Surface,ForeColor=Foreground};
            DarkNative(input);fields[entry.Key]=input;panel.Controls.Add(input);
        }
        panel.Controls.Add(MakeButton("Simpan mapping · restart diperlukan",(_,_)=>{
            var map=fields.ToDictionary(p=>p.Key,p=>p.Value.Text.Trim(),StringComparer.Ordinal);
            status.Text=KeyboardShortcuts.Save(projectRoot,map,out var error)?
                "Tersimpan. Restart seluruh launcher untuk menerapkan.":error;
        }));
        panel.Controls.Add(MakeButton("Reset ke default (draft)",(_,_)=>{
            foreach(var entry in KeyboardShortcuts.Defaults())fields[entry.Key].Text=entry.Value;
            status.Text="Default di editor. Klik Simpan untuk menerapkan.";
        }));
        return page;
    }
}
