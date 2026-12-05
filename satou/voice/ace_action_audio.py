"""ACE-04A3 finite local outcome bank; never cache user text or app names."""
from __future__ import annotations

import json
import re
from pathlib import Path

PHRASES = {
    "attached": "Sudah, aku masuk ke jendelanya.",
    "already-attached": "Aku sudah di jendela itu, santai.",
    "choose": "Pilih jendelanya dulu, choom.",
    "missing": "Jendelanya belum kelihatan. Buka dulu, dong.",
    "permission": "Kontrol jendelanya masih dikunci. Cek izin di Settings.",
    "mismatch": "Itu bukan jendela yang sedang kurasuki.",
    "busy": "Lagi ada urusan. Kasih aku sebentar.",
    "no-target": "Belum ada jendela yang kupilih. Tentukan targetnya dulu.",
    "changed": "Jendelanya berubah atau sudah tidak tersedia.",
    "cancelled": "Oke, kubatalkan.",
    "unverified": "Belum bisa kupastikan aksinya berhasil.",
    "close-unverified": "Jendelanya belum tertutup. Cek dulu, mungkin masih ada dialog yang nunggu jawaban.",
    "maximize": "Nah, jendelanya sudah kubesarkan.",
    "minimize": "Sip, jendelanya sudah minggir.",
    "restore": "Sudah, ukurannya balik seperti semula.",
    "close": "Sudah, jendelanya tertutup.",
    "already": "Itu sudah dalam posisi yang kamu mau.",
    "foreground": "Jendela mana yang mau kuambil alih?",
    "transfer-blocked": "Aku masih pegang jendela ini. Suruh aku keluar dulu kalau mau pindah.",
    "geometry": "Beres. Posisi dan ukurannya sudah kuatur.",
    "action-received": "Oke, perintahnya kutangkap.",
    "avatar-info": "Detailnya ada di chat. Cek sana.",
    "bulk-complete": "Beres. Semua target sudah sesuai.",
    "bulk-partial": "Nggak semuanya beres. Cek detail yang gagal di chat.",
    "avatar-stop": "Oke, cukup. Gerakanku kuhentikan.",
    "avatar-dance-a": "Ayo, aku coba menari!",
    "avatar-dance-b": "Oke, lihat nih, aku mau joget.",
    "avatar-hop-a": "Hop! Aku coba lompat.",
    "avatar-hop-b": "Siap, satu lompatan!",
    "avatar-face-a": "Hehe, aku coba ekspresinya.",
    "avatar-face-b": "Oke, lihat wajahku.",
    "avatar-motion-a": "Oke, lihat. Aku coba gerakannya.",
    "avatar-motion-b": "Oke, aku bergerak dulu.",
    "avatar-body-a": "Oke, aku kembali ke bentuk tubuhku.",
    "avatar-body-b": "Oke, balik ke mode Body.",
    "avatar-floating-a": "Oke, aku berubah jadi wajah saja.",
    "avatar-floating-b": "Aku coba kembali jadi wajah melayang.",
    "avatar-sequence-a": "Satu-satu, ya. Aku mulai sekarang.",
    "avatar-sequence-b": "Oke, mulai dari langkah pertama.",
    "avatar-mode-already": "Aku sudah berada di mode itu.",
    "avatar-control-off": "Kontrol avatarku mati. Nyalakan dulu di Settings.",
    "avatar-mode-blocked": "Mode sekarang nggak cocok buat aksi itu. Ganti mode avatar dulu.",
    "avatar-locked": "Gerakanku lagi dikunci. Buka kuncinya dulu.",
    "avatar-failed": "Yah, gagal. Aksi itu belum bisa kujalankan.",
    "avatar-release-a": "Oke, aku keluar dari jendela ini.",
    "avatar-release-b": "Lepas possession. Aku keluar dulu.",
    "avatar-reset": "Oke, ekspresi asli kupulihkan.",
    "avatar-busy": "Tunggu transisiku selesai. Aku belum bisa lompat ke aksi lain.",
    "avatar-dance-c": "Aku coba joget sebentar, ya.",
    "avatar-hop-c": "Oke, aku coba melompat.",
    "avatar-face-c": "Aku coba ekspresi itu, ya.",
    "avatar-motion-c": "Aku coba lakukan gerakan itu, ya.",
    "avatar-dance-cheerful": "Asyik, waktunya joget!",
    "avatar-hop-cheerful": "Ayo, aku coba lompat!",
    "avatar-face-cheerful": "Hehe, perhatikan wajahku!",
    "avatar-motion-cheerful": "Seru juga! Aku coba gerakannya.",
    "avatar-dance-focused": "Oke, fokus. Aku mulai joget.",
    "avatar-hop-focused": "Siap. Satu lompatan, jangan kedip.",
    "avatar-face-focused": "Oke, aku coba ekspresi itu.",
    "avatar-motion-focused": "Oke, kulakukan. Perhatikan.",
    "avatar-dance-sleepy": "Hmm, aku coba joget sebentar, ya.",
    "avatar-hop-sleepy": "Hmm, aku coba lompat, ya.",
    "avatar-face-sleepy": "Hmm, lihat ekspresiku, ya.",
    "avatar-motion-sleepy": "Oke, aku coba bergerak sebentar.",
    "window-focus": "Sudah, jendelanya sekarang aktif.",
    "pc-focus-success": "Nah, Notepad-nya sudah aktif.",
    "pc-focus-missing": "Notepad belum terbuka. Buka dulu, lalu coba lagi.",
    "pc-focus-choose": "Ada lebih dari satu jendela Notepad. Tentukan targetnya dulu.",
    "pc-action-cancelled": "Oke, aksi PC dibatalkan. Tidak ada perubahan.",
    "pc-action-failed": "Aku belum bisa memastikan aksi PC berhasil.",
    "living-start-a": "Hei, aku balik. Ada apa?",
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
    "living-chatter-tease": "Heh, kamu dari tadi serius banget. Santai sedikit, dong.",
    "living-chatter-observe": "Aku cuma duduk di sini, tapi suasananya tetap sibuk.",
    "living-chatter-prank": "Kalau aku pura-pura tidur, jangan percaya. Aku cuma lagi malas.",
    "living-chatter-smirk": "Hmm. Aku punya komentar, tapi nanti kamu protes.",
    "living-chatter-snack": "Ngomong-ngomong, ngemil sekarang kedengarannya ide bagus.",
    "living-chatter-bored": "Hadeh, sepi banget. Bahkan kipas laptop lebih ekspresif.",
    "living-chatter-yawn": "Huaaah... aku cuma ikut menguap, bukan ngantuk.",
    "living-chatter-quiet": "Aku di sini, kok. Nggak harus selalu ada topik.",
    "living-start-morning": "Pagi, choom. Sudah siap menghadapi hari ini?",
    "living-start-afternoon": "Hei, siang. Gimana, masih waras menghadapi hari ini?",
    "living-start-evening": "Sore. Akhirnya ada jeda juga, ya?",
    "living-start-night": "Malam. Belum mau menyerah sama hari ini?",
}
_ID = re.compile(r"acevoice-[a-f0-9]{32}")


PC_RESULT_CUES = frozenset({
    "pc-focus-success", "pc-focus-missing", "pc-focus-choose",
    "pc-action-cancelled", "pc-action-failed",
})


def pc_result_voice_allowed(cue, *, session_state, lease_valid, action_idle):
    """Allow only a finite PC result cue after its one-shot action has settled."""
    if type(cue) is not str or cue not in PC_RESULT_CUES or action_idle is not True:
        return False
    if session_state == "read_only":
        return lease_valid is True
    if session_state == "paused":
        return cue == "pc-action-cancelled"
    return False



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
