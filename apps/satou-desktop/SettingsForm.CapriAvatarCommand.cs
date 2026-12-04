using System;
using System.Windows.Forms;

namespace Satou.Desktop;

internal sealed partial class SettingsForm
{
    private Panel BuildCapriAvatarCommand()
    {
        var page=NewPage("Avatar Control");
        var panel=Stack(page);
        panel.Controls.Add(TextLine("Avatar Control // ACE Finalization",40,true));
        panel.Controls.Add(TextLine("Izin lokal tersimpan hingga dinonaktifkan. Default ON sesuai preferensi pengguna; OFF tersimpan. Mengaktifkan pose manual melalui ACE; tidak mengaktifkan event otomatis, akses file, tool CIAE atau izin Groq.",100));
        var status=TextLine("Membaca status...",320);
        void Status(string command="ace-status")
        {status.Text=aieProbeCommand?.Invoke(command) ?? "UNAVAILABLE";}
        panel.Controls.Add(MakeButton("ON · simpan izin Avatar Control",(_,_)=>Status("ace-enable")));
        panel.Controls.Add(MakeButton("OFF · cabut izin Avatar Control",(_,_)=>Status("ace-disable")));
        panel.Controls.Add(MakeButton("Baca status / hasil terakhir",(_,_)=>Status()));
        panel.Controls.Add(MakeButton("■ Stop aksi lokal ACE",(_,_)=>{
            Status("ace-preview:stop");
        }));
        panel.Controls.Add(status);
        panel.Controls.Add(TextLine("COMMAND GUIDE · READ ONLY",38,true));
        panel.Controls.Add(TextLine("Cari nama aksi, kategori atau alias. Panduan hanya membaca contoh canonical lokal, tidak menjalankan perintah. Rekomendasi aplikasi terdaftar dan jendela aktual tetap tersedia di input chat.",105));
        var guideFilter=new TextBox {Width=300,MaxLength=120,PlaceholderText="Contoh: joget, possession, layout"};
        DarkNative(guideFilter);
        var guideResult=new TextBox {Multiline=true,ReadOnly=true,ScrollBars=ScrollBars.Vertical,Height=240,Width=400,WordWrap=true};
        DarkNative(guideResult);
        void Guide()=>guideResult.Text=CapriCommandSuggestionPolicy.Guide(guideFilter.Text);
        guideFilter.TextChanged+=(_,_)=>Guide();
        panel.Controls.Add(guideFilter);panel.Controls.Add(guideResult);Guide();
        panel.Controls.Add(TextLine("ACTION RESPONSE · VOICE FREQUENCY",38,true));
        panel.Controls.Add(TextLine("Atur suara untuk perintah ACE (Body, Face, Possession, Window). Silent: tanpa suara ACE. Minimal: aksi ekspresif diam; konfirmasi penting tetap bersuara. Natural: variasi dan jeda diam. Always Speak: semua feedback yang memiliki cue diucapkan jika voice siap. Teks tetap ditampilkan. Tidak mengubah suara percakapan, CIAE, izin atau Audio Bank.",170));
        var responseModes=CapriAceResponsePreferences.Modes;
        var responseChoice=MakeChoice(new[]{"Silent","Minimal","Natural (default)","Always Speak"},2);
        var responseResult=TextLine("Membaca mode tersimpan...",135);
        void ReadResponseMode()
        {
            string mode=aieProbeCommand?.Invoke("ace-response-status") ?? "UNAVAILABLE";
            int i=Array.IndexOf(responseModes,mode);
            if(i>=0)responseChoice.SelectedIndex=i;
            responseResult.Text=i>=0?"Mode aktif: "+responseChoice.Items[i]:"Status: "+mode;
        }
        panel.Controls.Add(SettingRow("Action Response","Simpan mode lokal; langsung berlaku untuk feedback berikutnya.",responseChoice,86));
        panel.Controls.Add(MakeButton("Simpan Action Response",(_,_)=>{
            int i=responseChoice.SelectedIndex;
            if(i<0 || i>=responseModes.Length)return;
            string result=aieProbeCommand?.Invoke("ace-response-mode:"+responseModes[i]) ?? "UNAVAILABLE";
            if(result==responseModes[i])ReadResponseMode();
            else responseResult.Text="Gagal menyimpan: "+result;
        }));
        panel.Controls.Add(MakeButton("▶ Preview respons ekspresif (tanpa aksi)",(_,_)=>{
            responseResult.Text=aieProbeCommand?.Invoke("ace-response-preview:expression") ?? "UNAVAILABLE";
        }));
        panel.Controls.Add(MakeButton("▶ Preview feedback izin (tanpa aksi)",(_,_)=>{
            responseResult.Text=aieProbeCommand?.Invoke("ace-response-preview:result") ?? "UNAVAILABLE";
        }));
        panel.Controls.Add(responseResult);
        panel.Controls.Add(TextLine("CONTEXTUAL ACTION RESPONSE",38,true));
        panel.Controls.Add(TextLine("Jika Mood Engine aktif, sebagian respons ekspresif mengikuti mood sesi: Happy/Playful lebih ceria, Curious/Focused lebih terarah, Sleepy lebih santai. Calm/OFF memakai respons lama. Frekuensi suara, izin dan hasil aksi tidak berubah. Gunakan preview ekspresif di atas untuk mendengar variasi.",140));
        var contextResult=TextLine("Membaca mood respons...",65);
        void ReadContext()=>contextResult.Text=aieProbeCommand?.Invoke("ace-response-context") ?? "UNAVAILABLE";
        panel.Controls.Add(MakeButton("Baca mood & gaya respons",(_,_)=>ReadContext()));
        panel.Controls.Add(contextResult);
        page.VisibleChanged+=(_,_)=>{if(page.Visible){ReadResponseMode();ReadContext();}};
        ReadResponseMode();ReadContext();
        panel.Controls.Add(TextLine("POSSESSED · WINDOW CONTROL",38,true));
        panel.Controls.Add(TextLine("Izin kontrol jendela dan eksekusi massal. Default OFF; pengaturan tersimpan. Perintah massal eksplisit langsung dijalankan; tutup satu jendela tetap mengikuti konfirmasi sebelumnya. Tidak force kill.",125));
        panel.Controls.Add(MakeButton("ON · izinkan kontrol jendela Possessed",(_,_)=>Status("ace-window-enable")));
        panel.Controls.Add(MakeButton("OFF · cabut izin kontrol jendela",(_,_)=>Status("ace-window-disable")));
        var windowResult=TextLine("Pilih aksi pada target Possessed aktif.",110);
        foreach(string op in new[]{"maximize","minimize","restore","close","move-left","move-right","move-up","move-down","snap-left","snap-right","center","resize-800x600","resize-1024x768"})
            panel.Controls.Add(MakeButton("Jalankan · "+op,(_,_)=>{windowResult.Text=aieProbeCommand?.Invoke("ace-preview:window:"+op+":current") ?? "UNAVAILABLE";Status();}));
        panel.Controls.Add(windowResult);
        panel.Controls.Add(TextLine("MASS WINDOW CONTROL · EXECUTION MODE",38,true));
        var bulkChoice=MakeChoice(new[]{"Direct Control","Sequential Possession"},0);
        var bulkStatus=TextLine("Membaca mode eksekusi...",85);
        void ReadBulkMode()
        {
            string mode=aieProbeCommand?.Invoke("ace-bulk-mode-status") ?? "UNAVAILABLE";
            if(mode is "direct" or "sequential")bulkChoice.SelectedIndex=mode=="sequential"?1:0;
            bulkStatus.Text="Mode aktif: "+mode;
        }
        panel.Controls.Add(SettingRow("Mode eksekusi semua jendela","Direct: tanpa perpindahan avatar. Sequential: Face sekali, rasuki, eksekusi, langsung pindah target, lalu kembali ke Face.",bulkChoice,110));
        panel.Controls.Add(TextLine("Mode tersimpan. Sequential memfokuskan/restore target bila perlu. Tambahkan 'kecuali jendela aktif' untuk melindungi jendela awal. Perintah massal langsung berjalan bila kedua izin kontrol aktif. Dialog simpan aplikasi tetap berlaku.",120));
        panel.Controls.Add(MakeButton("Simpan mode eksekusi massal",(_,_)=>{
            string mode=bulkChoice.SelectedIndex==1?"sequential":"direct";
            string result=aieProbeCommand?.Invoke("ace-bulk-mode:"+mode) ?? "UNAVAILABLE";
            if(result==mode)ReadBulkMode();else bulkStatus.Text="Gagal menyimpan: "+result;
        }));
        panel.Controls.Add(bulkStatus);
        page.VisibleChanged+=(_,_)=>{if(page.Visible)ReadBulkMode();};
        ReadBulkMode();
        panel.Controls.Add(TextLine("POSSESSED · ADVANCED LAYOUT & FOCUS",38,true));
        panel.Controls.Add(TextLine("Fokus hanya dengan permintaan eksplisit. Layout bekerja pada jendela normal tanpa mengambil fokus; undo satu perubahan posisi/ukuran terverifikasi pada monitor yang sama, berlaku 120 detik dan tidak menimpa perubahan manual.",125));
        var advancedResult=TextLine("Baca status atau pilih layout.",180);
        foreach(var op in new[]{("Baca status jendela","window-status"),("Fokuskan jendela","focus"),("Penuhi area kerja","layout-fit"),
            ("Kiri atas","layout-top-left"),("Kanan atas","layout-top-right"),("Kiri bawah","layout-bottom-left"),("Kanan bawah","layout-bottom-right"),("Undo layout terakhir","undo-geometry")})
            panel.Controls.Add(MakeButton(op.Item1,(_,_)=>{
                advancedResult.Text=aieProbeCommand?.Invoke("ace-preview:window:"+op.Item2+":current") ?? "UNAVAILABLE";
                Status();
            }));
        panel.Controls.Add(advancedResult);
        panel.Controls.Add(TextLine("POSSESSED · MULTI-MONITOR",38,true));
        panel.Controls.Add(TextLine("Rasuki jendela normal dan aktifkan izin Window Control untuk memindahkannya. Baca daftar Capri terlebih dahulu; nomor berlaku 60 detik. Monitor utama bisa dipilih langsung. Ukuran dipertahankan, tanpa aktivasi fokus. Jika tidak muat, aksi ditolak.",140));
        var monitorResult=TextLine("Rasuki jendela, lalu baca daftar monitor.",230);
        panel.Controls.Add(MakeButton("Baca daftar monitor Capri",(_,_)=>{
            monitorResult.Text=aieProbeCommand?.Invoke("ace-preview:window:monitor-list:current") ?? "UNAVAILABLE";
        }));
        var monitorChoice=MakeChoice(Array.ConvertAll(System.Linq.Enumerable.ToArray(System.Linq.Enumerable.Range(1,CapriAceWindowControlPolicy.MaxMonitors)),n=>n.ToString()),0);
        panel.Controls.Add(SettingRow("Monitor tujuan","Nomor dari daftar Capri terbaru, bukan nomor Windows.",monitorChoice,88));
        panel.Controls.Add(MakeButton("Pindahkan ke monitor terpilih",(_,_)=>{
            if(monitorChoice.SelectedIndex<0)return;
            monitorResult.Text=aieProbeCommand?.Invoke("ace-preview:window:monitor-"+(monitorChoice.SelectedIndex+1)+":current") ?? "UNAVAILABLE";
            Status();
        }));
        panel.Controls.Add(MakeButton("Pindahkan ke monitor utama",(_,_)=>{
            monitorResult.Text=aieProbeCommand?.Invoke("ace-preview:window:monitor-primary:current") ?? "UNAVAILABLE";
            Status();
        }));
        panel.Controls.Add(monitorResult);
        panel.Controls.Add(TextLine("LIVING POSSESSION · REACTION & FOLLOW",38,true));
        panel.Controls.Add(TextLine("Transfer menggunakan teleport jika sumber dan tujuan aman, atau reveal di tujuan. Reaksi move/resize/focus memakai efek Multi Eye, Peek dan Border Glitch yang sudah diaktifkan. Ikuti foreground bersifat opt-in sesi, setelah 8 detik target stabil, cooldown 60 detik; tidak membuka atau mengontrol aplikasi.",158));
        var livingResult=TextLine("Baca status Living Possession.",110);
        void Living(string cmd="ace-living-status")
        {livingResult.Text=aieProbeCommand?.Invoke(cmd) ?? "UNAVAILABLE";}
        panel.Controls.Add(MakeButton("ON · reaksi jendela",(_,_)=>Living("ace-living-reactions-on")));
        panel.Controls.Add(MakeButton("OFF · reaksi jendela",(_,_)=>Living("ace-living-reactions-off")));
        panel.Controls.Add(MakeButton("ON · ikuti foreground selama sesi ini",(_,_)=>Living("ace-living-follow-on")));
        panel.Controls.Add(MakeButton("OFF · hentikan ikuti foreground",(_,_)=>Living("ace-living-follow-off")));
        panel.Controls.Add(MakeButton("Baca status Living Possession",(_,_)=>Living()));
        panel.Controls.Add(livingResult);
        Living();
        panel.Controls.Add(TextLine("ADVANCED VISUAL INTERACTION",38,true));
        panel.Controls.Add(TextLine("Elastic Soft/Bouncy menggambar squash & settle di dalam wajah saat posisi/ukuran jendela stabil. Echo menampilkan bayangan singkat pada jendela sebelumnya jika terlihat dan tidak tertutup. Hanya satu target possession yang bisa dikontrol. Profil dan Echo disimpan lokal; default OFF. Reaksi jendela juga tersimpan. Auto Follow tetap hanya per sesi.",150));
        var visualResult=TextLine("Baca status efek visual.",120);
        void Visual(string cmd="ace-visual-status") {visualResult.Text=aieProbeCommand?.Invoke(cmd) ?? "UNAVAILABLE";}
        foreach(string profile in new[]{"off","soft","bouncy"})
            panel.Controls.Add(MakeButton("Elastic · "+profile,(_,_)=>Visual("ace-visual-profile:"+profile)));
        panel.Controls.Add(MakeButton("ON · Previous Window Echo",(_,_)=>Visual("ace-visual-echo-on")));
        panel.Controls.Add(MakeButton("OFF · Previous Window Echo",(_,_)=>Visual("ace-visual-echo-off")));
        panel.Controls.Add(MakeButton("Preview elastic (tutup Settings)",(_,_)=>Visual("ace-visual-preview-settle")));
        panel.Controls.Add(MakeButton("Preview echo (tutup Settings)",(_,_)=>Visual("ace-visual-preview-echo")));
        panel.Controls.Add(MakeButton("Stop visual preview",(_,_)=>Visual("ace-visual-stop")));
        panel.Controls.Add(MakeButton("Reset preferensi visual (bukan izin)",(_,_)=>{
            Visual("ace-visual-defaults");Living();
        }));
        panel.Controls.Add(MakeButton("Baca status visual",(_,_)=>Visual()));
        panel.Controls.Add(visualResult);
        Visual();
        panel.Controls.Add(TextLine("POSSESSED · TARGET SELECTION",38,true));
        panel.Controls.Add(TextLine("Chat: tolong masuk ke aplikasi Firefox; Capri, jadi possessed; balas angka saat daftar ditawarkan. Voice: pilih nomor dua setelah review F8. Status teknis tetap di Settings.",105));
        var targetInput=new TextBox {Text="firefox",Width=240,MaxLength=48};
        DarkNative(targetInput);
        panel.Controls.Add(SettingRow("Nama aplikasi","Nama proses lokal, mis. firefox, notepad, chrome, explorer.",targetInput,88));
        var targetResult=TextLine("Baca daftar atau pilih nama aplikasi.",240);
        panel.Controls.Add(MakeButton("▶ Rasuki aplikasi terpilih",(_,_)=>{
            var app=CapriAcePossessionPolicy.Normalize(targetInput.Text);
            targetResult.Text=app.Length==0?"INVALID · nama aplikasi":aieProbeCommand?.Invoke("ace-possession:possess-app:"+app) ?? "UNAVAILABLE";
        }));
        var targetNumber=MakeChoice(Array.ConvertAll(System.Linq.Enumerable.ToArray(System.Linq.Enumerable.Range(1,64)),x=>x.ToString()),0);
        panel.Controls.Add(SettingRow("Nomor target","Nomor sesuai daftar terakhir (60 detik).",targetNumber,80));
        panel.Controls.Add(MakeButton("▶ Rasuki nomor target",(_,_)=>targetResult.Text=aieProbeCommand?.Invoke("ace-possession:possess-index:"+(targetNumber.SelectedIndex+1)) ?? "UNAVAILABLE"));
        panel.Controls.Add(MakeButton("Kembali ke jendela sebelumnya (Possessed)",(_,_)=>targetResult.Text=aieProbeCommand?.Invoke("ace-possession:possess-previous") ?? "UNAVAILABLE"));
        panel.Controls.Add(TextLine("Perintah manual berdasarkan nama, nomor atau target sebelumnya mendukung jendela minimized dan tertutup. Dengan izin Possessed Window Control, Capri meminta restore dan fokus, lalu memverifikasi target sebelum masuk. Windows dapat menolak fokus; tidak ada retry paksa. Autonomous Possession tetap tanpa aktivasi.",148));
        panel.Controls.Add(MakeButton("Pilih foreground dalam 3 detik (Face)",(_,_)=>targetResult.Text=aieProbeCommand?.Invoke("ace-possession:possess-active") ?? "UNAVAILABLE"));
        var targetList=new TextBox {Multiline=true,ReadOnly=true,ScrollBars=ScrollBars.Vertical,Height=220,Width=400,WordWrap=true};
        DarkNative(targetList);
        panel.Controls.Add(MakeButton("Baca daftar jendela lokal",(_,_)=>targetList.Text=aieProbeCommand?.Invoke("ace-possession-list") ?? "UNAVAILABLE"));
        panel.Controls.Add(targetList);
        panel.Controls.Add(MakeButton("Baca progress possession",(_,_)=>Status()));
        panel.Controls.Add(MakeButton("■ Batalkan pemilihan",(_,_)=>{targetResult.Text=aieProbeCommand?.Invoke("ace-preview:stop") ?? "UNAVAILABLE";Status();}));
        panel.Controls.Add(targetResult);
        panel.Controls.Add(TextLine("FLOATING FACE · EXPRESSION & DIGITAL EFFECTS",38,true));
        var faceItems=CapriAceFacePolicy.Catalog;
        var faceChoice=MakeChoice(Array.ConvertAll(faceItems,x=>x.Label+" · "+x.Duration+"ms"),0);
        var faceResult=TextLine("Aktifkan Floating Face dahulu.",100);
        panel.Controls.Add(SettingRow("Face Action","Aksi sementara; anchor tidak bergerak.",faceChoice,88));
        panel.Controls.Add(MakeButton("▶ Preview Face action",(_,_)=>{
            if(faceChoice.SelectedIndex>=0) faceResult.Text=aieProbeCommand?.Invoke("ace-preview:"+faceItems[faceChoice.SelectedIndex].Id) ?? "UNAVAILABLE";
        }));
        panel.Controls.Add(MakeButton("Reset ekspresi wajah",(_,_)=>faceResult.Text=aieProbeCommand?.Invoke("ace-preview:face-reset") ?? "UNAVAILABLE"));
        panel.Controls.Add(faceResult);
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
        panel.Controls.Add(TextLine("CHAT / VOICE / SLASH",38,true));
        panel.Controls.Add(TextLine("Chat: Capri, menari. Voice: F9, ucapkan perintah yang sama, review dan F8. Slash di full Chat: /avatar dance. /avatar menampilkan katalog. ACE-02: hop 1–5 kali, dance/sleep 1–15 detik, maksimal 8 langkah dengan kata lalu. Target possession nama proses dan nomor tersedia; perintah bebas dan negasi belum didukung.",112));
        panel.Controls.Add(TextLine(CapriAvatarCommandPolicy.Help(),520));
        panel.Controls.Add(TextLine(CapriAceFacePolicy.Help(),640));
        page.VisibleChanged+=(_,_)=>{if(page.Visible){Status();Living();Visual();}};
        Status();
        return page;
    }
}
