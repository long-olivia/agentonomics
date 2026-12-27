"""One organization's durable state: an append-only, hash-chained event log and the current state derived from it.

Every change is written with its event in one transaction. Objects are T# tasks, F# findings, C# challenges, X#
experiments, M# messages and R:<section> report sections."""
import json
import sqlite3

from epistemic_contagion import log
from epistemic_contagion.log import transaction  # noqa: F401
from .market_lab import canonical

SCHEMA = """
CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, t REAL, kind TEXT, actor TEXT, object TEXT, body TEXT, digest TEXT,
 meta TEXT);
CREATE INDEX IF NOT EXISTS by_kind ON events(kind,seq);
CREATE INDEX IF NOT EXISTS by_object ON events(object,seq);
CREATE TRIGGER IF NOT EXISTS events_u BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT,'immutable event'); END;
CREATE TRIGGER IF NOT EXISTS events_d BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT,'immutable event'); END;
-- status: ready, running, parked (in wait_for), asleep, capped (used its share of the budget)
CREATE TABLE IF NOT EXISTS agents(name TEXT PRIMARY KEY, status TEXT DEFAULT 'ready', served REAL DEFAULT 0, steps INT DEFAULT 0,
 session INT DEFAULT 0, in_session INT DEFAULT 0, fresh INT DEFAULT 0, barren INT DEFAULT 0, seen_at REAL DEFAULT 0);
CREATE TABLE IF NOT EXISTS notebook(agent TEXT, section TEXT, text TEXT, step INT, PRIMARY KEY(agent,section));
CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY, title TEXT, goal TEXT, creator TEXT, owner TEXT, parent TEXT, status TEXT,
 lease REAL, result TEXT, refs TEXT);
CREATE TABLE IF NOT EXISTS findings(id TEXT PRIMARY KEY, author TEXT, claim TEXT, scope TEXT, confidence TEXT, conjecture INT,
 refs TEXT, task TEXT, supersedes TEXT, status TEXT);
CREATE TABLE IF NOT EXISTS challenges(id TEXT PRIMARY KEY, target TEXT, author TEXT, owner TEXT, text TEXT, refs TEXT, status TEXT,
 answer TEXT);
CREATE TABLE IF NOT EXISTS experiments(id TEXT PRIMARY KEY, spec TEXT UNIQUE, status TEXT, requester TEXT, replicates TEXT,
 result TEXT);
CREATE TABLE IF NOT EXISTS followers(experiment TEXT, agent TEXT, PRIMARY KEY(experiment,agent));
-- Waits ended early by other news. The agent is still told when one of the objects settles.
CREATE TABLE IF NOT EXISTS interrupted(agent TEXT PRIMARY KEY, objects TEXT);
CREATE TABLE IF NOT EXISTS messages(id TEXT PRIMARY KEY, sender TEXT, recipient TEXT, text TEXT, refs TEXT, reply_to TEXT);
CREATE TABLE IF NOT EXISTS report(section TEXT PRIMARY KEY, text TEXT, refs TEXT, conjecture INT, version INT, author TEXT);
-- What each agent is still to be shown. wake=1 also starts a session.
CREATE TABLE IF NOT EXISTS inbox(n INTEGER PRIMARY KEY, agent TEXT, reason TEXT, object TEXT, wake INT, seen INT DEFAULT 0);
CREATE INDEX IF NOT EXISTS unseen ON inbox(agent,seen,wake);
CREATE TABLE IF NOT EXISTS waits(agent TEXT PRIMARY KEY, objects TEXT, since REAL, deadline REAL, note TEXT);
CREATE TABLE IF NOT EXISTS known(agent TEXT, object TEXT, full INT, PRIMARY KEY(agent,object)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS transcript(agent TEXT, step INT, session INT, body TEXT, PRIMARY KEY(agent,step));
"""
TABLES = dict(T="tasks", F="findings", C="challenges", X="experiments", M="messages")


def connect(path):
    db = sqlite3.connect(path, isolation_level=None, timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    db.executescript(SCHEMA)
    return db


append, events, verify, readonly = log.append, log.events, log.verify, log.readonly


def new_id(db, letter):
    return f"{letter}{db.execute(f'SELECT count(*) FROM {TABLES[letter]}').fetchone()[0] + 1}"


def get(db, oid):
    """The row for an object ID, or None. Report sections are R:<section>."""
    if not isinstance(oid, str):
        return None
    if oid.startswith("R:"):
        return db.execute("SELECT * FROM report WHERE section=?", (oid[2:],)).fetchone()
    table = TABLES.get(oid[:1])
    return db.execute(f"SELECT * FROM {table} WHERE id=?", (oid,)).fetchone() if table else None


def visible(db, agent, oid):
    """Direct messages are private to their two ends. Everything else is shared."""
    row = get(db, oid)
    return row is not None and (oid[0] != "M" or row["recipient"] in ("all", agent) or row["sender"] == agent)


def notify(db, t, agent, reason, oid, wake=True):
    db.execute("INSERT INTO inbox(agent,reason,object,wake) VALUES(?,?,?,?)", (agent, reason, oid, int(wake)))
    append(db, t, "notified", agent, dict(reason=reason, wake=bool(wake)), oid)


def watchers(db, oid):
    """Agents waiting for this object, including those whose wait was interrupted."""
    return {r["agent"] for r in db.execute("SELECT agent,objects FROM waits UNION ALL SELECT agent,objects FROM interrupted")
            if oid in json.loads(r["objects"])}


def learn(db, agent, oid, full):
    db.execute("INSERT INTO known VALUES(?,?,?) ON CONFLICT(agent,object) DO UPDATE SET full=max(full,excluded.full)",
               (agent, oid, int(full)))


def knows(db, agent, oid):
    r = db.execute("SELECT full FROM known WHERE agent=? AND object=?", (agent, oid)).fetchone()
    return bool(r and r["full"])


def clip(text, limit):
    text = text if isinstance(text, str) else canonical(text)
    return text if len(text.encode()) <= limit else text.encode()[:limit].decode(errors="ignore") + " [cut; read the object]"


def show(db, oid):
    """An object in full, as agents see it."""
    row = get(db, oid)
    out = {k: v for k, v in dict(row).items() if v not in (None, "")}
    for k in ("refs", "spec", "result"):
        if isinstance(out.get(k), str) and out[k][:1] in "[{":
            out[k] = json.loads(out[k])
    if oid[0] == "X" and isinstance(out.get("result"), dict):
        r = out.pop("result")
        out.pop("spec")
        out.update(seeds=r["spec"]["seeds"], rounds=r["spec"]["rounds"], results=r["results"])
    if oid[0] in "FR":
        out["challenges"] = [dict(id=c["id"], by=c["author"], status=c["status"], text=clip(c["text"], 300)) for c in
                             db.execute("SELECT * FROM challenges WHERE target=?", (oid,))]
    if "conjecture" in out:
        out["conjecture"] = bool(out["conjecture"])
    out.pop("lease", None)
    return dict(out, id=oid)


def line(db, oid):
    """One line for the shared index."""
    r = get(db, oid)
    k = oid[0]
    if k == "T":
        text = f"task, {r['status']}, by {r['creator']}, owner {r['owner'] or 'none'}" + \
               (f", part of {r['parent']}" if r["parent"] else "") + f": {r['title']}"
    elif k == "F":
        text = f"finding, {r['status']}, {r['author']}: {r['claim']}"
    elif k == "C":
        text = f"challenge to {r['target']}, {r['status']}, {r['author']}: {r['text']}"
    elif k == "X":
        ds = json.loads(r["spec"])["designs"]
        text = f"experiment, {r['status']}, {r['requester']}: " + (f"replicates {r['replicates']}" if r["replicates"] else
                                                                   f"{len(ds)} design(s), {', '.join(d['institution'] for d in ds)}")
    elif k == "R":
        text = f"report section, version {r['version']}, {r['author']}: {r['text']}"
    else:
        text = f"message, {r['sender']} to {r['recipient']}: {r['text']}"
    return f"{oid} {clip(' '.join(text.split()), 170)}"


def finding_roots(db, oid, seen=None):
    """Every experiment an object finally rests on, following its references."""
    seen = set() if seen is None else seen
    if oid in seen:
        return set()
    seen.add(oid)
    row = get(db, oid)
    if row is None:
        return set()
    if oid[0] == "X":
        return {oid}
    refs = json.loads(row["refs"] or "[]") if "refs" in row.keys() else []
    return set().union(set(), *(finding_roots(db, r, seen) for r in refs))
