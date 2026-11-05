"""Explicit, allowlisted PC commands. No arbitrary shell execution."""
from pathlib import Path
import os
import subprocess
import sys
import webbrowser
from urllib.parse import urlparse

ALLOWED_APPS = {
    'notepad': ['notepad.exe'],
    'calculator': ['calc.exe'],
    'explorer': ['explorer.exe'],
}

def open_website(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {'http','https'} or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('URL harus http(s) dengan hostname valid, tanpa kredensial')
    webbrowser.open(url)
    return f'Membuka browser: {url}'

def open_app(name: str) -> str:
    if sys.platform != 'win32':
        raise OSError('Fitur membuka aplikasi hanya tersedia di Windows')
    command = ALLOWED_APPS.get(name.lower())
    if not command:
        raise ValueError('Aplikasi belum diizinkan: ' + name)
    subprocess.Popen(command, shell=False)
    return 'Menjalankan ' + name

def read_text(path: str, workspace: Path) -> str:
    workspace = workspace.resolve()
    candidate = (workspace / path).resolve()
    if not candidate.is_relative_to(workspace) or not candidate.is_file():
        raise ValueError('File harus berada di dalam workspace dan sudah ada')
    if candidate.suffix.lower() not in {'.txt','.md','.py','.json','.csv','.log'}:
        raise ValueError('Jenis file tidak diizinkan')
    if candidate.stat().st_size > 256_000:
        raise ValueError('File terlalu besar (batas 256 KB)')
    return candidate.read_text(encoding='utf-8')
