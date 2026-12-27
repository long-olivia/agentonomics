"""What an agent is told. Every difference from version 1's instructions is one of the replacements below; nothing else changes."""
import json

from continuous_swarm import prompts as v1, store
from continuous_swarm.prompts import direction  # noqa: F401
from continuous_swarm.store import clip
from .summary import READING, view as display
from .tools import ASKED, ASKED_ORIGINAL, MOST

START, END = "TOOLS (args; ? = optional)\n", "IDs: T task,"
TOOLS = """TOOLS. The names before the brackets are the only tools. ? marks an optional argument, [] a list.
- browse(kind?, query?, before?) lists shared objects. read(ids[], original?) shows 1 to """ + str(MOST) + """ objects.
- note(section, text): your private notebook. It replaces that section; "" deletes it; up to 6 sections of 1,500 bytes, 5,000 in all.
- create_task(title, goal, assign_to?, parent?, refs?), claim(task), assign(task, to), decline(task, reason), complete_task(task, result, refs?)
- run_experiment(designs[], seeds[], rounds?), replicate(experiment): same designs, seeds chosen by the system.
- publish_finding(claim, scope, confidence, refs?, conjecture?, task?, supersedes?): confidence is low, medium or high.
- challenge(target, text, refs?), answer_challenge(challenge, text, refs?)
- message(to, text, refs?, reply_to?): to is a name or "all". A message to one agent wakes them. One to "all" does not.
- edit_report(section, text, version, refs?, conjecture?): the shared report. version is the current one, 0 if new. Read it with id R:<section>.
- wait_for(ids[], minutes?, note?), always the last call: 1 to 6 IDs, at most 30 minutes. It wakes you when any one settles; if other news wakes
  you first, you are still told when it settles.
- finish(summary?), always the last call: sleep until something concerns you.
"""
CHANGES = (
    ("carried out in order. Your intent is logged for the operator.",
     "carried out in order. Your intent is logged for the operator.\n"
     "  Each result says done true or false. A call that is not done changed nothing, and the reason is given. All calls of a step are\n"
     "  written before any is carried out, so nothing in it, such as a message or a note, can know whether the others were done. Results\n"
     "  come by themselves in your next step; no wait is needed for them."),
    ("\nEXPERIMENTS\n", "\nREADING\n"
     f"A step can show you {READING:,} bytes through read and browse. An experiment is shown as a summary of about 1,000 to 3,400 bytes: its exact\n"
     "settings and, for every measure, the mean, the lowest and the highest seed. read with original true shows every seed's values, up to\n"
     "7,500 bytes. What does not fit is queued and shown in a later step without asking again.\n\nEXPERIMENTS\n"),
    ("Results give each design's mean and per-seed values after the first 20 rounds:", "Results cover each design after the first 20 rounds:"))


def revise(text):
    a, b = text.index(START), text.index(END)
    text = text[:a] + TOOLS + text[b:]
    for old, new in CHANGES:
        if text.count(old) != 1:
            raise RuntimeError("version 1's instructions are not the ones this version was written for")
        text = text.replace(old, new)
    return text


def system(cfg, name):
    return revise(v1.system(cfg, name))


def shorten(step, level):
    """A past step at decreasing detail: 0 full, 1 clipped results, 2 one line. A refused call is never listed as done."""
    if level < 2:
        return v1.shorten(step, level)
    out = dict(step=step["step"], intended=clip(step["intent"], 160), done=[], not_done=[])
    for c, r in zip(step["calls"], step["results"]):
        out["done" if isinstance(r, dict) and r.get("done") else "not_done"].append(c["tool"])
    return out


def build(db, cfg, name, now, left):
    """Version 1's working view, with experiments as summaries and queued reading delivered whole. Returns the text, the inbox rows it
    carries and the objects it shows."""
    size = lambda x: len(json.dumps(x, ensure_ascii=False).encode()) + 2
    a = db.execute("SELECT * FROM agents WHERE name=?", (name,)).fetchone()
    index = [r["object"] for r in db.execute("""SELECT object, max(seq) AS n FROM events WHERE kind IN ('task_created','task_claimed',
        'task_assigned','task_declined','task_completed','finding_published','challenged','challenge_answered',
        'experiment_requested','report_edited') GROUP BY object ORDER BY n DESC LIMIT 15""")]
    mine = db.execute("SELECT * FROM tasks WHERE owner=? AND status IN ('claimed','assigned') ORDER BY rowid DESC LIMIT 6", (name,))
    view = dict(
        you=name, starting_direction=direction(cfg, name) + " (a suggestion; follow or leave it)",
        minutes_since_your_last_step=round((now - a["seen_at"]) / 60, 1) if a["seen_at"] else None,
        organization_budget_left=f"{left:.0%}",
        notebook={r["section"]: r["text"] for r in db.execute("SELECT * FROM notebook WHERE agent=? ORDER BY section", (name,))},
        your_tasks=[dict(id=r["id"], status=r["status"], title=r["title"], goal=clip(r["goal"], 300), creator=r["creator"],
                         parent=r["parent"]) for r in mine],
        shared_record_latest_first=[store.line(db, o) for o in index], recent_steps=[], new=[])
    past = [json.loads(r["body"]) for r in
            db.execute("SELECT body FROM transcript WHERE agent=? ORDER BY step DESC LIMIT 40", (name,))]
    room = cfg.context_bytes - size(view) - 100
    full = [o for s in past[:1] for o in s.get("full", [])]
    for s in past:
        s.pop("full", None)
    if past and size(past[0]) > room:               # what the last step returned is always shown whole; its own long requests may not be
        past[0] = dict(past[0], calls=[dict(c, args=clip(c["args"], 200)) for c in past[0]["calls"]])
    newest = size(past[0]) if past else 0
    if newest > room:
        raise RuntimeError("context does not fit")
    carried, spare, waiting, given = [], min(8000, room - newest), [], set()
    rows = db.execute("SELECT * FROM inbox WHERE agent=? AND seen=0 AND reason NOT IN (?,?) ORDER BY wake DESC, n LIMIT 12",
                      (name, ASKED, ASKED_ORIGINAL)).fetchall()
    for r in rows:
        item, whole = dict(why=r["reason"]), bool(r["object"])
        if whole:
            item["object"] = display(db, r["object"])
            if size(item) > spare and not carried:
                item, whole = dict(item, object=clip(item["object"], max(200, spare - 400))), False
        if size(item) > spare:
            break
        if whole:
            full.append(r["object"])
            given.add((r["object"], False))
        view["new"].append(item)
        carried.append(r["n"])
        spare -= size(item)
        room -= size(item)
    spare = min(READING * 5 // 4 - sum(size(x) for x in view["new"]), room - newest - 300)       # the same reading, with this view's spacing
    for r in db.execute("SELECT * FROM inbox WHERE agent=? AND seen=0 AND reason IN (?,?) ORDER BY n", (name, ASKED, ASKED_ORIGINAL)).fetchall():
        form = (r["object"], r["reason"] == ASKED_ORIGINAL)
        item = dict(why=r["reason"], object=display(db, *form))
        if form in given:                           # already in this view as news
            carried.append(r["n"])
        elif size(item) > spare:
            waiting.append(r["object"])             # whole or not yet: a queued object is never cut
        else:
            full.append(r["object"])
            view["new"].append(item)
            carried.append(r["n"])
            given.add(form)
            spare -= size(item)
            room -= size(item)
    if waiting:
        view["still_queued_to_read"] = waiting[:24]
        room -= size(waiting[:24]) + 30
    for i, body in enumerate(past):
        for level in range(0 if i < 4 else 1 if i < 10 else 2, 3):
            s = shorten(body, level)
            if size(s) <= (room if level or not i else room * .6):
                break
        else:
            break
        view["recent_steps"].insert(0, s)
        room -= size(s)
    text = json.dumps(view, ensure_ascii=False)
    if len(text.encode()) > cfg.context_bytes:
        raise RuntimeError("context does not fit")
    return text, carried, full
