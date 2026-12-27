"""What version 2 would have shown for the reads that agents really asked for in recorded version 1 runs, and what a summary leaves out
when a published claim is checked. Reads the records, calls no model, changes nothing.

  python3 -m continuous_swarm_v2.replay continuous_swarm/records/cswarm-diag-a ... [--out FILE.json]

The requests are held fixed. Agents who had been shown their results would have asked for other things next, so this measures the
reading limit, not how a new run would go."""
import argparse
from collections import Counter
from decimal import Decimal
from itertools import combinations
import json
from pathlib import Path
import re
import sqlite3

from continuous_swarm import store
from continuous_swarm.flow import matches
from .summary import READING, size, view
from .tools import ASKED, ASKED_ORIGINAL, Tools

NUMBER = re.compile(r"(?<![\w.])\d*\.\d+(?![\w.]*\d)")
ROWS = dict(T="tasks", F="findings", C="challenges", X="experiments", M="messages")


def load(directory):
    """A private copy in memory of a finished, kept record. ``immutable`` leaves no lock files beside it."""
    source = sqlite3.connect(f"{(Path(directory) / 'organization.sqlite').resolve().as_uri()}?mode=ro&immutable=1", uri=True)
    db = sqlite3.connect(":memory:", isolation_level=None)
    source.backup(db)
    source.close()
    db.row_factory = sqlite3.Row
    store.verify(db)
    return db


def asked_for(call):
    """Object IDs of one recorded read, including those sent to a tool that does not exist."""
    args = call.get("args") if isinstance(call.get("args"), dict) else {}
    ids = args.get("ids") if call.get("tool") == "read" else args.get("read") if call.get("tool") == "Look" else None
    return [i for i in ids if isinstance(i, str)] if isinstance(ids, list) else []


def reads(directory, original=False):
    """One entry per requested object: what version 1 answered and what version 2 would have."""
    db = load(directory)
    ev = list(store.events(db))
    db.execute("DROP TRIGGER events_u")
    db.execute("DROP TRIGGER events_d")
    before = {(r["agent"], r["step"]): json.loads(r["body"]) for r in db.execute("SELECT * FROM transcript")}
    news = {r["n"]: r["object"] for r in db.execute("SELECT * FROM inbox")}
    final = {k: {r["id"]: tuple(r) for r in db.execute(f"SELECT * FROM {t}")} for k, t in ROWS.items()}
    for t in (*ROWS.values(), "report", "inbox", "events"):        # then rebuilt as the log goes on, so nothing is seen early
        db.execute(f"DELETE FROM {t}")
    tools, out, open_ = Tools(db, None), [], {}
    for e in ev:
        kind, who, oid, b = e["kind"], e["actor"], e["object"], e["body"]
        if kind in ("task_created", "finding_published", "challenged", "message_sent", "experiment_requested"):
            row = final[oid[0]][oid]
            db.execute(f"INSERT INTO {ROWS[oid[0]]} VALUES({','.join('?' * len(row))})", row)
            if oid[0] == "X":
                db.execute("UPDATE experiments SET status='queued', result=NULL WHERE id=?", (oid,))
        elif kind == "experiment_finished":
            db.execute("UPDATE experiments SET status=?, result=? WHERE id=?", (*[final["X"][oid][i] for i in (2, 5)], oid))
        elif kind == "report_edited":
            db.execute("INSERT OR REPLACE INTO report VALUES(?,?,?,?,?,?)", (oid[2:], b["text"], json.dumps(b["refs"]), int(b["conjecture"]), b["version"], who))
        elif kind == "step_started":                    # queued reading arrives after the step's own news
            left = READING - sum(size(view(db, news[n])) for n in b["inbox"] if news[n])
            for r in db.execute("SELECT * FROM inbox WHERE agent=? AND seen=0 ORDER BY n", (who,)).fetchall():
                need = size(view(db, r["object"], r["reason"] == ASKED_ORIGINAL))
                if need <= left:
                    left -= need
                    db.execute("UPDATE inbox SET seen=1 WHERE n=?", (r["n"],))
                    for x in open_.pop((who, r["object"]), []):
                        x["v2"], x["steps_later"] = "shown later", int(oid.split(".")[1]) - x["step"]
                else:
                    db.execute("UPDATE inbox SET seen=0 WHERE n=?", (r["n"],))
        elif kind == "response":
            step = int(oid.split(".")[1])
            tools.begin()
            body = before[who, step]
            raw = json.loads(b["raw"])["calls"] if b["raw"] else []
            for call, result in zip(raw, body["results"]):
                ids = list(dict.fromkeys(asked_for(call)))
                if not ids:
                    continue
                old = {o["id"]: o for o in result.get("objects", [])} if isinstance(result, dict) else {}
                new = {o["id"]: o for o in tools.read(e["t"], who, ids, original)["objects"]}
                for i in ids:
                    was = "shown" if i in old and "error" not in old[i] else "no room" if i in old and "no room" in old[i]["error"] else "request refused"
                    x = dict(run=Path(directory).name, agent=who, step=step, object=i, v1=was,
                             v2="unknown" if "error" in new[i] else "queued to the end" if "queued" in new[i] else "shown")
                    out.append(x)
                    if "queued" in new[i]:
                        open_.setdefault((who, i), []).append(x)
    db.close()
    return out


def numbers(x):
    if isinstance(x, dict):
        return set().union(set(), *(numbers(v) for v in x.values()))
    if isinstance(x, (list, tuple)):
        return set().union(set(), *(numbers(v) for v in x))
    return {abs(Decimal(str(x)))} if isinstance(x, (int, float)) and not isinstance(x, bool) else set()


def claims(directory):
    """Every decimal number in a finding, report section or message, looked up in the experiments it rests on."""
    db, out = load(directory), []
    for e in store.events(db, "finding_published", "report_edited", "message_sent"):
        b = e["body"]
        roots = sorted(set().union(set(), *(store.finding_roots(db, r) for r in b["refs"])))
        done = [x for x in roots if store.get(db, x)["status"] == "done"]
        short, whole = [set().union(set(), *(numbers({k: v for k, v in view(db, x, o).items() if k != "id"}) for x in done)) for o in (False, True)]
        said = list(dict.fromkeys(NUMBER.findall(" ".join(str(b.get(k, "")) for k in ("claim", "scope", "text")))))
        out.append(dict(run=Path(directory).name, object=e["object"], author=e["actor"], experiments=done, numbers=len(said),
                        in_original=sum(matches(n, whole) for n in said), in_summary=sum(matches(n, short) for n in said),
                        only_in_original=[n for n in said if matches(n, whole) and not matches(n, short)],
                        in_neither=[n for n in said if not matches(n, whole)]))
    db.close()
    return out


def pairs(directory):
    """For each pair of designs and measure: can a summary show whether every seed agrees on which is larger?"""
    db, count = load(directory), Counter()
    for r in db.execute("SELECT id FROM experiments WHERE status='done'").fetchall():
        for a, b in combinations(store.show(db, r["id"])["results"], 2):
            for m in a["mean"]:
                x, y = [s[m] for s in a["per_seed"]], [s[m] for s in b["per_seed"]]
                if None in x or None in y:
                    count["undefined for some seed"] += 1
                elif min(x) == max(x) and min(y) == max(y) or max(x) < min(y) or max(y) < min(x):
                    count["summary is enough"] += 1
                else:
                    count["needs the original"] += 1
    db.close()
    return dict(count)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("directories", type=Path, nargs="+")
    p.add_argument("--out", type=Path)
    a = p.parse_args(argv)
    result = {}
    for d in a.directories:
        summary, full = reads(d), reads(d, original=True)
        table = lambda xs: {k: n for k, n in sorted(Counter(f"{x['v1']} -> {x['v2']}" for x in xs).items())}
        later = Counter(x["steps_later"] for x in summary if "steps_later" in x)
        result[d.name] = dict(reads=table(summary), steps_waited=dict(later), if_every_read_asked_for_originals=table(full),
                              claims=claims(d), same_seed_comparisons=pairs(d))
    text = json.dumps(result, indent=1)
    if a.out:
        a.out.write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
