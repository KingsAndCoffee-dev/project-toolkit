"""Running something so that Stop really ends it: the program, everything it started, or the call to a model.

A job's thread says which Stopper it belongs to (using); whatever it then launches registers a way to be ended.
"""
from __future__ import annotations

import contextlib
import http.client
import io
import json
import os
import signal
import socket
import subprocess
import threading
import urllib.error
import urllib.request
from typing import Any, Callable, Iterator, Optional
from urllib.parse import urlparse

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_LOCAL = threading.local()


class Stopped(BaseException):
    """Not an Exception on purpose: a loop that shrugs off errors must not carry on after Stop."""


class Stopper:
    def __init__(self) -> None:
        self.stopped, self.ends, self.lock = False, [], threading.Lock()

    def add(self, end: Callable[[], None]) -> None:
        with self.lock:
            if not self.stopped:
                return self.ends.append(end)
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            end()  # Stop was pressed while it was starting

    def remove(self, end: Callable[[], None]) -> None:
        with self.lock:
            if end in self.ends:
                self.ends.remove(end)

    def stop(self) -> None:
        with self.lock:
            self.stopped, ends, self.ends = True, self.ends, []
        for end in ends:
            with contextlib.suppress(OSError, subprocess.SubprocessError):
                end()


def current() -> Optional[Stopper]:
    return getattr(_LOCAL, "stopper", None)


@contextlib.contextmanager
def using(stopper: Optional[Stopper]) -> Iterator[None]:
    before, _LOCAL.stopper = current(), stopper
    try:
        yield
    finally:
        _LOCAL.stopper = before


def check() -> None:
    stopper = current()
    if stopper and stopper.stopped:
        raise Stopped()


def _job_object(proc: subprocess.Popen) -> Optional[Callable[[], None]]:
    """Windows: put the program in a job, so everything it starts can be ended with it. None when that fails."""
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes

    class Basic(ctypes.Structure):
        _fields_ = [("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64), ("flags", wintypes.DWORD),
                    ("min_set", ctypes.c_size_t), ("max_set", ctypes.c_size_t), ("processes", wintypes.DWORD),
                    ("affinity", ctypes.c_size_t), ("priority", wintypes.DWORD), ("scheduling", wintypes.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [("basic", Basic), ("io", ctypes.c_uint64 * 6), ("process_memory", ctypes.c_size_t),
                    ("job_memory", ctypes.c_size_t), ("peak_process", ctypes.c_size_t), ("peak_job", ctypes.c_size_t)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.CreateJobObjectW(None, None)
    info = Extended()
    info.basic.flags = 0x2000  # ending the dashboard ends them too
    if not handle or not kernel.SetInformationJobObject(handle, 9, ctypes.byref(info), ctypes.sizeof(info)) \
            or not kernel.AssignProcessToJobObject(handle, int(proc._handle)):
        if handle:
            kernel.CloseHandle(handle)
        return None
    once = threading.Lock()

    def end() -> None:
        if once.acquire(blocking=False):
            kernel.TerminateJobObject(handle, 1)
            kernel.CloseHandle(handle)

    return end


def tree(proc: subprocess.Popen) -> Callable[[], None]:
    """A way to end this program and all it started. Call right after starting it (POSIX: in a new session)."""
    job = _job_object(proc)
    if job:
        return job

    def end() -> None:
        if os.name == "nt":
            if proc.poll() is None:
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, timeout=30,
                               creationflags=NO_WINDOW)
        else:
            with contextlib.suppress(OSError):
                os.killpg(proc.pid, signal.SIGKILL)

    return end


def run(command: list, input: Optional[str] = None, timeout: Optional[float] = None, **options: Any) -> subprocess.CompletedProcess:
    """subprocess.run, except that inside a job Stop ends the whole family."""
    stopper = current()
    if stopper is None:
        return subprocess.run(command, input=input, timeout=timeout, **options)
    check()
    if options.pop("capture_output", False):
        options.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if input is not None:
        options["stdin"] = subprocess.PIPE
    if os.name != "nt":
        options["start_new_session"] = True
    proc = subprocess.Popen(command, **options)
    end = tree(proc)
    stopper.add(end)
    try:
        out, err = proc.communicate(input, timeout=timeout)
    except subprocess.TimeoutExpired:
        end()
        with contextlib.suppress(subprocess.TimeoutExpired):
            proc.communicate(timeout=10)  # something that escaped may still hold the pipe: do not wait on it
        raise
    finally:
        stopper.remove(end)
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            end()  # anything left behind
    check()
    return subprocess.CompletedProcess(command, proc.returncode, out, err)


def post_json(url: str, body: bytes, timeout: float) -> Any:
    """POST to a model on this computer. Inside a job, Stop hangs up, which makes the model server give up."""
    headers = {"Content-Type": "application/json"}
    stopper = current()
    if stopper is None:
        request = urllib.request.Request(url, data=body, headers=headers)
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=timeout) as response:
            return json.load(response)
    check()
    where = urlparse(url)
    link = http.client.HTTPConnection(where.hostname, where.port, timeout=timeout)
    link.connect()
    line = link.sock

    def hang_up() -> None:
        with contextlib.suppress(OSError):
            line.shutdown(socket.SHUT_RDWR)
        with contextlib.suppress(OSError):
            socket.close(line.detach())  # closing the handle is what wakes a waiting read on Windows

    stopper.add(hang_up)
    try:
        link.request("POST", where.path, body, headers)
        response = link.getresponse()
        data = response.read()
    except (OSError, http.client.HTTPException, ValueError, AttributeError):
        check()
        raise
    finally:
        stopper.remove(hang_up)
        link.close()
    check()
    if response.status >= 400:
        raise urllib.error.HTTPError(url, response.status, response.reason, response.headers, io.BytesIO(data))
    return json.loads(data)
