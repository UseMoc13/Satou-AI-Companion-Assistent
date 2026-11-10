"""Record one labeled utterance for the offline S6f STT benchmark.

Audio and its manually supplied reference transcript remain local. There is
no AI model, cloud call, or automatic learning in this utility.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import wave


SAMPLE_RATE = 16000
CATEGORIES = ("id", "en", "mixed")


def validate_recording_request(
    *, manifest: Path, audio_name: str, reference: str,
    category: str, samples: bytes = b"\x00\x00", sample_rate: int = SAMPLE_RATE,
) -> list[dict]:
    """Validate inputs and existing manifest before starting the microphone.

    Read UTF-8 with or without BOM, common in Windows PowerShell output.
    This is intentionally read-only, even for a malformed manifest.
    """
    if category not in CATEGORIES:
        raise ValueError("category must be id, en, or mixed")
    if not isinstance(reference, str) or not reference.strip() or len(reference) > 500:
        raise ValueError("reference must contain 1-500 characters")
    if any(ord(c) < 32 and c not in "\t" for c in reference):
        raise ValueError("reference contains control characters")
    if (not isinstance(audio_name, str) or
            Path(audio_name).name != audio_name or
            audio_name in (".", "..") or
            not audio_name.lower().endswith(".wav")):
        raise ValueError("audio must be a simple .wav filename, without path separators")
    if not isinstance(samples, bytes) or not samples or len(samples) % 2:
        raise ValueError("audio must contain nonempty 16-bit PCM bytes")
    if sample_rate != SAMPLE_RATE:
        raise ValueError("audio must be recorded at 16000 Hz")
    target = manifest.parent / audio_name
    if target.exists():
        raise FileExistsError(f"Audio sudah ada; tidak ditimpa: {audio_name}")
    if manifest.exists():
        entries = json.loads(manifest.read_text(encoding="utf-8-sig"))
        if not isinstance(entries, list) or len(entries) >= 100:
            raise ValueError("Manifest must be a list with fewer than 100 entries")
        # Existing example manifests may refer to recordings not yet made.
        # Validate their structure, while leaving their incomplete samples
        # in place until user records all referenced audio.
        for row in entries:
            if (not isinstance(row, dict) or row.get("category") not in CATEGORIES or
                    not isinstance(row.get("audio"), str) or
                    not isinstance(row.get("reference"), str)):
                raise ValueError("Existing manifest has invalid entries")
        if any(row["audio"] == audio_name for row in entries):
            raise ValueError("Audio name is already referenced in manifest")
    else:
        entries = []
    return entries


def save_sample(
    *,
    manifest: Path,
    audio_name: str,
    reference: str,
    category: str,
    samples: bytes,
    sample_rate: int = SAMPLE_RATE,
) -> None:
    """Write a unique WAV and update the local manifest without overwriting.

    Reject bad arguments before creating any file. If a manifest already
    exists, require it to be valid; never silently overwrite corrupt data.
    """
    entries = validate_recording_request(
        manifest=manifest, audio_name=audio_name, reference=reference,
        category=category, samples=samples, sample_rate=sample_rate,
    )
    target = manifest.parent / audio_name
    manifest.parent.mkdir(parents=True, exist_ok=True)
    entry = {"audio": audio_name, "reference": reference.strip(), "category": category}
    # Use exclusive-create to preserve audio, even if another recording
    # created the filename after the initial check.
    with target.open("xb") as raw:
        with wave.open(raw, "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(SAMPLE_RATE)
            out.writeframes(samples)
    try:
        tmp = manifest.with_name(manifest.name + ".tmp")
        with tmp.open("x", encoding="utf-8") as out:
            json.dump([*entries, entry], out, indent=2, ensure_ascii=False)
            out.write("\n")
        os.replace(tmp, manifest)
    except Exception:
        # No orphaned audio if the manifest write fails.
        target.unlink(missing_ok=True)
        raise


def record_pcm(duration: float) -> bytes:
    """Record from the Windows-selected default microphone with sounddevice."""
    import sounddevice as sd

    frames = int(duration * SAMPLE_RATE)
    print(f"[Satou STT] Rekaman {duration:g} detik. Mulai bicara...", flush=True)
    recorded = sd.rec(frames, samplerate=SAMPLE_RATE, channels=1, dtype="int16")
    sd.wait()
    return recorded.tobytes()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--audio", required=True, help="New WAV basename, e.g. en_02.wav")
    parser.add_argument("--category", required=True, choices=CATEGORIES)
    parser.add_argument("--reference", required=True, help="Exact words you intend to speak")
    parser.add_argument("--duration", type=float, default=5.0)
    args = parser.parse_args(argv)
    if not 1 <= args.duration <= 20:
        parser.error("duration must be between 1 and 20 seconds")
    if args.manifest.exists() and args.manifest.is_dir():
        parser.error("manifest must be a JSON file")
    if (args.manifest.parent / args.audio).exists():
        parser.error("audio already exists; choose a new name")
    try:
        validate_recording_request(
            manifest=args.manifest, audio_name=args.audio,
            reference=args.reference, category=args.category,
        )
    except (ValueError, FileExistsError, OSError, UnicodeError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    print("[Satou STT] Rekaman lokal. Jangan mengucapkan informasi pribadi.")
    samples = record_pcm(args.duration)
    try:
        save_sample(
            manifest=args.manifest, audio_name=args.audio, reference=args.reference,
            category=args.category, samples=samples,
        )
    except (ValueError, FileExistsError, OSError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    print(f"[Satou STT] Berhasil: kategori {args.category}; dataset lokal diperbarui.")
    print("[Satou STT] Periksa apakah reference sama dengan ucapan aktual sebelum benchmark.")


if __name__ == "__main__":
    main()
