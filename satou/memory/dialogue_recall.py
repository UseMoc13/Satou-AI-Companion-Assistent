"""Grounded recall of recent character dialogue, independent of structured facts.

A narrow explicit topic-recall question can quote a matching previous USER
message directly. Assistant-generated text is never evidence. No inference,
new persistent facts or cross-character access.
"""
import re
from satou.memory.extraction import _SENSITIVE

_ADDRESSEE = r"(?:(?:apakah |apa )?(?:kamu|kau|anda) )"
_QUESTION_TAG = r"(?:nggak|enggak|gak)"
# Casual phrasing needs an addressee, "masih", or an interrogative tag.
_RECALL = re.compile(
    rf"^(?:{_ADDRESSEE}?(?:masih )?ing[ae]t {_QUESTION_TAG} "
    rf"|{_ADDRESSEE}(?:masih )?ingat "
    rf"|(?P<short>(?:{_ADDRESSEE}(?:masih )?|masih )ing[ae]t )"
    r"|(?:do you|can you) (?:still )?remember )"
    r"(?:(?:tentang|soal|about) )?", re.I,
)
_REMINDER = re.compile(r"^(?:untuk|agar|supaya|jangan|harus|to)\b", re.I)
_STOP = frozenset("""
apa apakah kamu kau anda aku saya kita kami pernah masih ingat tentang
yang mana itu ini tadi dahulu dulu sebelumnya terakhir gunakan memakai
pakai dipakai digunakan bilang katakan pernahkah sedang sudah waktu saat
pada dengan dari untuk dan atau dalam percakapan obrolan sesi setelah
sebelum kembali apakah coba kalau ya tidak belum dong
do you can still remember about the a an i we me my our your was were
did said say told tell used use before earlier last previous in on at
conversation chat session again what which that this and or
""".split())
_QUESTION = re.compile(r"^(?:apa(?:kah)?|siapa|kapan|kenapa|mengapa|bagaimana|berapa|"
                       r"dimana|di mana|tolong|coba|jelaskan|buatkan|what|who|when|why|"
                       r"how|where|please|do you|can you)\b", re.I)
_WORD = re.compile(r"\w+", re.UNICODE)


def topic_words(text):
    return {w for w in _WORD.findall(text.casefold()) if len(w) >= 3 and w not in _STOP}


def dialogue_recall_reply(question, history):
    """Quote actual user text only for clear topic recall with strong overlap.

    Require at least two meaningful topic words to avoid intercepting normal
    questions. If no reliable match exists, defer to normal model/fact recall
    rather than pretending that nothing has ever been saved.
    """
    query = " ".join(question.strip().split())
    match = _RECALL.match(query)
    if not match or len(query) > 250 or _SENSITIVE.search(query):
        return None
    if match["short"] and not (query.endswith("?") or query.casefold().startswith(("apa ", "apakah "))):
        return None
    # One question, not a mixed request to manipulate files or run tools.
    if any(ch in query.rstrip("?!.") for ch in "?!;:"):
        return None
    subject = query[match.end():]
    if _REMINDER.match(subject):
        return None
    topics = topic_words(subject)
    if len(topics) < 2:
        return None
    candidates = []
    for index, item in enumerate(history[-24:]):
        if item.get("role") != "user":
            continue
        text = item.get("content", "").strip()
        if (not text or len(text) > 400 or "?" in text or _QUESTION.match(text)
                or _RECALL.match(" ".join(text.split())) or _SENSITIVE.search(text)
                or text.startswith(("/", "!"))):
            continue
        overlap = topics & topic_words(text)
        if len(overlap) >= 2 and len(overlap) * 2 >= len(topics):
            candidates.append((len(overlap), index, text))
    if not candidates:
        return None
    _, _, evidence = max(candidates)
    if query.casefold().startswith(("do you", "can you")):
        return f'Yes. Earlier, you said: "{evidence}"'
    return f'Iya. Sebelumnya kamu mengatakan: "{evidence}"'


def dialogue_guidance(history):
    """Fixed trusted metadata, not arbitrary history injected as instructions."""
    count = sum(1 for item in history if item.get("role") == "user")
    if count:
        return (
            f"Aplikasi menyediakan {count} pesan pengguna sebelumnya dalam riwayat aktif. "
            "Pesan tersebut dapat berasal dari sesi sebelumnya atau sesi berjalan. "
            "Gunakan isi pesan pengguna untuk menjawab pertanyaan tentang percakapan sebelumnya. "
            "Jawaban asisten lama bukan bukti fakta. Jangan menyangkal akses konteks yang tersedia, "
            "jangan mengaku menyimpan sesuatu hanya karena diminta, dan jika detail tidak terlihat, "
            "katakan belum menemukan detail itu di konteks yang tersedia."
        )
    return (
        "Tidak ada pesan percakapan sebelumnya dalam konteks dialog aktif. "
        "Fakta memori lokal dapat tetap tersedia secara terpisah. Jangan mengarang riwayat "
        "atau menyimpulkan aplikasi tidak memiliki memori; katakan detail belum tersedia jika diperlukan."
    )
