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
        panel.Controls.Add(TextLine("Avatar Interaction // AIE-03F", 42, true));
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
        panel.Controls.Add(TextLine("AIE-03F · wajah digital terpisah, tidak mengubah sprite tubuh. Aset lokal saja; preview dibersihkan saat halaman ditutup.", 88));
        panel.Controls.Add(TextLine("Jika aset belum tersedia: python scripts/aie_face_asset_import.py --install", 64));

        var savedFace = CapriFacePreferences.Load(projectRoot);
        var faceParts = savedFace.Payload.Split(',');
        if (faceParts.Length==17) faceParts=faceParts.Concat(new[]{"0","center","0"}).ToArray();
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
        panel.Controls.Add(TextLine("LIVE DIGITAL FACE", 36, true));
        panel.Controls.Add(TextLine("Uji desktop manual 60 detik. Overlay transparan, tidak mengambil fokus atau klik. Tutup Settings untuk melihatnya. Tetap tampil saat voice biasa; berakhir saat avatar disembunyikan, gesture/desktop task, fullscreen atau waktu habis.", 112));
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
        string FacePayload() => FormattableString.Invariant($"{eyeChoice.SelectedIndex},{mouthChoice.SelectedIndex},{(int)mouthOffset.Value},{(faceFlip.Checked ? 1 : 0)},{(greenEyePanel.Checked ? 1 : 0)},{(int)liveWidth.Value},{liveCorner.SelectedIndex},{(liveGaze.SelectedIndex > 0 ? 1 : 0)},{(liveBlink.Checked ? 1 : 0)},{liveMouthModes[Math.Max(0, liveMouthMode.SelectedIndex)]},{gazeModes[Math.Max(0,liveGaze.SelectedIndex)]},{subtitleStyles[Math.Max(0,subtitleStyle.SelectedIndex)]},{subtitlePositions[Math.Max(0,subtitlePosition.SelectedIndex)]},{(int)subtitleWidth.Value},{(int)subtitleFont.Value},{(int)subtitleGap.Value},{(int)subtitleX.Value},{(int)subtitleY.Value},{subtitleAligns[Math.Max(0,subtitleAlign.SelectedIndex)]},{(autoExpression.Checked ? 1 : 0)}");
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
            var next = new CapriFacePreferences(choice.SelectedIndex,FacePayload());
            saveFaceStatus.Text = CapriFacePreferences.Save(projectRoot,next)
                ? "Preferensi wajah tersimpan. Tampilkan / perbarui untuk menerapkan."
                : "Gagal menyimpan preferensi wajah. Periksa izin folder lokal.";
        }
        persistFace = SaveFace;
        foreach (var n in new[] {mouthOffset,liveWidth,subtitleWidth,subtitleFont,subtitleGap,subtitleX,subtitleY})
            n.ValueChanged += (_,_) => SaveFace();
        foreach (var c in new[] {choice,eyeChoice,mouthChoice,liveCorner,liveGaze,liveMouthMode,subtitleStyle,subtitlePosition,subtitleAlign})
            c.SelectedIndexChanged += (_,_) => SaveFace();
        foreach (var c in new[] {faceFlip,greenEyePanel,liveBlink,autoExpression})
            c.CheckedChanged += (_,_) => SaveFace();
        RefreshSubtitlePreview();
        panel.Controls.Add(saveFaceStatus);
        panel.Controls.Add(MakeButton("Tampilkan / perbarui wajah desktop", (_, _) => {
            SaveFace();
            liveStatus.Text = aieProbeCommand?.Invoke("face-live-show:" + FacePayload()) ?? "Tidak tersedia.";
        }));
        panel.Controls.Add(MakeButton("Baca status wajah desktop", (_, _) =>
            liveStatus.Text = aieProbeCommand?.Invoke("face-live-status") ?? "Tidak tersedia."));
        panel.Controls.Add(MakeButton("Hentikan wajah desktop", (_, _) =>
            liveStatus.Text = aieProbeCommand?.Invoke("face-live-stop") ?? "Tidak tersedia."));
        panel.Controls.Add(liveStatus);

        panel.Controls.Add(TextLine("BODY CALIBRATION LAB",36,true));
        panel.Controls.Add(TextLine("Eksperimen lokal saja. Bandingkan sprite asli dan layer wajah pada frame tubuh yang sama. Mata/mulut lama masih menyatu dengan sprite; ini bukan integrasi runtime.",112));
        var bodyPose=MakeChoice(new[]{"Standing","Perch","Laydown"},0);
        var bodyMirror=new CheckBox {Text="Arah hadap kebalikan (native flipped + mirror)",AutoSize=true,ForeColor=Foreground,BackColor=Surface};
        var bodyFrame=Number(0,59,1,0);
        var bodyEyeX=Number(0,499,1,39);
        var bodyEyeY=Number(0,599,1,76);
        var bodyEyeW=Number(1,500,1,38);
        var bodyEyeH=Number(1,600,1,12);
        var bodyMouthX=Number(0,499,1,39);
        var bodyMouthY=Number(0,599,1,90);
        var bodyMouthW=Number(1,500,1,38);
        var bodyMouthH=Number(1,600,1,12);
        var bodyAlpha=Number(0,100,5,100);
        var bodyGreen=new CheckBox {Text="Panel hijau pada mata",Checked=true,AutoSize=true,ForeColor=Foreground,BackColor=Surface};
        var bodyFaceFlip=new CheckBox {Text="Flip layer wajah (independen)",AutoSize=true,ForeColor=Foreground,BackColor=Surface};
        var bodyGuides=new CheckBox {Text="Tampilkan batas layer",Checked=true,AutoSize=true,ForeColor=Foreground,BackColor=Surface};
        var bodyStatus=TextLine("Preview belum dimuat. Koordinat dalam piksel sprite asli.",72);
        var bodyPreview=new CapriBodyCalibrationPreview {Height=380,Width=550,BackColor=Color.FromArgb(17,19,24)};
        bool bodyLoaded=false, bodySync=false;
        void RefreshBodyPlacement()
        {
            if(bodySync) return;
            var eye=new Rectangle((int)bodyEyeX.Value,(int)bodyEyeY.Value,(int)bodyEyeW.Value,(int)bodyEyeH.Value);
            var lip=new Rectangle((int)bodyMouthX.Value,(int)bodyMouthY.Value,(int)bodyMouthW.Value,(int)bodyMouthH.Value);
            bodyPreview.SetPlacement(eye,lip,(int)bodyAlpha.Value,bodyGreen.Checked,bodyFaceFlip.Checked,bodyGuides.Checked);
            bool valid=CapriBodyCalibrationPolicy.TryClip(bodyPose.SelectedIndex,bodyMirror.Checked,(int)bodyFrame.Value,out _,out var size) &&
                CapriBodyCalibrationPolicy.ValidPlacement(size,eye,lip,(int)bodyAlpha.Value);
            bodyStatus.Text=!valid ? "Layer di luar frame; hanya tubuh asli ditampilkan. Sesuaikan koordinat." :
                bodyLoaded ? $"Preview {size.Width} × {size.Height} · frame {(int)bodyFrame.Value+1}/60 · eksperimen saja." :
                "Muat frame tubuh + wajah. Koordinat valid, belum terkalibrasi.";
        }
        void LoadBody()
        {
            bodyLoaded=bodyPreview.LoadFrame(projectRoot,bodyPose.SelectedIndex,bodyMirror.Checked,
                (int)bodyFrame.Value,eyeChoice.SelectedIndex,mouthChoice.SelectedIndex);
            RefreshBodyPlacement();
            if(!bodyLoaded) bodyStatus.Text="Frame/aset tidak tersedia atau tidak valid. Periksa pack lokal.";
        }
        void ResetBodyDraft()
        {
            if(!CapriBodyCalibrationPolicy.TryClip(bodyPose.SelectedIndex,bodyMirror.Checked,(int)bodyFrame.Value,out _,out var size)) return;
            var draft=CapriBodyCalibrationPolicy.Draft(size);
            bodySync=true;
            try {
                bodyEyeX.Value=draft.Eyes.X; bodyEyeY.Value=draft.Eyes.Y;
                bodyEyeW.Value=draft.Eyes.Width; bodyEyeH.Value=draft.Eyes.Height;
                bodyMouthX.Value=draft.Mouth.X; bodyMouthY.Value=draft.Mouth.Y;
                bodyMouthW.Value=draft.Mouth.Width; bodyMouthH.Value=draft.Mouth.Height;
            } finally {bodySync=false;}
            RefreshBodyPlacement();
        }
        panel.Controls.Add(SettingRow("Body Pose","Tiga keluarga sprite native.",bodyPose,84));
        panel.Controls.Add(bodyMirror);
        panel.Controls.Add(SettingRow("Frame Index","0–59; muat kembali setelah memilih frame.",bodyFrame,84));
        foreach(var item in new[]{("Eye X",bodyEyeX),("Eye Y",bodyEyeY),("Eye Width",bodyEyeW),("Eye Height",bodyEyeH),
            ("Mouth X",bodyMouthX),("Mouth Y",bodyMouthY),("Mouth Width",bodyMouthW),("Mouth Height",bodyMouthH)})
            panel.Controls.Add(SettingRow(item.Item1,"Piksel dalam frame asli.",item.Item2,72));
        panel.Controls.Add(SettingRow("Layer Opacity","0–100%; bandingkan artwork yang sudah menyatu.",bodyAlpha,84));
        panel.Controls.Add(bodyGreen);panel.Controls.Add(bodyFaceFlip);panel.Controls.Add(bodyGuides);
        panel.Controls.Add(MakeButton("Reset draft posisi (bukan kalibrasi final)",(_,_)=>ResetBodyDraft()));
        panel.Controls.Add(MakeButton("Muat / perbarui frame tubuh + wajah",(_,_)=>LoadBody()));
        panel.Controls.Add(bodyStatus);panel.Controls.Add(bodyPreview);
        foreach(var n in new[]{bodyEyeX,bodyEyeY,bodyEyeW,bodyEyeH,bodyMouthX,bodyMouthY,bodyMouthW,bodyMouthH,bodyAlpha})
            n.ValueChanged+=(_,_)=>RefreshBodyPlacement();
        foreach(var c in new[]{bodyGreen,bodyFaceFlip,bodyGuides}) c.CheckedChanged+=(_,_)=>RefreshBodyPlacement();
        bodyPose.SelectedIndexChanged+=(_,_)=>{bodyPreview.Release();bodyLoaded=false;ResetBodyDraft();};
        bodyMirror.CheckedChanged+=(_,_)=>{bodyPreview.Release();bodyLoaded=false;RefreshBodyPlacement();};
        bodyFrame.ValueChanged+=(_,_)=>{bodyPreview.Release();bodyLoaded=false;RefreshBodyPlacement();};
        eyeChoice.SelectedIndexChanged+=(_,_)=>{bodyPreview.Release();bodyLoaded=false;RefreshBodyPlacement();};
        mouthChoice.SelectedIndexChanged+=(_,_)=>{bodyPreview.Release();bodyLoaded=false;RefreshBodyPlacement();};
        page.VisibleChanged+=(_,_)=>{if(!page.Visible){bodyLoaded=false;bodyPreview.Release();}};
        page.Disposed+=(_,_)=>bodyPreview.Release();
        ResetBodyDraft();
        page.VisibleChanged += (_, _) => {
            if (!page.Visible) { Clear(); if (!status.IsDisposed) status.Text = "Preview belum dimuat."; }
        };
        page.Disposed += (_, _) => Clear();
        panel.Controls.Add(TextLine("Possessed Mode, Mischief, Mood, Music dan Task Reaction belum aktif pada batch ini.", 68));
        panel.Controls.Add(TextLine("RUNTIME DIAGNOSTIC", 36, true));
        panel.Controls.Add(TextLine("Uji lifecycle sesi ini saja, tanpa animasi, kontrol desktop, atau model. OFF saat Settings ditutup.", 76));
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
