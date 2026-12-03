"""Local Agent Desktop suite adapter: fixed commands, typed targets, no raw CLI passthrough."""
from __future__ import annotations
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

from satou.tools.agent_desktop_suite_catalog_h36 import APP_ALIASES, TEST_APPS, SAFE_KEYS, SPECS, Intent, app_name, BROWSER_TOOL, REGISTERED_LAUNCH_TOOL, REGISTERED_WINDOW_TOOL, TASK_PLAN_TOOL

MAX_OUTPUT = 2_000_000
_REF = re.compile(r"@[A-Za-z0-9_-]{1,80}:e[0-9]{1,8}")
_WINDOW = re.compile(r"[A-Za-z0-9][A-Za-z0-9_:.\-]{1,190}")
_ENV_KEYS = frozenset({"PATH","PATHEXT","SYSTEMROOT","WINDIR","COMSPEC","TEMP","TMP","USERPROFILE","APPDATA","LOCALAPPDATA","PROGRAMFILES","PROGRAMFILES(X86)","PROGRAMDATA","HOMEDRIVE","HOMEPATH","SYSTEMDRIVE","OS","PROCESSOR_ARCHITECTURE","NUMBER_OF_PROCESSORS"})


def _local_env():
    return {key:value for key,value in os.environ.items() if key.upper() in _ENV_KEYS}
_CODES = frozenset({
    "PERM_DENIED", "ELEMENT_NOT_FOUND", "STALE_REF", "AMBIGUOUS_TARGET",
    "SNAPSHOT_NOT_FOUND", "APP_NOT_FOUND", "WINDOW_NOT_FOUND", "ACTION_FAILED",
    "ACTION_NOT_SUPPORTED", "POLICY_DENIED", "APP_UNRESPONSIVE", "TIMEOUT",
    "INVALID_ARGS", "PLATFORM_NOT_SUPPORTED", "INTERNAL", "NOTIFICATION_NOT_FOUND",
})
_MESSAGES = {
    "not_installed": "Agent Desktop belum terpasang.",
    "unsupported_platform": "Fitur ini hanya tersedia pada Windows.",
    "cancelled": "Permintaan dibatalkan atau izin dicabut. Aksi yang sudah terkirim mungkin telah terjadi.",
    "desktop_input_busy": "Kontrol desktop sedang digunakan.",
    "timeout": "Waktu pemeriksaan habis. Jika ini aksi, periksa keadaan aplikasi sebelum mengulang.",
    "TIMEOUT": "Agent Desktop melewati batas waktu. Jika ini aksi, periksa keadaan aplikasi sebelum mengulang.",
    "INTERNAL": "Agent Desktop mengalami kesalahan internal. Aku belum bisa memastikan hasilnya.",
    "invalid_output": "Format hasil Agent Desktop belum dapat diverifikasi.",
    "ambiguous": "Target tidak unik. Sisakan satu jendela atau pilih aplikasi lain.",
    "missing": "Target tidak ditemukan.",
    "unsupported_target": "Operasi ini belum mendukung target tersebut.",
    "incomplete": "Struktur UI belum terbaca lengkap; aku tidak akan menebak target.",
    "ocr_missing": "Tesseract belum ditemukan pada PATH.",
    "capture_failed": "File screenshot belum dapat diverifikasi.",
    "invalid_request": "Parameter tool tidak valid.",
    "user_input": "Input fisik pengguna terdeteksi atau tidak dapat diperiksa. Aku tidak mengambil alih.",
    "sequence_stopped": "Urutan dihentikan; lihat hasil langkah sebelumnya.",
    "execution_failed": "Agent Desktop tidak menyelesaikan perintah. Periksa keadaan aplikasi sebelum mengulang.",
    "PERM_DENIED": "Izin sistem operasi belum tersedia.",
    "POLICY_DENIED": "Agent Desktop menolak jalur operasi ini.",
    "AMBIGUOUS_TARGET": "Agent Desktop menemukan lebih dari satu target.",
    "ELEMENT_NOT_FOUND": "Elemen tidak ditemukan.",
    "STALE_REF": "Elemen sudah berubah. Lihat UI lagi sebelum mengulang.",
    "ACTION_NOT_SUPPORTED": "Aplikasi tidak menyediakan mekanisme yang dibutuhkan.",
    "PLATFORM_NOT_SUPPORTED": "Operasi tidak didukung pada platform ini.",
    "ACTION_FAILED": "Hasil aksi belum dapat dipastikan. Periksa aplikasi sebelum mengulang.",
    "APP_NOT_FOUND": "Aplikasi belum berjalan.",
    "WINDOW_NOT_FOUND": "Jendela tidak ditemukan.",
    "APP_UNRESPONSIVE": "Aplikasi tidak merespons. Periksa keadaan sebelum mengulang.",
}
_REASONS = frozenset(_MESSAGES) | _CODES | {"ok", "verified", "unverified", "not_delivered"}
_SAFE_CALC = frozenset({
    "zero","one","two","three","four","five","six","seven","eight","nine",
    "plus","minus","multiply by","divide by","equals","decimal separator",
    "0","1","2","3","4","5","6","7","8","9","+","-","×","÷","=",".",
})
_BAD_ROLE = frozenset({"password","securetextfield","securetext","protected"})
_DENY_NAMES = re.compile(r"\b(delete|hapus|send|kirim|submit|pay|bayar|purchase|buy|beli|install|uninstall|password|security|permission|save|simpan|close|exit|quit|sign in|log in|login|logout)\b", re.I)


class Failure(Exception):
    def __init__(self, reason):
        self.reason = reason


def result(ok, reason, message):
    return {"ok": ok, "reason": reason, "message": message}


def failure(reason):
    return result(False, reason, _MESSAGES.get(reason, _MESSAGES["execution_failed"]))


def validated_result(data):
    if (type(data) is not dict or set(data) != {"ok","reason","message"}
            or type(data["ok"]) is not bool or type(data["reason"]) is not str
            or data["reason"] not in _REASONS
            or type(data["message"]) is not str or not 1 <= len(data["message"]) <= 4000
            or data["ok"] != (data["reason"] in {"ok","verified","unverified"})):
        return None
    return dict(data)


def display(value, limit=1800):
    if type(value) is not str:
        return ""
    value = "".join(c if c in "\n\t" or (ord(c) >= 32 and ord(c) != 127) else " " for c in value)
    value = value.replace(chr(96), "'").replace("<","‹").replace(">","›")
    value = value.replace("[","(").replace("]",")").replace("*","∗").replace("_","＿")
    return value[:limit] + (" …" if len(value) > limit else "")


def _rows(data, limit=500):
    if type(data) is not list or len(data) > limit or any(type(x) is not dict for x in data):
        raise Failure("invalid_output")
    return data


def _obj(data):
    if type(data) is not dict:
        raise Failure("invalid_output")
    return data


def _app_inventory(data):
    """v1.3.1 list-apps returns {apps:[...], complete?:false, skipped?:[...] }.
    Accept the previously supported array form; never use partial inventory
    for a destructive or app-wide action.
    """
    if type(data) is list:
        return _rows(data), True
    data = _obj(data)
    if not set(data) <= {"apps", "complete", "skipped"}:
        raise Failure("invalid_output")
    rows = _rows(data.get("apps"))
    complete = data.get("complete", True)
    skipped = data.get("skipped", [])
    if type(complete) is not bool or type(skipped) is not list or len(skipped) > 500:
        raise Failure("invalid_output")
    if skipped and complete:
        raise Failure("invalid_output")
    return rows, complete


def _notification_rows(data):
    # Pinned v1.3.1 response is {count, notifications}, not a bare array.
    if type(data) is list:
        return _rows(data, limit=20)
    data = _obj(data)
    rows = _rows(data.get("notifications"), limit=20)
    if type(data.get("count")) is not int or data["count"] != len(rows):
        raise Failure("invalid_output")
    return rows


def physical_state():
    """Windows last-input guard before physical dispatch; not a global input hook."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        class LastInput(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]
        info = LastInput(ctypes.sizeof(LastInput), 0)
        u = ctypes.windll.user32
        if not u.GetLastInputInfo(ctypes.byref(info)):
            return None
        pressed = any(u.GetAsyncKeyState(key) & 0x8000 for key in (1,2,4,0x10,0x11,0x12))
        return int(info.dwTime), bool(pressed)
    except (AttributeError, OSError, ValueError):
        return None


class Adapter:
    def __init__(self, binary, root, authorize, runner, *, on_window_visible=None, observe_authorize=None):
        self.binary = binary
        self.root = Path(root)
        # Windows upstream protects newly created private directories, but
        # validates (rather than repairs) existing directories. Do not point
        # AGENT_DESKTOP_HOME at Python's already-created TemporaryDirectory.
        # Let the CLI create and protect its own child, isolated per request.
        self.state_root = self.root / "agent-state"
        self.authorize = authorize
        self.runner = runner
        self.on_window_visible=on_window_visible
        self.observe_authorize=observe_authorize
        self.protocol = None
        self.last_command = "none"
        self.last_target = None

    def call(self, command, *args, stdin=None, headed=False, timeout=12):
        if not self.authorize():
            raise Failure("cancelled")
        self.last_command = command
        env = _local_env()
        env["AGENT_DESKTOP_HOME"] = str(self.state_root)
        argv = [self.binary, *(["--headed"] if headed else []), command, *args]
        try:
            output = self.runner(argv, input=stdin, capture_output=True, text=True,
                                 encoding="utf-8", errors="strict", timeout=timeout,
                                 check=False, shell=False, env=env)
        except subprocess.TimeoutExpired:
            raise Failure("timeout")
        except (OSError, ValueError, UnicodeError):
            raise Failure("execution_failed")
        if not self.authorize():
            raise Failure("cancelled")
        raw = output.stdout
        if type(raw) is not str or len(raw.encode("utf-8")) > MAX_OUTPUT:
            raise Failure("invalid_output")
        try:
            envelope = json.loads(raw)
        except (TypeError, ValueError):
            raise Failure("invalid_output")
        if type(envelope) is not dict or envelope.get("command") != command:
            raise Failure("invalid_output")
        protocol = envelope.get("version")
        if protocol not in ("2.6", "2.7") or (self.protocol is not None and self.protocol != protocol):
            raise Failure("invalid_output")
        self.protocol = protocol
        if output.returncode != 0 or envelope.get("ok") is not True:
            error = envelope.get("error")
            code = error.get("code") if type(error) is dict else None
            code = code if type(code) is str and code in _CODES else "execution_failed"
            # Never print upstream messages: they can include document text,
            # UI identities and paths. Only fixed diagnostic categories.
            message = error.get("message", "") if type(error) is dict else ""
            message = message.casefold() if type(message) is str else ""
            details = error.get("details") if type(error) is dict else None
            kind = details.get("kind") if type(details) is dict else None
            if type(kind) is not str or kind not in {
                "lock_timeout", "wait_timeout", "actionability_timeout",
                "resolution_identity_unknown", "live_read_incomplete",
                "focus_verification", "post_action_verification",
                "surface_absent", "identity_not_unique", "shell_surface_not_opened",
                "shell_surface_declined_foreground",
            }:
                kind = "other"
            category = "other"
            if code == "INTERNAL":
                if any(x in message for x in ("dacl", "untrusted principal", "private file parent", "private file", "ref store lock", "refstore.lock", "reparse point", "atomic replace")):
                    category = "private_state"
                elif any(x in message for x in ("access is denied", "access denied", "permission denied", "os error 5")):
                    category = "access_denied"
                elif "uia" in message or "automation" in message:
                    category = "uia"
            print("[H36-R2] command=" + command + "; code=" + code + "; kind=" + kind + "; category=" + category)
            raise Failure(code)
        return envelope.get("data")

    def windows(self):
        return _rows(self.call("list-windows"))

    def app_windows(self, app):
        matches = []
        for row in self.windows():
            try:
                same = app_name(row.get("app_name")) == app
            except ValueError:
                same = False
            if same:
                matches.append(row)
        return matches

    def target(self, app):
        matches = self.app_windows(app)
        if len(matches) != 1:
            raise Failure("ambiguous" if matches else "missing")
        row = matches[0]
        ident, pid = row.get("id"), row.get("pid")
        instance = row.get("process_instance")
        if (type(ident) is not str or not _WINDOW.fullmatch(ident) or type(pid) is not int or pid <= 0
                or instance is not None and (type(instance) is not str or len(instance) > 160)):
            raise Failure("invalid_output")
        self.last_target = (ident, pid, instance, app)
        return ident, pid, instance, row

    def unchanged(self, app, identity):
        current = self.target(app)
        if current[:3] != identity[:3]:
            raise Failure("ambiguous")
        return current[3]

    def snapshot(self, ident):
        # Match the previously owner-tested scoped syntax.
        rows = [r for r in self.windows() if r.get("id") == ident]
        if len(rows) != 1:
            raise Failure("ambiguous" if rows else "missing")
        row = rows[0]
        label = row.get("app_name")
        try:
            current = (ident, row.get("pid"), row.get("process_instance"), app_name(label))
        except ValueError:
            raise Failure("invalid_output")
        if self.last_target != current:
            raise Failure("ambiguous")
        if (type(label) is not str or not 1 <= len(label) <= 100
                or label.startswith("-") or any(ord(c) < 32 for c in label)):
            raise Failure("invalid_output")
        data = _obj(self.call("snapshot", "--app", label, "-i", "--compact",
                              "--window-id", ident, timeout=20))
        if data.get("complete") is not True or data.get("identity_unproven") is True:
            raise Failure("incomplete")
        win = data.get("window")
        if type(win) is not dict or win.get("id") != ident:
            raise Failure("invalid_output")
        stack = [data.get("tree")]
        nodes = []
        while stack:
            node = stack.pop()
            if type(node) is not dict or len(nodes) >= 20000:
                raise Failure("invalid_output")
            nodes.append(node)
            children = node.get("children", [])
            if type(children) is not list:
                raise Failure("invalid_output")
            stack.extend(reversed(children))
        return nodes

    def ref(self, ident, name=None, role=None, nodes=None):
        matches = []
        for node in self.snapshot(ident) if nodes is None else nodes:
            node_role, node_name = node.get("role"), node.get("name", "")
            if type(node_role) is not str or type(node_name) is not str:
                continue
            if node_role.casefold() in _BAD_ROLE or node.get("secure") is True or node.get("protected") is True:
                continue
            states = node.get("states", [])
            if type(states) is list and any(str(x).casefold() in {"protected","password","secure"} for x in states):
                continue
            if (name is None or node_name.casefold() == name.casefold()) and (role is None or node_role.casefold() in role):
                ref = node.get("ref_id")
                if type(ref) is str and _REF.fullmatch(ref):
                    matches.append((ref,node))
        if len(matches) != 1:
            raise Failure("ambiguous" if matches else "missing")
        return matches[0]

    def action(self, command, *args, stdin=None, headed=False):
        data = _obj(self.call(command, *args, stdin=stdin, headed=headed))
        d = data.get("disposition")
        delivery = d.get("delivery") if type(d) is dict else None
        if delivery == "delivered_verified":
            return result(True,"verified","Berhasil. Agent Desktop juga memverifikasi hasil operasinya.")
        if delivery == "not_delivered":
            return result(False,"not_delivered","Tidak ada tindakan yang terkirim.")
        if delivery is not None and delivery not in {"delivered_unverified", "delivery_uncertain"}:
            raise Failure("invalid_output")
        return result(True,"unverified","Perintah dikirim, tetapi hasil akhirnya belum dapat dipastikan. Periksa aplikasi sebelum mengulang.")

    def physical(self, baseline, command, *args, stdin=None):
        now = physical_state()
        if baseline is None or now is None or baseline[1] or now[1] or now[0] != baseline[0]:
            raise Failure("user_input")
        return self.action(command,*args,stdin=stdin,headed=True)

    def capture(self, ident):
        path = self.root / "capture.png"
        self.call("screenshot", "--window-id", ident, str(path))
        if not path.is_file() or path.is_symlink() or not 8 <= path.stat().st_size <= 20_000_000:
            raise Failure("capture_failed")
        with path.open("rb") as stream:
            if stream.read(8) != b"\x89PNG\r\n\x1a\n":
                raise Failure("capture_failed")
        return path


def _list_summary(lines, total, label):
    visible = lines[:25]
    text = f"Aku menemukan {total} {label}."
    if visible:
        text += "\n" + "\n".join("• " + line for line in visible)
    if total > len(visible):
        text += "\nDaftar dibatasi; masih ada entri lain."
    return result(True,"ok",text[:3800])


def dispatch(adapter, intent, workspace, *, locate=shutil.which):
    op = intent.tool_id.removeprefix("agent_desktop_")
    args = intent.args
    if op == "wait":
        end = time.monotonic() + args[0]
        while time.monotonic() < end:
            if not adapter.authorize():
                raise Failure("cancelled")
            time.sleep(min(0.1,max(0,end-time.monotonic())))
        return result(True,"ok",f"Aku sudah menunggu {args[0]} detik.")
    if op == "version":
        data = _obj(adapter.call("version"))
        version = data.get("version")
        if type(version) is not str or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:[-+][A-Za-z0-9.-]{1,32})?",version):
            raise Failure("invalid_output")
        return result(True,"ok","Versi Agent Desktop yang terpasang: " + version + ".")
    if op == "permissions":
        data = _obj(adapter.call("permissions"))
        labels = {"accessibility":"Accessibility", "screen_recording":"Screen recording","automation":"Automation"}
        states = {"granted":"diizinkan","denied":"ditolak","not_required":"tidak diperlukan","unknown":"belum diketahui"}
        lines = []
        for key,label in labels.items():
            state = data.get(key)
            if type(state) is dict and state.get("state") in states:
                lines.append(label + ": " + states[state["state"]])
        if not lines:
            raise Failure("invalid_output")
        return result(True,"ok","Status izin OS:\n" + "\n".join(lines))
    if op == "open_system_surface":
        # This upstream operation returns surface + actual window, not an
        # action disposition. Validate that explicit receipt on Windows.
        try:
            data = _obj(adapter.call("open-system-surface","--surface",args[0],headed=True))
        except Failure as exc:
            if exc.reason not in {"TIMEOUT", "timeout"}:
                raise
            # The accelerator may have landed. Observe the exact surface,
            # never issue a second toggle after an uncertain dispatch.
            try:
                observed = _obj(adapter.call("snapshot","--surface",args[0],
                                             "-i","--compact",timeout=15))
            except Failure as check:
                if check.reason == "cancelled":
                    raise
                return result(False,exc.reason,
                              "Panel belum terverifikasi. Buka panel notifikasi dengan Win+N secara manual, lalu minta aku membaca notifikasi."
                              if args[0] == "action-center" else
                              "Panel sistem belum terverifikasi. Periksa apakah panel sudah terbuka.")
            win = observed.get("window")
            if (observed.get("complete") is True and observed.get("identity_unproven") is not True
                    and type(win) is dict and type(win.get("id")) is str and _WINDOW.fullmatch(win["id"])):
                return result(True,"verified","Panel sistem sudah terdeteksi melalui pembacaan ulang.")
            return result(False,exc.reason,"Panel sistem belum terverifikasi; aku tidak mengulang tombol pembuka.")
        win = data.get("window")
        if (data.get("surface") == args[0] and type(win) is dict
                and type(win.get("id")) is str and _WINDOW.fullmatch(win["id"])):
            return result(True,"verified","Panel sistem terbuka; Agent Desktop mengembalikan identitas jendelanya.")
        return result(True,"unverified","Panel sistem diminta terbuka, tetapi identitas jendelanya belum terverifikasi.")
    if op == "dismiss_notification":
        rows = _notification_rows(adapter.call("list-notifications","--limit","20"))
        matches = [x for x in rows if type(x.get("index")) is int and x["index"] == args[0]
                   and type(x.get("app_name")) is str and x["app_name"].casefold() == args[1].casefold()]
        if len(matches) != 1:
            raise Failure("ambiguous" if matches else "missing")
        row = matches[0]
        title, app = row.get("title"),row["app_name"]
        if not _text(title,250) or not _text(app,100) or title.startswith("-") or app.startswith("-"):
            raise Failure("unsupported_target")
        return adapter.action("dismiss-notification",str(args[0]),"--expected-app",app,
                              "--expected-title",title,headed=True)
    if op == "list_apps":
        try:
            rows, complete = _app_inventory(adapter.call("list-apps"))
            if any(not _text(row.get("name"), 200) for row in rows):
                raise Failure("invalid_output")
            summary = _list_summary([display(x["name"],100) for x in rows],len(rows),"aplikasi GUI")
            if not complete:
                summary["message"] += "\nInventaris belum lengkap; beberapa aplikasi mungkin belum terbaca."
            return summary
        except Failure as exc:
            if exc.reason not in {"invalid_output", "execution_failed", "ACTION_NOT_SUPPORTED"}:
                raise
            names = sorted({row["app_name"] for row in adapter.windows()
                            if _text(row.get("app_name"), 200)}, key=str.casefold)
            summary = _list_summary([display(name,100) for name in names],len(names),
                                    "aplikasi dengan jendela terdeteksi")
            summary["message"] += "\nDaftar ini berasal dari jendela, bukan seluruh aplikasi GUI."
            return summary
    if op in {"list_windows","active_window"}:
        rows = adapter.windows()
        if op == "active_window":
            rows = [x for x in rows if x.get("is_focused") is True]
            if len(rows) != 1:
                raise Failure("ambiguous" if rows else "missing")
        lines = [(display(x.get("app_name"),80) or "Aplikasi") + " — " +
                 (display(x.get("title"),120) or "(tanpa judul)") for x in rows]
        return _list_summary(lines,len(rows),"jendela" if op == "list_windows" else "jendela aktif")
    if op == "list_displays":
        return result(True,"ok",f"Ada {len(_rows(adapter.call('list-displays'),limit=32))} display yang dilaporkan Agent Desktop.")
    if op == "list_notifications":
        try:
            rows = _notification_rows(adapter.call("list-notifications","--limit","20"))
        except Failure as exc:
            if exc.reason == "POLICY_DENIED":
                return result(False,"POLICY_DENIED","Panel notifikasi belum dapat dibaca secara headless. Buka Action Center terlebih dahulu; aku tidak mengambil fokus tanpa instruksi.")
            raise
        lines = [(str(x["index"]) if type(x.get("index")) is int else "?") + ". " + (display(x.get("app_name"),60) or "Aplikasi") + ": " +
                 display(x.get("title"),100) + " — " + display(x.get("body"),180) for x in rows]
        return _list_summary(lines,len(rows),"notifikasi yang dapat dibaca")
    if op == "clipboard_get":
        data = _obj(adapter.call("clipboard-get","--format","text"))
        if data.get("type") != "text":
            raise Failure("invalid_output")
        if data.get("found") is False:
            return result(True,"ok","Clipboard tidak berisi teks.")
        if type(data.get("text")) is not str:
            raise Failure("invalid_output")
        return result(True,"ok","Isi clipboard lokal:\n" + (display(data["text"]) or "(kosong)"))
    if op in {"clipboard_set", "clipboard_clear"}:
        outcome = (adapter.action("clipboard-set","--stdin",stdin=args[0])
                   if op == "clipboard_set" else adapter.action("clipboard-clear"))
        if not outcome["ok"]:
            return outcome
        try:
            current = _obj(adapter.call("clipboard-get","--format","text"))
        except Failure as exc:
            if exc.reason == "cancelled":
                raise
            return result(True,"unverified","Perintah clipboard dikirim, tetapi hasil baca ulang belum tersedia.")
        if current.get("type") == "text":
            if op == "clipboard_set" and current.get("text") == args[0] and current.get("found") is not False:
                return result(True,"verified","Teks sudah kusalin ke clipboard dan terverifikasi.")
            if op == "clipboard_clear" and (current.get("found") is False or current.get("text") == ""):
                return result(True,"verified","Clipboard teks aktif sudah kosong. Riwayat Windows (Win+V) tidak dihapus.")
        return result(True,"unverified","Perintah clipboard dikirim, tetapi isi aktif belum sesuai. Riwayat Win+V tidak diubah.")
    app = "notepad" if op == "read_notepad" else args[0]
    if op == "launch":
        binary = next((v[1] for v in APP_ALIASES.values() if v[0] == app),None)
        if binary is None:
            raise Failure("unsupported_target")
        before = adapter.app_windows(app)
        if before:
            return result(True,"verified","Aplikasi sudah terbuka.")
        receipt = None
        error = None
        try:
            from satou.tools.ciae_launch_sfx_observer import observe_launch
            with observe_launch(app,authorize=lambda:adapter.authorize() and
                    callable(getattr(adapter,"observe_authorize",None)) and adapter.observe_authorize(),
                    on_visible=getattr(adapter,"on_window_visible",None)):
                receipt = _obj(adapter.call("launch",binary,"--timeout","8000",timeout=12))
        except Failure as exc:
            if exc.reason == "cancelled":
                raise
            error = exc
        deadline = time.monotonic() + 5.0
        for attempt in range(8):
            if not adapter.authorize():
                raise Failure("cancelled")
            try:
                rows = adapter.app_windows(app)
            except Failure as exc:
                if exc.reason == "cancelled":
                    raise
                break
            if rows:
                return result(True,"verified","Aplikasi sudah terbuka dan jendelanya terdeteksi.")
            remaining = deadline - time.monotonic()
            if remaining <= 0 or attempt == 7:
                break
            time.sleep(min(0.7, remaining))
        if error is not None:
            raise error
        if not isinstance(receipt.get("app"),str) or type(receipt.get("pid")) is not int or receipt["pid"] <= 0:
            raise Failure("invalid_output")
        return result(True,"unverified","Proses aplikasi dilaporkan berjalan, tetapi jendela belum terverifikasi.")
    physical = SPECS[intent.tool_id].group == "physical"
    # Allow submission key/mouse release before capturing the input baseline.
    # Do not keep resetting it during target discovery or after a takeover.
    if physical:
        if not adapter.authorize():
            raise Failure("cancelled")
        time.sleep(0.25)
    baseline = physical_state() if physical else None
    if physical and (baseline is None or baseline[1] or app not in TEST_APPS):
        raise Failure("user_input" if app in TEST_APPS else "unsupported_target")
    if op in {"focus_window","minimize","maximize","restore"} and app not in {v[0] for v in APP_ALIASES.values()}:
        raise Failure("unsupported_target")  # registered windows use separate identity-bound gateway
    identity = adapter.target(app)
    ident = identity[0]
    if op == "close_app":
        if app not in TEST_APPS:
            raise Failure("unsupported_target")
        # A scoped inventory must be complete before an app-wide close.
        rows, complete = _app_inventory(adapter.call("list-apps","--app",identity[3]["app_name"]))
        if not complete:
            raise Failure("incomplete")
        matching = []
        for row in rows:
            try:
                if app_name(row.get("name")) == app:
                    matching.append(row)
            except ValueError:
                continue
        if len(matching) != 1 or matching[0].get("pid") != identity[1]:
            # UWP may use a different inventory label than its window.
            # A full, complete inventory can recover a scope-filter mismatch,
            # but never weaken the canonical app and PID checks.
            rows, complete = _app_inventory(adapter.call("list-apps"))
            if not complete:
                raise Failure("incomplete")
            matching = []
            for row in rows:
                try:
                    if app_name(row.get("name")) == app:
                        matching.append(row)
                except ValueError:
                    continue
            if not matching and app == "calculator":
                # Some packaged Calculator windows are discoverable through
                # list-windows, but absent from GUI process inventory. No
                # close mutation has been attempted. Use only the unique,
                # scoped Calculator title-bar close button, never kill a PID.
                ref, _ = adapter.ref(ident,"Close Calculator",{"button"})
                adapter.unchanged(app,identity)
                try:
                    outcome = adapter.action("click",ref)
                except Failure as exc:
                    if exc.reason == "cancelled":
                        raise
                    outcome = failure(exc.reason)
                # Verify absence of the unique window, not process exit.
                for attempt in range(5):
                    if not adapter.authorize():
                        raise Failure("cancelled")
                    try:
                        remaining = adapter.app_windows(app)
                    except Failure as exc:
                        if exc.reason == "cancelled":
                            raise
                        break
                    if not remaining:
                        return result(True,"verified","Jendela Kalkulator sudah ditutup. Aku tidak mematikan proses secara paksa.")
                    if attempt < 4:
                        time.sleep(0.4)
                if outcome["ok"]:
                    return result(True,"unverified","Perintah tutup Kalkulator dikirim, tetapi jendelanya masih terdeteksi.")
                return outcome
            if len(matching) != 1 or matching[0].get("pid") != identity[1]:
                print("[H36-R2] close_inventory_matches=" + str(len(matching)) +
                      "; pid_match=" + str(any(type(row.get("pid")) is int and row["pid"] == identity[1] for row in matching)).lower())
                raise Failure("ambiguous")
        name = matching[0]["name"]
        if type(name) is not str or name.startswith("-") or type(matching[0].get("pid")) is not int:
            raise Failure("invalid_output")
        adapter.unchanged(app,identity)
        try:
            outcome = adapter.action("close-app",name)
        except Failure as exc:
            if exc.reason == "cancelled":
                raise
            outcome = failure(exc.reason)
        # A disappearing exact window alone is not proof that the entire
        # process exited. Report the observed window state, not force-close.
        try:
            remaining = adapter.app_windows(app)
        except Failure as exc:
            if exc.reason == "cancelled":
                raise
            return outcome
        if not remaining:
            try:
                live_apps, complete = _app_inventory(adapter.call("list-apps","--app",name))
            except Failure as exc:
                if exc.reason == "cancelled":
                    raise
                complete, live_apps = False, []
            if complete and not live_apps:
                return result(True,"verified","Aplikasi dan jendelanya sudah tidak terdeteksi dalam inventaris. Aku tidak mematikan proses secara paksa.")
            return result(True,"unverified","Jendela sudah tidak terdeteksi, tetapi aplikasi belum bisa dipastikan berhenti.")
        if outcome["ok"]:
            return result(True,"unverified","Perintah tutup dikirim, tetapi jendela masih terdeteksi. Periksa kemungkinan dialog simpan.")
        return outcome
    if op in {"focus_window","minimize","maximize","restore","move_window","resize_window"}:
        extra = ()
        if op == "move_window":
            extra = ("--x",str(args[1]),"--y",str(args[2]))
        if op == "resize_window":
            extra = ("--width",str(args[1]),"--height",str(args[2]))
        adapter.unchanged(app, identity)
        outcome = adapter.action(op.replace("_","-"),"--window-id",ident,*extra,headed=adapter.protocol == "2.7")
        if not outcome["ok"]:
            return outcome
        try:
            after = adapter.unchanged(app, identity)
        except Failure:
            return result(True,"unverified","Perintah dikirim; jendela tidak dapat diverifikasi kembali. Periksa aplikasi.")
        verified = op == "focus_window" and after.get("is_focused") is True
        bounds = after.get("bounds")
        if type(bounds) is dict:
            if op == "move_window":
                verified = (bounds.get("x"),bounds.get("y")) == args[1:]
            elif op == "resize_window":
                verified = (bounds.get("width"),bounds.get("height")) == args[1:]
        if op == "minimize":
            verified = after.get("is_minimized") is True
        if op == "maximize":
            verified = after.get("is_maximized") is True
        if op == "restore":
            verified = after.get("is_minimized") is False
        return result(True,"verified","Perubahan jendela berhasil dan terverifikasi.") if verified else outcome
    if op == "snapshot":
        nodes = adapter.snapshot(ident)
        lines = [display(n.get("role"),50) + ": " + (display(n.get("name"),100) or "(tanpa nama)")
                 for n in nodes if type(n.get("ref_id")) is str and _REF.fullmatch(n["ref_id"])]
        return _list_summary(lines,len(lines),"elemen interaktif yang dapat dialamatkan")
    if op == "list_surfaces":
        adapter.unchanged(app, identity)
        data = adapter.call("list-surfaces","--app",identity[3]["app_name"])
        return result(True,"ok",f"Agent Desktop melaporkan {len(_rows(data))} surface untuk jendela itu.")
    if op in {"screenshot","ocr"}:
        adapter.unchanged(app, identity)
        path = adapter.capture(ident)
        if not adapter.authorize():
            raise Failure("cancelled")
        if op == "screenshot":
            folder = Path(workspace) / "capri-captures"
            if folder.is_symlink():
                raise Failure("capture_failed")
            folder.mkdir(parents=True,exist_ok=True)
            if not folder.is_dir() or folder.is_symlink():
                raise Failure("capture_failed")
            target = folder / ("capture-" + uuid.uuid4().hex + ".png")
            with target.open("xb") as stream, path.open("rb") as source:
                shutil.copyfileobj(source,stream)
            return result(True,"ok","Screenshot tersimpan secara lokal di workspace/capri-captures/" + target.name + ".")
        binary = locate("tesseract")
        if not binary:
            raise Failure("ocr_missing")
        try:
            out = adapter.runner([binary,str(path),"stdout"],capture_output=True,text=True,
                                 encoding="utf-8",errors="replace",timeout=15,check=False,shell=False,env=_local_env())
        except (OSError,ValueError,subprocess.TimeoutExpired):
            raise Failure("execution_failed")
        if not adapter.authorize():
            raise Failure("cancelled")
        if out.returncode != 0 or type(out.stdout) is not str or len(out.stdout) > MAX_OUTPUT:
            raise Failure("invalid_output")
        return result(True,"ok","Hasil OCR lokal:\n" + (display(out.stdout) or "(tidak ada teks terbaca)"))
    if op in {"find","get","read_notepad"}:
        ref,node = adapter.ref(ident,None if op == "read_notepad" else args[1],
                               {"textfield","textarea","edit"} if op == "read_notepad" else None)
        if op == "find":
            return result(True,"ok","Aku menemukan elemen unik: " + display(node.get("name"),150) +
                          " (" + display(node.get("role"),60) + ").")
        prop = "value" if op == "read_notepad" else "text"
        data = _obj(adapter.call("get",ref,"--property",prop))
        if data.get("ref") != ref or data.get("property") != prop or type(data.get("value")) is not str:
            raise Failure("invalid_output")
        return result(True,"ok","Teks elemen lokal:\n" + (display(data["value"]) or "(kosong)"))
    if app not in TEST_APPS:
        raise Failure("unsupported_target")
    if physical:
        if op == "press":
            adapter.unchanged(app,identity)
            return adapter.physical(baseline,"press",args[1],"--window-id",ident)
        if op == "type":
            if app != "notepad":
                raise Failure("unsupported_target")
            ref,_ = adapter.ref(ident,role={"textfield","textarea","edit"})
            adapter.unchanged(app,identity)
            return adapter.physical(baseline,"type",ref,"--stdin",stdin=args[1])
        if op == "drag":
            if app != "paint" or _DENY_NAMES.search(args[1]) or _DENY_NAMES.search(args[2]):
                raise Failure("unsupported_target")
            nodes = adapter.snapshot(ident)
            first,_ = adapter.ref(ident,args[1],nodes=nodes)
            second,_ = adapter.ref(ident,args[2],nodes=nodes)
            if first == second:
                raise Failure("ambiguous")
            adapter.unchanged(app,identity)
            return adapter.physical(baseline,"drag","--from",first,"--to",second)
        name = args[1]
        if _DENY_NAMES.search(name):
            raise Failure("unsupported_target")
        if op in {"double_click","triple_click"} and app == "calculator" and name.casefold() not in _SAFE_CALC:
            raise Failure("unsupported_target")
        ref,_ = adapter.ref(ident,name)
        adapter.unchanged(app,identity)
        return adapter.physical(baseline,"focus" if op == "focus_element" else op.replace("_","-"),ref)
    if op == "set_value":
        if app != "notepad":
            raise Failure("unsupported_target")
        ref,_ = adapter.ref(ident,role={"textfield","textarea","edit"})
        adapter.unchanged(app, identity)
        return adapter.action("set-value",ref,"--stdin","--timeout-ms","5000",stdin=args[1])
    name = args[1]
    if _DENY_NAMES.search(name):
        raise Failure("unsupported_target")
    if op == "click":
        if app != "calculator" or name.casefold() not in _SAFE_CALC:
            raise Failure("unsupported_target")
        nodes = adapter.snapshot(ident)
        ref,_ = adapter.ref(ident,name,{"button"},nodes=nodes)
        # Verify the common zero -> single nonzero digit case independently.
        # Other calculator states have more complex semantics; do not guess.
        digits = dict(zip(("one","two","three","four","five","six","seven","eight","nine"),"123456789"))
        digits.update({d:d for d in "123456789"})
        digit = digits.get(name.casefold())
        before = [n.get("name") for n in nodes if n.get("role") == "statictext"
                  and type(n.get("name")) is str and n["name"].startswith("Display is ")]
        adapter.unchanged(app, identity)
        outcome = adapter.action("click",ref)
        if outcome["reason"] != "unverified" or digit is None or before != ["Display is 0"]:
            return outcome
        for attempt in range(3):
            if not adapter.authorize():
                raise Failure("cancelled")
            try:
                adapter.unchanged(app,identity)
                after = adapter.snapshot(ident)
            except Failure as exc:
                if exc.reason == "cancelled":
                    raise
                break
            values = [n.get("name") for n in after if n.get("role") == "statictext"
                      and type(n.get("name")) is str and n["name"].startswith("Display is ")]
            if values == ["Display is " + digit]:
                return result(True,"verified","Tombol " + digit + " sudah ditekan dan tampilan Kalkulator terverifikasi.")
            if attempt < 2:
                time.sleep(0.2)
        return outcome
    roles = {
        "check":{"checkbox"},"uncheck":{"checkbox"},
        "expand":{"disclosure","treeitem","combobox"},
        "collapse":{"disclosure","treeitem","combobox"},
        "scroll":{"scrollarea","scrollbar","document","textfield"},
        "scroll_to":None,"select":{"combobox","listbox"},
    }
    if op not in roles:
        raise Failure("unsupported_target")
    ref,_ = adapter.ref(ident,name,roles[op])
    adapter.unchanged(app, identity)
    if op == "scroll":
        return adapter.action("scroll",ref,"--direction",args[2],"--amount","3")
    if op == "select":
        if _DENY_NAMES.search(args[2]) or args[2].startswith("-"):
            raise Failure("unsupported_target")
        return adapter.action("select",ref,args[2])
    return adapter.action(op.replace("_","-"),ref)


def _text(value,limit):
    return type(value) is str and 1 <= len(value) <= limit and all(ord(c) >= 32 and ord(c) != 127 for c in value)


def validate_intent(intent):
    if (type(intent) is not Intent or intent.tool_id not in SPECS or type(intent.args) is not tuple
            or intent.description != SPECS[intent.tool_id].description):
        return False
    op,args = intent.tool_id.removeprefix("agent_desktop_"),intent.args
    if intent.tool_id == TASK_PLAN_TOOL:
        from satou.tools.ciae_task_plan import compile_plan
        return len(args)==1 and compile_plan(args[0]) is not None
    if intent.tool_id == REGISTERED_WINDOW_TOOL:
        from satou.tools.ciae_registered_window import parse
        return len(args)==1 and parse(args[0]) is not None
    if intent.tool_id == REGISTERED_LAUNCH_TOOL:
        from satou.tools.ciae_registered_launch import launch_target
        return len(args)==1 and launch_target(args[0]) is not None
    if intent.tool_id == BROWSER_TOOL:
        from satou.tools.ciae_application_preview_h41 import preview_browser
        return len(args) == 1 and preview_browser(args[0]) is not None
    if op in {"list_apps","list_windows","active_window","list_displays","read_notepad",
              "clipboard_get","clipboard_clear","list_notifications","version","permissions"}:
        return not args
    if op == "sequence":
        return 2 <= len(args) <= 4 and all(type(step) is Intent and step.tool_id not in {intent.tool_id, BROWSER_TOOL, REGISTERED_LAUNCH_TOOL, REGISTERED_WINDOW_TOOL, TASK_PLAN_TOOL} and validate_intent(step) for step in args)
    if op == "wait":
        return len(args) == 1 and type(args[0]) is int and 1 <= args[0] <= 5
    if op == "open_system_surface":
        return len(args) == 1 and args[0] in ("action-center","start-menu")
    if op == "dismiss_notification":
        return len(args) == 2 and type(args[0]) is int and 1 <= args[0] <= 20 and _text(args[1],100)
    if op == "clipboard_set":
        return len(args) == 1 and _text(args[0],1000)
    try:
        if not args or app_name(args[0]) != args[0]:
            return False
    except ValueError:
        return False
    if op in {"snapshot","list_surfaces","launch","focus_window","minimize","maximize","restore","screenshot","ocr","close_app"}:
        return len(args) == 1
    if op in {"move_window","resize_window"}:
        if len(args) != 3 or any(type(x) is not int for x in args[1:]):
            return False
        a,b = args[1:]
        return (-16000 <= a <= 16000 and -16000 <= b <= 16000) if op == "move_window" else (200 <= a <= 7680 and 150 <= b <= 4320)
    if op == "scroll":
        return len(args) == 3 and _text(args[1],250) and args[2] in ("up","down","left","right")
    if op == "select":
        return len(args) == 3 and all(_text(x,250) for x in args[1:])
    if op in {"set_value","type"}:
        return len(args) == 2 and args[0] == "notepad" and _text(args[1],1000)
    if op == "press":
        return len(args) == 2 and args[0] in TEST_APPS and args[1] in SAFE_KEYS
    if op == "drag":
        return len(args) == 3 and args[0] == "paint" and all(_text(x,250) for x in args[1:])
    return op in {"find","get","click","check","uncheck","expand","collapse","scroll_to","double_click","triple_click","right_click","hover","focus_element"} and len(args) == 2 and _text(args[1],250)


def execute(intent, workspace, authorize, *, locate=shutil.which, runner=subprocess.run, platform=sys.platform, browser_receipt=None, on_window_visible=None, observe_authorize=None):
    if not validate_intent(intent):
        return failure("invalid_request")
    if platform != "win32":
        return failure("unsupported_platform")
    if not authorize():
        return failure("cancelled")
    if intent.tool_id in (REGISTERED_LAUNCH_TOOL,REGISTERED_WINDOW_TOOL,TASK_PLAN_TOOL):
        return failure("unsupported_target")  # only the consent gateway may execute registered apps
    if intent.tool_id == BROWSER_TOOL:
        from satou.tools.ciae_browser_delivery_h41 import deliver
        from satou.tools.ciae_application_preview_h41 import preview_browser
        text = intent.args[0]
        plan = preview_browser(text)
        if plan.browser != "default":
            if browser_receipt is None:
                return result(False, "unsupported_target",
                              "Browser pilihan belum disetujui di PC Control atau izinnya dicabut. Aku tidak akan menggantinya dengan browser default.")
            from satou.tools.ciae_app_approval_h41 import deliver_approved_browser
            from satou.tools.ciae_browser_receipt_h41 import fingerprint
            outcome = deliver_approved_browser(text,receipt=browser_receipt,authorize=authorize,
                                               identity=fingerprint,platform=platform)
        else:
            outcome = deliver(text, plan, authorize=authorize, platform=platform)
        if outcome.status == "delivered_unverified":
            return result(True, "unverified", outcome.message)
        reasons = {"denied":"cancelled", "cancelled_after_dispatch":"cancelled",
                   "desktop_busy":"desktop_input_busy", "unsupported_platform":"unsupported_platform",
                   "intent_mismatch":"invalid_request", "invalid_destination":"invalid_request"}
        return result(False, reasons.get(outcome.status, "execution_failed"), outcome.message)
    binary = locate("agent-desktop")
    if type(binary) is not str or not binary:
        return failure("not_installed")
    from satou.control.desktop_input_lock_g7 import InputLockDenied, run_with_input_lock
    try:
        def run():
            with tempfile.TemporaryDirectory(prefix="capri-suite-") as tmp:
                adapter = Adapter(binary,tmp,authorize,runner,
                    **({"on_window_visible":on_window_visible,"observe_authorize":observe_authorize}
                       if intent.tool_id=="agent_desktop_launch" and callable(on_window_visible) else {}))
                if intent.tool_id == "agent_desktop_sequence":
                    messages = []
                    for index,step in enumerate(intent.args,1):
                        try:
                            if not authorize():
                                raise Failure("cancelled")
                            outcome = dispatch(adapter,step,workspace,locate=locate)
                        except Failure as exc:
                            print("[H36-R] command=" + adapter.last_command + "; reason=" + exc.reason)
                            outcome = failure(exc.reason)
                        messages.append(str(index) + ". " + outcome["message"])
                        if not outcome["ok"] or outcome["reason"] == "unverified":
                            return result(False,"sequence_stopped",
                                          ("Urutan berhenti pada langkah " + str(index) + ".\n" + "\n".join(messages))[:3800])
                    return result(True,"ok",("Semua langkah selesai.\n" + "\n".join(messages))[:3800])
                try:
                    return dispatch(adapter,intent,workspace,locate=locate)
                except Failure as exc:
                    # Fixed command name and reason only. No argv, UI, or raw output.
                    print("[H36-R] command=" + adapter.last_command + "; reason=" + exc.reason)
                    return failure(exc.reason)
        return run_with_input_lock(run)
    except Failure as exc:
        return failure(exc.reason)
    except InputLockDenied:
        return failure("desktop_input_busy")
    except (OSError,ValueError,TypeError,RuntimeError):
        return failure("execution_failed")
