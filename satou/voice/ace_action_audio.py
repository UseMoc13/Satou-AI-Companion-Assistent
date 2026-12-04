"""ACE-04A3 finite local outcome bank; never cache user text or app names."""
from __future__ import annotations

import json
import re
from pathlib import Path

PHRASES = {
    "attached": "Aku sudah masuk ke jendelanya.",
    "already-attached": "Aku sudah berada di jendela itu.",
    "choose": "Pilih jendela yang kamu inginkan, ya.",
    "missing": "Aku belum menemukan jendelanya. Tampilkan dulu, ya.",
    "permission": "Izin kontrol jendelanya belum aktif.",
    "mismatch": "Itu bukan jendela yang sedang kurasuki.",
    "busy": "Aku masih sibuk. Coba lagi sebentar.",
    "no-target": "Aku belum merasuki jendela. Pilih target dulu, ya.",
    "changed": "Jendelanya berubah atau sudah tidak tersedia.",
    "cancelled": "Oke, kubatalkan.",
    "unverified": "Aku belum bisa memastikan hasil aksinya.",
    "close-unverified": "Jendelanya belum tertutup. Periksa dialog penyimpanan, ya.",
    "maximize": "Sudah, jendelanya sekarang maksimal.",
    "minimize": "Sudah, jendelanya diminimalkan.",
    "restore": "Sudah, ukuran jendelanya kembali normal.",
    "close": "Sudah, jendelanya tertutup.",
    "already": "Jendelanya sudah dalam keadaan yang kamu minta.",
    "foreground": "Pilih jendela yang ingin kurasuki.",
    "transfer-blocked": "Aku masih merasuki jendela ini. Minta aku keluar dulu.",
    "geometry": "Sudah, jendelanya kuatur sesuai permintaan.",
    "action-received": "Oke, perintah avatarmu kuterima.",
    "avatar-info": "Informasinya ada di chat, ya.",
    "bulk-complete": "Beres, semua target sudah sesuai perintahmu.",
    "bulk-partial": "Ada jendela yang belum berhasil kuatur. Cek hasilnya di chat, ya.",
    "avatar-stop": "Oke, aksi avatarnya kuhentikan.",
    "avatar-dance-a": "Ayo, aku coba menari!",
    "avatar-dance-b": "Oke, lihat nih, aku mau joget.",
    "avatar-hop-a": "Hop! Aku coba lompat.",
    "avatar-hop-b": "Siap, satu lompatan!",
    "avatar-face-a": "Hehe, aku coba ekspresinya.",
    "avatar-face-b": "Oke, lihat wajahku.",
    "avatar-motion-a": "Baik, aku coba gerakannya.",
    "avatar-motion-b": "Oke, aku bergerak dulu.",
    "avatar-body-a": "Oke, aku kembali ke bentuk tubuhku.",
    "avatar-body-b": "Baik, aku coba berubah ke mode Body.",
    "avatar-floating-a": "Oke, aku berubah jadi wajah saja.",
    "avatar-floating-b": "Aku coba kembali jadi wajah melayang.",
    "avatar-sequence-a": "Oke, aku lakukan urutannya satu per satu.",
    "avatar-sequence-b": "Baik, aku mulai dari langkah pertama.",
    "avatar-mode-already": "Aku sudah berada di mode itu.",
    "avatar-control-off": "Kontrol avatarku sedang dimatikan. Aktifkan dulu di Settings.",
    "avatar-mode-blocked": "Aksi itu tidak tersedia di modeku sekarang. Ubah mode avatar dulu, ya.",
    "avatar-locked": "Gerakanku sedang dikunci. Lepaskan kuncinya dulu.",
    "avatar-failed": "Aku belum berhasil menjalankan aksi itu.",
    "avatar-release-a": "Baik, aku coba keluar dari jendela ini.",
    "avatar-release-b": "Oke, aku coba lepaskan possession.",
    "avatar-reset": "Oke, ekspresi asli kupulihkan.",
    "avatar-busy": "Aku belum bisa melakukan itu sekarang. Coba lagi setelah aktivitas atau transisiku selesai.",
    "avatar-dance-c": "Aku coba joget sebentar, ya.",
    "avatar-hop-c": "Oke, aku coba melompat.",
    "avatar-face-c": "Aku coba ekspresi itu, ya.",
    "avatar-motion-c": "Aku coba lakukan gerakan itu, ya.",
    "avatar-dance-cheerful": "Asyik, waktunya joget!",
    "avatar-hop-cheerful": "Ayo, aku coba lompat!",
    "avatar-face-cheerful": "Hehe, perhatikan wajahku!",
    "avatar-motion-cheerful": "Seru juga! Aku coba gerakannya.",
    "avatar-dance-focused": "Baik, aku mulai menari sebentar.",
    "avatar-hop-focused": "Baik, aku coba melompat.",
    "avatar-face-focused": "Oke, aku coba ekspresi itu.",
    "avatar-motion-focused": "Baik, aku ikuti gerakan yang kamu minta.",
    "avatar-dance-sleepy": "Hmm, aku coba joget sebentar, ya.",
    "avatar-hop-sleepy": "Hmm, aku coba lompat, ya.",
    "avatar-face-sleepy": "Hmm, lihat ekspresiku, ya.",
    "avatar-motion-sleepy": "Oke, aku coba bergerak sebentar.",
    "window-focus": "Sudah, jendelanya sekarang aktif.",
    "living-start-a": "Hei, aku sudah siap menemanimu.",
    "living-start-b": "Hei, aku balik. Kalau ada yang seru, aku siap nyimak.",
    "living-start-c": "Aku nongol lagi. Santai, aku nggak bawa daftar tugas.",
    "living-talk-a": "Hei, mau ngobrol sebentar?",
    "living-talk-b": "Aku lagi senggang. Ada cerita yang pengin kamu lempar ke sini?",
    "living-talk-c": "Ada hal menarik yang ingin kamu ceritakan?",
    "living-talk-d": "Kalau sedang santai, kita bisa ngobrol sedikit.",
    "living-talk-e": "Hmm, kamu lagi ingin ngobrol tentang apa?",
    "living-talk-playful": "Hei, aku lagi pengin dengar cerita seru. Ada yang mau kamu bagi?",
    "living-talk-sleepy": "Hmm, kalau mau, kita ngobrol santai saja.",
    "living-talk-small-win": "Ada kemenangan kecil hari ini? Kalau mau, aku pengin dengar.",
    "living-talk-soundtrack": "Kalau hari ini punya lagu tema, kamu pilih apa? Mau bahas?",
    "living-talk-odd-idea": "Aku punya pertanyaan iseng. Mau bayangin satu fitur aneh buat desktop?",
    "living-talk-plot-twist": "Hari ini ada kejadian yang bikin kamu bilang, lah kok bisa? Mau cerita?",
    "living-talk-breather": "Kalau lagi pengin ngobrol pelan-pelan, kita bisa bahas momen paling adem hari ini.",
    "living-talk-curiosity": "Ada hal yang bikin kamu penasaran belakangan ini? Boleh kita obrolin.",
    "living-start-morning": "Selamat pagi! Aku sudah siap menemanimu.",
    "living-start-afternoon": "Selamat siang! Aku siap kalau kamu membutuhkanku.",
    "living-start-evening": "Selamat sore! Semoga harimu berjalan baik.",
    "living-start-night": "Selamat malam. Aku di sini kalau kamu ingin ditemani.",
}
_ID = re.compile(r"acevoice-[a-f0-9]{32}")


def valid_id(value):
    return type(value) is str and _ID.fullmatch(value) is not None


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate")
        result[key] = value
    return result


def validate_packet(line):
    if type(line) is not str or len(line) > 512:
        return None
    try:
        data = json.loads(line, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        return None
    if (type(data) is not dict or set(data) != {"version", "type", "request_id", "payload"}
            or type(data["version"]) is not int or data["version"] != 1
            or data["type"] != "avatar.action.voice" or not valid_id(data["request_id"])
            or type(data["payload"]) is not dict or set(data["payload"]) != {"cue"}):
        return None
    cue = data["payload"]["cue"]
    return (data["request_id"], cue) if type(cue) is str and cue in PHRASES else None


def phrase_for(cue, *, bank=None):
    from satou.voice.dialogue_bank import phrase
    return phrase("ace." + cue, PHRASES[cue], bank=bank)


def cache_path(cue, settings, *, root=None, spoken=None):
    if type(cue) is not str or cue not in PHRASES:
        return None
    from satou.voice.confirmation_cache import cache_path_for
    from satou.voice.runtime_style import preset_for, voice_settings
    from satou.voice.supertonic_step_experiment_c53 import select_supertonic_steps
    if root is None:
        from satou.settings import ROOT
        root = ROOT / "workspace" / "audio_cache" / "action" / "capri" / "ace-v1"
    try:
        steps = select_supertonic_steps(settings)
    except ValueError:
        return None
    key_settings = voice_settings(settings, None, supertonic_steps=steps)
    return cache_path_for(phrase_for(cue) if spoken is None else spoken,
                          key_settings, preset_for(settings, "supertonic"), root=Path(root))


def speak_action_feedback(cue, settings, cancel, on_speaking=None):
    if cancel.is_set() or type(cue) is not str or cue not in PHRASES:
        return False
    from satou.voice.audio_cache_store import valid_wav
    from satou.voice.tts import speak
    import time
    spoken = phrase_for(cue)
    path = cache_path(cue, settings, spoken=spoken)
    started = time.perf_counter()
    print("[ACE-AUDIO] cache=" + ("HIT" if path is not None and valid_wav(path) else "MISS") + " cue=" + cue)
    def ready():
        print(f"[ACE-AUDIO] first_playback_ms={(time.perf_counter()-started)*1000:.0f}")
        if on_speaking is not None:
            on_speaking()
    event = ("startup-speech" if cue.startswith("living-start-") else
             "random-speech" if cue.startswith("living-") else "before-speech")
    speak(spoken, settings, cancel, on_speaking=ready, cache_path=path, sfx_event=event)
    print("[ACE-AUDIO] done cue=" + cue + " cancelled=" + str(cancel.is_set()))
    return not cancel.is_set()
