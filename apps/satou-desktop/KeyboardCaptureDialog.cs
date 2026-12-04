using System;
using System.Drawing;
using System.Runtime.InteropServices;
using System.Windows.Forms;

namespace Satou.Desktop;

// Local, focused capture only. Never installs a keyboard hook or records text.
internal sealed class KeyboardCaptureDialog:Form
{
    private const string CaptureMarker="Satou.KeyboardCapture.v1";
    [DllImport("user32.dll",CharSet=CharSet.Unicode,ExactSpelling=true,SetLastError=true)]
    [return:MarshalAs(UnmanagedType.Bool)]
    private static extern bool SetPropW(IntPtr hwnd,string name,IntPtr data);
    [DllImport("user32.dll",CharSet=CharSet.Unicode,ExactSpelling=true)]
    private static extern IntPtr RemovePropW(IntPtr hwnd,string name);
    [DllImport("user32.dll")]
    private static extern short GetKeyState(int key);
    private readonly Func<string,bool> conflict;
    private readonly Label preview,status;
    private readonly Button apply;
    private string candidate="";
    private bool marked;
    private IntPtr markedHandle;
    internal string Value=>candidate;
    internal KeyboardCaptureDialog(string previous,Color surface,Color foreground,Color border,Func<string,bool> conflict)
    {
        this.conflict=conflict;
        Text="Satou · Rekam keybind";
        StartPosition=FormStartPosition.CenterParent;
        FormBorderStyle=FormBorderStyle.FixedDialog;
        ShowInTaskbar=false;MinimizeBox=false;MaximizeBox=false;
        ClientSize=new Size(420,216);BackColor=surface;ForeColor=foreground;
        Font=new Font("Segoe UI",9);KeyPreview=true;
        var instructions=new Label{Left=16,Top=12,Width=388,Height=42,
            Text="Tekan tombol atau kombinasi yang diinginkan.\nShortcut lama: "+(previous.Length==0?"OFF":previous)};
        preview=new Label{Left=16,Top=58,Width=388,Height=44,BorderStyle=BorderStyle.FixedSingle,
            Text="Menunggu tombol…",Font=new Font("Segoe UI",15,FontStyle.Bold),TextAlign=ContentAlignment.MiddleCenter};
        status=new Label{Left=16,Top=110,Width=388,Height=46,
            Text="F1–F24, NumPad (NumLock ON), atau Ctrl/Alt + huruf/angka. F12 dilindungi; ESC = batal."};
        apply=new Button{Left=210,Top=166,Width=94,Height=32,Text="Gunakan",Enabled=false,DialogResult=DialogResult.OK};
        var cancel=new Button{Left=310,Top=166,Width=94,Height=32,Text="Batal",DialogResult=DialogResult.Cancel};
        foreach(var b in new[]{apply,cancel})
        {b.FlatStyle=FlatStyle.Flat;b.BackColor=surface;b.ForeColor=foreground;b.FlatAppearance.BorderColor=border;}
        Controls.AddRange(new Control[]{instructions,preview,status,apply,cancel});
        CancelButton=cancel;
        // Enter can confirm only after a valid candidate has been captured.
        AcceptButton=apply;
    }
    internal DialogResult ShowCapture(IWin32Window owner)
    {
        // Register marker before suspending existing desktop shortcuts.
        // If Windows rejects the marker, do not expose a live capture UI.
        _=Handle;
        if(!marked)
        {
            MessageBox.Show(owner,"Perekam keybind tidak dapat diaktifkan.","Satou",MessageBoxButtons.OK,MessageBoxIcon.Warning);
            return DialogResult.Cancel;
        }
        try
        {
            DesktopShortcutWindow.SetCapture(true);
            return ShowDialog(owner);
        }
        finally{DesktopShortcutWindow.SetCapture(false);}
    }
    protected override void OnHandleCreated(EventArgs e)
    {
        base.OnHandleCreated(e);
        markedHandle=Handle;
        marked=SetPropW(markedHandle,CaptureMarker,new IntPtr(1));
    }
    protected override void OnHandleDestroyed(EventArgs e)
    {
        if(marked)RemovePropW(markedHandle,CaptureMarker);
        markedHandle=IntPtr.Zero;marked=false;base.OnHandleDestroyed(e);
    }
    private bool TryHandleCapture(Keys data)
    {
        if(!marked)return false;
        Keys key=data&Keys.KeyCode;
        if(key==Keys.Escape){DialogResult=DialogResult.Cancel;Close();return true;}
        if(key is Keys.Tab or Keys.Enter)return false;
        if(key==Keys.NumLock)
        {status.Text="NumLock mengubah mode keypad. Aktifkan lalu tekan angka NumPad.";return true;}
        if(key is Keys.Insert or Keys.End or Keys.Down or Keys.PageDown or Keys.Left or Keys.Clear or
            Keys.Right or Keys.Home or Keys.Up or Keys.PageUp or Keys.Delete)
        {candidate="";apply.Enabled=false;preview.Text="NumLock ON?";
            status.Text="Untuk angka NumPad, aktifkan NumLock. Tombol navigasi tidak digunakan.";return true;}
        if(key is Keys.ControlKey or Keys.ShiftKey or Keys.Menu or Keys.LControlKey or Keys.RControlKey or
            Keys.LShiftKey or Keys.RShiftKey or Keys.LMenu or Keys.RMenu)
        {
            status.Text="Tahan modifier, kemudian tekan tombol utama.";return true;
        }
        if((GetKeyState(0x5B)&0x8000)!=0||(GetKeyState(0x5C)&0x8000)!=0||
            !KeyboardShortcuts.TryCaptureChord(data,out string chord))
        {
            candidate="";apply.Enabled=false;preview.Text="Tidak valid";
            status.Text="Kombinasi tidak didukung atau dilindungi (ESC, F12, Ctrl+C, Win).";return true;
        }
        candidate=chord;preview.Text=chord;
        bool duplicate=conflict(chord);
        apply.Enabled=!duplicate;
        status.Text=duplicate?"Sudah digunakan oleh action lain. Pilih kombinasi berbeda.":
            "Valid. Klik Gunakan atau tekan Enter untuk menyimpan draft.";
        return true;
    }
    protected override bool ProcessCmdKey(ref Message msg,Keys keyData)
    {
        if(TryHandleCapture(keyData))return true;
        return base.ProcessCmdKey(ref msg,keyData);
    }
    protected override void OnKeyDown(KeyEventArgs e)
    {
        if(TryHandleCapture(e.KeyData)){e.Handled=true;e.SuppressKeyPress=true;return;}
        base.OnKeyDown(e);
    }
}
