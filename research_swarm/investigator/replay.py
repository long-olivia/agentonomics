"""Import immutable Pilot 2 events into a separate read-only-analysis dataset."""
from hashlib import sha256
import json
import sqlite3
from . import work
from research_swarm.store import transaction

BASELINE_SHA = "32a63dadc147161209559e910a3d64b35d078b56becbcc8889c49ead65edce4e"


def replay(snapshot, destination):
    if sha256(snapshot.read_bytes()).hexdigest()!=BASELINE_SHA:
        raise ValueError("baseline digest mismatch")
    source=sqlite3.connect(snapshot.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
    source.row_factory=sqlite3.Row
    try:
        if source.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
            raise ValueError("baseline integrity failure")
        db=work.connect(destination)
        try:
            with transaction(db):
                existing=db.execute("SELECT value FROM config").fetchone()
                if existing and json.loads(existing[0])!={"replay":BASELINE_SHA}:
                    raise ValueError("destination belongs to another study")
                if not existing:
                    db.execute("INSERT INTO config VALUES(?)",(json.dumps({"replay":BASELINE_SHA}),))
                    mapping={}
                    for row in source.execute("SELECT * FROM events WHERE arm='pilot2/swarm' ORDER BY id"):
                        data=json.loads(row["data"])
                        refs=[mapping[i] for i in json.loads(row["refs"])]
                        kind=row["kind"]
                        payload=dict(data,original_event=row["id"])
                        roots=None
                        if kind=="source":
                            roots=["source:"+data["sha256"]]
                        if kind=="experiment":
                            proposal=work.event(db,"proposal",row["agent"],-1,
                                {"text":data["text"],"original_event":row["id"]},refs,roots=[])
                            kind="receipt"
                            payload={"design":data["design"],"samples":data["result"]["samples"],
                                     "proposal":proposal,"original_event":row["id"]}
                            refs=[proposal]
                            roots=["shock:institution-screen-v1:"+p["draws"] for p in payload["samples"]]
                        eid=work.event(db,kind,row["agent"],-1,payload,refs,roots)
                        mapping[row["id"]]=eid
                        if "tokens" in data:
                            db.execute("INSERT INTO turns VALUES(?,?,?,?)",(data["call"],row["agent"],eid,data["tokens"]))
            return work.summary(db)
        finally:
            db.close()
    finally:
        source.close()
