using System;
using System.Windows.Forms;

namespace Satou.Desktop;

internal sealed partial class SettingsForm
{
    private Panel BuildCapriAvatarCommand()
    {
        var page=NewPage("Avatar Control");
        var panel=Stack(page);
        panel.Controls.Add(TextLine("Avatar Control // ACE-03 · Floating Face Expansion",40,true));
        panel.Controls.Add(TextLine("Izin lokal tersimpan hingga dinonaktifkan. Default ON sesuai preferensi pengguna; OFF tersimpan. Mengaktifkan pose manual melalui ACE; tidak mengaktifkan event otomatis, akses file, tool CIAE atau izin Groq.",100));
        var status=TextLine("Membaca status...",145);
        void Status(string command="ace-status")
        {status.Text=aieProbeCommand?.Invoke(command) ?? "UNAVAILABLE";}
        panel.Controls.Add(MakeButton("ON · simpan izin Avatar Control",(_,_)=>Status("ace-enable")));
        panel.Controls.Add(MakeButton("OFF · cabut izin Avatar Control",(_,_)=>Status("ace-disable")));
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
        panel.Controls.Add(TextLine("ADVANCED BODY SEQUENCE · PREVIEW",38,true));
        var examples=new[]{"Capri, lompat tiga kali","Capri, menari selama 5 detik lalu berdiri","Capri, tidur selama 5 detik lalu bangun","Capri, lompat dua kali lalu duduk di taskbar","Capri, duduk di jendela ini","Capri, berbaring di jendela ini","Capri, sini dekat mouse"};
        var sequence=MakeChoice(examples,0);
        panel.Controls.Add(SettingRow("Sequence","Untuk target jendela, pilih jendela normal dalam 3 detik. Cursor perlu area aman di luar Settings.",sequence,96));
        panel.Controls.Add(MakeButton("▶ Jalankan sequence terpilih",(_,_)=>{
            if(sequence.SelectedIndex>=0) result.Text=aieProbeCommand?.Invoke("ace-sequence:"+examples[sequence.SelectedIndex]) ?? "UNAVAILABLE";
        }));
        panel.Controls.Add(MakeButton("Baca progress sequence",(_,_)=>Status()));
        panel.Controls.Add(MakeButton("■ Batalkan sequence",(_,_)=>{result.Text=aieProbeCommand?.Invoke("ace-preview:stop") ?? "UNAVAILABLE";Status();}));
        panel.Controls.Add(TextLine("FLOATING FACE · EXPRESSION & DIGITAL EFFECTS",38,true));
        var faceItems=CapriAceFacePolicy.Catalog;
        var faceChoice=MakeChoice(Array.ConvertAll(faceItems,x=>x.Label+" · "+x.Duration+"ms"),0);
        var faceResult=TextLine("Aktifkan Floating Face dahulu.",100);
        panel.Controls.Add(SettingRow("Face Action","Aksi sementara; kembali ke ekspresi asli, anchor tidak bergerak.",faceChoice,88));
        panel.Controls.Add(MakeButton("▶ Preview Face action",(_,_)=>{
            if(faceChoice.SelectedIndex>=0) faceResult.Text=aieProbeCommand?.Invoke("ace-preview:"+faceItems[faceChoice.SelectedIndex].Id) ?? "UNAVAILABLE";
        }));
        panel.Controls.Add(MakeButton("Reset ekspresi wajah",(_,_)=>faceResult.Text=aieProbeCommand?.Invoke("ace-preview:face-reset") ?? "UNAVAILABLE"));
        panel.Controls.Add(faceResult);
        panel.Controls.Add(TextLine("CHAT / VOICE / SLASH",38,true));
        panel.Controls.Add(TextLine("Chat: Capri, menari. Voice: F9, ucapkan perintah yang sama, review dan F8. Slash di full Chat: /avatar dance. /avatar menampilkan katalog. ACE-02: hop 1–5 kali, dance/sleep 1–15 detik, maksimal 8 langkah dengan kata lalu. Perintah bebas, negasi, dan target nama aplikasi belum didukung.",112));
        panel.Controls.Add(TextLine(CapriAvatarCommandPolicy.Help(),520));
        panel.Controls.Add(TextLine(CapriAceFacePolicy.Help(),640));
        page.VisibleChanged+=(_,_)=>{if(page.Visible) Status();};
        Status();
        return page;
    }
}
