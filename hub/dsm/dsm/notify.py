"""A Windows notification, and a phone ping if the person set one up, when a job starts waiting for approval.
The text names the job, never its arguments."""
from __future__ import annotations

import json
import os
import re
import secrets
import subprocess
import threading
import urllib.request
from pathlib import Path
from typing import Callable

# {"url": "https://ntfy.sh/<topic>"}. Only a command the person runs writes it; no file means no ping.
PING = Path(os.environ.get("DSM_HOME") or Path.home() / ".dsm-orchestrator") / "ping.json"

# Windows shows a toast only under a registered app, so this borrows PowerShell's own entry.
APP = r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"
SCRIPT = """$m = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
$x = $m::GetTemplateContent('ToastText02')
$t = $x.GetElementsByTagName('text')
$null = $t.Item(0).AppendChild($x.CreateTextNode('DSM: approval needed'))
$null = $t.Item(1).AppendChild($x.CreateTextNode({text}))
$m::CreateToastNotifier('{app}').Show([Windows.UI.Notifications.ToastNotification, Windows.UI.Notifications, ContentType = WindowsRuntime]::new($x))"""


def toast(text: str) -> None:
    """Fire and forget: the caller is the dispatcher, which must not wait for Windows."""
    quoted = "'" + re.sub("(['\u2018\u2019\u201a\u201b])", r"\1\1", text) + "'"  # PowerShell ends strings on all of these
    try:
        subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                          SCRIPT.replace("{app}", APP).replace("{text}", quoted)],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError:
        pass


def ping_url() -> str:
    try:
        url = json.loads(PING.read_text(encoding="utf-8-sig"))["url"]
    except (OSError, ValueError, KeyError, TypeError):
        return ""
    return url if isinstance(url, str) and url.startswith("https://") else ""


def post(url: str, text: str) -> bool:
    try:
        request = urllib.request.Request(url, data=text.encode("utf-8"), headers={"Title": "DSM: approval needed"})
        with urllib.request.urlopen(request, timeout=10):
            return True
    except (OSError, ValueError):
        return False


def announce(text: str) -> None:
    toast(text)
    url = ping_url()
    if url:  # its own thread: a slow network must not stall the dispatcher
        threading.Thread(target=post, args=(url, text), daemon=True).start()


def command(action: str) -> str:
    """`run.py ping on|off|test`. The topic name is the only thing keeping it private, so it is long and random."""
    if action == "off":
        PING.unlink(missing_ok=True)
        return "Phone pings are off."
    if action == "on" and not ping_url():
        PING.parent.mkdir(parents=True, exist_ok=True)
        PING.write_text(json.dumps({"url": "https://ntfy.sh/dsm-" + secrets.token_urlsafe(18)}), encoding="utf-8")
    url = ping_url()
    if not url:
        return "Phone pings are off. Turn them on with: run.py ping on"
    if action == "test":
        return "Sent." if post(url, "Test ping from DSM.") else "Could not reach " + url.rsplit("/", 1)[0]
    return ("Phone pings are on. In the ntfy app, subscribe to this topic (keep it private):\n" + url
            + "\nThen try: run.py ping test. Restarting the dashboard is not needed.")


def check(store, seen: set, send: Callable[[str], None] = announce) -> set:
    """Announce jobs that were not waiting last time; returns the ones waiting now."""
    waiting = store.waiting_approval()
    new = [(jid, cap) for jid, cap in waiting if jid not in seen]
    if len(new) == 1:
        send("Job %d (%s) is waiting for approval. Open the DSM page." % new[0])
    elif new:
        send(f"{len(new)} jobs are waiting for approval. Open the DSM page.")
    return {jid for jid, _ in waiting}
