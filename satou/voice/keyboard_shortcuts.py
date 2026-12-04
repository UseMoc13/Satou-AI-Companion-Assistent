"""Shared startup keyboard mapping. No injection or suppression of OS input."""
import json
import sys
from pathlib import Path

def capture_window_active():
    """Check only the foreground window's local capture marker, not its text."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes
        user32=ctypes.windll.user32
        foreground=user32.GetForegroundWindow
        foreground.restype=wintypes.HWND
        getprop=user32.GetPropW
        getprop.argtypes=(wintypes.HWND,wintypes.LPCWSTR)
        getprop.restype=wintypes.HANDLE
        hwnd=foreground()
        return bool(hwnd and getprop(hwnd,"Satou.KeyboardCapture.v1"))
    except (OSError,AttributeError,TypeError):
        return False

DEFAULTS={"mic":"F9","confirm":"F8","edit":"F7","cancel-extra":"","gesture-stop-extra":"","chat":"Ctrl+Alt+C","capri-chat":"Ctrl+Alt+P","all-chat":"","quick-input":"","tools":"","settings":"","recall":"","hide":"","body-face":"","gesture-start":"","pc-stop":"","dock-toggle":"Ctrl+Alt+D"}
VOICE={"mic":"f9","confirm":"f8","edit":"f7","cancel-extra":"esc"}
MOD={"Alt":1,"Ctrl":2,"Shift":4}
NUMPAD={f"Num{i}":0x60+i for i in range(10)}
NUMPAD.update({"NumMultiply":0x6A,"NumAdd":0x6B,"NumSubtract":0x6D,
               "NumDecimal":0x6E,"NumDivide":0x6F})
MOD_VK={0x12:1,0xA4:1,0xA5:1,0x11:2,0xA2:2,0xA3:2,0x10:4,0xA0:4,0xA1:4,0x5B:8,0x5C:8}
KEY_NAMES={"alt":0x12,"alt_l":0xA4,"alt_r":0xA5,"alt_gr":0xA5,
           "ctrl":0x11,"ctrl_l":0xA2,"ctrl_r":0xA3,"shift":0x10,"shift_l":0xA0,
           "shift_r":0xA1,"cmd":0x5B,"cmd_l":0x5B,"cmd_r":0x5C,"esc":0x1B}
KEY_NAMES.update({f"f{i}":0x70+i-1 for i in range(1,25)})

def parse_chord(text):
    if type(text) is not str or len(text)>40:raise ValueError("invalid chord")
    if not text:return None
    parts=text.split("+")
    if len(parts)>4:raise ValueError("invalid chord")
    mods=0
    for p in parts[:-1]:
        bit=MOD.get(p,0)
        if not bit or mods&bit:raise ValueError("invalid modifier")
        mods|=bit
    key=parts[-1]
    if key.startswith("F") and key[1:].isascii() and key[1:].isdigit() and 1<=int(key[1:])<=24 and int(key[1:])!=12 and key=="F"+str(int(key[1:])):
        vk=0x70+int(key[1:])-1
    elif key in NUMPAD:
        vk=NUMPAD[key]
    elif len(key)==1 and key in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789" and mods&3:
        vk=ord(key)
    else:raise ValueError("invalid key")
    if (mods,vk)==(2,ord("C")):raise ValueError("reserved terminal exit")
    return mods,vk

def _unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate key")
        out[k]=v
    return out

def validate(mapping):
    if type(mapping) is not dict or set(mapping)!=set(DEFAULTS):raise ValueError("invalid schema")
    parsed={k:parse_chord(v) for k,v in mapping.items()}
    nonempty=[v for v in parsed.values() if v is not None]
    if len(nonempty)!=len(set(nonempty)):raise ValueError("duplicate shortcut")
    return parsed

def load(root):
    path=Path(root)/"workspace/avatar/keyboard-shortcuts.json"
    try:
        for p in (path,*path.parents):
            if p.is_symlink() or getattr(p,"is_junction",lambda:False)():raise ValueError("unsafe")
        if not path.exists():return dict(DEFAULTS),"default"
        with path.open("rb") as stream:raw=stream.read(8193)
        if not 0<len(raw)<=8192:raise ValueError("size")
        data=json.loads(raw.decode("utf-8-sig"),object_pairs_hook=_unique)
        if type(data) is dict and set(data)==set(DEFAULTS)-{"dock-toggle"}:
            data["dock-toggle"]=DEFAULTS["dock-toggle"]
            try:validate(data)
            except ValueError:data["dock-toggle"]=""
        validate(data)
        return data,"custom"
    except (OSError,ValueError,TypeError,UnicodeError,RecursionError):
        return dict(DEFAULTS),"invalid-default"

class VoiceShortcuts:
    def __init__(self,mapping):
        parsed=validate(mapping)
        self.actions={parsed[k]:v for k,v in VOICE.items() if parsed[k] is not None}
        self.watched=set(MOD_VK)|{0x1B,0x7B}|{key for _,key in self.actions}
        self.down=set()
    def press(self,vk,*,enabled=True,capturing=False):
        if vk not in self.watched or vk in self.down:return None
        self.down.add(vk)
        if not enabled:return None
        if vk==0x1B:return "esc"
        if vk==0x7B:return "f12"
        if capturing:return None
        if vk in MOD_VK:return None
        mods=0
        for key in self.down:mods|=MOD_VK.get(key,0)
        return self.actions.get((mods,vk))
    def release(self,vk):
        self.down.discard(vk)

def virtual_key(key):
    name=getattr(key,"name",None)
    if name in KEY_NAMES:return KEY_NAMES[name]
    vk=getattr(key,"vk",None)
    if vk is None:vk=getattr(getattr(key,"value",None),"vk",None)
    # NumPad digits often carry char="1" too; preserve the native VK.
    if type(vk) is int and vk in NUMPAD.values():return vk
    char=getattr(key,"char",None)
    if type(char) is str and len(char)==1 and char.upper() in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
        return ord(char.upper())
    return vk if type(vk) is int else None
