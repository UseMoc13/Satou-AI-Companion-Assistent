using System;
using System.IO;
using System.Linq;
using System.Windows.Forms;
namespace Satou.Desktop;
internal sealed partial class SettingsForm
{
    private Panel BuildCapriSfx()
    {
        var page=NewPage("Sound Effects");var panel=Stack(page);
        panel.Controls.Add(TextLine("CAPRI // SOUND EFFECTS",38,true));
        panel.Controls.Add(TextLine("Master OFF secara default. Floating Face, Mischief dan Interaction juga OFF. Semua event bisa diatur. Preview, ekspresi wajah eksplisit tertentu, duduk/berbaring, teleport Body, recall/summon/hide Dock dan transisi animasi mode/possession sudah terhubung; pre-roll Supertonic serta task lokal chat/F8 sudah terhubung. Landing, hop manual, drag/drop, klik, pose dan face ambient juga tersedia. Head Pat, menu/chat, Mischief dan hasil tool khusus juga tersedia. Event preview-only: menu-hover, recommendation, mic-start/end, task-step, gesture-start. Lihat dokumentasi coverage untuk batasan runtime.",110));
        var master=new CheckBox{Text="Enable SFX",AutoSize=true,ForeColor=Foreground,BackColor=Surface};
        NumericUpDown Number(int min,int max,int initial)
        {
            var n=new NumericUpDown{Minimum=min,Maximum=max,Value=initial,Width=118,BackColor=Surface,ForeColor=Foreground};
            DarkNative(n);return n;
        }
        ComboBox Choice(string[] items)
        {
            var c=new ComboBox{Width=300,DropDownStyle=ComboBoxStyle.DropDownList};
            c.Items.AddRange(items);DarkNative(c);return c;
        }
        var volume=Number(0,100,40);
        var group=Choice(CapriSfxPreferences.Catalog.Values.Distinct().ToArray());
        var groupOn=new CheckBox{Text="Enable category",AutoSize=true,ForeColor=Foreground,BackColor=Surface};
        var ev=Choice(Array.Empty<string>());
        var eventOn=new CheckBox{Text="Enable event",AutoSize=true,ForeColor=Foreground,BackColor=Surface};
        var sound=Choice(CapriSfxPreferences.Sounds);
        var gain=Number(0,100,35);var cooldown=Number(250,30000,1500);
        var status=TextLine("Load / save / preview",96);
        CapriSfxPreferences? p=null;bool busy=false;
        void LoadEvent()
        {
            if(p==null||ev.SelectedItem is not string id)return;
            var e=p.Events[id];busy=true;eventOn.Checked=e.Enabled;sound.SelectedItem=e.Sound;
            gain.Value=e.Volume;cooldown.Value=e.Cooldown;busy=false;
        }
        void LoadGroup()
        {
            if(p==null||group.SelectedItem is not string g)return;
            busy=true;groupOn.Checked=p.Groups[g];ev.Items.Clear();
            ev.Items.AddRange(CapriSfxPreferences.Catalog.Where(x=>x.Value==g).Select(x=>x.Key).ToArray());
            if(ev.Items.Count>0)ev.SelectedIndex=0;busy=false;LoadEvent();
        }
        void Reload(bool defaults=false)
        {
            try{
                if(projectRoot==null)throw new IOException();
                p=defaults?CapriSfxPreferences.Read(CapriSfxPreferences.DefaultPath(projectRoot)):CapriSfxPreferences.Load(projectRoot);
                busy=true;master.Checked=p.Enabled;volume.Value=p.Volume;
                if(group.SelectedIndex<0)group.SelectedIndex=0;
                busy=false;LoadGroup();status.Text=defaults?"Default draft · Save untuk menerapkan":"Loaded";
            }catch(Exception){busy=false;p=null;status.Text="INVALID CONFIG · SFX OFF. Muat default untuk perbaikan.";}
        }
        void UpdateEvent()
        {
            if(busy||p==null||ev.SelectedItem is not string id||sound.SelectedItem is not string cue)return;
            p.Events[id]=new CapriSfxEvent(eventOn.Checked,cue,(int)gain.Value,(int)cooldown.Value);
        }
        group.SelectedIndexChanged+=(_,_)=>{if(!busy)LoadGroup();};
        ev.SelectedIndexChanged+=(_,_)=>{if(!busy)LoadEvent();};
        groupOn.CheckedChanged+=(_,_)=>{if(!busy&&p!=null&&group.SelectedItem is string g)p.Groups[g]=groupOn.Checked;};
        eventOn.CheckedChanged+=(_,_)=>UpdateEvent();sound.SelectedIndexChanged+=(_,_)=>UpdateEvent();
        gain.ValueChanged+=(_,_)=>UpdateEvent();cooldown.ValueChanged+=(_,_)=>UpdateEvent();
        panel.Controls.Add(master);
        panel.Controls.Add(SettingRow("Master volume (%)","Volume efektif = master × event.",volume,82));
        panel.Controls.Add(group);panel.Controls.Add(groupOn);panel.Controls.Add(ev);panel.Controls.Add(eventOn);
        panel.Controls.Add(TextLine("Task: Hack sebelum tugas; Bolt saat jendela aplikasi bawaan terdeteksi (izin Discovery aktif), atau setelah hasil terverifikasi. Deteksi awal bukan status akhir tugas. Tanpa deteksi awal, hasil gagal/batal/unverified tidak memicu Bolt.",100));
        panel.Controls.Add(sound);
        panel.Controls.Add(SettingRow("Event volume (%)","Floating Face dapat dibuat senyap.",gain,82));
        panel.Controls.Add(SettingRow("Cooldown (ms)","250–30000 ms per event; satu SFX sekaligus.",cooldown,82));
        panel.Controls.Add(MakeButton("SIMPAN SFX",(_,_)=>{
            try{
                if(p==null||projectRoot==null)throw new IOException();
                p=p with {Enabled=master.Checked,Volume=(int)volume.Value};
                aieProbeCommand?.Invoke("sfx-stop");
                status.Text=CapriSfxPreferences.Save(projectRoot,p)?"SAVED":"SAVE FAILED";
            }catch(Exception){status.Text="SAVE FAILED";}
        }));
        panel.Controls.Add(MakeButton("PREVIEW EVENT TERSIMPAN",(_,_)=>{
            status.Text=ev.SelectedItem is string id?aieProbeCommand?.Invoke("sfx-preview:"+id)??"UNAVAILABLE":"INVALID";
        }));
        panel.Controls.Add(MakeButton("BACA STATUS SFX",(_,_)=>status.Text=aieProbeCommand?.Invoke("sfx-status")??"UNAVAILABLE"));
        panel.Controls.Add(MakeButton("STOP SFX",(_,_)=>status.Text=aieProbeCommand?.Invoke("sfx-stop")??"UNAVAILABLE"));
        panel.Controls.Add(MakeButton("RELOAD FILE",(_,_)=>Reload()));
        panel.Controls.Add(MakeButton("DEFAULT DRAFT",(_,_)=>Reload(true)));
        panel.Controls.Add(status);
        panel.Controls.Add(TextLine("Simpan sebelum preview. Preview eksplisit boleh melewati master/category OFF, tetapi bukan volume nol, voice busy atau Focus Mode. File lokal: workspace/avatar/capri-sfx.json. WAV: workspace/audio/capri/sfx. Edit JSON lalu Reload sebelum Save.",140));
        Reload();return page;
    }
}
