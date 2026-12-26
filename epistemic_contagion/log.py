"""Append-only, hash-chained event log with rebuildable indexes.

``events`` is the scientific record. The digest covers logical time, kind, actor, object and
body. Wall-clock time and CPU use go in ``meta``, outside the digest, so identical seeds and
identical raw model outputs give an identical log digest.
"""
from hashlib import sha256
import json
import sqlite3
import time

from research_swarm.store import transaction  # noqa: F401  (re-exported for the engine)
from .config import canonical

SCHEMA = """
CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, t REAL, kind TEXT, actor INT, object TEXT,
 body TEXT, digest TEXT, meta TEXT);
CREATE INDEX IF NOT EXISTS by_kind ON events(kind,seq);
CREATE INDEX IF NOT EXISTS by_actor ON events(actor,seq);
CREATE INDEX IF NOT EXISTS by_object ON events(object,seq);
CREATE TRIGGER IF NOT EXISTS events_u BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT,'immutable event'); END;
CREATE TRIGGER IF NOT EXISTS events_d BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT,'immutable event'); END;
-- Indexes over the log, for bounded retrieval. Never the record of what happened.
CREATE TABLE IF NOT EXISTS agents(id INTEGER PRIMARY KEY, turns INT DEFAULT 0, state TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS messages(n INTEGER PRIMARY KEY, author INT, kind TEXT, thread INT, parent INT,
 claim INT, body TEXT);
CREATE INDEX IF NOT EXISTS authored ON messages(author,n);
CREATE TABLE IF NOT EXISTS claims(n INTEGER PRIMARY KEY, message INT, author INT, body TEXT);
CREATE INDEX IF NOT EXISTS claim_message ON claims(message);
CREATE TABLE IF NOT EXISTS mail(agent INT, message INT, direct INT, seen INT DEFAULT 0, PRIMARY KEY(agent,message));
CREATE INDEX IF NOT EXISTS unread ON mail(agent,seen,direct,message);
CREATE TABLE IF NOT EXISTS known(agent INT, object TEXT, content INT, PRIMARY KEY(agent,object)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS evidence(id TEXT PRIMARY KEY, title TEXT, body TEXT, roots TEXT);
CREATE TABLE IF NOT EXISTS holdings(n INTEGER PRIMARY KEY, agent INT, evidence TEXT, UNIQUE(agent,evidence));
CREATE TABLE IF NOT EXISTS results(n INTEGER PRIMARY KEY, agent INT, body TEXT, seen INT DEFAULT 0);
CREATE INDEX IF NOT EXISTS unseen ON results(agent,seen,n);
CREATE TABLE IF NOT EXISTS jobs(spec TEXT PRIMARY KEY, evidence TEXT);
CREATE TABLE IF NOT EXISTS decisions(agent INT, site TEXT, n INT, body TEXT, PRIMARY KEY(agent,site));
"""


def connect(path):
    db = sqlite3.connect(path, isolation_level=None, timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    db.executescript(SCHEMA)
    return db


def readonly(path):
    db = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    return db


def _link(previous, seq, t, kind, actor, obj, body):
    return sha256((previous + canonical([seq, t, kind, actor, obj]) + body).encode()).hexdigest()


def append(db, t, kind, actor, body, obj=None, meta=None):
    """Caller owns the transaction. Returns the event's sequence number."""
    last = db.execute("SELECT seq,digest FROM events ORDER BY seq DESC LIMIT 1").fetchone()
    seq, previous = (last["seq"] + 1, last["digest"]) if last else (1, "")
    t, text = round(float(t), 6), canonical(body)
    db.execute("INSERT INTO events VALUES(?,?,?,?,?,?,?,?)",
               (seq, t, kind, actor, obj, text, _link(previous, seq, t, kind, actor, obj, text),
                canonical(dict(meta or {}, wall=time.time()))))
    return seq


def events(db, *kinds):
    where = f"WHERE kind IN ({','.join('?' * len(kinds))})" if kinds else ""
    for r in db.execute(f"SELECT * FROM events {where} ORDER BY seq", kinds):
        yield dict(seq=r["seq"], t=r["t"], kind=r["kind"], actor=r["actor"], object=r["object"],
                   body=json.loads(r["body"]), meta=json.loads(r["meta"]))


def verify(db):
    """Recompute the hash chain and return its head."""
    head, expected = "", 1
    for r in db.execute("SELECT * FROM events ORDER BY seq"):
        head = _link(head, r["seq"], r["t"], r["kind"], r["actor"], r["object"], r["body"])
        if r["seq"] != expected or head != r["digest"]:
            raise RuntimeError(f"event log damaged at {r['seq']}")
        expected += 1
    return head


def learn(db, agent, objects, content):
    """Index what an agent may cite. content=1: shown in full; 0: only the ID or title was shown."""
    db.executemany("""INSERT INTO known VALUES(?,?,?) ON CONFLICT(agent,object)
                      DO UPDATE SET content=max(content,excluded.content)""",
                   [(agent, o, int(content)) for o in objects])


def knows(db, agent, obj):
    return db.execute("SELECT 1 FROM known WHERE agent=? AND object=?", (agent, obj)).fetchone() is not None
