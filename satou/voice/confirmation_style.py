"""Short, bounded local voice-review wording, never an LLM request.

No personalized facts, cloud access, tools or transcripts are persisted. The
owner's existing Personality settings influence tone; no arbitrary prompt text
is executed or sent back over the GUI permission channel.
"""
from __future__ import annotations

from satou.core.personality_profiles import (
    DEFAULTS, load_personality, personality_path,
)


def review_message(character: str, reason: str, transcript: str, sequence: int) -> str:
    """A natural *display-only* line. Full captured words remain available.

    The GUI embeds this text inline (not in a separate preview box). Styles
    are deterministic and diverse without asking the LLM to classify audio.
    """
    if character not in ("capri", "satou"):
        character = "satou"
    try:
        profile = load_personality(personality_path(), character)
    except (ValueError, TypeError, OSError, RecursionError):
        profile = DEFAULTS[character]
    playful = character == "capri" and (
        not profile.enabled or (profile.formality == 0 and
                                (profile.humor > 0 or profile.mischief > 0)))
    formal = character == "satou" or (profile.enabled and profile.formality >= 2)
    if reason == "empty" or not transcript.strip():
        options = (
            ("Aku nggak nangkep suaramu tadi. Mau bicara lagi atau ketik saja?",
             "Hmm, suaramu belum kebaca. Coba bicara lagi, ya?",
             "Aku sepertinya kelewatan ucapanmu. Ulangi sedikit, choom.",
             "Hah, suaramu tadi nggak masuk. Mau coba sekali lagi?",
             "Kayaknya mic kita lagi nggak sinkron. Ulangi, ya?",
             "Sebentar, aku belum dengar apa-apa. Bilang lagi dong.",
             "Aku ketinggalan yang tadi. Bisa ulang dari awal?",
             "Suaranya hilang, choom. Mau bicara lagi atau ketik saja?")
            if playful else
            ("Saya belum menangkap ucapanmu. Silakan ulangi atau ketik.",
             "Suaranya belum terdeteksi dengan jelas. Bisa diulangi?")
            if formal else
            ("Aku belum menangkap ucapanmu. Mau coba lagi atau ketik saja?",
             "Sepertinya tadi tidak terdengar. Bisa diulangi?")
        )
    elif reason == "correction":
        options = (
            ("Aku punya tebakan buat kalimatmu. Ini yang kamu maksud?",
             "Kayaknya aku nangkep maksudnya, tapi cek dulu ya.",
             "Biar nggak salah paham, yang ini benar?",
             "Aku coba merapikan yang tadi. Cocok nggak?",
             "Wah, kuping digitalku sempat belok. Ini lebih pas?",
             "Nih, aku punya versi yang lebih masuk akal. Bener?",
             "Aku coba tebak yang kamu bilang. Cek dulu, ya.",
             "Mau pastiin dulu, hasil koreksi ini sesuai nggak?")
            if playful else
            ("Saya mencoba memperbaiki hasil dengar. Apakah sudah benar?",
             "Mohon periksa hasil koreksi ucapan berikut.")
            if formal else
            ("Aku coba koreksi hasil dengarnya. Sudah sesuai?",
             "Coba periksa lagi kalimat yang kutangkap, ya.")
        )
    else:
        options = (
            ("Aku sepertinya salah dengar... yang ini benar?",
             "Hmm, kayaknya ada yang miss. Maksudmu seperti ini?",
             "Aku kurang yakin nih, choom. Cek kalimatnya, ya.",
             "Kuping digitalku kelewat bagian tadi. Ulangi sebentar atau koreksi yang ini, ya.",
             "Wah, kuping digitalku kayaknya lagi ngaco. Ini benar?",
             "Aku nangkep begini. Ada yang perlu dibenerin?",
             "Coba cek, choom. Yang kudengar udah tepat belum?",
             "Kayaknya ada satu-dua kata yang meleset. Betul begitu?",
             "Aku masih ragu sama hasil dengarnya. Bantu cek ya.",
             "Hmm, yang kudengar agak aneh. Ini maksudmu?",
             "Bisa konfirmasi sebentar? Aku takut salah tangkap.",
             "Jangan-jangan aku salah denger lagi. Yang ini bener?",
             "Aku dengar sesuatu, tapi belum yakin. Cek dulu deh.")
            if playful else
            ("Saya kurang yakin dengan hasil tangkapan suara ini. Benar?",
             "Mohon periksa hasil dengar sebelum dilanjutkan.")
            if formal else
            ("Aku kurang yakin menangkap ucapanmu. Ini benar?",
             "Sepertinya aku salah dengar. Mau koreksi atau coba lagi?")
        )
    selected = options[sequence % len(options)]
    if character == "capri":
        from satou.voice.dialogue_bank import original_phrase
        return original_phrase("review", selected)
    return selected


def review_display_text(message: str, transcript: str) -> str:
    """Present all words inline, not in a separate transcript preview field.

    Only show this for a <=500 character transcript; the transport refuses
    larger ones to avoid a hidden/unseen tail being approved by 'Benar'.
    """
    if not transcript:
        return message
    # C6.8.2: Capri's existing bubble displays the latest paragraph only.
    # Keep the question and full recognized words in one paragraph.
    return message + "  “" + transcript + "”"


def review_spoken_text(message: str, transcript: str) -> str:
    """Bounded local speech matching Capri's *natural* confirmation bubble.

    Never voice keyboard shortcuts, nor a partial/truncated Whisper guess.
    Longer/garbled transcript stays in the bubble for human review; spoken
    text only invites the user to check it. No model/tool calls.
    """
    spoken = " ".join(message.split()).strip()
    if not spoken:
        return ""
    if transcript and len(transcript) <= 90 and all(
            char.isprintable() for char in transcript):
        return spoken + " Aku dengar: " + " ".join(transcript.split()) + "."
    if transcript:
        return spoken + " Cek teks yang muncul di bubble, ya."
    return spoken
