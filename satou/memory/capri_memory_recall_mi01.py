"""MI-01: explicit, owner-approved manual memory recall, strictly local.

This is a separate read-only retrieval route, not auto-extraction, global
memory merging, model context injection, or a cloud consent change.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import re
import sqlite3

from satou.memory.capri_manual_consent_h39ne1e7k import valid_subject
from satou.memory.capri_fact_validation_c3a import review_memory_candidate, _preference_polarity
from satou.memory.capri_memory_audit_c3c import _age_bucket, _open_readonly, _table_status
from satou.memory.memory_consent import no_memory_requested

_MAX_SCAN=256
_MAX_RESULTS=4
_LABELS={"project":"proyek","preference":"preferensi","activity":"aktivitas"}
_CATEGORY={"proyek":"project","projek":"project","project":"project",
           "preferensi":"preference","kesukaan":"preference","aktivitas":"activity","kegiatan":"activity"}
_PREFIX=re.compile(r"^(?:capri[, ]+)?(?:apa yang (?:kamu|kau) ingat dari memori capri|"
                   r"apa isi memori capri|(?:tolong )?(?:cek|baca|ingat kembali) memori capri)"
                   r"(?: (?:tentang|mengenai) ([\w .,'’()-]{1,100}))?[?!. ]*$",re.I)
_STOP={"aku","saya","kamu","capri","yang","dan","atau","itu","ini","tentang",
       "mengenai","apa","dari","dengan","suka","tidak","lagi","punya","ku"}
def _words(text):
    return {w for w in re.findall(r"\w+",text.casefold()) if len(w)>2 and w not in _STOP}

def parse_request(text):
    if type(text) is not str or not 1<=len(text)<=180 or any(ord(ch)<32 for ch in text):
        return None
    m=_PREFIX.fullmatch(" ".join(text.strip().split()))
    if not m or no_memory_requested(text):
        return None
    topic=(m.group(1) or "").strip(" .!?").casefold()
    parts=topic.split(maxsplit=1)
    kind=_CATEGORY.get(parts[0]) if parts else None
    target=parts[1] if kind and len(parts)>1 else "" if kind else topic
    return kind,target

def _safe_path(path):
    # A junction or symlink parent can redirect the fixed database filename.
    for parent in (path,*path.parents):
        if parent.is_symlink() or getattr(parent,"is_junction",lambda:False)():
            return False
    return True

def read_manual_records(base):
    """Bounded read-only scan; absent DB is empty, incomplete scan fails closed."""
    base=Path(base).absolute()
    if not _safe_path(base/"capri_manual_context.db"):
        raise ValueError("unsafe_source")
    conn=_open_readonly(base,"capri_manual_context.db")
    if conn is None:
        return []
    try:
        if _table_status(conn,"capri_manual_facts")!="ok":
            raise ValueError("missing_table")
        rows=conn.execute(
            "SELECT kind,subject,updated_at FROM capri_manual_facts "
            "ORDER BY updated_at DESC,id ASC LIMIT ?",(_MAX_SCAN+1,)).fetchall()
    finally:
        conn.close()
    if len(rows)>_MAX_SCAN:
        raise ValueError("incomplete_scan")
    if any(k not in _LABELS or not valid_subject(s) for k,s,_ in rows):
        raise ValueError("invalid_record")
    return rows

def select_records(rows,kind,target,*,now=None):
    now=now or datetime.now(timezone.utc)
    words=_words(target)
    if target and not words:
        return [],0
    polarity={}
    for k,s,_ in rows:
        if k=="preference":
            p=_preference_polarity(s)
            if p:
                polarity.setdefault(p[0],set()).add(p[1])
    conflicts={name for name,flags in polarity.items() if len(flags)>1}
    ranked=[]
    seen=set()
    blocked=0
    for k,s,updated in rows:
        if kind is not None and k!=kind:
            continue
        overlap=words&_words(s)
        if words and not words.issubset(_words(s)):
            continue
        norm=(k," ".join(s.casefold().split()).strip(" .!?"))
        if norm in seen:
            continue
        seen.add(norm)
        p=_preference_polarity(s) if k=="preference" else None
        if (p and p[0] in conflicts) or review_memory_candidate(k,s).blocked:
            blocked+=1
            continue
        age=_age_bucket(updated,now)
        ranked.append((len(overlap),age,k,s))
    # Recency labels describe record updates, not factual validity.
    ranked.sort(key=lambda row:-row[0])
    return [(k,s,age) for _,age,k,s in ranked[:_MAX_RESULTS]],blocked

def recall_reply(ai,text):
    """None means unrecognized. Recognized request never goes to a model."""
    if getattr(getattr(ai,"settings",None),"character_id","")!="capri":
        return None
    parsed=parse_request(text)
    if parsed is None:
        return None
    settings=ai.settings
    if not getattr(settings,"companion_enabled",True) or not getattr(settings,"companion_memory",True):
        return "Memori companion sedang nonaktif. Aku tidak membaca catatan."
    try:
        rows=read_manual_records(settings.data_dir)
        records,blocked=select_records(rows,*parsed)
    except (OSError,ValueError,TypeError,AttributeError,sqlite3.Error):
        return "Memori Capri belum dapat kubaca dengan aman. Coba periksa Settings > Capri Memory."
    if not records:
        answer="Aku belum menemukan catatan manual Capri yang sesuai."
    else:
        lines=[]
        for kind,subject,age in records:
            suffix={"older_90d":" (diperbarui ≥90 hari lalu; perlu cek ulang)",
                    "unknown":" (usia catatan tidak diketahui)",
                    "future":" (tanggal pembaruan perlu diperiksa)"}.get(age,"")
            lines.append(f"{_LABELS[kind].capitalize()}: {subject}{suffix}")
        answer="Ini yang kamu konfirmasi di memori lokal Capri: "+"; ".join(lines)+"."
        answer+=" Ini catatanmu, bukan fakta yang sudah kuverifikasi secara independen."
    if blocked:
        answer+=" Ada catatan yang perlu ditinjau atau dikoreksi di Settings > Capri Memory."
    return answer
