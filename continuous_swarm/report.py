"""Reads a run back from its event log: who used what, what built on what, who asked whom, and why anyone woke. It counts and
links recorded events. It does not judge whether a claim is right."""
from collections import Counter, defaultdict
import json
from pathlib import Path

from . import store
from .store import clip


def summarize(db):
    ev = list(store.events(db))
    kinds = Counter(e["kind"] for e in ev)
    start = next(e for e in ev if e["kind"] == "run_started")["body"]["config"]
    names = [f"A{i + 1}" for i in range(start["agents"])]
    author, made = {}, {}
    for e in ev:
        if e["kind"] in ("task_created", "finding_published", "challenged", "experiment_requested", "message_sent"):
            author[e["object"]] = e["actor"]
            made[e["object"]] = e["seq"]
    links = []          # (kind of work, id, author, cited id, cited author)
    for e in ev:
        if e["kind"] in ("finding_published", "report_edited", "task_created", "task_completed", "challenged", "message_sent"):
            links += [(e["kind"], e["object"], e["actor"], r, author.get(r)) for r in e["body"].get("refs", ())]
        if e["kind"] == "experiment_requested" and e["body"]["replicates"]:
            x = e["body"]["replicates"]
            links.append(("replication", e["object"], e["actor"], x, author.get(x)))
    per = {n: Counter() for n in names}
    for e in ev:
        if e["actor"] in per:
            per[e["actor"]][e["kind"]] += 1
            if e["kind"] in ("response", "response_after_halt"):
                per[e["actor"]]["tokens"] += e["body"]["usage"]["total_tokens"]
    asked = Counter((e["actor"], e["body"]["owner"]) for e in ev if e["kind"] == "task_created" and e["body"]["status"] == "assigned")
    asked += Counter((e["actor"], e["body"]["to"]) for e in ev if e["kind"] == "task_assigned" and e["body"]["to"] != e["actor"])
    talk = Counter((e["actor"], e["body"]["to"]) for e in ev if e["kind"] == "message_sent")
    tasks = {r["id"]: dict(r) for r in db.execute("SELECT * FROM tasks")}
    leads = Counter()   # agents who split a task and gave its parts to others
    for t in tasks.values():
        if t["parent"] and t["owner"] and t["owner"] != t["creator"]:
            leads[t["creator"]] += 1
    findings = [dict(id=r["id"], author=r["author"], claim=r["claim"], status=r["status"], conjecture=bool(r["conjecture"]),
                     refs=json.loads(r["refs"]), experiments=sorted(store.finding_roots(db, r["id"])),
                     supersedes=r["supersedes"]) for r in db.execute("SELECT * FROM findings")]
    ended = Counter(e["body"]["why"] for e in ev if e["kind"] == "session_ended")
    sessions = [e["body"] for e in ev if e["kind"] == "session_ended"]
    edge = lambda c: [dict(source=a, to=b, n=n) for (a, b), n in sorted(c.items())]
    pauses = [e["body"] for e in ev if e["kind"] == "run_paused"]
    return dict(
        organization="flat" if start["lead"] is None else f"led by {start['lead']}", budget=start["budget"],
        ended=pauses[-1] if pauses else "still running or interrupted", log_head=store.verify(db),
        tokens=sum(p["tokens"] for p in per.values()), agents={n: dict(sorted(c.items())) for n, c in per.items()},
        steps=kinds["step_started"], lost_calls=kinds["response_unavailable"], refused_requests=kinds["request_refused"],
        rejected_replies=kinds["reply_rejected"],
        sessions=dict(total=len(sessions), nothing_new=sum(not s["new_things"] for s in sessions), ended=dict(ended)),
        waits=dict(waiting=kinds["waiting"], deadlocks=kinds["deadlock"], stranded=kinds["stranded_wait"],
                   abandoned=kinds["wait_abandoned"]), quiescent=kinds["quiescent"],
        experiments=dict(run=kinds["experiment_finished"], requested=kinds["experiment_requested"], reused=kinds["experiment_reused"],
                         failed=sum(e["kind"] == "experiment_finished" and "error" in e["body"] for e in ev),
                         replications=sum(link[0] == "replication" for link in links)),
        tasks=dict(Counter(t["status"] for t in tasks.values())), delegations=edge(asked), declined=kinds["task_declined"],
        messages=edge(talk), challenges=dict(raised=kinds["challenged"], answered=kinds["challenge_answered"]),
        intermediate_leads=dict(leads), findings=findings,
        building=dict(citations=len(links), of_others=sum(w is not None and w != a for _, _, a, _, w in links),
                      findings_citing_findings=sum(k == "finding_published" and r[0] == "F" for k, _, _, r, _ in links),
                      cited_without_reading=sum(len(e["body"].get("unseen", ())) for e in ev)))


NOTED = {"woken": lambda b: "woken: " + "; ".join(w["reason"] + (f" [{w['object']}]" if w["object"] else "") for w in b["why"]),
         "waiting": lambda b: f"waits for {', '.join(b['objects'])}", "deadlock": lambda b: f"DEADLOCK broken: {b['waits']}",
         "stranded_wait": lambda b: f"wait that nobody could settle: {b['waits']}",
         "wait_abandoned": lambda b: f"wait dropped after no progress ({b['kind']})",
         "quiescent": lambda b: f"everyone idle; told {b['told']}; unfinished: {', '.join(b['unfinished']) or 'nothing'}",
         "session_ended": lambda b: f"session {b['session']} ended ({b['why']}) after {b['steps']} steps",
         "experiment_finished": lambda b: "failed: " + b["error"] if b.get("error") else "finished",
         "step_intent": lambda b: "intends: " + b["intent"], "task_created": lambda b: f"new task ({b['status']}, owner {b['owner']}): {b['title']}",
         "task_claimed": lambda b: "claimed", "task_assigned": lambda b: f"asks {b['to']} to take it",
         "task_declined": lambda b: f"declined: {b['reason']}", "task_completed": lambda b: f"completed: {b['result']}",
         "experiment_requested": lambda b: f"replicates {b['replicates']}" if b["replicates"] else "new experiment",
         "experiment_reused": lambda b: "asked for an experiment that already exists",
         "finding_published": lambda b: f"finding, refs {', '.join(b['refs']) or 'none (conjecture)'}: {b['claim']}",
         "challenged": lambda b: f"challenges {b['target']}: {b['text']}", "challenge_answered": lambda b: f"answers: {b['text']}",
         "message_sent": lambda b: f"to {b['to']}" + (f", reply to {b['reply_to']}" if b["reply_to"] else "") + f": {b['text']}",
         "report_edited": lambda b: f"report version {b['version']}, refs {', '.join(b['refs'])}",
         "note_written": lambda b: f"notebook [{b['section']}]: {b['text']}", "request_refused": lambda b: f"refused {b['tool']}: {b['reason']}",
         "reply_rejected": lambda b: f"unusable reply: {b['reason']}", "response_unavailable": lambda b: "no reply arrived",
         "share_used": lambda b: "used its share of the budget", "run_paused": lambda b: f"run paused: {b['reason']}",
         "run_continued": lambda b: "run continued"}


def trace(db, s):
    begin = db.execute("SELECT t FROM events ORDER BY seq LIMIT 1").fetchone()[0]
    out = [f"# Run trace ({s['organization']})", "", f"{s['tokens']:,} tokens, {s['steps']} steps, {s['sessions']['total']} sessions. "
           "Quoted text was written by the agents and has not been checked.", "", "## Report", ""]
    for r in db.execute("SELECT * FROM report ORDER BY rowid"):
        refs = json.loads(r["refs"])
        roots = sorted(set().union(set(), *(store.finding_roots(db, x) for x in refs)))
        out += [f"### {clip(r['section'], 60)} (version {r['version']}, {r['author']})", "", r["text"], "",
                f"Cites {', '.join(refs) or 'nothing (conjecture)'}. Rests on experiments: {', '.join(roots) or 'none'}.", ""]
    out += ["## Findings and what they rest on", "", "| ID | Author | Status | Cites | Experiments behind it | Claim |", "|---|---|---|---|---|---|"]
    cell = lambda x: " ".join(str(x).split()).replace("|", "\\|")
    for f in s["findings"]:
        out.append("| " + " | ".join(cell(x) for x in (f["id"], f["author"], f["status"] + (", conjecture" if f["conjecture"] else ""),
                   ", ".join(f["refs"]) or "none", ", ".join(f["experiments"]) or "none", clip(f["claim"], 300))) + " |")
    out += ["", "## Tasks", ""]
    kids = defaultdict(list)
    for r in db.execute("SELECT * FROM tasks ORDER BY rowid"):
        kids[r["parent"]].append(r)

    def tree(parent, depth):
        for r in kids[parent]:
            out.append(f"{'  ' * depth}- {r['id']} [{r['status']}] {cell(r['title'])} (created by {r['creator']}, owner {r['owner'] or 'none'})")
            tree(r["id"], depth + 1)
    tree(None, 0)
    out += ["", "## Timeline", ""]
    for e in store.events(db, *NOTED):
        out.append(f"- {(e['t'] - begin) / 60:.1f} min, {e['actor'] or 'system'}{' ' + e['object'] if e['object'] else ''}: "
                   f"{cell(clip(NOTED[e['kind']](e['body']), 500))}")
    return "\n".join(out) + "\n"


def write(directory):
    directory = Path(directory)
    db = store.readonly(directory / "organization.sqlite")
    try:
        s = summarize(db)
        (directory / "summary.json").write_text(json.dumps(s, indent=1, sort_keys=True) + "\n")
        (directory / "TRACE.md").write_text(trace(db, s))
    finally:
        db.close()
    return f"{s['organization']}: {s['tokens']:,} tokens, {len(s['findings'])} findings. See {directory / 'TRACE.md'}"
