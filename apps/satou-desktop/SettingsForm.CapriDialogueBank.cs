using System;
using System.Diagnostics;
using System.IO;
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
        var status=TextLine("Klik Muat untuk membuka katalog.",100);
        string? loadedFile=null;
        bool FileUnchanged(string root)
        {
            string path=CapriDialogueBank.UserPath(root);
            return CapriHeadPatPreferences.SafePath(path) &&
                (File.Exists(path)?File.ReadAllText(path):null)==loadedFile;
        }
        void Reload()
        {
            try
            {
                if(projectRoot==null)throw new IOException("Project tidak tersedia.");
                var merged=CapriDialogueBank.Merged(projectRoot,out bool invalid);
                string path=CapriDialogueBank.UserPath(projectRoot);
                loadedFile=CapriHeadPatPreferences.SafePath(path)&&File.Exists(path)&&new FileInfo(path).Length<=CapriDialogueBank.MaxBytes
                    ?File.ReadAllText(path):null;
                editor.Text=CapriDialogueBank.Serialize(merged);
                status.Text=invalid?"File override tidak valid; default aktif. Perbaiki file eksternal atau simpan ulang secara sadar."
                    :$"{merged.Count} ucapan · UTF-8 JSON · perubahan dibaca pada pemakaian berikutnya.";
            }
            catch(Exception e) when(e is IOException or UnauthorizedAccessException or FormatException or JsonException or InvalidOperationException or ArgumentException)
            {status.Text="Katalog tidak tersedia / tidak valid.";}
        }
        panel.Controls.Add(MakeButton("MUAT / RELOAD KATALOG",(_,_)=>Reload()));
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
                {
                    // Materialize a full editable copy, preserving every ID.
                    var baseline=CapriDialogueBank.Read(CapriDialogueBank.DefaultPath(projectRoot));
                    Directory.CreateDirectory(Path.GetDirectoryName(path)!);
                    using var stream=new FileStream(path,FileMode.CreateNew,FileAccess.Write,FileShare.None);
                    stream.Write(System.Text.Encoding.UTF8.GetBytes(CapriDialogueBank.Serialize(baseline)));
                }
                var psi=new ProcessStartInfo("notepad.exe"){UseShellExecute=false};
                psi.ArgumentList.Add(path);Process.Start(psi);
                status.Text="File dibuka untuk edit. Simpan di Notepad; reload untuk memperbarui editor Settings.";
            }
            catch(Exception e) when(e is IOException or UnauthorizedAccessException or System.ComponentModel.Win32Exception or FormatException or JsonException or InvalidOperationException or ArgumentException)
            {status.Text="File tidak dapat dibuka.";}
        }));
        panel.Controls.Add(MakeButton("MUAT DEFAULT KE EDITOR (belum disimpan)",(_,_)=>{
            try{if(projectRoot!=null)editor.Text=CapriDialogueBank.Serialize(CapriDialogueBank.Read(CapriDialogueBank.DefaultPath(projectRoot)));}
            catch(Exception){status.Text="Default tidak tersedia.";}
        }));
        panel.Controls.Add(status);Reload();return page;
    }
}
