"""The job queue. One SQLite file on the controller's own disk; never synced or shared.

States: waiting, needs-approval, ready, running, done, failed, cancelled, paused.
Every claim raises the job's fence number; a result carrying an old fence is refused.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from . import workflow

LIVE = ("waiting", "needs-approval", "ready", "running", "paused")

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs(
  id INTEGER PRIMARY KEY, cap TEXT, args TEXT, state TEXT, priority INTEGER, key TEXT,
  needs TEXT, meta TEXT, fence INTEGER DEFAULT 0, attempts INTEGER DEFAULT 0, max_attempts INTEGER,
  worker TEXT, lease_until REAL, not_before REAL DEFAULT 0, approved INTEGER DEFAULT 0, approved_hash TEXT,
  output TEXT, error TEXT, usage TEXT, created REAL, started REAL, finished REAL, signature TEXT);
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, at REAL, job INTEGER, kind TEXT, text TEXT);
"""


APPROVAL_LIFE = 86400


def filled(job: Dict[str, Any]) -> Dict[str, Any]:
    """The arguments as they will really run, with earlier stages' results put in."""
    project = job["meta"].get("project")
    return workflow.fill(Path(project), job["args"]) if project else job["args"]


def content_hash(job: Dict[str, Any], args: Dict[str, Any]) -> str:
    """What an approval covers: this job, its capability, and the exact arguments."""
    raw = json.dumps([job["id"], job["cap"], args, job["meta"].get("project"), job["meta"].get("stage")], sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()


class Signer:
    """Proof that a yes was given inside this running dashboard. The key is never written anywhere, so an edited queue
    or another program cannot make one; after a restart, waiting jobs ask again. Each yes is good for one run."""

    def __init__(self) -> None:
        self.key, self.live, self.lock = secrets.token_bytes(32), {}, threading.Lock()  # live: the one unused yes per job

    def _mac(self, jid: int, content: str, nonce: str) -> str:
        return nonce + ":" + hmac.new(self.key, f"{jid}:{content}:{nonce}".encode(), hashlib.sha256).hexdigest()

    def sign(self, jid: int, content: str) -> str:
        """A new yes. Any earlier one for this job stops counting."""
        signed = self._mac(jid, content, secrets.token_hex(8))
        with self.lock:
            self.live[jid] = signed
        return signed

    def revoke(self, jid: int) -> None:
        with self.lock:
            self.live.pop(jid, None)

    def take(self, job: Dict[str, Any], content: str) -> bool:
        signed = str(job.get("signature") or "")
        good = hmac.compare_digest(signed.encode(), self._mac(job["id"], content, signed.split(":")[0]).encode())
        with self.lock:
            if not good or self.live.get(job["id"]) != signed:
                return False
            del self.live[job["id"]]
            return True


class Store:
    def __init__(self, path: Path, capabilities: Dict[str, Dict[str, Any]], signer: Optional[Signer] = None):
        self.signer = signer
        path.parent.mkdir(parents=True, exist_ok=True)
        self.caps = capabilities
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None, timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)
        for column in ("approved_hash", "signature"):
            if column not in [c["name"] for c in self.db.execute("PRAGMA table_info(jobs)")]:
                try:
                    self.db.execute(f"ALTER TABLE jobs ADD COLUMN {column} TEXT")
                except sqlite3.OperationalError as exc:  # another process opening the queue added it first
                    if "duplicate column" not in str(exc):
                        raise

    def close(self) -> None:
        self.db.close()

    def _tx(self):
        store = self

        class Tx:
            def __enter__(self):
                store.lock.acquire()
                try:
                    store.db.execute("BEGIN IMMEDIATE")
                except BaseException:
                    store.lock.release()
                    raise
                return store.db

            def __exit__(self, kind, *_):
                try:
                    store.db.execute("ROLLBACK" if kind else "COMMIT")
                finally:
                    store.lock.release()

        return Tx()

    def _event(self, db, job: int, kind: str, text: str = "") -> None:
        db.execute("INSERT INTO events(at, job, kind, text) VALUES(?,?,?,?)", (time.time(), job, kind, text[:300]))

    def submit(self, cap: str, args: Dict[str, Any], needs: Iterable[int] = (), priority: int = 0,
               max_attempts: int = 3, fingerprint: str = "", meta: Optional[Dict[str, Any]] = None, reuse: bool = True) -> int:
        spec = self.caps[cap]  # paid and external jobs run once: a silent retry costs money or repeats an action
        needs = list(needs)
        key = None
        if spec["cache"] and reuse:
            where = [(meta or {}).get("project"), (meta or {}).get("stage")]  # the same words mean other things elsewhere
            raw = json.dumps([cap, args, fingerprint, needs, *(where if any(where) else [])], sort_keys=True)
            key = hashlib.sha256(raw.encode()).hexdigest()
        with self._tx() as db:
            if key:
                marks = ",".join("?" * len(LIVE))
                row = db.execute(f"SELECT id FROM jobs WHERE key=? AND state IN ({marks},'done') ORDER BY id DESC",
                                 (key, *LIVE)).fetchone()
                if row:
                    self._event(db, row["id"], "reused", cap)
                    return row["id"]
            state = "waiting" if needs else ("needs-approval" if spec["approval"] else "ready")
            jid = db.execute(
                "INSERT INTO jobs(cap,args,state,priority,key,needs,meta,max_attempts,created) VALUES(?,?,?,?,?,?,?,?,?)",
                (cap, json.dumps(args), state, priority, key, json.dumps(needs), json.dumps(meta or {}),
                 1 if spec["effect"] == "external" or spec["slot"] == "paid" or spec.get("once") else max_attempts, time.time())).lastrowid
            self._event(db, jid, state, cap)
            if needs:
                self._promote(db)
            return jid

    def _promote(self, db) -> None:
        """Release jobs whose dependencies finished; cancel those whose dependencies cannot."""
        changed = True
        while changed:
            changed = False
            for row in db.execute("SELECT id, cap, needs, approved, meta FROM jobs WHERE state='waiting'").fetchall():
                ids = json.loads(row["needs"])
                states = [db.execute("SELECT state FROM jobs WHERE id=?", (i,)).fetchone() for i in ids]
                names = [s["state"] if s else "failed" for s in states]
                if json.loads(row["meta"] or "{}").get("any"):  # one good answer is enough, once all have ended
                    if not all(n in ("done", "failed", "cancelled") for n in names):
                        continue
                    names = ["done"] if "done" in names else ["cancelled"]
                if any(n in ("failed", "cancelled") for n in names):
                    new = "cancelled"
                elif all(n == "done" for n in names):
                    new = "needs-approval" if self.caps[row["cap"]]["approval"] and not row["approved"] else "ready"
                else:
                    continue
                db.execute("UPDATE jobs SET state=? WHERE id=?", (new, row["id"]))
                self._event(db, row["id"], new, row["cap"])
                changed = True

    def claim(self, worker: str, cap_ids: List[str], lease: float = 60.0, defer=None, local_only: str = "",
              only_local: bool = False) -> Optional[Dict[str, Any]]:
        if not cap_ids:
            return None
        marks = ",".join("?" * len(cap_ids))
        now = time.time()
        with self._tx() as db:
            later, extra = "", ()
            if defer:  # (caps, seconds): leave these alone while new, so a faster computer can take them
                later = f" AND (cap NOT IN ({','.join('?' * len(defer[0]))}) OR created<=?)"
                extra = (*defer[0], now - defer[1])
            if local_only:  # a mark on jobs that must run here: handed over by the other computer, or already tried
                here = "(attempts>0 OR COALESCE(meta,'') LIKE ?)"
                later += f" AND {here}" if only_local else f" AND NOT {here}"
                extra = (*extra, f"%{local_only}%")
            row = db.execute(
                f"SELECT id FROM jobs WHERE state='ready' AND not_before<=? AND cap IN ({marks}){later} "
                "ORDER BY priority DESC, id LIMIT 1", (now, *cap_ids, *extra)).fetchone()
            if not row:
                return None
            db.execute("UPDATE jobs SET state='running', fence=fence+1, attempts=attempts+1, worker=?, "
                       "lease_until=?, started=? WHERE id=?", (worker, now + lease, now, row["id"]))
            self._event(db, row["id"], "running", worker)
            return self.get(row["id"])  # before anyone else can move it, so the fence is the one just taken

    def renew(self, jid: int, fence: int, lease: float = 60.0) -> bool:
        with self._tx() as db:
            return db.execute("UPDATE jobs SET lease_until=? WHERE id=? AND fence=? AND state='running'",
                              (time.time() + lease, jid, fence)).rowcount == 1

    def _retry_or_fail(self, db, row, error: str) -> None:
        if self.caps[row["cap"]]["effect"] == "external":
            # It may or may not have happened, so only a person may run it again.
            state, delay = "needs-approval", 0
            db.execute("UPDATE jobs SET approved=0, approved_hash=NULL WHERE id=?", (row["id"],))
        elif row["attempts"] < row["max_attempts"]:
            state, delay = "ready", 2 ** row["attempts"] if error != "lease expired" else 0
        else:
            state, delay = "failed", 0
        db.execute("UPDATE jobs SET state=?, error=?, not_before=?, finished=? WHERE id=?",
                   (state, error[:4000], time.time() + delay, time.time(), row["id"]))
        self._event(db, row["id"], state, error)

    def finish(self, jid: int, fence: int, ok: bool, output: str, error: str = "",
               usage: Optional[Dict[str, Any]] = None) -> bool:
        with self._tx() as db:
            row = db.execute("SELECT * FROM jobs WHERE id=? AND fence=? AND state='running'", (jid, fence)).fetchone()
            if not row:
                return False
            db.execute("UPDATE jobs SET output=?, usage=? WHERE id=?",
                       (output[:200000], json.dumps(usage or {}), jid))
            if ok:
                db.execute("UPDATE jobs SET state='done', error='', finished=? WHERE id=?", (time.time(), jid))
                self._event(db, jid, "done", row["cap"])
            else:
                self._retry_or_fail(db, row, error or "failed")
            self._promote(db)
            return True

    def expire(self) -> int:
        with self._tx() as db:
            rows = db.execute("SELECT * FROM jobs WHERE state='running' AND lease_until<?", (time.time(),)).fetchall()
            for row in rows:
                self._retry_or_fail(db, row, "lease expired")
            old = db.execute("SELECT id FROM jobs j WHERE state='needs-approval' AND "
                             "(SELECT MAX(at) FROM events WHERE job=j.id AND kind='needs-approval')<?",
                             (time.time() - APPROVAL_LIFE,)).fetchall()
            for row in old:  # nobody approved it: nothing ran, and Again submits it afresh
                db.execute("UPDATE jobs SET state='cancelled', error='expired: not approved within a day', finished=? "
                           "WHERE id=?", (time.time(), row["id"]))
                self._event(db, row["id"], "cancelled", "expired")
            self._promote(db)
            return len(rows)

    def _move(self, jid: int, from_states: tuple, to: str, extra: str = "") -> bool:
        marks = ",".join("?" * len(from_states))
        with self._tx() as db:
            done = db.execute(f"UPDATE jobs SET state=?{extra} WHERE id=? AND state IN ({marks})",
                              (to, jid, *from_states)).rowcount == 1
            if done:
                self._event(db, jid, to)
                self._promote(db)
            return done

    def approve(self, jid: int, shown: Optional[str] = None) -> bool:
        """Approve exactly this content. `shown` is the hash of what the person saw; a different job is refused."""
        with self._tx() as db:
            job = self.get(jid)
            if not job or job["state"] != "needs-approval":
                return False
            now = content_hash(job, filled(job))
            if shown is not None and shown != now:
                raise ValueError("This job is not the one you were shown. Reload the page and look at it again.")
            signed = self.signer.sign(jid, now) if self.signer else None  # without the key the job will not run
            db.execute("UPDATE jobs SET state='ready', approved=1, approved_hash=?, signature=?, not_before=0 WHERE id=?",
                       (now, signed, jid))
            self._event(db, jid, "ready")
            return True

    def unapprove(self, jid: int, fence: int, why: str) -> bool:
        """A claimed job whose yes cannot be proven goes back to asking."""
        with self._tx() as db:
            done = db.execute("UPDATE jobs SET state='needs-approval', approved=0, approved_hash=NULL, signature=NULL, "
                              "attempts=0, error=? WHERE id=? AND fence=? AND state='running'", (why, jid, fence)).rowcount == 1
            if done:
                self._event(db, jid, "needs-approval", why)
            return done

    def rate(self, jid: int, good: bool) -> bool:
        """The person kept or discarded a finished model answer."""
        with self._tx() as db:
            row = db.execute("SELECT meta FROM jobs WHERE id=? AND state='done' AND cap LIKE 'llm.%'", (jid,)).fetchone()
            if not row:
                return False
            meta = {**json.loads(row["meta"] or "{}"), "kept": bool(good)}
            db.execute("UPDATE jobs SET meta=? WHERE id=?", (json.dumps(meta), jid))
            return True

    def scores(self) -> Dict[str, Dict[str, list]]:
        """{kind of work: {capability: [kept, rated]}}."""
        with self.lock:
            rows = self.db.execute("SELECT cap, meta FROM jobs WHERE meta LIKE '%\"kept\"%'").fetchall()
        out: Dict[str, Dict[str, list]] = {}
        for row in rows:
            meta = json.loads(row["meta"])
            tally = out.setdefault(meta.get("kind") or "other", {}).setdefault(row["cap"], [0, 0])
            tally[0] += meta["kept"]
            tally[1] += 1
        return out

    def _take_back(self, jid: int) -> None:
        if self.signer:
            self.signer.revoke(jid)

    def cancel(self, jid: int) -> bool:
        done = self._move(jid, LIVE, "cancelled", ", fence=fence+1, approved=0, approved_hash=NULL, signature=NULL")
        if done:
            self._take_back(jid)
        return done

    def requeue(self, jid: int) -> bool:
        """Put a running job back in line without counting the try. Its old run can no longer report.
        Never one that needed a yes."""
        job = self.get(jid)
        if not job or self.caps[job["cap"]]["approval"] or self.caps[job["cap"]]["slot"] == "paid":
            return False
        return self._move(jid, ("running",), "ready", ", fence=fence+1, attempts=MAX(attempts-1, 0), not_before=0")

    def running(self) -> List[tuple]:
        with self.lock:
            return [(r["id"], r["cap"]) for r in self.db.execute("SELECT id, cap FROM jobs WHERE state='running'")]

    def pause(self, jid: int) -> bool:
        done = self._move(jid, ("ready",), "paused", ", approved=0, approved_hash=NULL, signature=NULL")
        if done:
            self._take_back(jid)
        return done

    def resume(self, jid: int) -> bool:
        job = self.get(jid)
        asks = job and self.caps[job["cap"]]["approval"]  # its yes was taken back by the pause
        return self._move(jid, ("paused",), "needs-approval" if asks else "ready")

    def get(self, jid: int) -> Optional[Dict[str, Any]]:
        with self.lock:
            row = self.db.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone()
        if not row:
            return None
        job = dict(row)
        for field in ("args", "needs", "meta", "usage"):
            job[field] = json.loads(job[field] or "{}")
        return job

    def recent(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self.lock:
            ids = [r["id"] for r in self.db.execute("SELECT id FROM jobs ORDER BY id DESC LIMIT ?", (limit,))]
        return [self.get(i) for i in ids]

    def waiting_approval(self) -> List[tuple]:
        with self.lock:
            return [(r["id"], r["cap"]) for r in
                    self.db.execute("SELECT id, cap FROM jobs WHERE state='needs-approval' ORDER BY id")]

    def finished_models(self) -> List[Dict[str, Any]]:
        with self.lock:
            ids = [r["id"] for r in self.db.execute(
                "SELECT id FROM jobs WHERE cap LIKE 'llm.%' AND state IN ('done','failed') ORDER BY id")]
        return [self.get(i) for i in ids]

    def events_after(self, last: int) -> List[Dict[str, Any]]:
        with self.lock:
            return [dict(r) for r in self.db.execute("SELECT * FROM events WHERE id>? ORDER BY id LIMIT 200", (last,))]
