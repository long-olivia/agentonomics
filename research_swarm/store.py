"""SQLite is owned by the controller. Events and their backward edges are immutable."""
import json
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = """
CREATE TABLE IF NOT EXISTS arms(name TEXT PRIMARY KEY, agents INT, budget INT, fingerprint TEXT);
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, arm TEXT, ts REAL, agent INT,
 kind TEXT, recipient INT, data TEXT, refs TEXT);
CREATE INDEX IF NOT EXISTS mailbox ON events(arm,recipient,id);
CREATE INDEX IF NOT EXISTS authored ON events(arm,agent,id);
CREATE TRIGGER IF NOT EXISTS immutable_update BEFORE UPDATE ON events
 BEGIN SELECT RAISE(ABORT,'immutable event'); END;
CREATE TRIGGER IF NOT EXISTS immutable_delete BEFORE DELETE ON events
 BEGIN SELECT RAISE(ABORT,'immutable event'); END;
CREATE TABLE IF NOT EXISTS actors(arm TEXT, agent INT, turns INT DEFAULT 0, cursor INT DEFAULT 0,
 PRIMARY KEY(arm,agent));
CREATE TABLE IF NOT EXISTS calls(id INTEGER PRIMARY KEY, arm TEXT, agent INT, day TEXT,
 reserved INT, charged INT, status TEXT, seen TEXT, cursor INT);
CREATE TABLE IF NOT EXISTS crossing(call INT PRIMARY KEY, day TEXT, amount INT);
CREATE INDEX IF NOT EXISTS by_arm ON calls(arm);
CREATE INDEX IF NOT EXISTS daily ON calls(day);
CREATE UNIQUE INDEX IF NOT EXISTS busy ON calls(arm,agent) WHERE status='pending';
CREATE TABLE IF NOT EXISTS elites(arm TEXT, owner INT, cell TEXT, score REAL, event INT,
 PRIMARY KEY(arm,owner,cell));
"""


def connect(path):
    db = sqlite3.connect(path, isolation_level=None, timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    db.executescript(SCHEMA)
    return db


@contextmanager
def transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def event(db, arm, agent, kind, data, refs=(), recipient=None):
    return db.execute("INSERT INTO events(arm,ts,agent,kind,recipient,data,refs) VALUES(?,?,?,?,?,?,?)",
                      (arm, time.time(), agent, kind, recipient, json.dumps(data),
                       json.dumps(refs))).lastrowid


def collaborative(arm):
    return arm.rsplit("/", 1)[-1] == "swarm"


def initialize(db, arm, agents, budget):
    memo = ROOT / "RESEARCH_MEMO.md"
    # Bind persisted results to the actual local source, including uncommitted changes.
    paths = sorted((ROOT / "agentonomics").glob("*.py")) + [Path(__file__).with_name(f) for f in ("store.py", "live.py", "evaluator.py", "__main__.py")]
    fingerprint = sha256(b"".join(sha256(p.read_bytes()).digest() for p in [memo, *paths])).hexdigest()
    with transaction(db):
        cohort = arm.rpartition("/")[0] + "/"
        other = db.execute("SELECT budget FROM arms WHERE instr(name,?)=1 LIMIT 1", (cohort,)).fetchone()
        if other and other[0] != budget:
            raise ValueError("comparison arms require the same lifetime budget")
        comparable = db.execute("SELECT name,agents,fingerprint FROM arms WHERE instr(name,?)=1", (cohort,))
        for peer in comparable:
            if peer["fingerprint"] != fingerprint:
                raise ValueError("comparison arms require the same evaluator and program")
            if "single" not in (arm.split("/")[-1], peer["name"].split("/")[-1]) and agents != peer["agents"]:
                raise ValueError("multi-agent arms require equal populations")
        row = db.execute("SELECT agents,budget,fingerprint FROM arms WHERE name=?", (arm,)).fetchone()
        if row:
            if tuple(row) != (agents, budget, fingerprint):
                raise ValueError("checkpoint configuration or code changed")
            return
        db.execute("INSERT INTO arms VALUES(?,?,?,?)", (arm, agents, budget, fingerprint))
        db.executemany("INSERT INTO actors(arm,agent) VALUES(?,?)", ((arm, i) for i in range(agents)))
        excerpt = next(line for line in memo.read_text().splitlines() if line.startswith("**Organizational replacement."))
        event(db, arm, -1, "source", {"text": excerpt, "source": memo.name,
                                     "sha256": sha256(memo.read_bytes()).hexdigest()}, recipient=-1)


def context(db, arm, agent):
    state = db.execute("SELECT * FROM actors WHERE arm=? AND agent=?", (arm, agent)).fetchone()
    inbox = list(db.execute("""SELECT * FROM events WHERE arm=? AND recipient IN(-1,?) AND id>?
                            ORDER BY id LIMIT 4""", (arm, agent, state["cursor"])))
    own = list(db.execute("""SELECT * FROM events WHERE arm=? AND agent=? AND kind IN
                          ('hypothesis','experiment','review','message','delegate','rejected')
                          ORDER BY id DESC LIMIT 3""", (arm, agent)))
    owner = -1 if collaborative(arm) else agent
    # Uniform cell sampling gives lower-scoring, behaviorally distinct parents a turn.
    parent = db.execute("""SELECT e.* FROM elites x JOIN events e ON e.id=x.event
                         WHERE x.arm=? AND owner=? ORDER BY random() LIMIT 1""", (arm, owner)).fetchone()
    source = db.execute("SELECT * FROM events WHERE arm=? AND kind='source' LIMIT 1", (arm,)).fetchone()
    rows = {r["id"]: r for r in [source, *own, *inbox, *([parent] if parent else [])]}
    # Show one level of cited evidence for handoffs, including targeted corrections forwarded by peers.
    for r in list(rows.values()):
        for ref in json.loads(r["refs"])[:2]:
            if r["kind"] != "revision" and len(rows) < 15:
                rows[ref] = db.execute("SELECT * FROM events WHERE id=?", (ref,)).fetchone()
    view = [dict(id=i, author=r["agent"], kind=r["kind"], recipient=r["recipient"], data=json.loads(r["data"]),
                 refs=json.loads(r["refs"])) for i, r in rows.items()]
    return view, inbox[-1]["id"] if inbox else state["cursor"], parent["id"] if parent else None


def utc_day(now):
    return datetime.fromtimestamp(now, timezone.utc).date().isoformat()


def reserve(db, arm, agent, amount, cap, external, seen, cursor, now, parent=None):
    day = utc_day(now)
    with transaction(db):
        lifetime = db.execute("SELECT coalesce(sum(charged),0) FROM calls WHERE arm=?", (arm,)).fetchone()[0]
        budget = db.execute("SELECT budget FROM arms WHERE name=?", (arm,)).fetchone()[0]
        if lifetime + amount > budget:
            return "lifetime"
        daily = db.execute("""SELECT coalesce(sum(charged),0) FROM calls WHERE day=? OR
                           (day=date(?,'-1 day') AND status IN ('pending','uncertain','overrun'))""",
                           (day, day)).fetchone()[0]
        daily += db.execute("SELECT coalesce(sum(amount),0) FROM crossing WHERE day=?", (day,)).fetchone()[0]
        if daily + external + amount > cap:
            return "daily"
        call = db.execute("""INSERT INTO calls(arm,agent,day,reserved,charged,status,seen,cursor)
                          VALUES(?,?,?,?,?,'pending',?,?)""",
                          (arm, agent, day, amount, amount, json.dumps(seen), cursor)).lastrowid
        event(db, arm, agent, "dispatch", {"call": call, "seen": seen, "suggested_parent": parent, "reserved": amount})
        return call


def recover(db):
    with transaction(db):
        for r in db.execute("SELECT * FROM calls WHERE status='pending'").fetchall():
            event(db, r["arm"], r["agent"], "uncertain", {"call": r["id"], "held": r["reserved"]})
        db.execute("UPDATE calls SET status='uncertain' WHERE status='pending'")


def revision(db, arm, old, target, message):
    with transaction(db):
        row = db.execute("SELECT kind FROM events WHERE arm=? AND id=?", (arm, old)).fetchone()
        if not row or row[0] not in ("source","experiment","hypothesis","review","revision"):
            raise ValueError("unknown evidence")
        if not db.execute("SELECT 1 FROM actors WHERE arm=? AND agent=?", (arm,target)).fetchone():
            raise ValueError("unknown recipient")
        return event(db, arm, -1, "revision", {"text": message, "supersedes": old}, recipient=target)


def report(db, arm):
    """Track citation ancestry, cutting the old lineage at a replacement version."""
    rows = db.execute("SELECT * FROM events WHERE arm=? AND kind='revision' ORDER BY id", (arm,)).fetchall()
    output = []
    for rev in rows:
        old = json.loads(rev["data"])["supersedes"]
        stale, fresh = {old}, {rev["id"]}
        exposed, cited, outdated = {}, {}, []
        for r in db.execute("SELECT * FROM events WHERE arm=? AND id>? ORDER BY id", (arm,old)):
            data = json.loads(r["data"])
            refs = set(json.loads(r["refs"]))
            if r["kind"] == "dispatch":
                if fresh.intersection(data["seen"]):
                    exposed.setdefault(r["agent"], r["ts"]-rev["ts"])
                continue
            if refs & fresh:
                fresh.add(r["id"])
                cited.setdefault(r["agent"], r["ts"]-rev["ts"])
            if refs & stale:
                stale.add(r["id"])
                if r["id"] > rev["id"]:
                    outdated.append(r["id"])
        output.append(dict(revision=rev["id"], supersedes=old, first_exposure_seconds=exposed,
                           first_citation_seconds=cited, downstream_old_citations=outdated))
    archive = [dict(owner=r["owner"], cell=json.loads(r["cell"]), event=r["event"],
                    **json.loads(r["data"])) for r in db.execute(
        "SELECT x.*, e.data FROM elites x JOIN events e ON e.id=x.event WHERE x.arm=?", (arm,))]
    communication = [dict(r) for r in db.execute("""SELECT agent,recipient,kind,count(*) AS n FROM events
                     WHERE arm=? AND kind IN ('message','delegate') GROUP BY agent,recipient,kind""",(arm,))]
    findings = [dict(id=r["id"], author=r["agent"], kind=r["kind"], refs=json.loads(r["refs"]),
                     text=json.loads(r["data"])["text"]) for r in db.execute(
        "SELECT * FROM events WHERE arm=? AND kind IN ('review','hypothesis') ORDER BY id DESC LIMIT 20",(arm,))]
    sources = [dict(id=r["id"], kind=r["kind"], recipient=r["recipient"], **json.loads(r["data"]))
               for r in db.execute("SELECT * FROM events WHERE arm=? AND kind IN ('source','revision') ORDER BY id",(arm,))]
    return {"evidence": sources, "corrections": output, "elites": archive, "communications": communication, "recent_findings": findings,
            "calls": [dict(r) for r in db.execute("""SELECT status,count(*) AS n,sum(charged) AS tokens
                     FROM calls WHERE arm=? GROUP BY status""", (arm,))]}
