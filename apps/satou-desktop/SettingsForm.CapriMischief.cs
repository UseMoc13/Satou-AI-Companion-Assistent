using System;
using System.Windows.Forms;

namespace Satou.Desktop;

internal sealed partial class SettingsForm
{
    private Panel BuildCapriMischief()
    {
        var page=NewPage("Mischief & Random Interaction");
        // Explicit logical visibility: Control.Visible is false for every
        // child while its parent page is hidden, even for the selected section.
        var filteredOut=new System.Collections.Generic.HashSet<Control>();
        var panel=Stack(page,child=>!filteredOut.Contains(child));
        panel.Controls.Add(TextLine("Mischief & Random Interaction // AIE-06H · Lifecycle & Finalization",38,true));
        var sections=new System.Collections.Generic.List<int>();
        var sectionChoice=MakeChoice(new[]{"All sections","Effect Profiles","Dynamic Mood","Movement & Exploration","Digital Illusions","Peek & Hide","Cursor Interaction","Quick Visual Preview","Scheduler & Permissions","Scheduler Settings","Preview Lab"},1);
        panel.Controls.Add(SettingRow("Kategori Mischief","Pilih kelompok pengaturan atau preview.",sectionChoice,84));
        var healthStatus=TextLine("Lifecycle: belum diperiksa.",160);
        void RefreshHealth()
        {
            if(!healthStatus.IsDisposed) healthStatus.Text=aieProbeCommand?.Invoke("mischief-health") ?? "UNAVAILABLE";
        }
        panel.Controls.Add(MakeButton("Baca Lifecycle & Resource Health",(_,_)=>RefreshHealth()));
        panel.Controls.Add(MakeButton("■ Stop semua efek / countdown",(_,_)=>{aieProbeCommand?.Invoke("mischief-cancel");RefreshHealth();}));
        panel.Controls.Add(healthStatus);
        page.VisibleChanged+=(_,_)=>{if(page.Visible) RefreshHealth();};
        RefreshHealth();
        sections.Add(panel.Controls.Count);
        panel.Controls.Add(TextLine("ADVANCED EFFECT PROFILES · Body / Face",38,true));
        panel.Controls.Add(TextLine("Profil terpisah per mode dan efek. Simpan sebelum preview. Weight 0 mematikan pemilihan otomatis untuk mode itu; preview manual tetap tersedia. Master, izin dan guard tetap berlaku.",100));
        var customMode=MakeChoice(new[]{"Body","Face"},0);
        var customKind=MakeChoice(new[]{"CursorTeleport"},0);
        var customWeight=Number(0,200,100);
        var customDuration=Number(50,120,100);
        var customStrength=Number(25,100,100);
        var customSpeed=Number(50,150,100);
        var customCount=Number(1,2,2);
        var customAccent=MakeChoice(new[]{"Pink","Green","Cyan"},0);
        var customMood=Number(0,100,100);
        var customStatus=TextLine("Membaca profil...",94);
        CapriMischiefMode ProfileMode()=>customMode.SelectedIndex==1?CapriMischiefMode.Face:CapriMischiefMode.Body;
        bool TryProfileKind(out CapriMischiefEvent kind)=>Enum.TryParse(customKind.SelectedItem?.ToString(),out kind) &&
            CapriMischiefScheduler.Supports(ProfileMode(),kind);
        bool profileLoaded=false;
        void SetProfile(CapriMischiefEffectProfile v)
        {
            customWeight.Value=v.Weight; customDuration.Value=v.Duration;
            customStrength.Value=v.Strength;customSpeed.Value=v.ChaseSpeed;
            customCount.Value=v.Count;customAccent.SelectedIndex=v.Accent;customMood.Value=v.Mood;
        }
        void LoadProfile()
        {
            profileLoaded=false;
            if(!TryProfileKind(out var kind)) return;
            string result=aieProbeCommand?.Invoke("mischief-profile-get:"+ProfileMode()+":"+kind) ?? "UNAVAILABLE";
            if(!CapriMischiefEffectProfile.TryParse(result,out var v)) {customStatus.Text="BLOCKED · "+result;return;}
            SetProfile(v);profileLoaded=true;
            bool body=ProfileMode()==CapriMischiefMode.Body;
            customDuration.Enabled=!(body && kind==CapriMischiefEvent.CursorTeleport);
            customStrength.Enabled=!(body && kind is (CapriMischiefEvent.CursorTeleport or CapriMischiefEvent.CursorChase or CapriMischiefEvent.Pose));
            customSpeed.Enabled=body && kind==CapriMischiefEvent.CursorChase;
            customCount.Enabled=kind==CapriMischiefEvent.Clone || (!body && kind==CapriMischiefEvent.Explore);
            customAccent.Enabled=kind is CapriMischiefEvent.FakeCursor or CapriMischiefEvent.Glitch;
            customStatus.Text="Profil tersimpan · "+ProfileMode()+" / "+kind+" · "+v.Format();
        }
        void RefreshKinds()
        {
            customKind.Items.Clear();
            foreach(var kind in Enum.GetValues<CapriMischiefEvent>())
                if(CapriMischiefScheduler.Supports(ProfileMode(),kind)) customKind.Items.Add(kind.ToString());
            if(customKind.Items.Count>0) customKind.SelectedIndex=0;
        }
        void SaveProfile()
        {
            if(!profileLoaded || !TryProfileKind(out var kind)) {customStatus.Text="BLOCKED · profil belum terbaca";return;}
            var v=new CapriMischiefEffectProfile((int)customWeight.Value,(int)customDuration.Value,(int)customStrength.Value,
                (int)customSpeed.Value,(int)customCount.Value,Math.Max(0,customAccent.SelectedIndex),(int)customMood.Value);
            string result=aieProbeCommand?.Invoke("mischief-profile-save:"+ProfileMode()+":"+kind+":"+v.Format()) ?? "UNAVAILABLE";
            customStatus.Text=result=="SAVED"?"SAVED · "+ProfileMode()+" / "+kind+" · "+v.Format():"BLOCKED · "+result;
        }
        panel.Controls.Add(SettingRow("Mode","Profil Body dan Floating Face independen.",customMode,84));
        panel.Controls.Add(SettingRow("Efek","Hanya kandidat yang kompatibel.",customKind,84));
        panel.Controls.Add(SettingRow("Weight (%)","0–200; bobot relatif, bukan probabilitas absolut.",customWeight,92));
        panel.Controls.Add(SettingRow("Duration (%)","50–120; Body teleport native mengikuti timing lama.",customDuration,92));
        panel.Controls.Add(SettingRow("Strength (%)","25–100; opacity/visual, hop height atau travel distance.",customStrength,92));
        panel.Controls.Add(SettingRow("Chase speed (%)","50–150; hanya Body Cursor Chase.",customSpeed,92));
        panel.Controls.Add(SettingRow("Clone / echo count","1–2; maksimal dua proyeksi aman.",customCount,92));
        panel.Controls.Add(SettingRow("Accent","Pink / Green / Cyan; Fake Cursor dan Glitch.",customAccent,92));
        panel.Controls.Add(SettingRow("Mood influence (%)","0–100; kekuatan bias untuk kandidat ini.",customMood,92));
        panel.Controls.Add(MakeButton("Simpan profil efek",(_,_)=>SaveProfile()));
        panel.Controls.Add(MakeButton("Reset profil ini ke default",(_,_)=>{SetProfile(CapriMischiefEffectProfile.Default);SaveProfile();}));
        panel.Controls.Add(MakeButton("▶ Preview profil tersimpan · mode aktif",(_,_)=>{
            if(!profileLoaded || !TryProfileKind(out var kind)) return;
            string result=aieProbeCommand?.Invoke("mischief-profile-preview:"+ProfileMode()+":"+kind) ?? "UNAVAILABLE";
            customStatus.Text=result=="QUEUED"?"QUEUED · preview memakai profil tersimpan.": "BLOCKED · "+result;
        }));
        panel.Controls.Add(MakeButton("Baca hasil preview profil",(_,_)=>customStatus.Text=aieProbeCommand?.Invoke("mischief-actual-status") ?? "UNAVAILABLE"));
        panel.Controls.Add(MakeButton("■ Stop preview profil",(_,_)=>customStatus.Text=aieProbeCommand?.Invoke("mischief-visual-stop") ?? "UNAVAILABLE"));
        panel.Controls.Add(customStatus);
        customMode.SelectedIndexChanged+=(_,_)=>RefreshKinds();
        customKind.SelectedIndexChanged+=(_,_)=>LoadProfile();
        RefreshKinds();
        sections.Add(panel.Controls.Count);
        panel.Controls.Add(TextLine("DYNAMIC MOOD INTEGRATION",36,true));
        panel.Controls.Add(TextLine("Mood engine AIE-05 dan Ambient Influence harus ON. Bias sesi default ON; Mischief master tetap OFF saat startup. Mood hanya mengubah bobot dan jeda, bukan izin.",84));
        var moodStatus=TextLine("Membaca mood...",96);
        void RefreshMood(string command="mischief-mood-status")
        { moodStatus.Text=aieProbeCommand?.Invoke(command) ?? "UNAVAILABLE"; }
        panel.Controls.Add(MakeButton("ON · gunakan mood untuk Mischief",(_,_)=>RefreshMood("mischief-mood-on")));
        panel.Controls.Add(MakeButton("OFF · gunakan bobot dasar",(_,_)=>RefreshMood("mischief-mood-off")));
        panel.Controls.Add(MakeButton("Baca mood & pilihan terakhir",(_,_)=>RefreshMood()));
        panel.Controls.Add(moodStatus);
        var moodMode=MakeChoice(new[]{"Body","Face"},0);
        var moodProfile=MakeChoice(new[]{"Uniform","Calm","Happy","Playful","Curious","Focused","Sleepy"},0);
        var moodPreview=TextLine("Pilih profil untuk melihat bobot kandidat tersimpan.",280);
        panel.Controls.Add(SettingRow("Mode simulasi","Body atau Floating Face",moodMode,84));
        panel.Controls.Add(SettingRow("Mood simulasi","Tidak mengubah mood asli, scheduler atau izin.",moodProfile,84));
        panel.Controls.Add(MakeButton("Preview distribusi mood",(_,_)=>{
            string mode=moodMode.SelectedIndex==1?"Face":"Body";
            if(moodProfile.SelectedItem is not string profile) return;
            moodPreview.Text=aieProbeCommand?.Invoke("mischief-mood-preview:"+mode+":"+profile) ?? "UNAVAILABLE";
        }));
        panel.Controls.Add(moodPreview);
        page.VisibleChanged+=(_,_)=>{if(page.Visible) RefreshMood();};
        RefreshMood();
        sections.Add(panel.Controls.Count);
        panel.Controls.Add(TextLine("MOVEMENT & EXPLORATION PREVIEW",36,true));
        panel.Controls.Add(TextLine("Body: hop, pose native, eksplorasi floating. Face: eksplorasi proyeksi tanpa pindah anchor. Gunakan mode idle; arahkan mouse jauh dari avatar.",72));
        var exploreStatus=TextLine("Belum ada preview eksplorasi.",64);
        void Explore(string command)
        {
            string result=aieProbeCommand?.Invoke(command) ?? "UNAVAILABLE";
            exploreStatus.Text=result=="QUEUED" ? "QUEUED · mulai dalam 1,5 detik." : "BLOCKED · "+result;
        }
        panel.Controls.Add(MakeButton("▶ Random Hop · Body",(_,_)=>Explore("mischief-hop")));
        panel.Controls.Add(MakeButton("▶ Random Pose · Body",(_,_)=>Explore("mischief-pose")));
        panel.Controls.Add(MakeButton("▶ Exploration · Body / Face",(_,_)=>Explore("mischief-explore")));
        panel.Controls.Add(MakeButton("Baca hasil Movement & Exploration",(_,_)=>exploreStatus.Text=aieProbeCommand?.Invoke("mischief-actual-status") ?? "UNAVAILABLE"));
        panel.Controls.Add(MakeButton("■ Stop Movement & Exploration",(_,_)=>exploreStatus.Text=aieProbeCommand?.Invoke("mischief-visual-stop") ?? "UNAVAILABLE"));
        panel.Controls.Add(exploreStatus);
        sections.Add(panel.Controls.Count);
        panel.Controls.Add(TextLine("DIGITAL ILLUSION PREVIEW · Body / Face",36,true));
        panel.Controls.Add(TextLine("Durasi dasar 2,2 detik, mengikuti profil efek. Avatar utama tidak berpindah. Untuk Fake Cursor, arahkan mouse ke luar Settings dalam 1,5 detik. Pastikan avatar tidak tertutup Settings.",76));
        var illusionStatus=TextLine("Belum ada preview ilusi.",64);
        void Illusion(string command)
        {
            string result=aieProbeCommand?.Invoke(command) ?? "UNAVAILABLE";
            illusionStatus.Text=result=="QUEUED" ? "QUEUED · mulai dalam 1,5 detik." : "BLOCKED · "+result;
        }
        panel.Controls.Add(MakeButton("▶ Fake Cursor · visual CAPRI",(_,_)=>Illusion("mischief-fake-cursor")));
        panel.Controls.Add(MakeButton("▶ Avatar Clone · maksimal 2",(_,_)=>Illusion("mischief-clone")));
        panel.Controls.Add(MakeButton("▶ Digital Glitch · soft bands",(_,_)=>Illusion("mischief-glitch")));
        panel.Controls.Add(MakeButton("Baca hasil Digital Illusion",(_,_)=>illusionStatus.Text=aieProbeCommand?.Invoke("mischief-actual-status") ?? "UNAVAILABLE"));
        panel.Controls.Add(MakeButton("■ Stop Digital Illusion",(_,_)=>illusionStatus.Text=aieProbeCommand?.Invoke("mischief-visual-stop") ?? "UNAVAILABLE"));
        panel.Controls.Add(illusionStatus);
        sections.Add(panel.Controls.Count);
        panel.Controls.Add(TextLine("PEEK & HIDE PREVIEW · mode aktif",36,true));
        panel.Controls.Add(TextLine("Body dan Face tetap di posisi awal. Screen/Window Peek memakai proyeksi terpotong; Hide & Reappear menyembunyikan tampilan utama selama animasi dasar 2,4 detik (mengikuti profil). Master boleh OFF.",72));
        var peekStatus=TextLine("Belum ada preview Peek & Hide.",60);
        void Peek(string command)
        {
            string result=aieProbeCommand?.Invoke(command) ?? "UNAVAILABLE";
            peekStatus.Text=result=="QUEUED" ? "QUEUED · mulai dalam 1,5 detik." : "BLOCKED · "+result;
        }
        panel.Controls.Add(MakeButton("▶ Screen Edge Peek",(_,_)=>Peek("mischief-peek-screen")));
        panel.Controls.Add(MakeButton("▶ Window Edge Peek",(_,_)=>Peek("mischief-peek-window")));
        panel.Controls.Add(MakeButton("▶ Hide & Reappear",(_,_)=>Peek("mischief-peek-hide")));
        panel.Controls.Add(MakeButton("Baca hasil Peek & Hide",(_,_)=>peekStatus.Text=aieProbeCommand?.Invoke("mischief-actual-status") ?? "UNAVAILABLE"));
        panel.Controls.Add(MakeButton("■ Stop Peek & Hide",(_,_)=>peekStatus.Text=aieProbeCommand?.Invoke("mischief-visual-stop") ?? "UNAVAILABLE"));
        panel.Controls.Add(peekStatus);
        sections.Add(panel.Controls.Count);
        panel.Controls.Add(TextLine("AVATAR INTERACTION PREVIEW · Body / Face",32,true));
        panel.Controls.Add(TextLine("Body dapat berpindah. Face tetap pada posisi Settings; teleport hanya proyeksi sementara yang kembali. Klik preview, arahkan mouse ke luar Settings dalam 1,5 detik. Jangan tutup Settings.",74));
        var actualStatus=TextLine("Belum ada preview avatar.",58);
        panel.Controls.Add(MakeButton("▶ Preview teleport Body / proyeksi Face",(_,_)=>{
            string result=aieProbeCommand?.Invoke("mischief-actual-teleport") ?? "UNAVAILABLE";
            actualStatus.Text=result=="QUEUED" ? "QUEUED · arahkan mouse ke luar Settings sekarang." : "BLOCKED · "+result;
        }));
        panel.Controls.Add(MakeButton("▶ Preview Cursor Chase · Body asli",(_,_)=>{
            string result=aieProbeCommand?.Invoke("mischief-actual-chase") ?? "UNAVAILABLE";
            actualStatus.Text=result=="QUEUED" ? "QUEUED · gerakkan mouse di luar Settings; Body mengikuti jika jalur aman." : "BLOCKED · "+result;
        }));
        panel.Controls.Add(MakeButton("Baca hasil interaksi avatar",(_,_)=>actualStatus.Text=aieProbeCommand?.Invoke("mischief-actual-status") ?? "UNAVAILABLE"));
        panel.Controls.Add(MakeButton("■ Batalkan teleport / preview",(_,_)=>actualStatus.Text=aieProbeCommand?.Invoke("mischief-visual-stop") ?? "UNAVAILABLE"));
        panel.Controls.Add(actualStatus);
        sections.Add(panel.Controls.Count);
        panel.Controls.Add(TextLine("QUICK VISUAL PREVIEW · tes langsung",32,true));
        panel.Controls.Add(TextLine("Tidak perlu mengaktifkan Mischief, menunggu idle, mengubah pose, atau menyimpan kandidat. Efek muncul di dekat mouse selama durasi dasar 1,8 detik (mengikuti profil).",60));
        var quickStatus=TextLine("Pilih salah satu efek untuk diuji.",64);
        void QuickPreview(string mode,string kind)
        {
            string result=aieProbeCommand?.Invoke("mischief-visual:"+mode+":"+kind) ?? "UNAVAILABLE";
            quickStatus.Text=result=="VISUAL_STARTED" ? "STARTED · "+mode+" / "+kind+" · lihat dekat mouse." : "BLOCKED · "+result;
        }
        panel.Controls.Add(MakeButton("▶ Preview Body · Cursor Teleport",(_,_)=>QuickPreview("Body","CursorTeleport")));
        panel.Controls.Add(MakeButton("▶ Preview Floating Face · Cursor Teleport",(_,_)=>QuickPreview("Face","CursorTeleport")));
        panel.Controls.Add(MakeButton("▶ Preview Body · Cursor Chase",(_,_)=>QuickPreview("Body","CursorChase")));
        panel.Controls.Add(MakeButton("■ Hentikan preview",(_,_)=>quickStatus.Text=aieProbeCommand?.Invoke("mischief-visual-stop") ?? "UNAVAILABLE"));
        panel.Controls.Add(quickStatus);
        panel.Controls.Add(MakeButton("Baca hasil render preview",(_,_)=>quickStatus.Text=aieProbeCommand?.Invoke("mischief-visual-status") ?? "UNAVAILABLE"));
        sections.Add(panel.Controls.Count);
        panel.Controls.Add(TextLine("SCHEDULER OTOMATIS · dijeda selama Settings terbuka",40,true));
        var status=TextLine("Membaca status scheduler...",230);
        void Command(string command)
        {
            if(!status.IsDisposed) status.Text=aieProbeCommand?.Invoke(command) ?? "Tidak tersedia.";
        }
        panel.Controls.Add(MakeButton("Aktifkan Mischief",(_,_)=>Command("mischief-enable")));
        panel.Controls.Add(MakeButton("OFF / hentikan Mischief",(_,_)=>Command("mischief-disable")));
        panel.Controls.Add(MakeButton("Batalkan kandidat / cooldown",(_,_)=>Command("mischief-cancel")));
        panel.Controls.Add(MakeButton("Baca diagnostik Mischief",(_,_)=>Command("mischief-status")));
        panel.Controls.Add(status);
        panel.Controls.Add(TextLine("ACTUAL MOVEMENT OTOMATIS · izin sesi, default OFF",36,true));
        var actualAutoStatus=TextLine("OFF",45);
        void ActualAuto(string command)
        {
            actualAutoStatus.Text=aieProbeCommand?.Invoke(command) ?? "UNAVAILABLE";
        }
        panel.Controls.Add(MakeButton("Izinkan avatar asli bergerak otomatis (sesi ini)",(_,_)=>ActualAuto("mischief-actual-auto-on")));
        panel.Controls.Add(MakeButton("OFF · kembali ke cue visual otomatis",(_,_)=>ActualAuto("mischief-actual-auto-off")));
        panel.Controls.Add(actualAutoStatus);
        panel.Controls.Add(TextLine("Perlu master Mischief ON dan kandidat tersimpan. Body boleh bergerak; Face hanya proyeksi di luar anchor. Input membatalkan efek otomatis. Preview chase manual tetap bisa mengikuti mouse.",68));
        page.VisibleChanged+=(_,_)=>{if(page.Visible) ActualAuto("mischief-actual-auto-status");};
        ActualAuto("mischief-actual-auto-status");
        page.VisibleChanged += (_,_)=> {if(page.Visible) Command("mischief-status"); else aieProbeCommand?.Invoke("mischief-visual-stop");};
        EventHandler refresh=(_,_)=>{if(!page.IsDisposed && page.Visible) Command("mischief-status");};
        Activated+=refresh;
        page.Disposed+=(_,_)=>Activated-=refresh;
        Command("mischief-status");

        sections.Add(panel.Controls.Count);
        panel.Controls.Add(TextLine("SCHEDULER SETTINGS",40,true));
        CapriMischiefTuning.TryParse(aieProbeCommand?.Invoke("mischief-tuning") ?? "",out var saved);
        NumericUpDown Number(int min,int max,int value)
        {
            var n=new NumericUpDown {Minimum=min,Maximum=max,Increment=1,Value=value,
                Width=118,Height=30,BackColor=Surface,ForeColor=Foreground,TextAlign=HorizontalAlignment.Center};
            DarkNative(n);return n;
        }
        var minWait=Number(5,120,saved.MinSeconds);
        var maxWait=Number(5,120,saved.MaxSeconds);
        var cooldown=Number(5,120,saved.CooldownSeconds);
        var idle=Number(5,30,saved.IdleSeconds);
        minWait.ValueChanged+=(_,_)=>{if(maxWait.Value<minWait.Value) maxWait.Value=minWait.Value;};
        maxWait.ValueChanged+=(_,_)=>{if(minWait.Value>maxWait.Value) minWait.Value=maxWait.Value;};
        panel.Controls.Add(SettingRow("Minimum interval (s)","5–120 detik, dihitung setelah idle memenuhi syarat.",minWait,92));
        panel.Controls.Add(SettingRow("Maximum interval (s)","5–120 detik; minimum dan maksimum saling menyesuaikan.",maxWait,92));
        panel.Controls.Add(SettingRow("Cooldown (s)","5–120 detik setelah lease selesai/dibatalkan.",cooldown,92));
        panel.Controls.Add(SettingRow("Idle threshold (s)","5–30 detik sejak input terakhir; guard aktivitas tetap wajib.",idle,92));
        panel.Controls.Add(TextLine("KANDIDAT INTERAKSI · global mask",44,true));
        var kinds=new[]{CapriMischiefEvent.CursorTeleport,CapriMischiefEvent.CursorChase,CapriMischiefEvent.Peek,
            CapriMischiefEvent.FakeCursor,CapriMischiefEvent.Hop,CapriMischiefEvent.Pose,CapriMischiefEvent.Clone,CapriMischiefEvent.Glitch,CapriMischiefEvent.Explore};
        var labels=new[]{"Cursor Teleport (Body/Face)","Cursor Chase (Body)","Peek & Hide (Body/Face)",
            "Fake Cursor (Body/Face)","Random Hop (Body)","Random Pose (Body)","Avatar Clone (Body/Face)","Digital Glitch (Body/Face)","Exploration (Body/Face)"};
        var switches=new CheckBox[kinds.Length];
        for(int i=0;i<kinds.Length;i++)
        {
            switches[i]=new CheckBox {Text=labels[i],Checked=saved.Allows(kinds[i]),AutoSize=true,
                BackColor=Surface,ForeColor=Foreground};
            panel.Controls.Add(switches[i]);
        }
        var saveStatus=TextLine("Perubahan berlaku setelah Simpan.",72);
        CapriMischiefTuning Read()
        {
            int mask=0;
            for(int i=0;i<switches.Length;i++) if(switches[i].Checked) mask|=1<<((int)kinds[i]-1);
            return new((int)minWait.Value,(int)maxWait.Value,(int)cooldown.Value,(int)idle.Value,mask);
        }
        void Save()
        {
            string result=aieProbeCommand?.Invoke("mischief-tuning-save:"+Read().Format()) ?? "SAVE_FAILED";
            saveStatus.Text=result=="SAVED" ? "Tersimpan lokal. Jadwal aktif disusun ulang bila nilai berubah." : "Gagal menyimpan: "+result;
            if(result=="SAVED") Command("mischief-status");
        }
        panel.Controls.Add(MakeButton("Simpan pengaturan Mischief",(_,_)=>Save()));
        panel.Controls.Add(MakeButton("Reset pengaturan ke default",(_,_)=>{
            var d=CapriMischiefTuning.Default;
            minWait.Value=d.MinSeconds;maxWait.Value=d.MaxSeconds;cooldown.Value=d.CooldownSeconds;idle.Value=d.IdleSeconds;
            for(int i=0;i<switches.Length;i++) switches[i].Checked=d.Allows(kinds[i]);
            Save();
        }));
        panel.Controls.Add(saveStatus);

        sections.Add(panel.Controls.Count);
        panel.Controls.Add(TextLine("PREVIEW LAB · tes kandidat langsung",44,true));
        panel.Controls.Add(TextLine("Simulasi kandidat menggunakan konfigurasi tersimpan. Preview visual terpisah menguji renderer tanpa bergantung pada toggle, pose, atau scheduler.",104));
        var previewMode=MakeChoice(new[]{"Body","Face"},0);
        var previewKind=MakeChoice(labels,0);
        var previewStatus=TextLine("Belum ada preview.",96);
        panel.Controls.Add(SettingRow("Mode simulasi","Body atau Floating Face",previewMode,84));
        panel.Controls.Add(SettingRow("Kandidat","Pilih efek yang ingin diuji.",previewKind,84));
        panel.Controls.Add(MakeButton("Preview kandidat sekarang",(_,_)=>{
            if(previewKind.SelectedIndex<0 || previewKind.SelectedIndex>=kinds.Length || previewMode.SelectedIndex<0) return;
            string mode=previewMode.SelectedIndex==0?"Body":"Face";
            var kind=kinds[previewKind.SelectedIndex];
            string result=aieProbeCommand?.Invoke("mischief-preview:"+mode+":"+kind) ?? "UNAVAILABLE";
            previewStatus.Text=result switch {
                "PREVIEW_OK"=>$"PASS · {kind} / {mode} dipilih oleh scheduler simulasi. Belum ada animasi.",
                "DISABLED"=>"BLOCKED · kandidat OFF pada konfigurasi tersimpan.",
                "PROFILE_DISABLED"=>"BLOCKED · bobot profil mode ini 0.",
                "UNSUPPORTED"=>"BLOCKED · kandidat tidak mendukung mode tersebut.",
                _=>"BLOCKED · "+result
            };
        }));
        panel.Controls.Add(MakeButton("Preview visual cursor sekarang",(_,_)=>{
            if(previewKind.SelectedIndex<0 || previewKind.SelectedIndex>=kinds.Length || previewMode.SelectedIndex<0) return;
            string mode=previewMode.SelectedIndex==0?"Body":"Face";
            var kind=kinds[previewKind.SelectedIndex];
            string result=aieProbeCommand?.Invoke("mischief-visual:"+mode+":"+kind) ?? "UNAVAILABLE";
            previewStatus.Text=result=="VISUAL_STARTED" ? "STARTED · cue visual 1,8 detik; posisi avatar dan kursor tetap bebas." :
                result=="NOT_IMPLEMENTED" ? "Kandidat ini masih shadow." : "BLOCKED · "+result;
        }));
        panel.Controls.Add(MakeButton("Hentikan preview visual",(_,_)=>{
            previewStatus.Text=aieProbeCommand?.Invoke("mischief-visual-stop") ?? "UNAVAILABLE";
        }));
        panel.Controls.Add(previewStatus);
        panel.Controls.Add(TextLine("AIE-06G: Hop dan eksplorasi Body asli perlu izin Actual Movement untuk otomatis. Pose dan eksplorasi Face visual-only. Exploration default OFF; Fixed Face Anchor tetap berlaku.",104));
        void FilterSections()
        {
            int selected=sectionChoice.SelectedIndex;
            panel.SuspendLayout();
            try
            {
                // Reset the previous category's offset before changing extent.
                panel.AutoScrollPosition=System.Drawing.Point.Empty;
                filteredOut.Clear();
                for(int i=0;i<sections.Count;i++)
                {
                    int end=i+1<sections.Count?sections[i+1]:panel.Controls.Count;
                    bool show=selected<=0 || selected==i+1;
                    for(int j=sections[i];j<end;j++)
                    {
                        var child=panel.Controls[j];
                        if(!show) filteredOut.Add(child);
                        child.Visible=show;
                    }
                }
            }
            finally {panel.ResumeLayout(true);}
            panel.PerformLayout();
            panel.AutoScrollPosition=System.Drawing.Point.Empty;
        }
        sectionChoice.SelectedIndexChanged+=(_,_)=>{aieProbeCommand?.Invoke("mischief-visual-stop");FilterSections();RefreshHealth();};
        page.VisibleChanged+=(_,_)=>{if(page.Visible) {panel.PerformLayout();panel.AutoScrollPosition=System.Drawing.Point.Empty;}};
        FilterSections();
        return page;
    }
}
