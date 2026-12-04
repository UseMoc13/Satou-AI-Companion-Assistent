"""S12-B explicit, read-only hardware snapshots. No scheduling or model loads."""
from __future__ import annotations

import ctypes
import csv
import io
import os
import re
import shutil
import statistics
import subprocess
import time
from ctypes import wintypes

from satou.core.model_inventory import InventoryError, byte_count, rows

MIB = 1048576
MAX_GPUS = 16
GPU_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._()+/-]{0,119}\Z")


class MemoryStatus(ctypes.Structure):
    _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
                ("ullTotalPhys", ctypes.c_uint64), ("ullAvailPhys", ctypes.c_uint64),
                ("ullTotalPageFile", ctypes.c_uint64), ("ullAvailPageFile", ctypes.c_uint64),
                ("ullTotalVirtual", ctypes.c_uint64), ("ullAvailVirtual", ctypes.c_uint64),
                ("ullAvailExtendedVirtual", ctypes.c_uint64)]


def memory_values(total, available):
    total, available = byte_count(total), byte_count(available)
    if not total or available is None or available > total:
        return None
    return {"total_bytes": total, "available_bytes": available,
            "used_bytes": total - available}


def physical_memory():
    if os.name != "nt":
        return None
    try:
        status = MemoryStatus()
        status.dwLength = ctypes.sizeof(status)
        call = ctypes.WinDLL("kernel32", use_last_error=True).GlobalMemoryStatusEx
        call.argtypes = [ctypes.POINTER(MemoryStatus)]
        call.restype = wintypes.BOOL
        if call(ctypes.byref(status)):
            return memory_values(status.ullTotalPhys, status.ullAvailPhys)
    except (OSError, AttributeError):
        pass
    return None


def parse_uint(value):
    value = value.strip()
    return int(value) if re.fullmatch(r"[0-9]{1,9}", value) else None


def parse_gpus(output, *, memory_only=False):
    if not isinstance(output, str) or len(output) > 16384:
        return None
    parsed = []
    indexes = set()
    try:
        for fields in csv.reader(io.StringIO(output), strict=True):
            if len(fields) != (5 if memory_only else 6) or len(parsed) >= MAX_GPUS:
                return None
            if memory_only:
                fields.append("N/A")
            index, name, total, used, free, utilization = (v.strip() for v in fields)
            index = parse_uint(index)
            total, used, free = map(parse_uint, (total, used, free))
            utilization = parse_uint(utilization)
            if (index is None or index in indexes or not GPU_NAME.fullmatch(name)
                    or total == 0
                    or (total is not None and used is not None and used > total)
                    or (total is not None and free is not None and free > total)):
                return None
            # A driver may report N/A for individual memory counters. Preserve
            # available counters, never infer free from total-used (reserved
            # memory and WDDM accounting can differ).
            raw_memory = fields[2:5]
            if any(parse_uint(v) is None and v.strip().lower() not in
                   {"n/a", "[n/a]", "not supported", "[not supported]"}
                   for v in raw_memory):
                return None
            if total is not None and used is not None and free is not None and used + free > total + 2:
                return None
            indexes.add(index)
            parsed.append({"index": index, "name": name, "total_mib": total,
                           "used_mib": used, "free_mib": free,
                           "utilization_percent": utilization if utilization is not None
                           and utilization <= 100 else None})
    except csv.Error:
        return None
    return parsed or None


def find_nvidia_smi():
    """Prefer conventional Windows driver paths to ambiguous PATH aliases.

    Return only an executable path; never use a shell or search recursively.
    """
    if os.name == "nt":
        root = os.environ.get("SystemRoot", r"C:\Windows")
        program = os.environ.get("ProgramW6432") or os.environ.get(
            "ProgramFiles", r"C:\Program Files")
        candidates = []
        # A 32-bit Python on 64-bit Windows can use the native system alias.
        if ctypes.sizeof(ctypes.c_void_p) == 4 and os.environ.get("PROCESSOR_ARCHITEW6432"):
            candidates.append(os.path.join(root, "Sysnative", "nvidia-smi.exe"))
        candidates.extend((
            os.path.join(root, "System32", "nvidia-smi.exe"),
            os.path.join(program, "NVIDIA Corporation", "NVSMI", "nvidia-smi.exe"),
        ))
        for candidate in candidates:
            if os.path.isabs(candidate) and os.path.isfile(candidate):
                return candidate
        exe = shutil.which("nvidia-smi.exe")
    else:
        exe = shutil.which("nvidia-smi")
    return os.path.abspath(exe) if exe else None


def execution_error_status(exc):
    """Fixed diagnostic plus numeric OS error only; no raw exception/path."""
    code = getattr(exc, "winerror", None)
    if type(code) is int and 0 <= code <= 2**31 - 1:
        return f"execution_failed:winerror={code}"
    code = getattr(exc, "errno", None)
    if type(code) is int and 0 <= code <= 2**31 - 1:
        return f"execution_failed:errno={code}"
    return "execution_failed"


def query_nvidia(exe, *, memory_only=False):
    fields = "index,name,memory.total,memory.used,memory.free"
    if not memory_only:
        fields += ",utilization.gpu"
    command = [exe, "--query-gpu=" + fields, "--format=csv,noheader,nounits"]
    hidden = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    # Explicit executable and handles avoid shell alias resolution and
    # inheritance of the parent terminal stdin. If Windows rejects the
    # console-creation flag, retry once with normal process creation.
    flags = (hidden, 0) if hidden else (0,)
    for n, flag in enumerate(flags):
        try:
            result = subprocess.run(command, executable=exe, stdin=subprocess.DEVNULL,
                capture_output=True, text=True, encoding="utf-8-sig",
                errors="replace", timeout=5, check=False, shell=False,
                creationflags=flag)
        except subprocess.TimeoutExpired:
            return None, "timeout"
        except OSError as exc:
            if n + 1 < len(flags):
                continue
            return None, execution_error_status(exc)
        except subprocess.SubprocessError:
            return None, "execution_failed"
        if result.returncode != 0:
            return None, "query_failed"
        data = parse_gpus(result.stdout, memory_only=memory_only)
        return (data, "ok") if data is not None else (None, "invalid_output")
    return None, "execution_failed"


def nvidia_probe():
    exe = find_nvidia_smi()
    if not exe:
        return None, "executable_not_found"
    data, status = query_nvidia(exe)
    if data is not None:
        return data, ("ok" if all(g[k] is not None for g in data for k in
            ("total_mib", "used_mib", "free_mib", "utilization_percent")) else "partial")
    if status not in {"query_failed", "invalid_output"}:
        return None, status
    # Older drivers can reject a utilization field. Retry memory-only once.
    fallback, reason = query_nvidia(exe, memory_only=True)
    return (fallback, "memory_only") if fallback is not None else (None, reason)


def nvidia_gpus():
    """Compatibility wrapper for callers that only need data."""
    return nvidia_probe()[0]


def resident_snapshot(client):
    if client is None:
        return None
    try:
        active = rows(client.request("/api/ps"))
    except InventoryError:
        return None
    models = [{"model": name, "loaded_bytes": byte_count(row.get("size")),
               "vram_bytes": byte_count(row.get("size_vram"))}
              for name, row in active.items()]
    # Avoid counting the same model multiple times across configured roles.
    def total(field):
        values = [m[field] for m in models]
        return sum(values) if all(v is not None for v in values) else None
    return {"models": models, "loaded_bytes": total("loaded_bytes"),
            "reported_vram_bytes": total("vram_bytes")}


def snapshot(client, *, ram_probe=physical_memory, gpu_probe=None):
    # These measurements are sequential snapshots, not an atomic allocation map.
    ram = ram_probe()
    if gpu_probe is None:
        gpu, status = nvidia_probe()
    else:
        gpu = gpu_probe()
        status = "custom_probe" if gpu is not None else "unavailable"
    return {"logical_cpus": os.cpu_count(), "ram": ram, "nvidia": gpu,
            "nvidia_status": status, "ollama": resident_snapshot(client)}


def collect(client, count=5, interval=2, *, sample=snapshot, sleeper=time.sleep):
    if (type(count) is not int or not 1 <= count <= 30 or type(interval) is not int
            or not 1 <= interval <= 10 or count * interval > 120):
        raise ValueError("invalid_sample_window")
    result = []
    for i in range(count):
        if i:
            sleeper(interval)
        result.append(sample(client))
    return result


def stats(values):
    known = [v for v in values if v is not None]
    return {"valid_samples": len(known), "total_samples": len(values),
            "min": min(known) if known else None,
            "median": statistics.median(known) if known else None,
            "max": max(known) if known else None}


def summarize(samples):
    gpu_keys = sorted({(g["index"], g["name"]) for s in samples
                       for g in (s["nvidia"] or [])})
    gpu_rows = []
    for index, name in gpu_keys:
        rows_for_gpu = [next((g for g in (s["nvidia"] or [])
                             if (g["index"], g["name"]) == (index, name)), None)
                        for s in samples]
        gpu_rows.append({"index": index, "name": name,
            "free_mib": stats([g["free_mib"] if g else None for g in rows_for_gpu]),
            "used_mib": stats([g["used_mib"] if g else None for g in rows_for_gpu]),
            "utilization_percent": stats([g["utilization_percent"] if g else None for g in rows_for_gpu])})
    return {"ram_available_bytes": stats([s["ram"]["available_bytes"] if s["ram"] else None
                                          for s in samples]),
            "ollama_reported_vram_bytes": stats([s["ollama"]["reported_vram_bytes"]
                                                if s["ollama"] else None for s in samples]),
            "nvidia": gpu_rows}
