"""Local, short-lived context for completed Living Companion invitations.

No model prompts, tool permissions, durable memory, or synthetic user turns.
Preview and incomplete/cancelled playback cannot arm an invitation.
"""
from dataclasses import dataclass
import json
import math

from satou.voice.ace_action_audio import PHRASES, valid_id, _unique
from satou.voice.dialogue_bank import phrase

TTL_SECONDS = 90
ACCEPT = frozenset(("ya", "iya", "boleh", "oke", "ok", "ayo", "mau",
                    "boleh tentang apa", "tentang apa", "ngobrol apa",
                    "bahas apa", "ayo ngobrol", "iya boleh", "boleh dong", "yuk", "gas", "ayo dong", "gas ngobrol", "cerita dong",
                    "yuk ngobrol", "boleh ngobrol", "aku mau ngobrol"))
DECLINE = frozenset(("tidak", "nggak", "enggak", "nanti", "nanti saja",
                     "lain kali", "lagi sibuk", "aku sibuk", "tidak dulu",
                     "nggak dulu", "enggak dulu", "lagi nggak bisa", "nanti aja"))
TOPICS = (
    "Gimana kalau kita mulai dari hal menarik yang kamu alami hari ini?",
    "Boleh. Kita bisa ngobrol tentang game, film, atau hal yang sedang kamu pelajari. Kamu pilih yang mana?",
    "Yuk. Ada sesuatu yang akhir-akhir ini bikin kamu penasaran?",
)


TOPIC_REPLIES = {
    "living-talk-small-win": ("small-win", "Kemenangan kecil tetap dihitung. Hal apa yang akhirnya berhasil kamu beresin hari ini?"),
    "living-talk-soundtrack": ("soundtrack", "Kalau harus pilih satu lagu buat menggambarkan harimu, judulnya apa?"),
    "living-talk-odd-idea": ("odd-idea", "Kalau desktop bisa punya satu fitur absurd, kamu mau apa? Aku pilih tombol mute buat notifikasi yang nyebelin."),
    "living-talk-plot-twist": ("plot-twist", "Ceritain satu kejadian tak terduga hari ini. Aku penasaran bagian mana yang bikin kamu kaget."),
    "living-talk-breather": ("breather", "Ada momen hari ini yang bikin kamu bisa tarik napas lega? Sesederhana apa pun boleh."),
    "living-talk-curiosity": ("curiosity", "Kalau bisa dapat jawaban buat satu hal yang bikin kamu penasaran, kamu pilih pertanyaan apa?"),
}


def validate_packet(line):
    if type(line) is not str or len(line) > 512:
        return None
    try:
        obj = json.loads(line, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        return None
    if (type(obj) is not dict or set(obj) != {"version","type","request_id","payload"}
            or type(obj["version"]) is not int or obj["version"] != 1
            or obj["type"] != "living.voice.control" or not valid_id(obj["request_id"])):
        return None
    p = obj["payload"]
    if type(p) is not dict:
        return None
    if p == {"action":"cancel"}:
        return obj["request_id"], "cancel", "", False
    if (set(p) != {"action","cue","preview"} or p["action"] != "play"
            or type(p["preview"]) is not bool or type(p["cue"]) is not str
            or not p["cue"].startswith("living-") or p["cue"] not in PHRASES):
        return None
    return obj["request_id"], "play", p["cue"], p["preview"]


def valid_time(now):
    return type(now) in (int,float) and math.isfinite(now) and now >= 0


@dataclass(frozen=True)
class Invitation:
    ident: str
    cue: str
    deadline: float


def completed_invitation(ident, cue, preview, outcome, now):
    if (not valid_id(ident) or type(cue) is not str or cue not in PHRASES
            or not cue.startswith("living-talk-") or preview is not False
            or outcome != "completed" or not valid_time(now)):
        return None
    return Invitation(ident, cue, now+TTL_SECONDS)


def resolve(invitation, text, now):
    if (type(invitation) is not Invitation or not valid_time(now)
            or not invitation.deadline-TTL_SECONDS <= now < invitation.deadline
            or type(text) is not str or len(text) > 100 or any(c in text for c in "\r\n\t")):
        return None
    norm = " ".join(text.casefold().strip(" .,!?:").replace(",", " ").split())
    if norm in DECLINE:
        if invitation.cue in TOPIC_REPLIES:
            return phrase("living.reply.decline-brief",
                          "Sip, aku tenang dulu. Panggil kalau sudah senggang.")
        return phrase("living.reply.decline",
                      "Oke, aku temani dengan tenang dulu. Panggil aku kalau mau ngobrol.")
    if norm in ACCEPT:
        topic = TOPIC_REPLIES.get(invitation.cue)
        if topic is not None:
            key, reply = topic
            return phrase(f"living.reply.{key}", reply)
        index = sum(ord(c) for c in invitation.ident[-8:]) % len(TOPICS)
        return phrase(f"living.reply.topic-{index + 1}", TOPICS[index])
    return None


def consume(engine, text, now):
    invitation = getattr(engine, "_living_invitation", None)
    engine._living_invitation = None
    if getattr(engine.settings, "character_id", "") != "capri":
        return None
    reply = resolve(invitation, text, now)
    if reply is not None:
        # Old provider dialogue cannot claim this local interaction as a
        # continuation; do not add either synthetic cue or reply to history.
        from satou.core.groq_chat_gateway_h39 import clear_history_after_external_answer
        clear_history_after_external_answer(engine.assistant)
        engine._capri_recent_model_answer = None
        engine._capri_guided_speech_pending = None
        engine._desktop_groq_turn = None
        engine._publish_guided_options()
    return reply


def passive_reminder_event(action, payload, feed):
    """Only validated, feed-bound notification housekeeping is non-interrupting."""
    if (action != "workspace_change" or type(payload) is not tuple
            or len(payload) != 3 or feed is None or payload[2] is not feed):
        return False
    ident, data, _ = payload
    if type(data) is not dict or data.get("action") not in ("notification.poll", "notification.shown"):
        return False
    from satou.productivity.workspace import validate_workspace_request
    try:
        raw = json.dumps(dict(version=1, type="workspace.change", request_id=ident, payload=data))
        return validate_workspace_request(raw) == (ident, data)
    except (TypeError, ValueError, RecursionError):
        return False


def cancel_owned(engine, ident=None, *, reason=None):
    current = getattr(engine, "_living_voice_owner", None)
    invitation = getattr(engine, "_living_invitation", None)
    if invitation is not None and (ident is None or invitation.ident == ident):
        engine._living_invitation = None
    if current is None or (ident is not None and ident != current[0]):
        return False
    # A stale cancel never touches the next AI/recording worker.
    if current[3] is not engine._cancel:
        return False
    if not current[3].is_set() and reason is not None:
        print("[LIVING-AUDIO] cancel origin=" + reason)
    current[3].set()
    return True
