"""H41 isolated local executable approval and launch candidate.

Not wired to chat, voice, settings, or model dispatch. The trusted local UI
must obtain separate scope-specific approval and live authorization.
A receipt is an in-process value, not an unforgeable or persistent token.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
import subprocess
import sys

from satou.tools.ciae_application_preview_h41 import (
    AppCandidate, app_candidate, discover_app_paths, normalize_name, resolve_app,
    preview_browser,
)
from satou.tools.ciae_browser_delivery_h41 import Delivery, deliver, _identity, _allowed

_BROWSERS = frozenset({"firefox","chrome","msedge"})
# Defense in depth, not a guarantee that all other executables are safe.
_EXCLUDED = frozenset({"cmd","powershell","pwsh","wscript","cscript","mshta",
    "rundll32","regsvr32","msiexec","schtasks","taskmgr","regedit","python",
    "pythonw","node","bash","wsl","conhost","wt","terminal","satou","capri",
    "satou.desktop","agent-desktop","explorer","control"})


@dataclass(frozen=True)
class Approval:
    scope: str
    candidate: AppCandidate
    identity: tuple


def _permitted_name(name, scope):
    return (name in _BROWSERS if scope=="browser" else
            name not in _EXCLUDED and (scope=="registered_launch" or (scope=="launch" and name not in _BROWSERS)))


def issue_approval(selected, *, scope, confirmed=False, authorize, inventory=discover_app_paths,
                   identity=_identity, platform=None):
    """Called only after trusted UI displays exact name, path and scope to owner.

    Selection and confirmation must originate locally; no model-supplied values.
    Return None if approval cannot be safely bound. No action is executed.
    """
    if (sys.platform if platform is None else platform)!="win32" or confirmed is not True or not _allowed(authorize):
        return None
    if type(selected) is not AppCandidate or scope not in ("browser","launch","registered_launch"):
        return None
    try:
        checked=app_candidate(selected.name,selected.executable,selected.source)
        if checked!=selected or not _permitted_name(checked.name,scope):
            return None
        status,current=resolve_app(checked.name,inventory())
        if status!="candidate" or current!=checked:
            return None
        fingerprint=identity(current.executable)
        if type(fingerprint) is not tuple or not fingerprint or not _allowed(authorize):
            return None
        return Approval(scope,current,fingerprint)
    except (OSError,ValueError,TypeError,AttributeError):
        return None


def _approved_identity(receipt, path, identity):
    if path.casefold()!=receipt.candidate.executable.casefold():
        raise ValueError("identity_mismatch")
    current=identity(path)
    if current!=receipt.identity:
        raise ValueError("identity_mismatch")
    return current


def deliver_approved_browser(text, *, receipt, authorize, inventory=discover_app_paths,
                             identity=_identity, platform=None, lock=None, explicit_open=None):
    """Use exact local browser plan and pre-approved identity, never fallback."""
    plan=preview_browser(text)
    if (type(receipt) is not Approval or receipt.scope!="browser" or
            plan is None or plan.browser not in _BROWSERS or
            receipt.candidate.name!=plan.browser):
        return Delivery("approval_required","Browser pilihan belum memiliki persetujuan yang sesuai.")
    kwargs={}
    if explicit_open is not None:
        kwargs["explicit_open"]=explicit_open
    return deliver(text,plan,authorize=authorize,approved_executable=receipt.candidate.executable,
                   inventory=inventory,identity=lambda p:_approved_identity(receipt,p,identity),
                   platform=platform,lock=lock,**kwargs)


def launch_name(text):
    """Strict one-app imperative; no paths, arguments, questions or conditions."""
    if type(text) is not str or not 4<=len(text)<=120 or any(ord(c)<32 or ord(c)==127 for c in text):
        return None
    m=re.fullmatch(r"(?:capri, )?(?:tolong )?buka aplikasi ([a-zA-Z0-9][a-zA-Z0-9 _-]{0,79})[.!]?",text,re.I)
    if not m:
        return None
    target=m[1].casefold().strip()
    if re.search(r"\b(dan|atau|lalu|kemudian|jika|kalau|setelah|sebelum|jangan|batal)\b",target):
        return None
    try:
        name=normalize_name(target)
        return name if _permitted_name(name,"launch") else None
    except ValueError:
        return None


def _launch(path):
    from satou.tools.agent_desktop_suite_adapter_h36 import _local_env
    subprocess.Popen([path],shell=False,close_fds=True,env=_local_env())


def launch_approved(text, *, receipt, authorize, inventory=discover_app_paths,
                    identity=_identity, platform=None, lock=None, launch=_launch):
    """One launch under local approval, fresh identity and cooperative input lock.

    OS delivery is not proof of a visible window or readiness. Never retry.
    No model path, arguments, shell, arbitrary commands or automatic consent.
    """
    if (sys.platform if platform is None else platform)!="win32":
        return Delivery("unsupported_platform","Peluncuran aplikasi hanya tersedia di Windows.")
    if type(receipt) is Approval and receipt.scope=="registered_launch":
        from satou.tools.ciae_registered_launch import launch_target
        name=launch_target(text)
    else:
        name=launch_name(text)
    if name is None:
        return Delivery("intent_mismatch","Perintah membuka satu aplikasi belum jelas.")
    if type(receipt) is not Approval or receipt.scope not in ("launch","registered_launch") or receipt.candidate.name!=name:
        return Delivery("approval_required","Aplikasi belum memiliki persetujuan identitas yang sesuai.")
    if not _allowed(authorize):
        return Delivery("denied","Izin membuka aplikasi tidak aktif.")

    def locked():
        if not _allowed(authorize):
            return Delivery("denied","Izin membuka aplikasi dicabut.")
        try:
            status,current=resolve_app(name,inventory())
            if status!="candidate" or current!=receipt.candidate:
                return Delivery("identity_mismatch","Identitas aplikasi berubah atau tidak unik.")
            _approved_identity(receipt,current.executable,identity)
            if not _allowed(authorize):
                return Delivery("denied","Izin membuka aplikasi dicabut.")
            status,now=resolve_app(name,inventory())
            if status!="candidate" or now!=current:
                return Delivery("identity_mismatch","Identitas aplikasi berubah.")
            _approved_identity(receipt,current.executable,identity)
        except (OSError,ValueError,TypeError,AttributeError):
            return Delivery("identity_unavailable","Identitas aplikasi belum dapat diverifikasi.")
        if not _allowed(authorize):
            return Delivery("denied","Izin membuka aplikasi dicabut.")
        try:
            launch(current.executable)
        except (OSError,ValueError):
            return Delivery("delivery_uncertain","Permintaan mungkin terkirim; periksa sebelum mengulang.")
        if not _allowed(authorize):
            return Delivery("cancelled_after_dispatch","Izin dicabut setelah permintaan dikirim.")
        return Delivery("delivered_unverified","Permintaan membuka aplikasi dikirim; jendela belum terverifikasi.")

    from satou.control.desktop_input_lock_g7 import InputLockDenied, run_with_input_lock
    try:
        outcome=(run_with_input_lock if lock is None else lock)(locked)
    except InputLockDenied:
        return Delivery("desktop_busy","Kontrol desktop sedang tidak tersedia.")
    except Exception:
        return Delivery("delivery_uncertain","Status peluncuran belum pasti; jangan ulang otomatis.")
    return outcome if type(outcome) is Delivery else Delivery("desktop_busy","Kontrol desktop tidak tersedia.")
