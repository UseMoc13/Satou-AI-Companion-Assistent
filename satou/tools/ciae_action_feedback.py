"""CIAE-09 truthful, bounded local response variants; no extra model call."""
from __future__ import annotations
from random import choice

from satou.tools.agent_desktop_suite_catalog_h36 import BROWSER_TOOL, REGISTERED_LAUNCH_TOOL
from satou.tools.ciae_application_preview_h41 import preview_browser
from satou.tools.ciae_registered_launch import launch_target

BROWSER_LABEL={"firefox":"Firefox","chrome":"Chrome","msedge":"Edge","default":"browser default"}
APP_LABEL={"calculator":"Kalkulator","notepad":"Notepad","paint":"Paint","file explorer":"File Explorer",
           "firefox":"Firefox","chrome":"Chrome","msedge":"Edge"}


def format_action(tool,data,intent,*,choose=choice):
    # Only fixed labels or a bounded validated app name. Never repeat query,
    # titles, raw output or private context in an acknowledgement.
    reason=data["reason"]
    if tool==BROWSER_TOOL and getattr(intent,"args",()):
        plan=preview_browser(intent.args[0])
        if plan is not None and data["ok"] and reason=="unverified":
            site="YouTube" if plan.site=="youtube" else "Google"
            browser=BROWSER_LABEL[plan.browser]
            action="pencarian" if plan.query is not None else "halaman "+site
            return choose((
                f"Sudah kukirim ke {browser}. Belum kucek hasilnya.",
                f"Oke, permintaan {site} lewat {browser} sudah terkirim. Belum kucek.",
                f"Aku sudah meminta {browser} membuka {action}. Belum kucek."
            ))
        if plan is not None and reason=="unsupported_target" and plan.browser!="default":
            # Unsupported may mean identity changed or missing consent; don't
            # erase the original more specific diagnostic.
            return data["message"]
    if tool==REGISTERED_LAUNCH_TOOL and data["ok"] and reason=="verified":
        name=launch_target(intent.args[0])
        label=APP_LABEL.get(name,name or "Aplikasinya")
        if data["message"]=="Jendela aplikasi sudah terdeteksi; tidak dibuka ulang.":
            return choose((f"{label} sudah terbuka, kok.",f"Jendela {label} sudah ada."))
        if data["message"]=="Jendela aplikasi terdeteksi setelah permintaan buka.":
            return choose((f"Jendela {label} sudah terbuka.",f"Oke, jendela {label} terdeteksi."))
    if tool==REGISTERED_LAUNCH_TOOL and data["ok"] and reason=="unverified":
        name=launch_target(intent.args[0])
        if data["message"]=="Link sudah dikirim ke browser. Halaman belum kucek.":
            return choose(("Oke, linknya sudah kukirim ke browser. Belum kucek halamannya.",
                           "Link sudah terkirim. Belum bisa kupastikan halamannya."))
        label=APP_LABEL.get(name,name or "aplikasi pilihanmu")
        return choose((f"Sudah kuminta Windows membuka {label}. Belum kucek.",
                       f"Oke, perintah buka {label} terkirim. Belum kucek."))
    if tool=="agent_desktop_launch" and getattr(intent,"args",()):
        label=APP_LABEL.get(intent.args[0])
        if label and data["ok"] and reason=="verified" and data["message"] in {"Aplikasi sudah terbuka.","Aplikasi sudah terbuka dan jendelanya terdeteksi."}:
            if data["message"]=="Aplikasi sudah terbuka.":
                return choose((f"{label} sudah terbuka, kok.",f"{label} sudah ada di komputer kamu. Jendelanya terdeteksi."))
            return choose((f"Sudah kubuka {label}.",f"Oke, jendela {label} sudah terdeteksi."))
        if label and data["ok"] and reason=="unverified":
            return choose((f"Aku sudah mencoba membuka {label}, tapi jendelanya belum terlihat olehku.",
                           f"Perintah buka {label} sudah dikirim. Aku belum bisa memastikan jendelanya."))
    return data["message"]
