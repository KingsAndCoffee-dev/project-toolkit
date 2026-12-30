"""Let the local models use the graphics card fully, ease them off when it runs hot, and switch them off.

NVIDIA cards are read with nvidia-smi, AMD cards with the driver's own library (atiadlxx.dll).
Only model runners (llama-server, ollama, LM Studio's lms) are ever slowed or stopped; games and other apps are left alone.
Slowing is a duty cycle: a runner is frozen for part of each second and always woken again, so its answer is late, not lost.
"""
from __future__ import annotations

import atexit
import ctypes
import json
import subprocess
import time
from pathlib import Path
from typing import Any, Callable, Dict, List

RUNNERS = ("llama-server", "ollama", "lms")
LIMIT = 100  # percent of the card; full use unless the person sets less
WARM, HOT = 80, 8  # ease off from WARM degrees C; at WARM + HOT run as little as allowed
MAX_FREEZE = 0.8  # seconds in each 1 second cycle
FLOOR = 1.0 - MAX_FREEZE
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def settings(home: Path) -> Dict[str, Any]:
    try:
        saved = json.loads((home / "gpu.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = {}
    limit = saved.get("limit", LIMIT) if "temp" in saved else LIMIT  # a limit saved before heat control is dropped
    return {"limit": min(100, max(10, int(limit))), "temp": min(90, max(60, int(saved.get("temp", WARM)))),
            "off": bool(saved.get("off"))}


def change(home: Path, off: Any = None, limit: Any = None, temp: Any = None) -> Dict[str, Any]:
    now = settings(home)
    if off is not None:
        now["off"] = off is True
    if limit is not None:
        now["limit"] = min(100, max(10, int(limit)))
    if temp is not None:
        now["temp"] = min(90, max(60, int(temp)))
    home.mkdir(parents=True, exist_ok=True)
    (home / "gpu.json").write_text(json.dumps(now), encoding="utf-8")
    return now


def _smi(query: str) -> List[str]:
    try:
        out = subprocess.run(["nvidia-smi", query, "--format=csv,noheader,nounits"], capture_output=True, text=True,
                             timeout=5, creationflags=_NO_WINDOW).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return [line.strip() for line in out.splitlines() if line.strip()]


class _Sensor(ctypes.Structure):
    _fields_ = [("supported", ctypes.c_int), ("value", ctypes.c_int)]


class _Log(ctypes.Structure):
    _fields_ = [("size", ctypes.c_int), ("sensors", _Sensor * 256)]


_amd: Any = None  # (library, context) once opened, False when there is no AMD driver


def _amd_open() -> Any:
    try:
        adl = ctypes.WinDLL("atiadlxx.dll")
        libc = ctypes.cdll.msvcrt
        libc.malloc.restype, libc.malloc.argtypes = ctypes.c_void_p, [ctypes.c_size_t]
        alloc = ctypes.WINFUNCTYPE(ctypes.c_void_p, ctypes.c_int)(lambda size: libc.malloc(size))
        context = ctypes.c_void_p()
        if adl.ADL2_Main_Control_Create(alloc, 1, ctypes.byref(context)):
            return False
        adl._alloc = alloc  # the driver keeps calling it, so it must stay alive
        return adl, context
    except (OSError, AttributeError):
        return False


def _amd_read(sensor: int) -> int | None:
    """Highest reading of one sensor over the AMD adapters (8 = edge temperature, 19 = load)."""
    global _amd
    if _amd is None:
        _amd = _amd_open()
    if not _amd:
        return None
    adl, context = _amd
    count, seen = ctypes.c_int(), []
    adl.ADL2_Adapter_NumberOfAdapters_Get(context, ctypes.byref(count))
    for index in range(count.value):
        log = _Log()
        log.size = ctypes.sizeof(log)
        if not adl.ADL2_New_QueryPMLogData_Get(context, index, ctypes.byref(log)) and log.sensors[sensor].supported:
            seen.append(log.sensors[sensor].value)
    return max(seen) if seen else None


def _reading(query: str, amd_sensor: int) -> int | None:
    lines = _smi(f"--query-gpu={query}")
    if lines:
        return max((int(line) for line in lines if line.isdigit()), default=None)
    return _amd_read(amd_sensor)


def usage() -> int | None:
    return _reading("utilization.gpu", 19)


def temperature() -> int | None:
    return _reading("temperature.gpu", 8)


def runners() -> List[int]:
    """Process ids of model programs that are on the graphics card right now."""
    found = []
    for line in _smi("--query-compute-apps=pid,process_name"):
        pid, _, name = line.partition(",")
        if name.strip().replace("\\", "/").rsplit("/", 1)[-1].lower().removesuffix(".exe") in RUNNERS:
            found.append(int(pid))
    if found or _smi("--query-gpu=name"):
        return found
    # No nvidia-smi: AMD does not say who is on the card, so take the program that does the model work.
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq llama-server.exe", "/FO", "CSV", "/NH"],
                             capture_output=True, text=True, timeout=5, creationflags=_NO_WINDOW).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return [int(row.split('","')[1]) for row in out.splitlines() if row.startswith('"llama-server')]


def _each(pids: List[int], access: int, call: Callable[[int], Any]) -> None:
    kernel = ctypes.windll.kernel32
    kernel.OpenProcess.restype = ctypes.c_void_p
    for pid in pids:
        handle = kernel.OpenProcess(access, False, pid)
        if handle:
            try:
                call(ctypes.c_void_p(handle))
            finally:
                kernel.CloseHandle(ctypes.c_void_p(handle))


def freeze(pids: List[int]) -> None:
    _each(pids, 0x0800, ctypes.windll.ntdll.NtSuspendProcess)


def wake(pids: List[int]) -> None:
    _each(pids, 0x0800, ctypes.windll.ntdll.NtResumeProcess)


def stop(pids: List[int]) -> None:
    _each(pids, 0x0001, lambda handle: ctypes.windll.kernel32.TerminateProcess(handle, 1))


class Guard:
    def __init__(self, home: Path, usage=usage, runners=runners, freeze=freeze, wake=wake, stop=stop, sleep=time.sleep,
                 temp=temperature):
        self.home, self.usage, self.runners, self.sleep, self.temp = home, usage, runners, sleep, temp
        self.freeze, self.wake, self.stop = freeze, wake, stop
        self.run_share, self.load_share, self.heat_share = 1.0, 1.0, 1.0
        self.now, self.degrees, self.slowed = None, None, False

    def _reset(self) -> None:
        self.run_share, self.load_share, self.heat_share, self.slowed = 1.0, 1.0, 1.0, False

    def _heat(self, warm: int) -> None:
        """Lower the share while the card is warm, raise it again once it has cooled a few degrees."""
        self.degrees = self.temp()
        if self.degrees is None:
            self.heat_share = 1.0
        elif self.degrees >= warm + HOT:
            self.heat_share = FLOOR
        elif self.degrees >= warm:
            self.heat_share = max(FLOOR, round(self.heat_share - 0.1, 2))
        elif self.degrees < warm - 4:
            self.heat_share = min(1.0, round(self.heat_share + 0.1, 2))

    def step(self) -> float:
        """One cycle. Returns how many seconds to wait before the next."""
        want = settings(self.home)
        self._heat(want["temp"])
        if want["off"]:
            self.now = self.usage()
            self.stop(self.runners())
            self._reset()
            return 1.0
        if self.load_share >= 1.0:
            self.now = self.usage()
            over = self.now is not None and self.now > want["limit"]
            if not over and self.heat_share >= 1.0:
                self._reset()
                return 1.0
        pids = self.runners()
        if not pids:  # something else is using or heating the card: not ours to touch
            self.now = self.usage()
            self._reset()
            return 2.0
        if self.load_share >= 1.0 and self.now is not None and self.now > want["limit"]:
            self.load_share = max(FLOOR, want["limit"] / self.now)
        self.run_share = min(self.load_share, self.heat_share)
        if self.run_share >= 1.0:
            self._reset()
            return 1.0
        self.slowed = True
        frozen, running = 1.0 - self.run_share, self.run_share
        self.freeze(pids)
        try:
            idle = self._measure(frozen)
        finally:
            self.wake(pids)
        busy = self._measure(running)
        self.now = round(idle * frozen + busy * running)  # the whole second, not only the busy part
        if want["limit"] < 100:
            self.load_share = min(1.0, max(FLOOR, running * want["limit"] / max(self.now, 1)))
        else:
            self.load_share = 1.0
        return 0.0

    def _measure(self, seconds: float) -> int:
        self.sleep(seconds / 2)
        seen = self.usage() or 0
        self.sleep(seconds / 2)
        return seen

    def status(self) -> Dict[str, Any]:
        return {**settings(self.home), "usage": self.now, "degrees": self.degrees, "slowed": self.slowed}

    def forever(self) -> None:
        atexit.register(lambda: self.wake(self.runners()))
        self.wake(self.runners())  # in case an earlier run ended mid-freeze
        while True:
            try:
                wait = self.step()
            except Exception:  # the guard must not die quietly
                wait = 5.0
            self.sleep(wait)
