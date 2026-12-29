from __future__ import annotations

import csv
import io
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import resource
except ImportError:  # Windows
    resource = None  # type: ignore


def find_llama_binary(name: str, extra_dirs: Optional[List[Path]] = None) -> str:
    """Locate llama-server / llama-completion across macOS, Linux, and Windows (.exe)."""
    candidates = [name + ".exe", name] if sys.platform == "win32" else [name]
    for cand in candidates:
        found = shutil.which(cand)
        if found:
            return found
    if extra_dirs:
        for d in extra_dirs:
            for cand in candidates:
                p = d / cand
                if p.exists():
                    return str(p)
    return candidates[0]


def get_self_cpu_and_rss_mb() -> Dict[str, float]:
    """Return current process CPU seconds and peak/working RSS in MB across macOS, Linux, Windows."""
    if sys.platform == "win32":
        rss_mb = _windows_self_rss_mb()
        return {"cpu_sec": round(time.process_time(), 2), "rss_mb": round(rss_mb, 1)}
    if resource is None:
        return {"cpu_sec": round(time.process_time(), 2), "rss_mb": 0.0}
    ru = resource.getrusage(resource.RUSAGE_SELF)
    cpu_sec = ru.ru_utime + ru.ru_stime
    # macOS reports ru_maxrss in bytes; Linux reports kilobytes
    divisor = (1024 * 1024) if sys.platform == "darwin" else 1024
    return {"cpu_sec": round(cpu_sec, 2), "rss_mb": round(ru.ru_maxrss / divisor, 1)}


def _windows_self_rss_mb() -> float:
    try:
        import ctypes

        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_ulong),
                ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        pmc = PROCESS_MEMORY_COUNTERS()
        pmc.cb = ctypes.sizeof(pmc)
        handle = ctypes.windll.kernel32.GetCurrentProcess()
        if ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(pmc), pmc.cb):
            return pmc.PeakWorkingSetSize / (1024 * 1024)
    except Exception:
        pass
    return 0.0


def sample_proc_utilization(pids: List[int]) -> Dict[str, float]:
    """Sample combined CPU% and RSS MB for a list of PIDs on macOS, Linux, or Windows."""
    if sys.platform == "win32":
        return _sample_windows_pids(pids)
    total_cpu = 0.0
    total_rss = 0.0
    for pid in pids:
        if pid <= 0:
            continue
        try:
            out = subprocess.check_output(
                ["ps", "-o", "%cpu=,rss=", "-p", str(pid)],
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip()
            if out:
                parts = out.split()
                total_cpu += float(parts[0])
                total_rss += float(parts[1]) / 1024.0
        except Exception:
            pass
    return {"cpu_pct": round(total_cpu, 1), "rss_mb": round(total_rss, 1)}


def _sample_windows_pids(pids: List[int]) -> Dict[str, float]:
    total_rss = 0.0
    for pid in pids:
        if pid <= 0:
            continue
        try:
            out = subprocess.check_output(
                ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip()
            for row in csv.reader(io.StringIO(out)):
                if len(row) >= 5:
                    kb = "".join(ch for ch in row[4] if ch.isdigit())
                    if kb:
                        total_rss += int(kb) / 1024.0
        except Exception:
            pass
    return {"cpu_pct": 0.0, "rss_mb": round(total_rss, 1)}


def os_label() -> str:
    if sys.platform == "darwin":
        return "macos"
    if sys.platform.startswith("linux"):
        return "linux"
    if sys.platform == "win32":
        return "windows"
    return sys.platform
