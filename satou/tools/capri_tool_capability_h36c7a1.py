"""H36-C7A.1: local capability answers from registered tool contracts.

Metadata is not a runtime probe, consent receipt, or permission to execute.
Only bounded capability questions are intercepted; ordinary chat is unchanged.
"""
from __future__ import annotations

import re

from satou.tools.agent_desktop_readonly_h36 import capri_agent_desktop_enabled
from satou.tools.registry import describe_registered_contracts
from satou.tools.agent_desktop_suite_catalog_h36 import SPECS as SUITE_SPECS, GROUPS as SUITE_GROUPS, explanation as suite_explanation

_REQUEST_ID = re.compile(r"chat-[A-Za-z0-9_-]{1,40}")
_OVERVIEW = frozenset({
    "apa saja yang bisa kamu lakukan di komputerku",
    "apa saja yang bisa kamu lakukan di komputer saya",
    "apa saja kemampuan agent desktop",
    "apa saja tool yang tersedia",
    "tool apa saja yang tersedia",
    "apa saja tool capri",
    "apa kemampuan agent desktop",
    "what tools can you use",
})
_QUESTION = re.compile(
    r"(?:apa fungsi(?: tool)?|apa itu(?: tool)?|jelaskan fungsi(?: tool)?|"
    r"what is|what does) ([a-z][a-z0-9_]{0,79})(?: do)?"
)
_LABELS = {
    "os": "sistem operasi", "release": "versi OS", "python": "versi Python",
    "architecture": "arsitektur komputer", "ready": "kesiapan",
    "reason": "kode alasan", "ok": "status keberhasilan",
    "element_count": "jumlah elemen UI", "files": "daftar nama berkas",
    "truncated": "indikator pemotongan daftar", "path": "path relatif",
    "content": "isi teks", "app_count": "jumlah aplikasi GUI",
    "window_count": "jumlah jendela",
}
_NAV = "pc_control"


def _question(text: object) -> str | None:
    if (type(text) is not str or not 8 <= len(text) <= 140
            or text != text.strip()
            or any(ord(c) < 32 or ord(c) > 126 for c in text)):
        return None
    candidate = text.casefold()
    if candidate.endswith(("?", ".", "!")):
        candidate = candidate[:-1]
    if candidate.startswith("capri, "):
        candidate = candidate[7:]
    if candidate in _OVERVIEW:
        return "overview"
    found = _QUESTION.fullmatch(candidate)
    if found:
        name = found.group(1)
        # Unknown ordinary words are not capability questions.
        if "_" in name:
            return name
    return None


def capability_answer(settings, request_id: object, text: object, *,
                      trusted_gui: bool, research: bool) -> str | None:
    if (trusted_gui is not True or research is not False
            or getattr(settings, "character_id", "") != "capri"
            or type(request_id) is not str
            or _REQUEST_ID.fullmatch(request_id) is None
            or request_id.startswith(("chat-ws-", "chat-voice-"))):
        return None
    target = _question(text)
    if target is None:
        return None

    known = {c.tool_id: c for c in describe_registered_contracts(
        enable_agent_desktop=True, enable_inventory=True)}
    assistant_on = getattr(settings, "assistant_enabled", False) is True
    desktop_on = capri_agent_desktop_enabled(settings)
    active = {c.tool_id for c in describe_registered_contracts(
        enable_agent_desktop=desktop_on, enable_inventory=desktop_on)} if assistant_on else set()

    if target in SUITE_SPECS:
        answer = suite_explanation(target)
        from satou.tools.capri_local_tool_consent_h36c7b import granted, group_granted
        return answer + (" Izin tersimpan aktif." if granted(settings, target) else " Izin belum aktif pada konfigurasi ini.")
    if target == "overview":
        lines = ["Ini kemampuan tool lokal yang terdaftar di Capri:"]
        for name, contract in known.items():
            state = "tersedia dengan izin" if name in active else "nonaktif pada konfigurasi ini"
            lines.append("- " + chr(96) + name + chr(96) + ": " +
                         contract.description + " (" + state + ").")
        from satou.tools.capri_local_tool_consent_h36c7b import granted, group_granted
        lines.append("\nAgent Desktop Suite — izin per kategori di PC Control:")
        for group in SUITE_GROUPS:
            group_specs = [spec for spec in SUITE_SPECS.values() if spec.group == group]
            state = "izin aktif" if (group_granted(settings, group) if group == "voice" else group_specs and granted(settings, group_specs[0].tool_id)) else "izin belum aktif"
            lines.append(group + " (" + state + "):")
            if group == "voice":
                lines.append("- Perintah suara setelah review transkrip F8; izin tool tetap berlaku.")
            for spec in group_specs:
                lines.append("- " + chr(96) + spec.tool_id + chr(96) + ": " + spec.description + ".")
        lines.extend([
            "- " + chr(96) + _NAV + chr(96) +
            ": navigasi Settings PC Control; bukan izin fokus atau klik.",
            "Fokus Notepad memakai gateway aksi terpisah. "
            "Kontrol aplikasi umum belum terintegrasi penuh.",
            "Daftar ini bukan pemeriksaan runtime dan bukan izin menjalankan tool.",
        ])
        return "\n".join(lines)
    if target == _NAV:
        return ("Tool " + chr(96) + _NAV + chr(96) +
                " membuka pengaturan PC Control melalui jalur yang tersedia. "
                "Bukan eksekusi klik, fokus jendela, atau izin mengontrol PC. "
                "Aksi PC membutuhkan persetujuan terpisah.")
    contract = known.get(target)
    if contract is None:
        # Ordinary programming identifiers (e.g. read_csv) are not Capri tools.
        if " tool " not in text.casefold() and not target.startswith("agent_desktop_"):
            return None
        # Do not echo arbitrary user text or invent a capability.
        return ("ID tersebut tidak terdaftar dalam registry tool lokal Capri. "
                "Aku tidak bisa memastikan fungsinya sebagai tool Capri.")
    fields = contract.result_schema.get("properties", {})
    labels = [(_LABELS.get(key) or chr(96) + key + chr(96)) for key in fields]
    state = ("Tersedia pada konfigurasi ini; izin eksekusi tetap berlaku."
             if target in active else
             "Tool terdaftar, tetapi nonaktif pada konfigurasi ini.")
    answer = ("Tool " + chr(96) + contract.tool_id + chr(96) + ": " +
              contract.description + ".\n"
              "Hasil yang didefinisikan: " + ", ".join(labels) + ".\n"
              "Parameter: " + contract.parameter_summary + ".\n" + state)
    if target == "system_status":
        answer += ("\nTidak mengukur koneksi internet, kapasitas disk, "
                   "atau proses yang berjalan.")
    return answer + "\nIni penjelasan lokal, bukan hasil eksekusi tool."
