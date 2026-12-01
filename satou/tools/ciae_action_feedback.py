"""CIAE-09 finite truthful action acknowledgements, suitable for local WAV cache."""
from __future__ import annotations
from collections import OrderedDict
from random import choice
from threading import Lock

from satou.tools.agent_desktop_suite_catalog_h36 import BROWSER_TOOL, REGISTERED_LAUNCH_TOOL, REGISTERED_WINDOW_TOOL, TASK_PLAN_TOOL
from satou.tools.ciae_application_preview_h41 import preview_browser
from satou.tools.ciae_registered_launch import launch_target

BROWSER_LABEL={"firefox":"Firefox","chrome":"Chrome","msedge":"Edge","default":"browser default"}
APP_LABEL={"calculator":"Kalkulator","notepad":"Notepad","paint":"Paint","file explorer":"File Explorer",
           "firefox":"Firefox","chrome":"Chrome","msedge":"Edge","discord":"Discord","steam":"Steam"}
ACTION_TOOLS=frozenset((BROWSER_TOOL,REGISTERED_LAUNCH_TOOL,REGISTERED_WINDOW_TOOL,TASK_PLAN_TOOL,"agent_desktop_launch"))
_last=OrderedDict()
_lock=Lock()


def varied(items):
    """No consecutive repeat within the same bounded semantic phrase pool."""
    items=tuple(items)
    with _lock:
        previous=_last.get(items)
        selected=choice(tuple(m for m in items if m!=previous) or items)
        _last[items]=selected
        _last.move_to_end(items)
        while len(_last)>128:
            _last.popitem(last=False)
        return selected


def browser_phrases(browser,site,search):
    action="pencarian" if search else "halaman "+site
    return (f"Sudah kukirim ke {browser}.",
            f"Oke, permintaan {site} lewat {browser} sudah terkirim.",
            f"Aku sudah meminta {browser} membuka {action}.",
            f"Siap, {action} kukirim lewat {browser}.")


def app_phrases(label,state):
    if state=="existing":
        return (f"{label} sudah terbuka, kok.",f"Jendela {label} sudah ada.",
                f"Sudah ada jendela {label}.",f"{label} sudah punya jendela terbuka.")
    if state=="verified":
        return (f"Jendela {label} sudah terbuka.",f"Oke, jendela {label} terdeteksi.",
                f"Sudah ada jendela {label}.",f"Siap, jendela {label} sudah terlihat.")
    return (f"Oke, perintah buka {label} terkirim.",f"Sudah kuminta Windows membuka {label}.",
            f"Siap, aku sudah mengirim perintah buka {label}.",f"Permintaan membuka {label} sudah kukirim.")


LINK_PHRASES=("Oke, linknya sudah kukirim ke browser.","Link sudah terkirim.",
              "Siap, aku sudah mengirim linknya.","Sudah kukirim alamatnya ke browser.")
WINDOW_PHRASES={
    "focus":("Oke, jendelanya sudah aktif.","Fokusnya sudah berpindah.","Jendelanya sudah menjadi fokus."),
    "minimize":("Sudah kukecilkan.","Oke, jendelanya sudah diminimize.","Siap, jendelanya sudah diperkecil."),
    "maximize":("Sudah kubesarkan.","Oke, jendelanya sudah maksimal.","Siap, jendelanya sudah dimaximize."),
    "restore":("Sudah kukembalikan ke ukuran normal.","Oke, jendelanya sudah normal.","Siap, jendelanya sudah dipulihkan."),
    "unminimize":("Jendelanya sudah dipulihkan.","Oke, jendelanya sudah tampil lagi.","Sudah kukembalikan jendelanya."),
    "sent":("Perintah jendela sudah kukirim.","Oke, perintahnya sudah terkirim.","Sudah kukirim perintahnya.")
}
# Only these literal labels enter persistent cache; custom aliases use a generic
# acknowledgement, never store a user's shortcut name, path, URL or query.
CACHEABLE=frozenset(LINK_PHRASES).union(*WINDOW_PHRASES.values(),
    ("Tool belum berhasil. Detail kendalanya ada di chat.",
     "Urutan belum selesai. Detailnya ada di chat.",
     "Semua langkah sudah terverifikasi.",
     "Langkah terakhir sudah kukirim. Rinciannya ada di chat."),
    *(browser_phrases(b,s,q) for b in BROWSER_LABEL.values() for s in ("YouTube","Google") for q in (False,True)),
    *(app_phrases(a,state) for a in (*APP_LABEL.values(),"aplikasinya") for state in ("existing","verified","sent")))


def format_action(tool,data,intent,*,choose=varied):
    reason=data["reason"]
    if not data["ok"] or tool not in ACTION_TOOLS:
        return data["message"]
    if tool==REGISTERED_WINDOW_TOOL and getattr(intent,"args",()):
        from satou.tools.ciae_registered_window import parse, MESSAGES
        parsed=parse(intent.args[0])
        if parsed and parsed[0]=="restore" and reason=="verified" and data["message"]==MESSAGES["unminimize"]:
            return choose(WINDOW_PHRASES["unminimize"])
        if parsed and reason=="verified" and data["message"]==MESSAGES[parsed[0]]:
            return choose(WINDOW_PHRASES[parsed[0]])
        if parsed and reason=="unverified":
            return choose(WINDOW_PHRASES["sent"])
    if tool==BROWSER_TOOL and getattr(intent,"args",()):
        plan=preview_browser(intent.args[0])
        if plan is not None and reason=="unverified":
            return choose(browser_phrases(BROWSER_LABEL[plan.browser],
                          "YouTube" if plan.site=="youtube" else "Google",plan.query is not None))
    if tool==REGISTERED_LAUNCH_TOOL and getattr(intent,"args",()):
        label=APP_LABEL.get(launch_target(intent.args[0]),"aplikasinya")
        if reason=="verified":
            if data["message"]=="Jendela aplikasi sudah terdeteksi; tidak dibuka ulang.":
                return choose(app_phrases(label,"existing"))
            if data["message"]=="Jendela aplikasi terdeteksi setelah permintaan buka.":
                return choose(app_phrases(label,"verified"))
        if reason=="unverified":
            if data["message"]=="Link sudah dikirim ke browser. Halaman belum kucek.":
                return choose(LINK_PHRASES)
            return choose(app_phrases(label,"sent"))
    if tool=="agent_desktop_launch" and getattr(intent,"args",()):
        label=APP_LABEL.get(intent.args[0])
        if label and reason=="verified" and data["message"] in {"Aplikasi sudah terbuka.","Aplikasi sudah terbuka dan jendelanya terdeteksi."}:
            return choose(app_phrases(label,"existing" if data["message"]=="Aplikasi sudah terbuka." else "verified"))
        if label and reason=="unverified":
            return choose(app_phrases(label,"sent"))
    return data["message"]
