"""H41 default-browser delivery primitive used by the local H36 consent gateway.

The suite adapter calls this only after its typed/F8 local intent route and
current category authorization. Explicit browsers use the separate persisted
executable receipt path. This function is not exposed as a model tool and
accepts no model-supplied executable path. No arbitrary URLs, shell commands,
background automation or automatic retry.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import os
import subprocess
import sys

from satou.tools.ciae_application_preview_h41 import (
    BrowserPlan, discover_app_paths, resolve_app, preview_browser, url_for, app_candidate,
)


@dataclass(frozen=True)
class Delivery:
    status: str
    message: str


def _allowed(authorize):
    try:
        return authorize() is True
    except Exception:
        return False


def _identity(path):
    # Recheck the local file rather than trusting registry metadata. A file
    # identity is not a digital signature or publisher verification.
    p=Path(path)
    if not p.is_file() or p.is_symlink():
        raise ValueError("missing_executable")
    actual=p.resolve(strict=True)
    stat=actual.stat()
    return (str(actual).casefold(),stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns)


def _default_open(url):
    os.startfile(url)


def _explicit_open(path,url):
    from satou.tools.agent_desktop_suite_adapter_h36 import _local_env
    subprocess.Popen([path,url],shell=False,close_fds=True,env=_local_env())


def deliver(text, plan, *, authorize, approved_executable=None,
            inventory=discover_app_paths, identity=_identity,
            default_open=_default_open, explicit_open=_explicit_open,
            platform=None, lock=None):
    """Dispatch at most once, under live consent. Never claim page loaded.

    approved_executable is a trusted local receipt, NOT a model argument.
    Current code does not issue receipts or expose this function to Chat.
    A delivered request may have happened even if dispatch raised or
    authorization was revoked while the OS handled it.
    """
    if (sys.platform if platform is None else platform)!="win32":
        return Delivery("unsupported_platform","Navigasi ini hanya tersedia di Windows.")
    if type(plan) is not BrowserPlan or preview_browser(text)!=plan:
        return Delivery("intent_mismatch","Tujuan browser belum cocok dengan instruksi pengguna.")
    try:
        url=url_for(plan)
    except ValueError:
        return Delivery("invalid_destination","Tujuan browser tidak valid.")
    if not _allowed(authorize):
        return Delivery("denied","Izin navigasi browser belum aktif atau telah dicabut.")

    def locked():
        if not _allowed(authorize):
            return Delivery("denied","Izin navigasi browser telah dicabut.")
        path=None
        if plan.browser!="default":
            if type(approved_executable) is not str:
                return Delivery("approval_required","Browser pilihan belum memiliki identitas executable yang disetujui.")
            try:
                approved=app_candidate(plan.browser,approved_executable,"hkcu_app_paths")
                status,row=resolve_app(plan.browser,inventory())
                if status!="candidate" or row is None:
                    return Delivery(status,"Identitas browser belum ditemukan secara unik.")
                if row.executable.casefold()!=approved.executable.casefold():
                    return Delivery("identity_mismatch","Lokasi browser berubah; periksa kembali persetujuan.")
                path=row.executable
                first=identity(path)
                if not _allowed(authorize):
                    return Delivery("denied","Izin navigasi browser telah dicabut.")
                status,now=resolve_app(plan.browser,inventory())
                if status!="candidate" or now!=row or identity(path)!=first:
                    return Delivery("identity_mismatch","Identitas browser berubah sebelum navigasi.")
            except (OSError,ValueError,TypeError):
                return Delivery("identity_unavailable","Identitas browser tidak dapat diverifikasi.")
        if not _allowed(authorize):
            return Delivery("denied","Izin navigasi browser telah dicabut.")
        try:
            if path is None:
                default_open(url)
            else:
                explicit_open(path,url)
        except (OSError,ValueError):
            return Delivery("delivery_uncertain","Permintaan navigasi mungkin terkirim; periksa browser sebelum mengulang.")
        if not _allowed(authorize):
            return Delivery("cancelled_after_dispatch","Izin dicabut setelah permintaan dikirim. Browser mungkin sudah membuka tujuan.")
        return Delivery("delivered_unverified","Permintaan navigasi dikirim. Halaman dan profil aktif belum terverifikasi.")

    from satou.control.desktop_input_lock_g7 import InputLockDenied, run_with_input_lock
    if lock is None:
        lock=run_with_input_lock
    try:
        outcome=lock(locked)
    except InputLockDenied:
        return Delivery("desktop_busy","Kontrol desktop sedang tidak tersedia.")
    except Exception:
        # No automatic retry after a possible side effect.
        return Delivery("delivery_uncertain","Kontrol desktop tidak selesai; periksa browser sebelum mengulang.")
    if type(outcome) is not Delivery:
        return Delivery("desktop_busy","Kontrol desktop sedang tidak tersedia.")
    return outcome
