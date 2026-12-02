using System;
using System.Windows.Forms;

namespace Satou.Desktop;

internal sealed partial class SettingsForm
{
    private Panel BuildCapriAvatarCommand()
    {
        var page=NewPage("Avatar Control");
        var panel=Stack(page);
        panel.Controls.Add(TextLine("Avatar Control // ACE-01 · Command Foundation",40,true));
        panel.Controls.Add(TextLine("Izin lokal per sesi, default OFF. Mengaktifkan pose manual melalui ACE; tidak mengaktifkan event otomatis, akses file, tool CIAE atau izin Groq.",100));
        var status=TextLine("Membaca status...",110);
        void Status(string command="ace-status")
        {status.Text=aieProbeCommand?.Invoke(command) ?? "UNAVAILABLE";}
        panel.Controls.Add(MakeButton("ON · izinkan Avatar Control sesi ini",(_,_)=>Status("ace-enable")));
        panel.Controls.Add(MakeButton("OFF · nonaktifkan Avatar Control",(_,_)=>Status("ace-disable")));
        panel.Controls.Add(MakeButton("Baca status / hasil terakhir",(_,_)=>Status()));
        panel.Controls.Add(status);
        panel.Controls.Add(TextLine("COMMAND PALETTE & PREVIEW",38,true));
        var items=CapriAvatarCommandPolicy.Catalog;
        var choice=MakeChoice(Array.ConvertAll(items,x=>x.Label+" · "+x.Mode),0);
        var result=TextLine("Pilih aksi lalu preview.",230);
        panel.Controls.Add(SettingRow("Aksi avatar","Katalog lokal; aksi ditolak bila mode tidak kompatibel.",choice,84));
        panel.Controls.Add(MakeButton("▶ Jalankan aksi terpilih",(_,_)=>{
            if(choice.SelectedIndex<0 || choice.SelectedIndex>=items.Length) return;
            result.Text=aieProbeCommand?.Invoke("ace-preview:"+items[choice.SelectedIndex].Id) ?? "UNAVAILABLE";
        }));
        panel.Controls.Add(MakeButton("■ Stop aksi avatar",(_,_)=>result.Text=aieProbeCommand?.Invoke("ace-preview:stop") ?? "UNAVAILABLE"));
        panel.Controls.Add(result);
        panel.Controls.Add(TextLine("CHAT / VOICE / SLASH",38,true));
        panel.Controls.Add(TextLine("Chat: Capri, menari. Voice: F9, ucapkan perintah yang sama, review dan F8. Slash di full Chat: /avatar dance. /avatar menampilkan katalog. Aksi tertutup untuk perintah bebas, negasi atau rangkaian kompleks.",112));
        panel.Controls.Add(TextLine(CapriAvatarCommandPolicy.Help(),520));
        page.VisibleChanged+=(_,_)=>{if(page.Visible) Status();};
        Status();
        return page;
    }
}
