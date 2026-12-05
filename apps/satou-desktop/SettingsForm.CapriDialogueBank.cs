using System.Collections.Generic;
using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Windows.Forms;
using System.Text.Json;
namespace Satou.Desktop;
internal sealed partial class SettingsForm
{
    private Panel BuildCapriDialogueBank()
    {
        var page=NewPage("Voice Dialogue Bank");var panel=Stack(page);
        panel.Controls.Add(TextLine("CAPRI // VOICE DIALOGUE BANK",40,true));
        panel.Controls.Add(TextLine("Edit kalimat tetap tanpa mengganti ID. ACE/Living, Head Pat, CIAE, review mic dan balasan spontan lokal. Teks baru dibaca saat cue digunakan; WAV baru dibuat saat diperlukan, cache lain tetap. Jangan masukkan informasi pribadi. Jawaban AI bebas tidak diubah di sini.",150));
        var editor=new TextBox{Multiline=true,ScrollBars=ScrollBars.Both,WordWrap=false,AcceptsReturn=true,
            Width=530,Height=420,BackColor=Surface,ForeColor=Foreground,
            Font=new System.Drawing.Font("Consolas",10)};
        DarkNative(editor);
        bool draftDirty=false, suppressDraftDirty=false;
        editor.TextChanged += (_,_) => { if(!suppressDraftDirty) draftDirty=true; };
        var status=TextLine("Klik Muat untuk membuka katalog.",100);
        var search=new TextBox{Width=360,BackColor=Surface,ForeColor=Foreground,PlaceholderText="Cari ID atau kalimat..."};
        var cueChoice=new ComboBox{Width=360,DropDownStyle=ComboBoxStyle.DropDownList};
        var phraseEdit=new TextBox{Width=360,Multiline=true,Height=80,MaxLength=160,BackColor=Surface,ForeColor=Foreground};
        DarkNative(search);DarkNative(cueChoice);DarkNative(phraseEdit);
        string? loadedFile=null;
        bool loadedOk=false;
        string? pendingAudioBank=null;
        prepareDialogueBankCue = cue => { search.Text = cue; RefreshChoices(); };
        receiveAudioBank += (id, payload) =>
        {
            if (id != pendingAudioBank || page.IsDisposed) return;
            pendingAudioBank = null;
            try
            {
                status.Text = payload.GetProperty("message").GetString() ?? "Audio selesai.";
                if (!payload.GetProperty("ok").GetBoolean())
                    status.Text = "Sintesis audio gagal: " + status.Text;
            }
            catch (Exception ex) when (ex is InvalidOperationException or KeyNotFoundException or FormatException)
            { status.Text = "Respons sintesis audio tidak valid."; }
        };
        void RefreshChoices()
        {
            try
            {
                var rows=CapriDialogueBank.Parse(editor.Text);
                string query=search.Text.Trim();
                string previous=cueChoice.SelectedItem?.ToString()??"";
                cueChoice.Items.Clear();
                foreach(var pair in rows)
                    if(query.Length==0 || pair.Key.Contains(query,StringComparison.OrdinalIgnoreCase) ||
                        pair.Value.Contains(query,StringComparison.OrdinalIgnoreCase))
                        cueChoice.Items.Add(pair.Key);
                if(cueChoice.Items.Count>0)
                    cueChoice.SelectedIndex=Math.Max(0,cueChoice.Items.IndexOf(previous));
                else phraseEdit.Clear();
            }
            catch(Exception e) when(e is FormatException or JsonException or InvalidOperationException)
            {status.Text="JSON draft belum valid. Perbaiki sebelum memilih ucapan.";}
        }
        search.TextChanged+=(_,_)=>RefreshChoices();
        cueChoice.SelectedIndexChanged+=(_,_)=>{
            try
            {
                if(cueChoice.SelectedItem is string id &&
                    CapriDialogueBank.Parse(editor.Text).TryGetValue(id,out var value))phraseEdit.Text=value;
            }
            catch(Exception e) when(e is FormatException or JsonException or InvalidOperationException){}
        };
        bool FileUnchanged(string root)
        {
            string path=CapriDialogueBank.UserPath(root);
            return loadedOk && CapriHeadPatPreferences.SafePath(path) &&
                (File.Exists(path)?CapriDialogueBank.ReadRaw(path):null)==loadedFile;
        }
        void Reload()
        {
            try
            {
                if(projectRoot==null)throw new IOException("Project tidak tersedia.");
                var merged=CapriDialogueBank.Merged(projectRoot,out bool invalid);
                string path=CapriDialogueBank.UserPath(projectRoot);
                loadedOk=false;
                if(!CapriHeadPatPreferences.SafePath(path))throw new IOException("Path tidak aman.");
                loadedFile=File.Exists(path)?CapriDialogueBank.ReadRaw(path):null;
                loadedOk=true;
                suppressDraftDirty=true;
                editor.Text=CapriDialogueBank.Serialize(merged);
                suppressDraftDirty=false;
                draftDirty=false;
                RefreshChoices();
                status.Text=invalid?"File override tidak valid; default aktif. Perbaiki file eksternal atau simpan ulang secara sadar."
                    :$"{merged.Count} ucapan · UTF-8 JSON · perubahan dibaca pada pemakaian berikutnya.";
            }
            catch(Exception e) when(e is IOException or UnauthorizedAccessException or FormatException or JsonException or InvalidOperationException or ArgumentException)
            {loadedOk=false;status.Text="Katalog tidak tersedia / tidak valid." ;}
        }
        panel.Controls.Add(MakeButton("MUAT / RELOAD KATALOG",(_,_)=>Reload()));
        panel.Controls.Add(SettingRow("Cari ucapan","Cari living-talk untuk ajakan, living.reply untuk balasan, atau presence.dock untuk aktivitas di dock.",search,84));
        panel.Controls.Add(SettingRow("Pilih ucapan","ID tetap; bukan perintah yang dapat dijalankan.",cueChoice,84));
        panel.Controls.Add(SettingRow("Edit kalimat","8–160 karakter; satu baris ucapan.",phraseEdit,120));
        panel.Controls.Add(MakeButton("TERAPKAN KALIMAT KE DRAFT JSON",(_,_)=>{
            try
            {
                if(cueChoice.SelectedItem is not string id || !CapriDialogueBank.ValidText(phraseEdit.Text))
                {status.Text="Pilih ID dan masukkan kalimat valid.";return;}
                var rows=CapriDialogueBank.Parse(editor.Text);
                if(!rows.ContainsKey(id)){status.Text="ID tidak ada di draft. Reload.";return;}
                rows[id]=phraseEdit.Text;editor.Text=CapriDialogueBank.Serialize(rows);
                status.Text="Draft diperbarui. Klik Simpan untuk menerapkan.";
            }
            catch(Exception e) when(e is FormatException or JsonException or InvalidOperationException)
            {status.Text="JSON draft belum valid.";}
        }));
        panel.Controls.Add(MakeButton("REFRESH PILIHAN DARI DRAFT JSON",(_,_)=>RefreshChoices()));
        panel.Controls.Add(MakeButton("SINTESIS ULANG & DENGARKAN CUE TERPILIH",(_,_)=>{
            if(requestStudio==null || cueChoice.SelectedItem is not string id ||
                !id.StartsWith("ace.",StringComparison.Ordinal))
            {status.Text="Pilih cue ACE/Living terlebih dahulu.";return;}
            if(draftDirty)
            {status.Text="Simpan perubahan kalimat terlebih dahulu, lalu sintesis ulang audio.";return;}
            if(pendingAudioBank!=null){status.Text="Sintesis audio masih berjalan.";return;}
            string cue=id["ace.".Length..];
            pendingAudioBank=requestStudio(new System.Collections.Generic.Dictionary<string,object>{
                ["action"]="bank-generate",["character"]="capri",["cue"]=cue
            });
            status.Text=pendingAudioBank==null?"Runtime sibuk atau belum siap.":"Membuat audio lokal untuk "+cue+"…";
        }));
        panel.Controls.Add(TextLine("BULK EDIT · JSON",35,true));
        panel.Controls.Add(editor);
        panel.Controls.Add(MakeButton("SIMPAN PERUBAHAN UCAPAN",(_,_)=>{
            try
            {
                if(projectRoot==null || !FileUnchanged(projectRoot))
                {status.Text="File berubah di luar Settings. Reload dulu agar perubahan tidak tertimpa.";return;}
                CapriDialogueBank.Save(projectRoot,editor.Text);Reload();
                status.Text="Tersimpan. Audio terkait memakai fingerprint baru pada pemakaian berikutnya.";
            }
            catch(Exception e) when(e is IOException or UnauthorizedAccessException or FormatException or JsonException or InvalidOperationException or ArgumentException)
            {status.Text="Gagal menyimpan: "+e.Message;}
        }));
        panel.Controls.Add(MakeButton("BUKA FILE JSON (EDIT SEKALIGUS)",(_,_)=>{
            try
            {
                if(projectRoot==null)throw new IOException("Project tidak tersedia.");
                string path=CapriDialogueBank.UserPath(projectRoot);
                if(!CapriHeadPatPreferences.SafePath(path))throw new IOException("Path tidak aman.");
                if(!File.Exists(path))
                    CapriDialogueBank.Save(projectRoot,CapriDialogueBank.Serialize(
                        CapriDialogueBank.Read(CapriDialogueBank.DefaultPath(projectRoot))));
                // Preserve externally edited files exactly. Reload then Save
                // in Settings expands any intentionally partial file.
                var psi=new ProcessStartInfo("notepad.exe"){UseShellExecute=false};
                psi.ArgumentList.Add(path);Process.Start(psi);
                status.Text="File dibuka untuk edit. Simpan di Notepad; reload untuk memperbarui editor Settings.";
            }
            catch(Exception e) when(e is IOException or UnauthorizedAccessException or System.ComponentModel.Win32Exception or FormatException or JsonException or InvalidOperationException or ArgumentException)
            {status.Text="File tidak dapat dibuka.";}
        }));
        panel.Controls.Add(MakeButton("MUAT DEFAULT KE EDITOR (belum disimpan)",(_,_)=>{
            try{if(projectRoot!=null){editor.Text=CapriDialogueBank.Serialize(CapriDialogueBank.Read(CapriDialogueBank.DefaultPath(projectRoot)));RefreshChoices();}}
            catch(Exception){status.Text="Default tidak tersedia.";}
        }));
        panel.Controls.Add(status);Reload();return page;
    }
}
