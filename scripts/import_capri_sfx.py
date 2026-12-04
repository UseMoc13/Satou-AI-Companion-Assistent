"""Import owner's Sound.zip locally; never extract arbitrary archive paths."""
import argparse
import os
from pathlib import Path
import tempfile
import wave
import zipfile

SOUNDS=("capri_appear","capri_vanish","capri_blip_1","capri_blip_2","capri_blip_3","capri_blip_4",
        "ui_hover","capri_hack","capri_bolt","capri_storm")
ROOT=Path(__file__).resolve().parents[1]

def import_bank(source, root=ROOT):
    import soundfile as sf
    out=Path(root)/"workspace"/"audio"/"capri"/"sfx"
    for p in (out,*out.parents):
        if p.is_symlink() or getattr(p,"is_junction",lambda:False)():
            raise ValueError("unsafe output")
    out.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(source) as z:
        pending={}
        for cue in SOUNDS:
            names=[i for i in z.infolist() if i.filename in (cue+".ogg","Sound/"+cue+".ogg")]
            if len(names)!=1 or not 0<names[0].file_size<=200000:
                raise ValueError("missing/duplicate/oversized cue: "+cue)
            import io
            with sf.SoundFile(io.BytesIO(z.read(names[0]))) as f:
                if f.samplerate!=44100 or f.channels!=1 or not 0<len(f)<=220500:
                    raise ValueError("expected mono 44.1kHz <=5s: "+cue)
                pcm=f.read(dtype="int16")
                pending[cue]=pcm.astype("<i2",copy=False).tobytes()
        for cue,pcm in pending.items():
            dest=out/(cue+".wav")
            if dest.is_symlink():raise ValueError("unsafe destination")
            fd,tmp=tempfile.mkstemp(dir=out,suffix=".tmp");os.close(fd)
            try:
                with wave.open(tmp,"wb") as w:
                    w.setnchannels(1);w.setsampwidth(2);w.setframerate(44100);w.writeframes(pcm)
                os.replace(tmp,dest)
            finally:
                if os.path.exists(tmp):os.unlink(tmp)
    return len(pending)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("zip",type=Path)
    args=parser.parse_args()
    print("Imported",import_bank(args.zip),"local SFX WAV files")
