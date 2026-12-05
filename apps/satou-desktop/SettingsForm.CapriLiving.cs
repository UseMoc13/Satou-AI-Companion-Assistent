using System;
using System.Windows.Forms;
namespace Satou.Desktop;
internal sealed partial class SettingsForm
{
    private Panel BuildCapriLiving()
    {
        var page=NewPage("Living Companion");var panel=Stack(page);
        panel.Controls.Add(TextLine("CAPRI // LIVING COMPANION",38,true));
        panel.Controls.Add(TextLine("Salam startup sekali setelah VoiceEngine siap. Ajakan ngobrol lokal dan ekspresi Body/Floating Face berjalan lebih sering dengan interval acak. Capri tetap bisa diajak ngobrol; jeda hanya menghentikan inisiatif spontan. Tidak membaca layar, melakukan aksi PC, atau memakai Groq.",105));
        var p=CapriLivingPreferences.Load(projectRoot);
        var start=new CheckBox{Text="Sapa saat startup",Checked=p.Startup,AutoSize=true,BackColor=Surface,ForeColor=Foreground};
        var talk=new CheckBox{Text="Ajakan ngobrol spontan",Checked=p.Speech,AutoSize=true,BackColor=Surface,ForeColor=Foreground};
        var expression=new CheckBox{Text="Ekspresi spontan (Body / Floating Face)",Checked=p.Expression,AutoSize=true,BackColor=Surface,ForeColor=Foreground};
        panel.Controls.Add(SettingRow("Startup greeting","Sekali per proses Capri, minimal 2 detik setelah VoiceEngine siap. Input biasa tidak menunda salam; aktivitas prioritas tetap memblokir (maks. 90 detik).",start,108));
        panel.Controls.Add(SettingRow("Random conversation","Default ON. Capri sesekali membuka topik sendiri; setelah kamu menanggapi, obrolan biasa tetap bisa dilanjutkan. Interval awal 3–8 menit saat idle.",talk,100));
        panel.Controls.Add(SettingRow("Random expression","Default ON. Face: ekspresi wajah acak. Body: reaksi hop singkat. Tidak menjalankan gerakan desktop atau teleport.",expression,100));
        NumericUpDown Number(int min,int max,int value)
        {
            var n=new NumericUpDown {Minimum=min,Maximum=max,Increment=1,Value=value,
                Width=118,Height=30,BackColor=Surface,ForeColor=Foreground,TextAlign=HorizontalAlignment.Center};
            DarkNative(n);return n;
        }
        var min=Number(1,60,p.MinMinutes);var max=Number(1,180,p.MaxMinutes);
        panel.Controls.Add(SettingRow("Jeda minimum (menit)","Countdown dimulai setelah kondisi idle.",min,90));
        panel.Controls.Add(SettingRow("Jeda maksimum (menit)","Interval diacak; aktivitas mereset countdown.",max,90));
        var status=TextLine("Simpan untuk menerapkan; preview tidak mengubah izin.",150);panel.Controls.Add(status);
        var pauseMinutes=Number(1,1440,5);
        panel.Controls.Add(SettingRow("Jeda inisiatif spontan","Hanya menghentikan dialog dan ekspresi acak; chat langsung tetap aktif. Maksimum 24 jam.",pauseMinutes,88));
        panel.Controls.Add(MakeButton("DIAMKAN CAPRI SEMENTARA",(_,_)=>{
            status.Text=aieProbeCommand?.Invoke("living-pause:"+((int)pauseMinutes.Value*60).ToString())??"UNAVAILABLE";
        }));
        panel.Controls.Add(MakeButton("IZINKAN CAPRI BERBICARA LAGI",(_,_)=>{
            status.Text=aieProbeCommand?.Invoke("living-resume")??"UNAVAILABLE";
        }));
        panel.Controls.Add(MakeButton("SIMPAN LIVING COMPANION",(_,_)=>{
            var next=new CapriLivingPreferences(start.Checked,talk.Checked,expression.Checked,(int)min.Value,(int)max.Value);
            status.Text=!next.Valid?"INVALID · maksimum harus >= minimum":aieProbeCommand?.Invoke("living-save:"+next.Format())??"UNAVAILABLE";
        }));
        panel.Controls.Add(MakeButton("PREVIEW SALAM STARTUP",(_,_)=>status.Text=aieProbeCommand?.Invoke("living-preview-start")??"UNAVAILABLE"));
        panel.Controls.Add(MakeButton("PREVIEW AJAKAN NGOBROL",(_,_)=>status.Text=aieProbeCommand?.Invoke("living-preview-talk")??"UNAVAILABLE"));
        panel.Controls.Add(MakeButton("PREVIEW EKSPRESI VISUAL · mode aktif",(_,_)=>status.Text=aieProbeCommand?.Invoke("living-preview-expression")??"UNAVAILABLE"));
        panel.Controls.Add(MakeButton("BACA STATUS",(_,_)=>status.Text=aieProbeCommand?.Invoke("living-status")??"UNAVAILABLE"));
        panel.Controls.Add(MakeButton("STOP / RESET COUNTDOWN",(_,_)=>status.Text=aieProbeCommand?.Invoke("living-stop")??"UNAVAILABLE"));
        panel.Controls.Add(TextLine("Audio mengikuti mode respons Avatar Control (Silent mematikan suara). Perintah: “Capri, tolong diam 5 menit”, “Capri, bicara lagi dalam 2 menit”, atau “Capri, kamu bisa berbicara sekarang”. Jeda hanya menghentikan dialog/ekspresi spontan; Capri tetap menjawab chat dan perintah langsung. ESC atau STOP membatalkan audio Living. Gesture, PC Control, fullscreen dan Settings memblokir event otomatis baru.",125));
        return page;
    }
}
