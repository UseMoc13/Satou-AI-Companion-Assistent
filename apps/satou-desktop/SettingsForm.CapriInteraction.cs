using System;
using System.Drawing;
using System.Linq;
using System.Windows.Forms;

namespace Satou.Desktop;

internal sealed partial class SettingsForm
{
    private readonly Func<string, string>? aieProbeCommand;

    private Panel BuildCapriInteraction()
    {
        var page = NewPage("Avatar Interaction");
        var panel = Stack(page);
        panel.Controls.Add(TextLine("Avatar Interaction // AIE-04A1", 42, true));
        panel.Controls.Add(TextLine("HEAD PAT", 36, true));
        panel.Controls.Add(TextLine("Klik singkat kepala Capri saat idle atau duduk (Modern). Tubuh menyusut lalu pulih cepat; posisi jendela tetap. Tutup Settings sebelum mencoba.", 76));
        var headPatStatus = TextLine("Head Pat OFF", 44);
        var headPatCheck = new CheckBox { Text = "Aktifkan Head Pat", AutoSize = true,
            ForeColor = Foreground, BackColor = Surface, Enabled = aieProbeCommand != null,
            Checked = aieProbeCommand?.Invoke("headpat-status") == "ON" };
        bool syncingHeadPat = false;
        headPatStatus.Text = headPatCheck.Checked ? "Head Pat ON" : "Head Pat OFF";
        headPatCheck.CheckedChanged += (_, _) => {
            if (syncingHeadPat) return;
            string result = aieProbeCommand?.Invoke(headPatCheck.Checked ? "headpat-on" : "headpat-off") ?? "SAVE_FAILED";
            syncingHeadPat = true;
            try { headPatCheck.Checked = aieProbeCommand?.Invoke("headpat-status") == "ON"; }
            finally { syncingHeadPat = false; }
            headPatStatus.Text = result == "SAVE_FAILED"
                ? "Gagal menyimpan preferensi. Periksa izin folder lokal."
                : "Head Pat " + result;
        };
        panel.Controls.Add(headPatCheck);
        panel.Controls.Add(headPatStatus);
        var tuning = CapriHeadPatPreferences.ParseTuning(aieProbeCommand?.Invoke("headpat-tuning") ?? "");
        int[] intensities = {5, 10, 15};
        NumericUpDown Number(int min, int max, int step, int value)
        {
            var n = new NumericUpDown { Minimum = min, Maximum = max, Increment = step,
                Value = value, Width = 118, Height = 30, BackColor = Surface,
                ForeColor = Foreground, TextAlign = HorizontalAlignment.Center };
            DarkNative(n);
            return n;
        }
        var speed = Number(120, 1200, 10, tuning.DurationMs);
        var intensity = MakeChoice(new[] {"Soft (5%)", "Normal (10%)", "Strong (15%)"}, Array.IndexOf(intensities, tuning.SquashPercent));
        var interval = Number(120, 2000, 10, tuning.IntervalMs);
        var gifSize = Number(25, 150, 5, tuning.GifSize);
        var gifX = Number(-100, 100, 1, tuning.GifX);
        var gifY = Number(-100, 100, 1, tuning.GifY);
        var gifSpeed = Number(50, 200, 5, tuning.GifSpeed);
        var flip = new CheckBox { Text = "Flip GIF horizontal", Checked = tuning.GifFlip,
            AutoSize = true, ForeColor = Foreground, BackColor = Surface };
        var rub = new CheckBox { Text = "Elusan cursor (Shift + gerak kiri-kanan pada kepala)",
            Checked = tuning.Rub, AutoSize = true, ForeColor = Foreground, BackColor = Surface };
        var hand = new CheckBox { Text = "Tampilkan GIF tangan", Checked = tuning.HandGif,
            AutoSize = true, ForeColor = Foreground, BackColor = Surface };
        panel.Controls.Add(SettingRow("Head Pat Speed", "120–1200 ms; lebih kecil lebih cepat.", speed, 96));
        panel.Controls.Add(SettingRow("Squash Intensity", "Penyusutan vertikal; kaki tetap pada anchor.", intensity, 96));
        panel.Controls.Add(SettingRow("Head Pat Interval", "Interval dihitung dari awal animasi dan minimal sepanjang durasinya.", interval, 96));
        panel.Controls.Add(hand);
        panel.Controls.Add(SettingRow("GIF Size", "25–150% lebar sprite.", gifSize, 84));
        panel.Controls.Add(SettingRow("GIF Offset X", "Persen lebar sprite; negatif = kiri.", gifX, 84));
        panel.Controls.Add(SettingRow("GIF Offset Y", "Persen tinggi sprite; positif = turun.", gifY, 84));
        panel.Controls.Add(SettingRow("GIF Speed", "50–200% timing; frame terakhir ditahan hingga squash selesai.", gifSpeed, 96));
        panel.Controls.Add(flip);
        panel.Controls.Add(rub);
        var tuningStatus = TextLine("", 68);
        void RefreshTuningStatus(string prefix = "")
        {
            tuningStatus.Text = prefix + $"Interval efektif: {tuning.EffectiveInterval} ms. " +
                (aieProbeCommand?.Invoke("headpat-gif-status") ?? "GIF tidak tersedia.");
        }
        bool syncingTuning = false;
        void SaveTuning()
        {
            if (syncingTuning || intensity.SelectedIndex < 0) return;
            var next = new CapriHeadPatTuning((int)speed.Value,
                intensities[intensity.SelectedIndex], (int)interval.Value, hand.Checked,
                (int)gifSize.Value, (int)gifX.Value, (int)gifY.Value, (int)gifSpeed.Value,
                flip.Checked, rub.Checked);
            string result = aieProbeCommand?.Invoke("headpat-tuning:" +
                CapriHeadPatPreferences.FormatTuning(next)) ?? "SAVE_FAILED";
            if (result == "SAVED") { tuning = next; RefreshTuningStatus("Tersimpan. "); return; }
            syncingTuning = true;
            try
            {
                speed.Value = tuning.DurationMs;
                intensity.SelectedIndex = Array.IndexOf(intensities, tuning.SquashPercent);
                interval.Value = tuning.IntervalMs;
                hand.Checked = tuning.HandGif;
                gifSize.Value = tuning.GifSize; gifX.Value = tuning.GifX;
                gifY.Value = tuning.GifY; gifSpeed.Value = tuning.GifSpeed;
                flip.Checked = tuning.GifFlip; rub.Checked = tuning.Rub;
            }
            finally { syncingTuning = false; }
            RefreshTuningStatus("Gagal menyimpan. ");
        }
        foreach (var n in new[] {speed, interval, gifSize, gifX, gifY, gifSpeed})
            n.ValueChanged += (_, _) => SaveTuning();
        intensity.SelectedIndexChanged += (_, _) => SaveTuning();
        hand.CheckedChanged += (_, _) => SaveTuning();
        flip.CheckedChanged += (_, _) => SaveTuning();
        rub.CheckedChanged += (_, _) => SaveTuning();
        panel.Controls.Add(MakeButton("Reset posisi / ukuran / speed GIF", (_, _) => {
            syncingTuning = true;
            try { gifSize.Value = 65; gifX.Value = gifY.Value = 0; gifSpeed.Value = 100; flip.Checked = false; }
            finally { syncingTuning = false; }
            SaveTuning();
        }));
        panel.Controls.Add(MakeButton("Muat ulang GIF lokal", (_, _) => {
            aieProbeCommand?.Invoke("headpat-gif-reload");
            RefreshTuningStatus();
        }));
        panel.Controls.Add(tuningStatus);
        RefreshTuningStatus();
        panel.Controls.Add(TextLine("HEAD PAT TOLERANCE", 36, true));
        var tolerance = CapriHeadPatPreferences.ParseTolerance(aieProbeCommand?.Invoke("headpat-tolerance") ?? "");
        var toleranceEnabled = new CheckBox { Text = "Aktifkan toleransi Head Pat", Checked = tolerance.Enabled,
            AutoSize = true, ForeColor = Foreground, BackColor = Surface };
        var escape = new CheckBox { Text = "Teleport saat menolak dan klik ulang selama recovery", Checked = tolerance.Teleport,
            AutoSize = true, ForeColor = Foreground, BackColor = Surface };
        var limit = Number(3, 30, 1, tolerance.Limit);
        var recovery = Number(5, 120, 1, tolerance.RecoverySeconds);
        panel.Controls.Add(toleranceEnabled);
        panel.Controls.Add(SettingRow("Tolerance Limit", "Jumlah Head Pat yang berhasil; peringatan satu sebelum batas.", limit, 96));
        panel.Controls.Add(SettingRow("Recovery", "Detik tanpa Head Pat untuk reset, atau jeda setelah penolakan.", recovery, 96));
        panel.Controls.Add(escape);
        var toleranceStatus = TextLine("Reaksi lokal, tanpa model. Tutup Settings sebelum mencoba.", 76);
        panel.Controls.Add(MakeButton("Simpan toleransi", (_, _) => {
            var next = new CapriHeadPatToleranceSettings(toleranceEnabled.Checked,
                (int)limit.Value, (int)recovery.Value, escape.Checked);
            string result = aieProbeCommand?.Invoke("headpat-tolerance:" +
                CapriHeadPatPreferences.FormatTolerance(next)) ?? "SAVE_FAILED";
            if (result == "SAVED") { tolerance = next; toleranceStatus.Text = "Tersimpan · toleransi sesi direset."; }
            else
            {
                toleranceEnabled.Checked = tolerance.Enabled; escape.Checked = tolerance.Teleport;
                limit.Value = tolerance.Limit; recovery.Value = tolerance.RecoverySeconds;
                toleranceStatus.Text = "Gagal menyimpan toleransi.";
            }
        }));
        panel.Controls.Add(MakeButton("Reset toleransi sesi", (_, _) => {
            toleranceStatus.Text = aieProbeCommand?.Invoke("headpat-tolerance-reset") == "RESET"
                ? "Toleransi sesi direset." : "Reset tidak tersedia.";
        }));
        panel.Controls.Add(toleranceStatus);
        panel.Controls.Add(TextLine("HEAD PAT VOICE REACTION", 36, true));
        string[] voiceModes = {"off", "reject", "all"};
        int voiceIndex = Array.IndexOf(voiceModes, aieProbeCommand?.Invoke("headpat-voice") ?? "off");
        var voiceChoice = MakeChoice(new[] {"OFF · teks saja", "Penolakan saja", "Peringatan + penolakan"}, Math.Max(0, voiceIndex));
        panel.Controls.Add(SettingRow("Voice Reaction", "Supertonic lokal · hanya saat voice idle; tanpa model. Peringatan bersuara bisa menunda pat berikutnya.", voiceChoice, 112));
        var voiceStatus = TextLine("OFF secara default · bubble tanpa riwayat. Audio baru dapat lebih lambat (cache MISS).", 64);
        panel.Controls.Add(MakeButton("Simpan voice reaction", (_, _) => {
            if (voiceChoice.SelectedIndex < 0) return;
            string result = aieProbeCommand?.Invoke("headpat-voice:" + voiceModes[voiceChoice.SelectedIndex]) ?? "SAVE_FAILED";
            voiceStatus.Text = result == "SAVED" ? "Tersimpan." : "Gagal menyimpan.";
            voiceChoice.SelectedIndex = Math.Max(0, Array.IndexOf(voiceModes, aieProbeCommand?.Invoke("headpat-voice") ?? "off"));
        }));
        panel.Controls.Add(voiceStatus);
        panel.Controls.Add(TextLine("FACIAL EXPRESSION LAB", 36, true));
        panel.Controls.Add(TextLine("AIE-04A1 · wajah digital terpisah, tidak mengubah sprite tubuh. Aset lokal saja; preview dibersihkan saat halaman ditutup.", 88));
        panel.Controls.Add(TextLine("Jika aset belum tersedia: python scripts/aie_face_asset_import.py --install", 64));

        var savedFace = CapriFacePreferences.Load(projectRoot);
        var faceParts = savedFace.Payload.Split(',');
        if (faceParts.Length==17) faceParts=faceParts.Concat(new[]{"0","center","0"}).ToArray();
        if(faceParts.Length==20) faceParts=faceParts.Concat(new[]{"fade","300","1"}).ToArray();
        if(faceParts.Length==23) faceParts=faceParts.Concat(new[]{"50"}).ToArray();
        if(faceParts.Length==24) faceParts=faceParts.Concat(new[]{"screen"}).ToArray();
        if(faceParts.Length==25) faceParts=faceParts.Concat(faceParts.Skip(11).Take(8)).Concat(new[]{"0","0"}).ToArray();
        if(faceParts.Length==35) faceParts=faceParts.Concat(new[]{"0"}).ToArray();
        if(faceParts.Length==36) faceParts=faceParts.Concat(new[]{"1000","0","180","8","16","02FA95","FF236A"}).ToArray();
        int FaceNumber(int i) => int.Parse(faceParts[i],System.Globalization.CultureInfo.InvariantCulture);
        Action? persistFace = null;
        var choice = MakeChoice(CapriFaceExpressionPolicy.Presets.Select(p => p.Label).Concat(new[] {"Custom"}).ToArray(), savedFace.Preset);
        CapriFaceExpressionPolicy.TryPreset(0, out int defaultEye, out int defaultMouth);
        var eyeChoice = MakeChoice(CapriFaceExpressionPolicy.Eyes.Select(p => p.Replace("eyes_", "").Replace(".png", "")).ToArray(), FaceNumber(0));
        var mouthChoice = MakeChoice(CapriFaceExpressionPolicy.Mouths.Select(p => p.Replace("mouth_", "").Replace(".png", "")).ToArray(), FaceNumber(1));
        var mouthOffset = Number(-120, 120, 5, FaceNumber(2));
        var faceFlip = new CheckBox { Text = "Flip wajah horizontal", Checked = faceParts[3]=="1", AutoSize = true,
            ForeColor = Foreground, BackColor = Surface };
        panel.Controls.Add(SettingRow("Expression preset", "16 kombinasi ekspresi siap pakai.", choice, 96));
        panel.Controls.Add(SettingRow("Eyes", "39 pilihan mata independen.", eyeChoice, 84));
        panel.Controls.Add(SettingRow("Mouth", "13 pilihan mulut independen.", mouthChoice, 84));
        panel.Controls.Add(SettingRow("Mouth Offset Y", "Positif = turun; satuan piksel aset asli, -120 hingga 120.", mouthOffset, 96));
        panel.Controls.Add(faceFlip);
        var greenEyePanel = new CheckBox { Text = "Panel hijau mata (#02FA95)", Checked = faceParts[4]=="1",
            AutoSize = true, ForeColor = Foreground, BackColor = Surface };
        panel.Controls.Add(greenEyePanel);
        var status = TextLine("Preview belum dimuat.", 60);
        var eyes = new PictureBox { Height = 112, Width = 550, BackColor = Surface, SizeMode = PictureBoxSizeMode.Zoom };
        var mouth = new PictureBox { Height = 112, Width = 550, BackColor = Surface, SizeMode = PictureBoxSizeMode.Zoom };
        var combined = new PictureBox { Height = 280, Width = 550, BackColor = Color.FromArgb(17, 19, 24), SizeMode = PictureBoxSizeMode.Zoom };
        Bitmap? loadedEyes = null, loadedMouth = null, loadedCombined = null;
        bool syncingFace = false;
        void ClearCombined()
        {
            if (!combined.IsDisposed) combined.Image = null;
            loadedCombined?.Dispose(); loadedCombined = null;
        }
        void Clear()
        {
            ClearCombined();
            if (!eyes.IsDisposed) eyes.Image = null;
            if (!mouth.IsDisposed) mouth.Image = null;
            loadedEyes?.Dispose(); loadedMouth?.Dispose();
            loadedEyes = loadedMouth = null;
        }
        void ComposePreview()
        {
            ClearCombined();
            if (loadedEyes == null || loadedMouth == null) return;
            loadedCombined = CapriFacePreviewAssets.Compose(loadedEyes, loadedMouth,
                (int)mouthOffset.Value, faceFlip.Checked, greenEyePanel.Checked);
            combined.Image = loadedCombined;
            status.Text = loadedCombined != null
                ? "Preview OK · 1024 × 920 · mata dan mulut terverifikasi."
                : "Komposisi gagal; sprite tubuh lama tidak berubah.";
        }
        void LoadPreview()
        {
            Clear();
            if (CapriFacePreviewAssets.TryLoadPair(projectRoot, eyeChoice.SelectedIndex,
                mouthChoice.SelectedIndex, out loadedEyes, out loadedMouth))
            {
                eyes.Image = loadedEyes; mouth.Image = loadedMouth;
                ComposePreview();
            }
            else status.Text = "Preview tidak tersedia. Periksa importer dan file lokal.";
        }
        void CustomChanged()
        {
            if (syncingFace) return;
            syncingFace = true;
            try { choice.SelectedIndex = CapriFaceExpressionPolicy.Presets.Length; }
            finally { syncingFace = false; }
            if (loadedEyes != null) LoadPreview();
        }
        choice.SelectedIndexChanged += (_, _) => {
            if (syncingFace || !CapriFaceExpressionPolicy.TryPreset(choice.SelectedIndex, out int e, out int m)) return;
            syncingFace = true;
            try { eyeChoice.SelectedIndex = e; mouthChoice.SelectedIndex = m; }
            finally { syncingFace = false; }
            if (loadedEyes != null) LoadPreview();
        };
        eyeChoice.SelectedIndexChanged += (_, _) => CustomChanged();
        mouthChoice.SelectedIndexChanged += (_, _) => CustomChanged();
        mouthOffset.ValueChanged += (_, _) => ComposePreview();
        faceFlip.CheckedChanged += (_, _) => ComposePreview();
        greenEyePanel.CheckedChanged += (_, _) => ComposePreview();
        panel.Controls.Add(MakeButton("Muat preview", (_, _) => LoadPreview()));
        panel.Controls.Add(MakeButton("Reset ekspresi & alignment", (_, _) => {
            syncingFace = true;
            try {
                choice.SelectedIndex = 0; eyeChoice.SelectedIndex = defaultEye;
                mouthChoice.SelectedIndex = defaultMouth;
            }
            finally { syncingFace = false; }
            mouthOffset.Value = 0; faceFlip.Checked = false; greenEyePanel.Checked = true;
            if (loadedEyes != null) LoadPreview();
            persistFace?.Invoke();
        }));
        panel.Controls.Add(status);
        panel.Controls.Add(TextLine("DIGITAL FACE", 30, true));
        panel.Controls.Add(combined);
        panel.Controls.Add(TextLine("EYES", 30, true));
        panel.Controls.Add(eyes);
        panel.Controls.Add(TextLine("MOUTH", 30, true));
        panel.Controls.Add(mouth);
        panel.Controls.Add(TextLine("FLOATING FACE MODE", 36, true));
        panel.Controls.Add(TextLine("Mode wajah tanpa timeout. Tubuh fade-out, wajah fade-in. Perbarui wajah saat idle tanpa kembali ke tubuh. Summon dock atau Body Mode untuk kembali. Konflik prioritas mengembalikan tubuh.", 112));
        string[] transformEffects={"fade","scanline","glitch","pixel","random"};
        int[] transformTimes={300,450,600};
        var transformEffect=MakeChoice(new[]{"OFF · fade standar","Scanline","Segmented glitch","Pixel dissolve","Random"},Array.IndexOf(transformEffects,faceParts[20]));
        var transformTime=MakeChoice(new[]{"0,6 detik","0,9 detik","1,2 detik"},Array.IndexOf(transformTimes,FaceNumber(21)));
        var transformLevel=MakeChoice(new[]{"Rendah","Sedang","Tinggi"},FaceNumber(22)-1);
        panel.Controls.Add(SettingRow("Transformation Effect","Efek wajah saat masuk/keluar; tubuh memakai sprite teleport jika tersedia. Jalur mengikuti efek teleport Capri.",transformEffect,104));
        panel.Controls.Add(SettingRow("Transition Duration","Durasi total dua tahap berurutan.",transformTime,84));
        panel.Controls.Add(SettingRow("Effect Detail","Jumlah segmen/pixel; tidak mengubah intensitas cahaya.",transformLevel,96));
        var perchChance=Number(0,100,5,FaceNumber(23));
        panel.Controls.Add(SettingRow("Return Perch Chance (%)","Peluang duduk pada dock saat kembali dari wajah; 0 = idle, 100 = perch jika aman.",perchChance,104));
        var liveWidth = Number(120, 480, 20, FaceNumber(5));
        var liveCorner = MakeChoice(new[] {"Kanan atas", "Kiri atas", "Kanan bawah", "Kiri bawah", "Tengah kanan", "Tengah kiri"}, FaceNumber(6));
        string[] gazeModes = {"off","occasional","continuous"};
        var liveGaze = MakeChoice(new[] {"OFF","Occasional · sesekali","Continuous · selalu"},Array.IndexOf(gazeModes,faceParts[10]));
        var liveBlink = new CheckBox { Text = "Natural Blink · acak 2,5–5,5 detik", Checked = faceParts[8]=="1",
            AutoSize = true, ForeColor = Foreground, BackColor = Surface };
        panel.Controls.Add(SettingRow("Live Face Width", "120–480 px; tinggi proporsional.", liveWidth, 84));
        panel.Controls.Add(SettingRow("Live Face Position", "Enam posisi tepi layar, alternatif bila bertabrakan dengan avatar/dock.", liveCorner, 96));
        panel.Controls.Add(SettingRow("Eye Tracking", "Sesekali: jeda 4–9 detik, lihat cursor 1–2,5 detik; Neutral/arah mata.",liveGaze,96));
        panel.Controls.Add(liveBlink);
        string[] liveMouthModes = {"off", "chunk", "continuous"};
        var liveMouthMode = MakeChoice(new[] {"OFF · ekspresi tetap", "Chunk sync · rekomendasi", "Continuous · saat speaking"}, Array.IndexOf(liveMouthModes,faceParts[9]));
        panel.Controls.Add(SettingRow("Mouth Animation", "Sinkron status playback lokal. Chunk memperkirakan jeda; bukan fonem atau waveform.", liveMouthMode, 104));
        panel.Controls.Add(TextLine("DIGITAL FACE SUBTITLE",36,true));
        string[] subtitleStyles = {"off","text","square","round","video"};
        string[] subtitlePositions = {"below","above","left","right","bottom-center","top-center","free"};
        string[] subtitleAligns = {"left","center","right"};
        var subtitleStyle = MakeChoice(new[] {"OFF","Text only","Night City kotak","Night City rounded","Video · latar per baris"},Array.IndexOf(subtitleStyles,faceParts[11]));
        var subtitlePosition = MakeChoice(new[] {"Di bawah wajah","Di atas wajah","Di kiri wajah","Di kanan wajah","Tengah bawah layar","Tengah atas layar","Posisi bebas"},Array.IndexOf(subtitlePositions,faceParts[12]));
        var subtitleWidth = Number(220,640,20,FaceNumber(13));
        var subtitleFont = Number(12,28,1,FaceNumber(14));
        var subtitleGap = Number(0,40,2,FaceNumber(15));
        var subtitleX = Number(-4000,4000,5,FaceNumber(16));
        var subtitleY = Number(-4000,4000,5,FaceNumber(17));
        var subtitleAlign = MakeChoice(new[]{"Kiri","Tengah","Kanan"},Array.IndexOf(subtitleAligns,faceParts[18]));
        var autoExpression = new CheckBox { Text="Automatic Activity Expressions · voice / Head Pat",
            Checked=faceParts[19]=="1",AutoSize=true,ForeColor=Foreground,BackColor=Surface };
        panel.Controls.Add(SettingRow("Subtitle Style","Teks playback lokal; tidak mengubah chat.",subtitleStyle,96));
        panel.Controls.Add(SettingRow("Subtitle Position","Relatif wajah atau posisi layar; posisi bebas bisa digeser pada preview.",subtitlePosition,96));
        panel.Controls.Add(SettingRow("Subtitle Width","Lebar maksimum (px).",subtitleWidth,84));
        panel.Controls.Add(SettingRow("Subtitle Font","Ukuran teks (px).",subtitleFont,84));
        panel.Controls.Add(SettingRow("Subtitle Gap","Jarak dari wajah (px).",subtitleGap,84));
        panel.Controls.Add(SettingRow("Subtitle Offset X","Geser kiri/kanan (px).",subtitleX,84));
        panel.Controls.Add(SettingRow("Subtitle Offset Y","Geser atas/bawah (px).",subtitleY,84));
        panel.Controls.Add(SettingRow("Subtitle Alignment","Arah rata teks kiri/tengah/kanan.",subtitleAlign,84));
        panel.Controls.Add(autoExpression);
        panel.Controls.Add(TextLine("Aktif: listening, confirming, thinking (squint setelah 3 detik), happy saat elus, warning/reject saat reaksi. Voice utama lebih prioritas; kembali ke preset setelah reaksi.",96));
        panel.Controls.Add(TextLine("SUBTITLE PREVIEW · drag area subtitle untuk posisi bebas",60,true));
        var subtitlePreview = new CapriSubtitlePreview {
            Height=230, Width=550, BackColor=Color.FromArgb(17,19,24)
        };
        var subtitleSample = new Panel {Height=172,Width=550,BackColor=Color.FromArgb(17,19,24)};
        panel.Controls.Add(subtitlePreview);
        panel.Controls.Add(TextLine("Preview teks (ukuran mendekati asli)",48));
        panel.Controls.Add(subtitleSample);
        panel.Controls.Add(MakeButton("Reset subtitle",(_,_) => {
            subtitleStyle.SelectedIndex=4; subtitlePosition.SelectedIndex=0;
            subtitleWidth.Value=360; subtitleFont.Value=16; subtitleGap.Value=6; subtitleX.Value=0;
            subtitleY.Value=0; subtitleAlign.SelectedIndex=1;
        }));
        var liveStatus = TextLine(aieProbeCommand?.Invoke("face-live-status") ?? "Tidak tersedia.", 76);
        var saveFaceStatus = TextLine("Preferensi wajah lokal · tersimpan otomatis ketika diubah.",64);
        var possessedCaptionPlacements=new[]{"screen","inherit","window"};
        var possessedCaptionPlacement=MakeChoice(new[]{"Screen Bottom · tengah bawah layar","Inherit Floating Face · posisi sebelum possessed","Follow Window · dalam jendela"},Array.IndexOf(possessedCaptionPlacements,faceParts[24]));
        var possessedStyle=MakeChoice(new[]{"OFF","Text only","Night City kotak","Night City rounded","Video · latar per baris"},Array.IndexOf(subtitleStyles,faceParts[25]));
        var possessedPosition=MakeChoice(new[]{"Di bawah wajah","Di atas wajah","Di kiri wajah","Di kanan wajah","Tengah bawah","Tengah atas","Posisi bebas"},Array.IndexOf(subtitlePositions,faceParts[26]));
        var possessedWidth=Number(220,640,20,FaceNumber(27));
        var possessedFont=Number(12,28,1,FaceNumber(28));
        var possessedGap=Number(0,40,2,FaceNumber(29));
        var possessedX=Number(-4000,4000,5,FaceNumber(30));
        var possessedY=Number(-4000,4000,5,FaceNumber(31));
        var possessedAlign=MakeChoice(new[]{"Kiri","Tengah","Kanan"},Array.IndexOf(subtitleAligns,faceParts[32]));
        var possessedMulti=new CheckBox {Text="Multi-eye · mata tambahan sesekali",Checked=faceParts[33]=="1",AutoSize=true,ForeColor=Foreground,BackColor=Surface};
        var possessedPeek=new CheckBox {Text="Peek · intip dari sisi area wajah",Checked=faceParts[34]=="1",AutoSize=true,ForeColor=Foreground,BackColor=Surface};
        var possessedBorder=new CheckBox {Text="Window Border Glitch · energi digital di tepi jendela",Checked=faceParts[35]=="1",AutoSize=true,ForeColor=Foreground,BackColor=Surface};
        var borderDuration=Number(500,2500,100,FaceNumber(36));
        var borderDetailChoice=MakeChoice(new[]{"Inherit Transformation Detail","Rendah","Sedang","Tinggi"},FaceNumber(37));
        var borderOpacity=Number(30,220,5,FaceNumber(38));
        var ambientMin=Number(4,60,1,FaceNumber(39));
        var ambientMax=Number(4,60,1,FaceNumber(40));
        int borderPrimary=Convert.ToInt32(faceParts[41],16),borderSecondary=Convert.ToInt32(faceParts[42],16);
        var borderPrimaryButton=MakeButton("#"+borderPrimary.ToString("X6"),(_,_)=>{});
        var borderSecondaryButton=MakeButton("#"+borderSecondary.ToString("X6"),(_,_)=>{});
        void PickBorderColor(bool primary)
        {
            using var picker=new ColorDialog {FullOpen=true,Color=Color.FromArgb(unchecked((int)0xFF000000)|(primary?borderPrimary:borderSecondary))};
            if(picker.ShowDialog(this)!=DialogResult.OK) return;
            int rgb=picker.Color.ToArgb()&0xFFFFFF;
            if(primary) borderPrimary=rgb; else borderSecondary=rgb;
            RefreshBorderColors();
            SaveFace();
        }
        void RefreshBorderColors()
        {
            borderPrimaryButton.Text="#"+borderPrimary.ToString("X6");
            borderSecondaryButton.Text="#"+borderSecondary.ToString("X6");
        }
        CapriFaceCaptionOptions PossessedCaption()=>new(subtitleStyles[Math.Max(0,possessedStyle.SelectedIndex)],subtitlePositions[Math.Max(0,possessedPosition.SelectedIndex)],
            (int)possessedWidth.Value,(int)possessedFont.Value,(int)possessedGap.Value,(int)possessedX.Value,(int)possessedY.Value,subtitleAligns[Math.Max(0,possessedAlign.SelectedIndex)]);
        var possessedSample=new Panel {Height=172,Width=550,BackColor=Color.FromArgb(17,19,24)};
        possessedSample.Paint += (_,ev)=> {
            var opts=PossessedCaption();
            if(!opts.Enabled) return;
            int w=Math.Min(opts.Width,Math.Max(80,possessedSample.ClientSize.Width-12));
            int h=CapriLiveSubtitleOverlay.MeasureHeight(CapriSubtitlePreview.Sample,opts,w);
            float scale=Math.Min(1f,(possessedSample.ClientSize.Height-8)/(float)Math.Max(1,h));
            if(scale<=0) return;
            var state=ev.Graphics.Save();
            ev.Graphics.TranslateTransform((possessedSample.ClientSize.Width-w*scale)/2,4);
            ev.Graphics.ScaleTransform(scale,scale);
            CapriLiveSubtitleOverlay.DrawCaption(ev.Graphics,CapriSubtitlePreview.Sample,opts,w,h);
            ev.Graphics.Restore(state);
        };
        string FacePayload() => FormattableString.Invariant($"{eyeChoice.SelectedIndex},{mouthChoice.SelectedIndex},{(int)mouthOffset.Value},{(faceFlip.Checked ? 1 : 0)},{(greenEyePanel.Checked ? 1 : 0)},{(int)liveWidth.Value},{liveCorner.SelectedIndex},{(liveGaze.SelectedIndex > 0 ? 1 : 0)},{(liveBlink.Checked ? 1 : 0)},{liveMouthModes[Math.Max(0, liveMouthMode.SelectedIndex)]},{gazeModes[Math.Max(0,liveGaze.SelectedIndex)]},{subtitleStyles[Math.Max(0,subtitleStyle.SelectedIndex)]},{subtitlePositions[Math.Max(0,subtitlePosition.SelectedIndex)]},{(int)subtitleWidth.Value},{(int)subtitleFont.Value},{(int)subtitleGap.Value},{(int)subtitleX.Value},{(int)subtitleY.Value},{subtitleAligns[Math.Max(0,subtitleAlign.SelectedIndex)]},{(autoExpression.Checked ? 1 : 0)},{transformEffects[Math.Max(0,transformEffect.SelectedIndex)]},{transformTimes[Math.Max(0,transformTime.SelectedIndex)]},{Math.Max(0,transformLevel.SelectedIndex)+1},{(int)perchChance.Value},{possessedCaptionPlacements[Math.Max(0,possessedCaptionPlacement.SelectedIndex)]},{subtitleStyles[Math.Max(0,possessedStyle.SelectedIndex)]},{subtitlePositions[Math.Max(0,possessedPosition.SelectedIndex)]},{(int)possessedWidth.Value},{(int)possessedFont.Value},{(int)possessedGap.Value},{(int)possessedX.Value},{(int)possessedY.Value},{subtitleAligns[Math.Max(0,possessedAlign.SelectedIndex)]},{(possessedMulti.Checked?1:0)},{(possessedPeek.Checked?1:0)},{(possessedBorder.Checked?1:0)},{(int)borderDuration.Value},{Math.Max(0,borderDetailChoice.SelectedIndex)},{(int)borderOpacity.Value},{(int)ambientMin.Value},{(int)ambientMax.Value},{borderPrimary:X6},{borderSecondary:X6}");
        CapriFaceCaptionOptions CurrentCaption() => new(
            subtitleStyles[Math.Max(0,subtitleStyle.SelectedIndex)],
            subtitlePositions[Math.Max(0,subtitlePosition.SelectedIndex)],
            (int)subtitleWidth.Value,(int)subtitleFont.Value,(int)subtitleGap.Value,(int)subtitleX.Value,
            (int)subtitleY.Value,subtitleAligns[Math.Max(0,subtitleAlign.SelectedIndex)],autoExpression.Checked);
        void RefreshSubtitlePreview()
        {
            subtitlePreview.UpdatePreview(Screen.FromControl(this).WorkingArea,(int)liveWidth.Value,
                liveCorner.SelectedIndex,CurrentCaption());
            subtitleSample.Invalidate();
        }
        subtitleSample.Paint += (_, e) => {
            var opts=CurrentCaption();
            if(!opts.Enabled) return;
            int w=Math.Min(opts.Width,Math.Max(80,subtitleSample.ClientSize.Width-12));
            int h=CapriLiveSubtitleOverlay.MeasureHeight(CapriSubtitlePreview.Sample,opts,w);
            float scale=Math.Min(1f,(subtitleSample.ClientSize.Height-8)/(float)Math.Max(1,h));
            if(scale<=0) return;
            var state=e.Graphics.Save();
            e.Graphics.TranslateTransform((subtitleSample.ClientSize.Width-w*scale)/2,4);
            e.Graphics.ScaleTransform(scale,scale);
            CapriLiveSubtitleOverlay.DrawCaption(e.Graphics,CapriSubtitlePreview.Sample,opts,w,h);
            e.Graphics.Restore(state);
        };
        subtitlePreview.PositionChanged += point => {
            syncingFace=true;
            try { subtitlePosition.SelectedIndex=6; subtitleX.Value=point.X; subtitleY.Value=point.Y; }
            finally { syncingFace=false; }
            SaveFace();
        };
        void SaveFace()
        {
            if (syncingFace || page.IsDisposed || choice.SelectedIndex < 0) return;
            RefreshSubtitlePreview();
            possessedSample.Invalidate();
            var next = new CapriFacePreferences(choice.SelectedIndex,FacePayload());
            saveFaceStatus.Text = CapriFacePreferences.Save(projectRoot,next)
                ? "Preferensi wajah tersimpan. Aktifkan / perbarui untuk menerapkan."
                : "Gagal menyimpan preferensi wajah. Periksa izin folder lokal.";
        }
        persistFace = SaveFace;
        borderPrimaryButton.Click += (_,_)=>PickBorderColor(true);
        borderSecondaryButton.Click += (_,_)=>PickBorderColor(false);
        foreach (var n in new[] {mouthOffset,liveWidth,subtitleWidth,subtitleFont,subtitleGap,subtitleX,subtitleY,perchChance,possessedWidth,possessedFont,possessedGap,possessedX,possessedY,borderDuration,borderOpacity})
            n.ValueChanged += (_,_) => SaveFace();
        foreach (var c in new[] {choice,eyeChoice,mouthChoice,liveCorner,liveGaze,liveMouthMode,subtitleStyle,subtitlePosition,subtitleAlign,transformEffect,transformTime,transformLevel,possessedCaptionPlacement,possessedStyle,possessedPosition,possessedAlign,borderDetailChoice})
            c.SelectedIndexChanged += (_,_) => SaveFace();
        foreach (var c in new[] {faceFlip,greenEyePanel,liveBlink,autoExpression,possessedMulti,possessedPeek,possessedBorder})
            c.CheckedChanged += (_,_) => SaveFace();
        ambientMin.ValueChanged += (_,_)=>{
            if(syncingFace) return;
            syncingFace=true;
            try { if(ambientMax.Value<ambientMin.Value) ambientMax.Value=ambientMin.Value; }
            finally { syncingFace=false; }
            SaveFace();
        };
        ambientMax.ValueChanged += (_,_)=>{
            if(syncingFace) return;
            syncingFace=true;
            try { if(ambientMin.Value>ambientMax.Value) ambientMin.Value=ambientMax.Value; }
            finally { syncingFace=false; }
            SaveFace();
        };
        RefreshSubtitlePreview();
        panel.Controls.Add(saveFaceStatus);
        panel.Controls.Add(MakeButton("Aktifkan / perbarui Floating Face", (_, _) => {
            SaveFace();
            liveStatus.Text = aieProbeCommand?.Invoke("face-live-show:" + FacePayload()) ?? "Tidak tersedia.";
        }));
        panel.Controls.Add(MakeButton("Baca status mode Capri", (_, _) =>
            liveStatus.Text = aieProbeCommand?.Invoke("face-live-status") ?? "Tidak tersedia."));
        panel.Controls.Add(MakeButton("Kembali ke Body Mode", (_, _) =>
            liveStatus.Text = aieProbeCommand?.Invoke("face-live-stop") ?? "Tidak tersedia."));
        panel.Controls.Add(TextLine("POSSESSED MODE · Visual Only",36,true));
        panel.Controls.Add(SettingRow("Possessed Subtitle Placement","Screen Bottom: subtitle di layar target, di atas dock bila perlu. Inherit: posisi sebelum possessed. Follow Window: tetap dalam jendela.",possessedCaptionPlacement,124));
        panel.Controls.Add(TextLine("POSSESSED SUBTITLE · pengaturan independen",48,true));
        panel.Controls.Add(SettingRow("Style","OFF hanya untuk Possessed Mode.",possessedStyle,84));
        panel.Controls.Add(SettingRow("Position","Untuk Inherit/Follow Window; Screen Bottom memakai tengah bawah tetap.",possessedPosition,96));
        panel.Controls.Add(SettingRow("Width","Lebar maksimum (px).",possessedWidth,84));
        panel.Controls.Add(SettingRow("Font","Ukuran teks (px).",possessedFont,84));
        panel.Controls.Add(SettingRow("Gap","Jarak (px).",possessedGap,84));
        panel.Controls.Add(SettingRow("Offset X","Inherit/Follow Window.",possessedX,84));
        panel.Controls.Add(SettingRow("Offset Y","Inherit/Follow Window.",possessedY,84));
        panel.Controls.Add(SettingRow("Alignment","Rata teks.",possessedAlign,84));
        panel.Controls.Add(possessedSample);
        panel.Controls.Add(MakeButton("Salin konfigurasi subtitle Floating Face",(_,_)=>{
            syncingFace=true;
            try { possessedStyle.SelectedIndex=subtitleStyle.SelectedIndex; possessedPosition.SelectedIndex=subtitlePosition.SelectedIndex;
                possessedWidth.Value=subtitleWidth.Value; possessedFont.Value=subtitleFont.Value; possessedGap.Value=subtitleGap.Value;
                possessedX.Value=subtitleX.Value; possessedY.Value=subtitleY.Value; possessedAlign.SelectedIndex=subtitleAlign.SelectedIndex; }
            finally { syncingFace=false; }
            SaveFace();
        }));
        panel.Controls.Add(possessedMulti); panel.Controls.Add(possessedPeek); panel.Controls.Add(possessedBorder);
        panel.Controls.Add(TextLine("BORDER GLITCH · kustomisasi",40,true));
        panel.Controls.Add(SettingRow("Primary Color","Pilih warna RGB utama.",borderPrimaryButton,84));
        panel.Controls.Add(SettingRow("Secondary Color","Pilih warna RGB kedua.",borderSecondaryButton,84));
        panel.Controls.Add(SettingRow("Duration (ms)","500–2500 ms; fade halus.",borderDuration,84));
        panel.Controls.Add(SettingRow("Opacity","30–220 dari 255; batas aman visual.",borderOpacity,84));
        panel.Controls.Add(SettingRow("Border Detail","Independen atau mengikuti Transformation Detail.",borderDetailChoice,100));
        panel.Controls.Add(TextLine("AMBIENT INTERVAL · semua efek idle",40,true));
        panel.Controls.Add(SettingRow("Minimum (detik)","Jeda minimum antar kesempatan efek.",ambientMin,84));
        panel.Controls.Add(SettingRow("Maximum (detik)","Jeda maksimum; minimum tidak boleh melebihi maksimum.",ambientMax,96));
        panel.Controls.Add(MakeButton("Reset pengaturan efek ke default",(_,_)=>{
            var defaults=CapriBorderTuning.Default;
            syncingFace=true;
            try {
                borderDuration.Value=defaults.DurationMs; borderDetailChoice.SelectedIndex=defaults.Detail;
                borderOpacity.Value=defaults.PeakAlpha; ambientMin.Value=defaults.MinSeconds; ambientMax.Value=defaults.MaxSeconds;
                borderPrimary=defaults.PrimaryRgb; borderSecondary=defaults.SecondaryRgb; RefreshBorderColors();
            } finally { syncingFace=false; }
            SaveFace();
        }));
        panel.Controls.Add(TextLine("Satu efek idle pada satu waktu. Berhenti saat bicara/transisi atau wajah tertutup. Border dibatalkan jika target bergerak. Terapkan via Aktifkan / perbarui Floating Face.",100));
        panel.Controls.Add(TextLine("Aktifkan Floating Face, lalu pilih target dan klik jendela normal dalam 3 detik. Wajah mengikuti jendela termasuk maximize; bagian yang tertutup aplikasi lain disembunyikan. Tidak mengontrol aplikasi.",112));
        panel.Controls.Add(TextLine("Efek masuk/keluar memakai Transformation Effect, Duration, Detail dan efek teleport Capri. Minimize memakai recall jika aman; close tetap pemulihan langsung.",80));
        panel.Controls.Add(TextLine("Dock Recall: klik kanan singkat untuk Body ↔ Floating Face (Possessed kembali ke Body). Klik kiri tetap recall, Shift+klik kanan hide, tahan kanan emote. Gunakan pengaturan wajah tersimpan.",88));
        panel.Controls.Add(MakeButton("Pilih target Possessed Mode (3 detik)", (_,_) =>
            liveStatus.Text=aieProbeCommand?.Invoke("face-possession-select") ?? "Tidak tersedia."));
        panel.Controls.Add(TextLine("Lepaskan target: Settings disembunyikan saat animasi keluar agar jalur terlihat. Buka kembali lewat dock setelah selesai.",76));
        panel.Controls.Add(MakeButton("Lepaskan target / batalkan pemilihan", (_,_) =>
            liveStatus.Text=aieProbeCommand?.Invoke("face-possession-release") ?? "Tidak tersedia."));
        panel.Controls.Add(liveStatus);
        panel.Controls.Add(TextLine("POSSESSED LIFECYCLE · pemeriksaan lokal",40,true));
        var possessionHealth=TextLine("Baca status resource setelah transisi selesai. Tidak membaca isi jendela.",156);
        panel.Controls.Add(MakeButton("Baca diagnostik lifecycle & overlay",(_,_) =>
            possessionHealth.Text=aieProbeCommand?.Invoke("face-possession-diagnostics") ?? "Tidak tersedia."));
        panel.Controls.Add(possessionHealth);

        page.VisibleChanged += (_, _) => {
            if (!page.Visible) { Clear(); if (!status.IsDisposed) status.Text = "Preview belum dimuat."; }
        };
        page.Disposed += (_, _) => Clear();
        panel.Controls.Add(TextLine("Possessed Mode · visual-only, mengikuti target walau bukan foreground. Mischief masih shadow; Music dan Task Reaction belum aktif; mood internal tidak mengubah ekspresi idle; konteks ucapan memberi aksen sementara.", 68));
        panel.Controls.Add(TextLine("DYNAMIC MOOD · Internal State",40,true));
        panel.Controls.Add(TextLine("Bobot mood internal tidak mengganti wajah idle. Auto Expression tetap Calm dengan gaze/blink dan aksen ucapan. Head pat/rub yang diterima dan awal recording/processing memberi bobot lokal saat mood ON; cooldown bersama dapat diatur. Tidak membaca isi percakapan.",120));
        panel.Controls.Add(TextLine("Mood Ambient (Possessed saja): Happy/Playful cenderung jeda pendek, Focused/Sleepy jeda panjang, Curious lebih sering Peek. Tetap dalam interval dan pilihan efek yang kamu aktifkan. Mood OFF/Calm = acak normal. Diagnostik lifecycle menunjukkan jeda dan pilihan terakhir (bukan bukti render).",132));
        var moodStatus=TextLine("Membaca status mood sesi...",136);
        void MoodCommand(string action)
        {
            if(!moodStatus.IsDisposed)
                moodStatus.Text=aieProbeCommand?.Invoke(action) ?? "Tidak tersedia.";
        }
        // Settings is a view, not the owner of the mood session. Every reopen
        // samples actual engine state without enabling/resetting the engine.
        page.VisibleChanged += (_,_)=> { if(page.Visible) MoodCommand("mood-status"); };
        EventHandler refreshMoodOnActivation=(_,_)=> { if(!page.IsDisposed && page.Visible) MoodCommand("mood-status"); };
        Activated += refreshMoodOnActivation;
        page.Disposed += (_,_)=> Activated -= refreshMoodOnActivation;
        panel.Controls.Add(MakeButton("Aktifkan simulasi mood",(_,_)=>MoodCommand("mood-enable")));
        panel.Controls.Add(MakeButton("OFF / bersihkan mood",(_,_)=>MoodCommand("mood-disable")));
        foreach(var sample in new[]{"happy","playful","curious","focused","sleepy"})
        {
            string eventName=sample;
            panel.Controls.Add(MakeButton("Uji sintetis: "+eventName,(_,_)=>MoodCommand("mood-"+eventName)));
        }
        panel.Controls.Add(MakeButton("Baca bobot mood",(_,_)=>MoodCommand("mood-status")));
        panel.Controls.Add(MakeButton("Reset ke Calm",(_,_)=>MoodCommand("mood-reset")));
        panel.Controls.Add(moodStatus);
        panel.Controls.Add(TextLine("Mood tetap ON selama sesi Capri meskipun Settings ditutup atau mode avatar berubah. Tombol ON/OFF di atas berlaku untuk sesi saat ini. Startup mengikuti preferensi di bawah; bobot dan event tidak disimpan.",104));
        panel.Controls.Add(TextLine("MOOD CUSTOMIZATION · preferensi lokal",40,true));
        CapriMoodTuning.TryParse(aieProbeCommand?.Invoke("mood-tuning") ?? "",out var moodTuning);
        var moodStartup=new CheckBox {Text="Aktifkan mood saat startup Capri berikutnya",Checked=moodTuning.StartupEnabled,AutoSize=true,ForeColor=Foreground,BackColor=Surface};
        var moodAmbient=new CheckBox {Text="Mood memengaruhi efek ambient Possessed",Checked=moodTuning.AmbientEnabled,AutoSize=true,ForeColor=Foreground,BackColor=Surface};
        var moodSensitivity=Number(50,200,10,moodTuning.Sensitivity);
        var moodDecay=Number(500,10000,500,moodTuning.DecayIntervalMs);
        var moodCooldown=Number(1000,10000,500,moodTuning.EventCooldownMs);
        var moodPat=Number(0,100,5,moodTuning.PatBoost);
        var moodRub=Number(0,100,5,moodTuning.RubBoost);
        var moodRecording=Number(0,100,5,moodTuning.RecordingBoost);
        var moodProcessing=Number(0,100,5,moodTuning.ProcessingBoost);
        var moodSaveStatus=TextLine("Perubahan diterapkan setelah Simpan.",64);
        CapriMoodTuning ReadMoodTuning()=>new(moodStartup.Checked,moodAmbient.Checked,(int)moodSensitivity.Value,
            (int)moodDecay.Value,(int)moodCooldown.Value,(int)moodPat.Value,(int)moodRub.Value,
            (int)moodRecording.Value,(int)moodProcessing.Value);
        void FillMoodTuning(CapriMoodTuning value)
        {
            moodStartup.Checked=value.StartupEnabled; moodAmbient.Checked=value.AmbientEnabled;
            moodSensitivity.Value=value.Sensitivity; moodDecay.Value=value.DecayIntervalMs; moodCooldown.Value=value.EventCooldownMs;
            moodPat.Value=value.PatBoost; moodRub.Value=value.RubBoost;
            moodRecording.Value=value.RecordingBoost; moodProcessing.Value=value.ProcessingBoost;
        }
        void SaveMoodTuning()
        {
            string result=aieProbeCommand?.Invoke("mood-tuning-save:"+ReadMoodTuning().Format()) ?? "SAVE_FAILED";
            moodSaveStatus.Text=result=="SAVED" ? "Tersimpan · berlaku sekarang, startup pada sesi berikutnya." :
                "Gagal menyimpan: "+result+". Pengaturan engine tidak diubah bila penyimpanan gagal.";
            if(result=="SAVED") MoodCommand("mood-status");
        }
        panel.Controls.Add(moodStartup); panel.Controls.Add(moodAmbient);
        panel.Controls.Add(SettingRow("Sensitivity (%)","50–200%; pengali boost event, dibatasi 100.",moodSensitivity,96));
        panel.Controls.Add(SettingRow("Decay (ms / poin)","500–10000 ms; lebih kecil berarti kembali Calm lebih cepat.",moodDecay,96));
        panel.Controls.Add(SettingRow("Cooldown (ms)","1000–10000 ms; semua event memakai cooldown bersama.",moodCooldown,96));
        panel.Controls.Add(SettingRow("Head Pat → Happy","0 menonaktifkan boost event ini.",moodPat,84));
        panel.Controls.Add(SettingRow("Head Rub → Playful","0 menonaktifkan boost event ini.",moodRub,84));
        panel.Controls.Add(SettingRow("Recording → Curious","0 menonaktifkan boost event ini.",moodRecording,84));
        panel.Controls.Add(SettingRow("Processing → Focused","0 menonaktifkan boost event ini.",moodProcessing,84));
        panel.Controls.Add(MakeButton("Simpan pengaturan mood",(_,_)=>SaveMoodTuning()));
        panel.Controls.Add(MakeButton("Reset pengaturan mood ke default",(_,_)=>{
            FillMoodTuning(CapriMoodTuning.Default); SaveMoodTuning();
        }));
        panel.Controls.Add(moodSaveStatus);
        var moodHealth=TextLine("Pemeriksaan invariant sesi dan konfigurasi; bukan pengukuran resource native.",112);
        panel.Controls.Add(MakeButton("Baca diagnostik lifecycle mood",(_,_)=>{
            moodHealth.Text=aieProbeCommand?.Invoke("mood-health") ?? "Tidak tersedia.";
        }));
        panel.Controls.Add(moodHealth);
        MoodCommand("mood-status");
        panel.Controls.Add(TextLine("MISCHIEF · Random Interaction Foundation",40,true));
        panel.Controls.Add(TextLine("Shadow scheduler lokal: belum menjalankan efek. Default OFF; ON berlaku selama sesi Capri. Tunggu desktop idle 5 detik lalu jeda acak 15–30 detik; kandidat maksimal 3 detik, cooldown 30 detik. Settings terbuka menjeda pilihan baru. Body dan Floating Face saja; Possessed tetap memakai scheduler lama.",152));
        var mischiefStatus=TextLine("Membaca status scheduler...",100);
        void ReadMischief(string command)
        {
            if(!mischiefStatus.IsDisposed)
                mischiefStatus.Text=aieProbeCommand?.Invoke(command) ?? "Tidak tersedia.";
        }
        panel.Controls.Add(MakeButton("Aktifkan shadow Mischief",(_,_)=>ReadMischief("mischief-enable")));
        panel.Controls.Add(MakeButton("OFF / hentikan Mischief",(_,_)=>ReadMischief("mischief-disable")));
        panel.Controls.Add(MakeButton("Batalkan kandidat / cooldown",(_,_)=>ReadMischief("mischief-cancel")));
        panel.Controls.Add(MakeButton("Baca diagnostik Mischief",(_,_)=>ReadMischief("mischief-status")));
        panel.Controls.Add(mischiefStatus);
        page.VisibleChanged += (_,_)=> { if(page.Visible) ReadMischief("mischief-status"); };
        EventHandler refreshMischief=(_,_)=> { if(!page.IsDisposed && page.Visible) ReadMischief("mischief-status"); };
        Activated += refreshMischief;
        page.Disposed += (_,_)=> Activated -= refreshMischief;
        ReadMischief("mischief-status");
        panel.Controls.Add(TextLine("RUNTIME DIAGNOSTIC", 36, true));
        panel.Controls.Add(TextLine("Uji lease diagnostik terpisah (bukan Dynamic Mood), tanpa animasi, kontrol desktop, atau model. Lease OFF saat Settings ditutup.", 76));
        var probeStatus = TextLine("OFF · diagnostik sesi.", 52);
        var probeEnabled = new CheckBox { Text = "Aktifkan diagnostik sesi", AutoSize = true, ForeColor = Foreground, BackColor = Surface };
        void Command(string action)
        {
            probeStatus.Text = aieProbeCommand?.Invoke(action) ?? "Diagnostik tidak tersedia.";
        }
        probeEnabled.CheckedChanged += (_, _) => Command(probeEnabled.Checked ? "enable" : "disable");
        panel.Controls.Add(probeEnabled);
        panel.Controls.Add(MakeButton("Uji lease visual (10 detik)", (_, _) => Command("start")));
        panel.Controls.Add(MakeButton("Baca status", (_, _) => Command("status")));
        panel.Controls.Add(MakeButton("Batalkan uji", (_, _) => Command("cancel")));
        panel.Controls.Add(probeStatus);
        page.VisibleChanged += (_, _) => {
            if (!page.Visible && !probeEnabled.IsDisposed) { probeEnabled.Checked = false; Command("disable"); }
        };
        page.Disposed += (_, _) => aieProbeCommand?.Invoke("disable");
        return page;
    }
}
