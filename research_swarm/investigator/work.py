"""Durable scientific state. Each file belongs to exactly one study and arm."""
import json
import sqlite3
import time
from hashlib import sha256
from pathlib import Path

from research_swarm.store import ROOT, transaction
from . import diagnostic as lab

PUBLIC = -1
LEASE = 1800
SCHEMA = """
CREATE TABLE IF NOT EXISTS config(value TEXT);
CREATE TABLE IF NOT EXISTS actors(id INTEGER PRIMARY KEY,cursor INTEGER DEFAULT 0,sleep INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, ts REAL, kind TEXT, actor INT,
 audience INT, body TEXT, refs TEXT, roots TEXT);
CREATE INDEX IF NOT EXISTS access ON events(audience,id);
CREATE TRIGGER IF NOT EXISTS immutable_u BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT,'immutable'); END;
CREATE TRIGGER IF NOT EXISTS immutable_d BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT,'immutable'); END;
CREATE TABLE IF NOT EXISTS questions(id INTEGER PRIMARY KEY, owner INT, state TEXT, expires REAL);
CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, scope INT,spec TEXT,status TEXT,result INT, UNIQUE(scope,spec));
CREATE TABLE IF NOT EXISTS requests(event INTEGER PRIMARY KEY,job INT,actor INT);
CREATE TABLE IF NOT EXISTS turns(call INTEGER PRIMARY KEY,actor INT,action INT,used INT);
CREATE TABLE IF NOT EXISTS responses(call INTEGER PRIMARY KEY,ts REAL,actor INT,outcome TEXT,finish TEXT,trace TEXT);
CREATE TABLE IF NOT EXISTS validations(call INTEGER PRIMARY KEY,status TEXT,reason TEXT,action INT,normalized TEXT);
CREATE TRIGGER IF NOT EXISTS responses_u BEFORE UPDATE ON responses BEGIN SELECT RAISE(ABORT,'immutable'); END;
CREATE TRIGGER IF NOT EXISTS responses_d BEFORE DELETE ON responses BEGIN SELECT RAISE(ABORT,'immutable'); END;
CREATE TRIGGER IF NOT EXISTS validations_u BEFORE UPDATE ON validations BEGIN SELECT RAISE(ABORT,'immutable'); END;
CREATE TRIGGER IF NOT EXISTS validations_d BEFORE DELETE ON validations BEGIN SELECT RAISE(ABORT,'immutable'); END;
"""
ACTIONS = {"question","offer","claim","release","abandon","resolve","review","hypothesis",
           "message","search","wait","primitive","submit"}
SCIENTIFIC = {"source","revision","receipt","review","hypothesis","question","offer","primitive"}
SOURCES = [("RESEARCH_MEMO.md","**Organizational replacement."), ("RESEARCH_MEMO.md","Accountability may"),
           ("RESEARCH_MEMO.md","**Exploratory sensitivities."), ("RESEARCH_MEMO.md","Twenty organizations")]


def connect(path):
    db = sqlite3.connect(path, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    db.executescript(SCHEMA)
    return db


def fingerprint():
    files = [ROOT/"RESEARCH_MEMO.md", *sorted((ROOT/"agentonomics").glob("*.py")),
             *[ROOT/"research_swarm"/f for f in ("evaluator.py","store.py","live.py","__main__.py")],
             *sorted(Path(__file__).parent.glob("*.py"))]
    return lab.digest([(str(p.relative_to(ROOT)),sha256(p.read_bytes()).hexdigest()) for p in files])


def event(db, kind, actor, audience, body, refs=(), roots=None):
    if roots is None:
        roots = set()
        for ref in refs:
            row = db.execute("SELECT roots FROM events WHERE id=?", (ref,)).fetchone()
            roots.update(json.loads(row[0]))
    return db.execute("INSERT INTO events(ts,kind,actor,audience,body,refs,roots) VALUES(?,?,?,?,?,?,?)",
                      (time.time(),kind,actor,audience,lab.canonical(body),lab.canonical(refs),
                       lab.canonical(sorted(roots)))).lastrowid


def initialize(db, config):
    with transaction(db):
        row = db.execute("SELECT value FROM config").fetchone()
        if row:
            if row[0] != lab.canonical(config):
                raise ValueError("study configuration or code changed")
            return
        db.execute("INSERT INTO config VALUES(?)",(lab.canonical(config),))
        db.executemany("INSERT INTO actors(id) VALUES(?)",((i,) for i in range(config["agents"])))
        for path, prefix in SOURCES:
            blob = (ROOT/path).read_bytes()
            excerpt = next(p for p in blob.decode().splitlines() if p.startswith(prefix))
            source = sha256(blob).hexdigest()
            event(db,"source",-1,PUBLIC,dict(path=path,text=excerpt),roots=["source:"+source])


def packed(row):
    return dict(id=row["id"],kind=row["kind"],author=row["actor"],data=json.loads(row["body"]),
                refs=json.loads(row["refs"]))


def search(db, actor, query):
    rows = db.execute("""SELECT * FROM events WHERE audience IN (-1,?) AND kind IN
      ('source','receipt','submission','review','hypothesis','question','offer','revision','primitive')
      AND (instr(lower(body),lower(?))>0 OR CAST(id AS TEXT)=? OR kind=lower(?)) ORDER BY id DESC LIMIT 3""",
                      (actor,query,query,query))
    return [r["id"] for r in rows]


def context(db, actor):
    state = db.execute("SELECT * FROM actors WHERE id=?",(actor,)).fetchone()
    mail = list(db.execute("""SELECT * FROM events WHERE audience=? AND id>? AND kind IN
      ('delivery','revision','message','matches','available') ORDER BY id LIMIT 3""",(actor,state["cursor"])))
    if state["sleep"] and not mail:
        return None
    own = list(db.execute("""SELECT * FROM events WHERE actor=? AND kind IN
      ('question','review','hypothesis','primitive','rejected','offer','claim','submission','abandon','resolve','declined')
      ORDER BY id DESC LIMIT 2""",(actor,)))
    qs = list(db.execute("""SELECT e.*,q.state,q.expires FROM questions q JOIN events e ON q.id=e.id
                    WHERE q.owner=? AND q.state='owned' ORDER BY q.id DESC LIMIT 3""",(actor,)))
    seed = db.execute("SELECT * FROM events WHERE kind='source' ORDER BY id LIMIT 1").fetchone()
    rows = {r["id"]:r for r in [seed,*own,*qs,*mail]}
    for r in mail:
        for ref in json.loads(r["refs"]):
            linked = db.execute("SELECT * FROM events WHERE id=? AND audience IN (-1,?)",(ref,actor)).fetchone()
            if linked:
                rows[ref]=linked
    records = [packed(r) for r in rows.values()]
    # Keep enough room for conservative billing even if three full receipts arrived together.
    requested={ref for r in mail if r["kind"]=="matches" for ref in json.loads(r["refs"])}
    for record in records:
        if record["kind"] in {"question","offer"}:
            question=db.execute("SELECT owner,state,expires FROM questions WHERE id=?",(record["id"],)).fetchone()
            record["ownership"]=dict(question)
        if record["kind"]=="receipt" and record["id"] not in requested:
            body=record["data"]
            record["data"]=lab.brief(body)
    return dict(records=records, owned=[r["id"] for r in qs],
                cursor=mail[-1]["id"] if mail else state["cursor"])


def bounded(value, maximum):
    if not isinstance(value,str) or not 0 < len(value.strip()) <= maximum:
        raise ValueError("missing or oversized text")
    return value.strip()


def act(db, actor, action, seen, shared):
    """Caller owns transaction, including all validation failures and cursor advancement."""
    if not isinstance(action,dict) or action.get("kind") not in ACTIONS:
        raise ValueError("unknown action")
    kind=action["kind"]
    fields={"kind","text","refs"}
    if kind in {"claim","release","abandon","resolve"}:
        fields.add("question")
    if kind=="message":
        fields.add("target")
    if kind=="primitive":
        fields.update(("semantics","validation"))
    optional={"experiment","prediction"} if kind in {"review","hypothesis","question","claim","submit"} else set()
    if kind=="submit" and "experiment" not in action:
        raise ValueError("submit requires a comparison")
    if kind in {"submit","review","hypothesis","primitive"}:
        optional.add("question")
    if kind in {"review","hypothesis"}:
        optional.add("challenges")
    if not fields <= action.keys() or action.keys()-fields-optional:
        raise ValueError("unexpected or missing fields")
    text=bounded(action["text"],600)
    refs=action["refs"]
    if not isinstance(refs,list) or len(refs)>4 or any(type(i)!=int or i not in seen for i in refs):
        raise ValueError("invalid visible citations")
    if kind=="review" and not refs:
        raise ValueError("review requires a citation")
    scope=PUBLIC if shared else actor
    audience=actor if kind in {"wait","search"} else scope
    data={"text":text}
    if kind=="primitive":
        data.update(semantics=bounded(action["semantics"],600),validation=bounded(action["validation"],600),
                    status="awaiting independent implementation and validation")
    if kind=="message":
        audience=action["target"]
        if (not shared or type(audience)!=int or audience==actor or
            not db.execute("SELECT 1 FROM actors WHERE id=?",(audience,)).fetchone()):
            raise ValueError("invalid message recipient")
    if "challenges" in action:
        challenges=action["challenges"]
        if not isinstance(challenges,list) or any(type(i)!=int or i not in refs for i in challenges):
            raise ValueError("challenges must be cited evidence")
        data["challenges"]=challenges
    q=action.get("question")
    if "question" in action:
        if type(q)!=int or q not in seen:
            raise ValueError("question must be visible")
        row=db.execute("SELECT * FROM questions WHERE id=?",(q,)).fetchone()
        if not row:
            raise ValueError("unknown question")
        if kind=="claim":
            available=row["state"]=="open" or (row["state"]=="owned" and
                      (row["owner"]==actor or row["expires"]<=time.time()))
            if not available:
                raise ValueError("question already owned or closed")
        elif kind in {"release","abandon","resolve"} and (row["owner"]!=actor or row["state"]!="owned"):
            raise ValueError("only the owner can change this question")
        data["question"]=q
    eid=event(db,kind,actor,audience,data,refs)
    if kind in {"question","offer"}:
        owned=kind=="question"
        db.execute("INSERT INTO questions VALUES(?,?,?,?)",
                   (eid,actor if owned else None,"owned" if owned else "open",time.time()+LEASE if owned else 0))
    elif kind in {"claim","release","abandon","resolve"}:
        status={"claim":"owned","release":"open","resolve":"resolved","abandon":"abandoned"}[kind]
        db.execute("UPDATE questions SET owner=?,state=?,expires=? WHERE id=?",
                   (actor if status=="owned" else None,status,time.time()+LEASE if status=="owned" else 0,q))
    if shared and kind in {"offer","release"}:
        for peer in db.execute("SELECT id FROM actors WHERE id<>?",(actor,)):
            event(db,"available",actor,peer["id"],{"text":"A follow-up is available."},[q or eid],roots=[])
    if kind=="search":
        event(db,"matches",-1,actor,{"query":text},search(db,actor,text))
    if kind=="wait":
        db.execute("UPDATE actors SET sleep=1 WHERE id=?",(actor,))
    if "experiment" in action or "prediction" in action:
        try:
            spec=lab.validate(action.get("experiment"))
            prediction=bounded(action.get("prediction"),600)
        except (TypeError,ValueError) as exc:
            return event(db,"declined",actor,actor,{"text":str(exc)[:200],"proposal":eid,"attempt":str(action.get("experiment"))[:800]},[eid],roots=[])
        encoded=lab.canonical(spec)
        db.execute("INSERT OR IGNORE INTO jobs(scope,spec,status) VALUES(?,?,'queued')",(scope,encoded))
        job=db.execute("SELECT * FROM jobs WHERE scope=? AND spec=?",(scope,encoded)).fetchone()
        sub=event(db,"submission",actor,scope,dict(spec=spec,prediction=prediction,job=job["id"],
                  question=eid if kind=="question" else q),[eid],roots=[])
        db.execute("INSERT INTO requests VALUES(?,?,?)",(sub,job["id"],actor))
        if job["result"]:
            notify(db,actor,sub,job["id"],job["result"])
    return eid


def record_response(db, call, actor, trace):
    """Persist the provider reply (or its absence) before normalization, in its own commit."""
    trace=dict(trace) if trace else {"outcome":"untraced"}
    choices=(trace.get("response") or {}).get("choices") or [{}]
    with transaction(db):
        db.execute("INSERT INTO responses VALUES(?,?,?,?,?,?)",
                   (call,time.time(),actor,str(trace.get("outcome")),choices[0].get("finish_reason"),
                    json.dumps(trace,sort_keys=True,default=str)))


def settle(db, call, actor, raw, view, used, shared, provided=None):
    """``provided`` is the provider's content when the controller rewrote it before validation."""
    with transaction(db):
        seen=[r["id"] for r in view["records"]]
        db.execute("UPDATE actors SET sleep=0,cursor=? WHERE id=?",(view["cursor"],actor))
        db.execute("SAVEPOINT action")
        try:
            eid=act(db,actor,json.loads(raw),seen,shared)
            status,reason="accepted",None
        except (TypeError,ValueError,KeyError,RecursionError) as exc:
            db.execute("ROLLBACK TO action")
            status,reason="rejected",f"{type(exc).__name__}: {exc}"[:200]
            eid=event(db,"rejected",actor,actor,{"text":str(exc)[:200]})
        db.execute("RELEASE action")
        db.execute("INSERT INTO turns VALUES(?,?,?,?)",(call,actor,eid,used))
        normalized=raw if provided is not None and provided!=raw else None
        db.execute("INSERT INTO validations VALUES(?,?,?,?,?)",(call,status,reason,eid,normalized))


def notify(db, actor, submission, job, receipt):
    recipients={actor}
    row=db.execute("SELECT body FROM events WHERE id=?",(submission,)).fetchone()
    proposal=json.loads(row[0])
    question=proposal.get("question")
    if question:
        q=db.execute("SELECT q.owner,e.actor FROM questions q JOIN events e ON e.id=q.id WHERE q.id=?",
                     (question,)).fetchone()
        recipients.update(i for i in q if i is not None)
    for peer in recipients:
        event(db,"delivery",-1,peer,{"job":job,"submission":submission,"question":question,
              "prediction":proposal["prediction"]},[receipt])


def finish(db, job, result=None, error=None):
    with transaction(db):
        if db.execute("SELECT result FROM jobs WHERE id=?",(job["id"],)).fetchone()[0]:
            return
        if error:
            receipt=event(db,"failed",-1,job["scope"],{"job":job["id"],"error":error},roots=[])
        else:
            version=json.loads(db.execute("SELECT value FROM config").fetchone()[0])["version"]
            result,roots=lab.receipt(result,version)
            first=db.execute("SELECT min(event) FROM requests WHERE job=?",(job["id"],)).fetchone()[0]
            receipt=event(db,"receipt",-1,job["scope"],dict(result,job=job["id"],originating_submission=first),roots=roots)
        db.execute("UPDATE jobs SET status=?,result=? WHERE id=?",("failed" if error else "done",receipt,job["id"]))
        for req in db.execute("SELECT * FROM requests WHERE job=?",(job["id"],)):
            notify(db,req["actor"],req["event"],job["id"],receipt)


def summary(db):
    return dict(events=dict(db.execute("SELECT kind,count(*) FROM events GROUP BY kind")),
                jobs=dict(db.execute("SELECT status,count(*) FROM jobs GROUP BY status")),
                questions=[dict(r) for r in db.execute("SELECT * FROM questions")],
                paired_shock_families=len({s for r in db.execute("SELECT roots FROM events WHERE kind='receipt'")
                                            for s in json.loads(r[0]) if s.startswith("shock:")}),
                accounted_tokens=db.execute("SELECT coalesce(sum(used),0) FROM turns").fetchone()[0])

def report(db):
    """Observable citations and challenge labels; no automatic scientific validity score."""
    result=summary(db)
    scientific=[]
    duplicates={}
    stale={}
    for r in db.execute("SELECT * FROM events ORDER BY id"):
        kind=r["kind"]
        data=json.loads(r["body"])
        refs=set(json.loads(r["refs"]))
        if kind=="revision":
            old=data["supersedes"]
            downstream={old}
            # Include descendants already present when the correction arrived.
            for before in db.execute("SELECT id,refs FROM events WHERE id>? AND id<? ORDER BY id",(old,r["id"])):
                if downstream.intersection(json.loads(before["refs"])):
                    downstream.add(before["id"])
            stale[r["id"]]=(downstream,[],{})
        for revision,(downstream,uses,seen) in stale.items():
            if kind=="exposure" and revision in data["shown"]:
                seen.setdefault(r["actor"],r["id"])
            if downstream & refs:
                downstream.add(r["id"])
                if kind in {"review","hypothesis"}:
                    uses.append({"event":r["id"],"challenged_refs":sorted(set(data.get("challenges",[])) & downstream),
                                 "after_direct_exposure":r["actor"] in seen})
        if kind in SCIENTIFIC or kind in {"submission","proposal","failed","declined"}:
            item=packed(r)
            item["roots"]=json.loads(r["roots"])
            if kind in {"review","hypothesis"}:
                key=(kind,data["text"])
                item["exact_repeat_of"]=duplicates.get(key)
                duplicates.setdefault(key,r["id"])
            scientific.append(item)
    result["turns"]=[dict(r) for r in db.execute("SELECT * FROM turns ORDER BY action")]
    result["responses"]=responses(db)
    result["archive"]=scientific
    result["revision_citations"]={k:{"downstream":uses,"first_direct_exposure":seen}
                                  for k,(_,uses,seen) in stale.items()}
    return result


def responses(db):
    """Per-call decision trace: provider reply as received, then validation disposition.

    A response without a validation row was received but never settled (for example a crash
    or an overrun stop); a validation without a response predates trace capture.
    """
    rows=db.execute("""SELECT r.call,r.ts,r.actor,r.outcome,r.finish,r.trace,v.status,v.reason,v.action,v.normalized
      FROM responses r LEFT JOIN validations v ON v.call=r.call ORDER BY r.call""")
    return [dict(call=r["call"],ts=r["ts"],actor=r["actor"],outcome=r["outcome"],finish_reason=r["finish"],
                 trace=json.loads(r["trace"]),
                 validation=None if r["status"] is None else
                 dict(status=r["status"],reason=r["reason"],action=r["action"],normalized=r["normalized"]))
            for r in rows]
