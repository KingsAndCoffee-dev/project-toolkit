#!/usr/bin/env python3
"""WEB GET: one polite, read-only fetch, shared by every chat and job on this PC.

CONTACTS: only the hosts the caller names (researcher.py names three), over https, with GET.

GitHub allows 10 searches a minute without a key and answers 403 after that, so requests are spaced across processes
(a small state file under the shared folder), a refusal is waited out using the server's own Retry-After or reset time,
and a request is tried at most three times. What still fails is raised, with the reason. Stdlib only.
"""

from __future__ import annotations

import contextlib
import email
import json
import os
import socket
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

MAX_BYTES = 400_000
TIMEOUT = 12
TRIES = 3
GAP = {"api.github.com": 6.5, "export.arxiv.org": 3.5}  # seconds between requests: 10 a minute; 1 per 3 seconds
AGENT = "royal-roast-toolkit"  # a generic name: no contact details, no project names
ACCEPT = "application/json, application/atom+xml"


class Down(Exception):
    """The site did not give an answer, and why."""


def shared_dir() -> Path:
    """One folder for the whole PC: request spacing, cached answers and the find catalogue outlive any one project."""
    return Path(os.environ.get("TOOLKIT_SHARED_DIR") or Path.home() / ".dsm-orchestrator" / "shared")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # a redirect could leave the allowed hosts
        return None


def _curl(url: str) -> tuple[int, dict, bytes]:
    curl = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "curl.exe")
    got = subprocess.run([curl, "-sS", "-i", "--http1.1", "--proto", "=https", "--max-time", str(TIMEOUT), "--max-filesize", str(MAX_BYTES), "-A", AGENT,
                          "-H", "Accept: " + ACCEPT, url], capture_output=True, timeout=TIMEOUT + 3)
    if got.returncode != 0:
        raise Down("timed out" if got.returncode == 28 else f"no connection (curl {got.returncode})")
    head, _, body = got.stdout.partition(b"\r\n\r\n")
    while (head.split(b" ", 2) + [b"", b""])[1][:1] == b"1" or b"onnection established" in head[:80]:  # interim answers
        head, _, body = body.partition(b"\r\n\r\n")
    first, _, rest = head.partition(b"\r\n")
    return int(first.split()[1]), {k.lower(): v for k, v in email.message_from_bytes(rest).items()}, body


def send(url: str) -> tuple[int, dict, bytes]:
    """One request: status, headers, body. Certificates are always verified."""
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": ACCEPT})
    try:
        with urllib.request.build_opener(NoRedirect).open(req, timeout=TIMEOUT) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as exc:
        return exc.code, {k.lower(): v for k, v in (exc.headers or {}).items()}, b""
    except urllib.error.URLError as exc:
        if os.name == "nt" and isinstance(exc.reason, ssl.SSLCertVerificationError):
            return _curl(url)  # Python can't complete some chains that Windows can (GitHub's, for one); curl verifies too
        raise Down("timed out" if isinstance(exc.reason, socket.timeout) else f"no connection ({type(exc.reason).__name__})") from None
    except (TimeoutError, OSError) as exc:
        raise Down("timed out" if isinstance(exc, TimeoutError) else type(exc).__name__) from None


@contextlib.contextmanager
def locked(name: str):
    """The shared folder, held by one process at a time."""
    folder = shared_dir()
    folder.mkdir(parents=True, exist_ok=True)
    lock = folder / f"{name}.lock"
    for _ in range(200):
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
            break
        except OSError:  # held (Windows may say PermissionError); a crashed holder is ignored after 10 seconds
            try:
                if time.time() - lock.stat().st_mtime > 10:
                    lock.unlink()
            except OSError:
                pass
            time.sleep(0.05)
    else:
        raise Down("other searches are holding the queue")
    try:
        yield folder
    finally:
        lock.unlink(missing_ok=True)


def _slots(change) -> float:
    """Read and change the shared 'next allowed time' table."""
    with locked("web") as folder:
        table = folder / "web-slots.json"
        try:
            slots = json.loads(table.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            slots = {}
        result = change(slots)
        table.write_text(json.dumps(slots), encoding="utf-8")
        return result


def take_turn(host: str, deadline: float) -> None:
    def change(slots: dict) -> float:
        slot = max(time.time(), float(slots.get(host, 0)))
        if slot <= deadline:
            slots[host] = slot + GAP.get(host, 0.5)
        return slot
    slot = _slots(change)
    if slot > deadline:
        raise Down("rate limit: its queue is longer than this search may wait")
    time.sleep(max(0, slot - time.time()))


def refused_until(status: int, headers: dict, attempt: int) -> float:
    """When to ask again: the server's own word first, then a doubling wait."""
    now = time.time()
    after = headers.get("retry-after", "")
    if after.isdigit():
        return now + int(after) + 1
    if headers.get("x-ratelimit-remaining") == "0" and headers.get("x-ratelimit-reset", "").isdigit():
        return min(max(now, float(headers["x-ratelimit-reset"])) + 1, now + 3600)
    return now + (15 if status in (403, 429) else 2) * 2 ** attempt


def get(url: str, hosts: set[str], wait: float = 75) -> bytes:
    """The body of an allowed page, or Down/ValueError. `wait` is the longest this may take, waiting included."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in hosts:
        raise ValueError("not an allowed address")
    deadline, why = time.time() + wait, "no answer"
    for attempt in range(TRIES):
        try:
            take_turn(parts.hostname, deadline)
        except Down as exc:
            raise Down(f"{why}; {exc}" if attempt else str(exc)) from None
        try:
            status, headers, body = send(url)
        except Down as exc:
            why, again = str(exc), time.time() + 2 * 2 ** attempt
        else:
            if status == 200:
                if len(body) > MAX_BYTES:
                    raise ValueError("answer too large")
                return body
            limited = status == 429 or (status == 403 and (headers.get("x-ratelimit-remaining") == "0" or "retry-after" in headers))
            why = f"HTTP {status}" + (" rate limit" if limited else "")
            if not limited and status < 500:
                raise Down(why)  # asking again would get the same answer
            again = refused_until(status, headers, attempt)
        # Every process waits, not just this one: a second one asking now would be refused too.
        _slots(lambda slots, until=again: slots.__setitem__(parts.hostname, max(until, float(slots.get(parts.hostname, 0)))) or 0.0)
    raise Down(f"{why} after {TRIES} tries")


if __name__ == "__main__":
    print(__doc__)
    sys.exit(0)
