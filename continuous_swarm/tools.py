"""What an agent can do. Each tool checks its arguments, changes shared state and logs one event. A refused request
changes nothing, and the agent is told why. No tool is ever required."""
import json

from . import market_lab, store
from .market_lab import canonical
from .store import append, clip, get, new_id, notify, watchers

SECTIONS, NOTE_BYTES, NOTEBOOK_BYTES, RESULT_BYTES = 6, 1500, 5000, 8000
SPEC = {    # name: (required, optional)
    "browse": ((), ("kind", "query", "before")), "read": (("ids",), ()), "note": (("section", "text"), ()),
    "create_task": (("title", "goal"), ("assign_to", "parent", "refs")), "claim": (("task",), ()),
    "assign": (("task", "to"), ()), "decline": (("task", "reason"), ()), "complete_task": (("task", "result"), ("refs",)),
    "run_experiment": (("designs", "seeds"), ("rounds",)), "replicate": (("experiment",), ()),
    "publish_finding": (("claim", "scope", "confidence"), ("refs", "conjecture", "task", "supersedes")),
    "challenge": (("target", "text"), ("refs",)), "answer_challenge": (("challenge", "text"), ("refs",)),
    "message": (("to", "text"), ("refs", "reply_to")), "edit_report": (("section", "text", "version"), ("refs", "conjecture")),
    "wait_for": (("ids",), ("minutes", "note")), "finish": ((), ("summary",))}
ENDS = ("wait_for", "finish")
PRODUCTIVE = {"create_task", "claim", "assign", "decline", "complete_task", "run_experiment", "replicate", "publish_finding",
              "challenge", "answer_challenge", "message", "edit_report"}


def words(value, limit, what="text"):
    if not isinstance(value, str) or not value.strip() or len(value.encode()) > limit:
        raise ValueError(f"{what} must be text of at most {limit} bytes")
    return value.strip()


class Tools:
    def __init__(self, db, cfg):
        self.db, self.cfg = db, cfg
        self.begin()

    def begin(self):
        """Start of a step: how much its results may show, and which objects they show in full."""
        self.room, self.full = RESULT_BYTES, []

    # ---------- shared checks ----------
    def refs(self, agent, refs):
        """Existing, visible objects. Returns the list and the ones this agent was never shown in full."""
        if refs is None:
            refs = []
        if not isinstance(refs, list) or len(refs) > 12 or any(not isinstance(r, str) for r in refs):
            raise ValueError("refs must be a list of at most 12 object IDs")
        refs = list(dict.fromkeys(refs))
        missing = [r for r in refs if not store.visible(self.db, agent, r)]
        if missing:
            raise ValueError(f"unknown references: {', '.join(missing)[:200]}")
        return refs, [r for r in refs if not store.knows(self.db, agent, r)]

    def obj(self, oid, letter, what):
        row = get(self.db, oid) if isinstance(oid, str) and oid[:1] == letter else None
        if row is None:
            raise ValueError(f"no such {what}: {oid!r}"[:120])
        return row

    def peer(self, name):
        if name not in self.cfg.names():
            raise ValueError(f"agents are {', '.join(self.cfg.names())}")
        return name

    def unread(self, agent):
        """A direct message arrived while this step was being written: show it before anything is made final."""
        if self.db.execute("SELECT 1 FROM inbox WHERE agent=? AND seen=0 AND wake=1 AND object LIKE 'M%'", (agent,)).fetchone():
            raise ValueError("held: a direct message arrived meanwhile. It is shown next; repeat this if it still holds")

    def resolved(self, oid, why, t):
        """Wake every agent waiting on this object."""
        for name in sorted(watchers(self.db, oid)):
            notify(self.db, t, name, why, oid)

    # ---------- entry point ----------
    def apply(self, t, agent, name, args):
        if not isinstance(name, str) or name not in SPEC:
            raise ValueError(f"unknown tool {str(name)[:40]!r}")
        need, may = SPEC[name]
        if not isinstance(args, dict) or not set(need) <= set(args) <= {*need, *may}:
            raise ValueError(f"{name} needs {list(need)} and allows {list(may)}")
        return getattr(self, name)(t, agent, **args)

    # ---------- reading and private memory ----------
    def browse(self, t, agent, kind=None, query=None, before=None):
        kinds = dict(task="T", finding="F", challenge="C", experiment="X", message="M", report="R")
        if kind is not None and kind not in kinds:
            raise ValueError(f"kind is one of {', '.join(kinds)}")
        if query is not None:
            query = words(query, 100, "query").lower()
        if before is not None and type(before) is not int:
            raise ValueError("before is a number from an earlier browse")
        ids, last = [], None
        rows = self.db.execute("""SELECT min(seq) AS n, object FROM events WHERE kind IN ('task_created','finding_published',
            'challenged','experiment_requested','message_sent','report_edited') GROUP BY object ORDER BY n DESC""")
        for r in rows:
            o = r["object"]
            if (before is None or r["n"] < before) and (kind is None or o[0] == kinds[kind]) and store.visible(self.db, agent, o) \
                    and (query is None or query in canonical(store.show(self.db, o)).lower()):
                if len(ids) == 25:
                    return dict(objects=ids, more_before=last)
                ids.append(store.line(self.db, o))
                last = r["n"]
        return dict(objects=ids)

    def read(self, t, agent, ids):
        if not isinstance(ids, list) or not 1 <= len(ids) <= 6:
            raise ValueError("ids is a list of 1 to 6 object IDs")
        out, full = [], []
        for oid in dict.fromkeys(i for i in ids if isinstance(i, str)):
            if not store.visible(self.db, agent, oid):
                out.append(dict(id=oid[:40], error="no such object"))
                continue
            body = store.show(self.db, oid)
            size = len(canonical(body).encode())
            if size > self.room:
                out.append(dict(id=oid, error="no room left in this step; read it alone"))
                continue
            self.room -= size
            out.append(body)
            full.append(oid)
        self.full += full
        return dict(objects=out)

    def note(self, t, agent, section, text):
        section = words(section, 40, "section")
        if text == "":
            self.db.execute("DELETE FROM notebook WHERE agent=? AND section=?", (agent, section))
        else:
            text = words(text, NOTE_BYTES)
            held = [r["section"] for r in self.db.execute("SELECT section FROM notebook WHERE agent=?", (agent,))]
            if section not in held and len(held) >= SECTIONS:
                raise ValueError(f"at most {SECTIONS} sections; replace or empty one of: {', '.join(held)}")
            others = sum(len(r["text"].encode()) for r in self.db.execute(
                "SELECT text FROM notebook WHERE agent=? AND section<>?", (agent, section)))
            if others + len(text.encode()) > NOTEBOOK_BYTES:
                raise ValueError(f"the notebook holds {NOTEBOOK_BYTES} bytes in all; shorten a section")
            step = self.db.execute("SELECT steps FROM agents WHERE name=?", (agent,)).fetchone()[0]
            self.db.execute("INSERT OR REPLACE INTO notebook VALUES(?,?,?,?)", (agent, section, text, step))
        append(self.db, t, "note_written", agent, dict(section=section, text=text))
        return dict(saved=section)

    # ---------- tasks ----------
    def create_task(self, t, agent, title, goal, assign_to=None, parent=None, refs=None):
        title, goal = words(title, 160, "title"), words(goal, 1200, "goal")
        if parent is not None:
            self.obj(parent, "T", "task")
        refs, unseen = self.refs(agent, refs)
        owner = self.peer(assign_to) if assign_to is not None else None
        oid = new_id(self.db, "T")
        status = "open" if owner is None else "claimed" if owner == agent else "assigned"
        self.db.execute("INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (oid, title, goal, agent, owner, parent, status, t + self.cfg.lease_minutes * 60, None, canonical(refs)))
        append(self.db, t, "task_created", agent, dict(title=title, goal=goal, owner=owner, parent=parent, status=status, refs=refs,
                                                       unseen=unseen), oid)
        if status == "assigned":
            notify(self.db, t, owner, f"{agent} asks you to take this task; you may claim, assign or decline it", oid)
        return dict(id=oid, status=status)

    def owned(self, t, row):
        """A claim lapses when its owner has done nothing for the lease time and is not waiting on something."""
        return row["status"] == "claimed" and (row["lease"] > t or self.db.execute(
            "SELECT 1 FROM waits WHERE agent=?", (row["owner"],)).fetchone() is not None)

    def closed(self, row):
        if row["status"] == "done":
            raise ValueError(f"{row['id']} is finished. Create a follow-up task with it as parent if something is missing")

    def claim(self, t, agent, task):
        row = self.obj(task, "T", "task")
        self.closed(row)
        if self.owned(t, row) and row["owner"] != agent:
            raise ValueError(f"{row['owner']} is working on {task}")
        if row["status"] == "assigned" and row["owner"] != agent and row["lease"] > t:
            raise ValueError(f"{task} is offered to {row['owner']}")
        self.db.execute("UPDATE tasks SET owner=?,status='claimed',lease=? WHERE id=?",
                        (agent, t + self.cfg.lease_minutes * 60, task))
        append(self.db, t, "task_claimed", agent, {"from": row["owner"] if row["owner"] != agent else None}, task)
        return dict(id=task, status="claimed")

    def assign(self, t, agent, task, to):
        row = self.obj(task, "T", "task")
        self.closed(row)
        self.peer(to)
        if row["status"] != "open" and agent not in (row["owner"], *((row["creator"],) if not self.owned(t, row) else ())):
            raise ValueError(f"{task} belongs to {row['owner']}; ask them")
        status = "claimed" if to == agent else "assigned"
        self.db.execute("UPDATE tasks SET owner=?,status=?,lease=? WHERE id=?", (to, status, t + self.cfg.lease_minutes * 60, task))
        append(self.db, t, "task_assigned", agent, dict(to=to, previous=row["owner"]), task)
        if to != agent:
            notify(self.db, t, to, f"{agent} asks you to take this task; you may claim, assign or decline it", task)
        return dict(id=task, status=status)

    def decline(self, t, agent, task, reason):
        row = self.obj(task, "T", "task")
        self.closed(row)
        reason = words(reason, 600, "reason")
        if row["owner"] != agent:
            raise ValueError(f"{task} is not yours")
        self.db.execute("UPDATE tasks SET owner=NULL,status='open' WHERE id=?", (task,))
        append(self.db, t, "task_declined", agent, dict(reason=reason), task)
        if row["creator"] != agent:
            notify(self.db, t, row["creator"], f"{agent} declined: {reason}", task)
        self.resolved(task, f"{agent} declined: {reason}", t)
        return dict(id=task, status="open")

    def complete_task(self, t, agent, task, result, refs=None):
        row = self.obj(task, "T", "task")
        self.closed(row)
        if row["owner"] != agent or row["status"] != "claimed":
            raise ValueError(f"claim {task} before completing it")
        result = words(result, 1500, "result")
        refs, unseen = self.refs(agent, refs)
        self.unread(agent)
        self.db.execute("UPDATE tasks SET status='done',result=?,refs=? WHERE id=?", (result, canonical(refs), task))
        append(self.db, t, "task_completed", agent, dict(result=result, refs=refs, unseen=unseen), task)
        told = watchers(self.db, task)
        self.resolved(task, f"{agent} completed this task", t)
        if row["creator"] != agent and row["creator"] not in told:
            notify(self.db, t, row["creator"], f"{agent} completed this task", task)
        return dict(id=task, status="done")

    # ---------- experiments ----------
    def queue(self, t, agent, spec, replicates=None):
        key = canonical(spec)
        row = self.db.execute("SELECT * FROM experiments WHERE spec=?", (key,)).fetchone()
        if row:
            self.db.execute("INSERT OR IGNORE INTO followers VALUES(?,?)", (row["id"], agent))
            append(self.db, t, "experiment_reused", agent, dict(status=row["status"]), row["id"])
            if row["status"] == "done":
                self.full.append(row["id"])
            return dict(note="this exact experiment already exists", **store.show(self.db, row["id"]))
        oid = new_id(self.db, "X")
        self.db.execute("INSERT INTO experiments VALUES(?,?,?,?,?,?)", (oid, key, "queued", agent, replicates, None))
        self.db.execute("INSERT INTO followers VALUES(?,?)", (oid, agent))
        append(self.db, t, "experiment_requested", agent, dict(spec=spec, replicates=replicates), oid)
        return dict(id=oid, status="queued", seeds=spec["seeds"],
                    note="you will be told when it finishes; go on, or wait_for it")

    def run_experiment(self, t, agent, designs, seeds, rounds=100):
        return self.queue(t, agent, market_lab.validate(dict(designs=designs, seeds=seeds, rounds=rounds)))

    def replicate(self, t, agent, experiment):
        row = self.obj(experiment, "X", "experiment")
        source = row["replicates"] or experiment
        n = self.db.execute("SELECT count(*) FROM experiments WHERE replicates=?", (source,)).fetchone()[0]
        spec = json.loads(get(self.db, source)["spec"])
        return self.queue(t, agent, market_lab.replication(spec, n), source)

    def finish_experiment(self, t, oid, result=None, error=None):
        row = get(self.db, oid)
        self.db.execute("UPDATE experiments SET status=?,result=? WHERE id=?",
                        ("done" if error is None else "failed", canonical(result) if error is None else error, oid))
        append(self.db, t, "experiment_finished", None, dict(error=error) if error else dict(result=result), oid)
        why = "this experiment finished" if error is None else f"this experiment failed ({error})"
        for name in sorted(watchers(self.db, oid) | {r[0] for r in self.db.execute("SELECT agent FROM followers WHERE experiment=?", (oid,))}):
            notify(self.db, t, name, why, oid)
        return row["requester"]

    # ---------- findings and challenges ----------
    def supported(self, refs, conjecture):
        if type(conjecture) is not bool:
            raise ValueError("conjecture is true or false")
        if not conjecture and not [r for r in refs if r[0] in "XFM" or r[0] == "T" and get(self.db, r)["status"] == "done"]:
            raise ValueError("cite what this rests on in refs, or mark it conjecture: true")

    def publish_finding(self, t, agent, claim, scope, confidence, refs=None, conjecture=False, task=None, supersedes=None):
        claim, scope = words(claim, 800, "claim"), words(scope, 400, "scope")
        if confidence not in ("low", "medium", "high"):
            raise ValueError("confidence is low, medium or high")
        refs, unseen = self.refs(agent, refs)
        self.supported(refs, conjecture)
        if task is not None:
            self.obj(task, "T", "task")
        if supersedes is not None:
            old = self.obj(supersedes, "F", "finding")
            if old["author"] != agent:
                raise ValueError(f"{supersedes} is {old['author']}'s; challenge it or publish your own")
            if old["status"].startswith("superseded"):
                raise ValueError(f"{supersedes} is already {old['status']}")
        oid = new_id(self.db, "F")
        self.db.execute("INSERT INTO findings VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (oid, agent, claim, scope, confidence, int(conjecture), canonical(refs), task, supersedes, "current"))
        if supersedes:
            self.db.execute("UPDATE findings SET status=? WHERE id=?", (f"superseded by {oid}", supersedes))
        store.learn(self.db, agent, oid, True)
        append(self.db, t, "finding_published", agent, dict(
            claim=claim, scope=scope, confidence=confidence, conjecture=conjecture, refs=refs, unseen=unseen, task=task,
            supersedes=supersedes, experiments=sorted(store.finding_roots(self.db, oid))), oid)
        return dict(id=oid, **(dict(warning=f"you cited without reading: {', '.join(unseen)}") if unseen else {}))

    def challenge(self, t, agent, target, text, refs=None):
        text = words(text, 800)
        row = get(self.db, target) if isinstance(target, str) and target[:1] in "FRT" else None
        if row is None:
            raise ValueError("challenge a finding (F), a report section (R:name) or a task (T)")
        owner = row["author"] if target[0] in "FR" else row["creator"]
        if owner == agent:
            raise ValueError("this is your own; revise it instead")
        refs, unseen = self.refs(agent, refs)
        oid = new_id(self.db, "C")
        self.db.execute("INSERT INTO challenges VALUES(?,?,?,?,?,?,?,?)", (oid, target, agent, owner, text, canonical(refs), "open", None))
        append(self.db, t, "challenged", agent, dict(target=target, owner=owner, text=text, refs=refs, unseen=unseen), oid)
        notify(self.db, t, owner, f"{agent} challenges your {target}", oid)
        return dict(id=oid, status="open")

    def answer_challenge(self, t, agent, challenge, text, refs=None):
        row = self.obj(challenge, "C", "challenge")
        text = words(text, 800)
        if row["owner"] != agent:
            raise ValueError(f"{row['owner']} answers {challenge}")
        refs, unseen = self.refs(agent, refs)
        self.db.execute("UPDATE challenges SET status='answered',answer=? WHERE id=?", (text, challenge))
        append(self.db, t, "challenge_answered", agent, dict(text=text, refs=refs, unseen=unseen), challenge)
        notify(self.db, t, row["author"], f"{agent} answered your challenge", challenge)
        for name in sorted(watchers(self.db, challenge) - {row["author"]}):
            notify(self.db, t, name, f"{agent} answered this challenge", challenge)
        return dict(id=challenge, status="answered")

    # ---------- communication and the report ----------
    def message(self, t, agent, to, text, refs=None, reply_to=None):
        text = words(text, 1200)
        if to != "all":
            self.peer(to)
        if to == agent:
            raise ValueError("use your notebook for notes to yourself")
        refs, unseen = self.refs(agent, refs)
        if reply_to is not None and not store.visible(self.db, agent, self.obj(reply_to, "M", "message")["id"]):
            raise ValueError(f"no such message: {reply_to}")
        oid = new_id(self.db, "M")
        self.db.execute("INSERT INTO messages VALUES(?,?,?,?,?,?)", (oid, agent, to, text, canonical(refs), reply_to))
        store.learn(self.db, agent, oid, True)
        append(self.db, t, "message_sent", agent, dict(to=to, text=text, refs=refs, unseen=unseen, reply_to=reply_to), oid)
        waiting = watchers(self.db, reply_to) if reply_to else set()
        for name in (self.cfg.names() if to == "all" else [to]):
            if name != agent:
                notify(self.db, t, name, f"message from {agent}", oid, wake=to != "all" or name in waiting)
        return dict(id=oid)

    def edit_report(self, t, agent, section, text, version, refs=None, conjecture=False):
        section, body = words(section, 60, "section"), words(text, 4000)
        refs, unseen = self.refs(agent, refs)
        self.supported(refs, conjecture)
        self.unread(agent)
        row = self.db.execute("SELECT * FROM report WHERE section=?", (section,)).fetchone()
        now = row["version"] if row else 0
        if type(version) is not int or version != now:
            raise ValueError(f"section {section!r} is at version {now}; read R:{section}, then send version {now}")
        self.db.execute("INSERT OR REPLACE INTO report VALUES(?,?,?,?,?,?)",
                        (section, body, canonical(refs), int(conjecture), now + 1, agent))
        append(self.db, t, "report_edited", agent, dict(text=body, refs=refs, unseen=unseen, conjecture=conjecture, version=now + 1),
               f"R:{section}")
        store.learn(self.db, agent, f"R:{section}", True)
        return dict(id=f"R:{section}", version=now + 1)

    # ---------- waiting and stopping ----------
    def settled(self, agent, oid):
        r = get(self.db, oid)
        return (oid[0] == "T" and r["status"] in ("done", "open")) or (oid[0] == "X" and r["status"] in ("done", "failed")) \
            or (oid[0] == "C" and r["status"] == "answered") or (oid[0] == "M" and self.db.execute(
                "SELECT 1 FROM messages WHERE reply_to=? AND recipient IN ('all',?)", (oid, agent)).fetchone() is not None)

    def wait_for(self, t, agent, ids, minutes=None, note=""):
        if not isinstance(ids, list) or not 1 <= len(ids) <= 6 or any(
                not isinstance(i, str) or i[:1] not in ("T", "X", "C", "M") or not store.visible(self.db, agent, i) for i in ids):
            raise ValueError("ids is a list of 1 to 6 tasks, experiments, challenges, or messages you want answered")
        limit = self.cfg.wait_minutes
        if minutes is not None and (type(minutes) not in (int, float) or not 0 < minutes <= limit):
            raise ValueError(f"minutes is a number up to {limit:g}")
        if not isinstance(note, str):
            raise ValueError("note is text")
        for i in ids:
            r = get(self.db, i)
            if i[0] == "T" and r["status"] == "open":
                raise ValueError(f"nobody owns {i}; claim it or assign it first")
            if i[0] == "T" and r["owner"] == agent and r["status"] != "done":
                raise ValueError(f"{i} is your own task; only you can finish it")
            if i[0] == "M" and r["sender"] != agent:
                raise ValueError(f"{i} is not your message; you can only wait for replies to your own")
            if i[0] == "C" and r["owner"] == agent and r["status"] == "open":
                raise ValueError(f"{i} waits for your answer")
        ready = [i for i in ids if self.settled(agent, i)]
        if ready:
            return dict(already_settled=ready, note="no wait was needed")
        self.db.execute("DELETE FROM interrupted WHERE agent=?", (agent,))
        self.db.execute("INSERT OR REPLACE INTO waits VALUES(?,?,?,?,?)",
                        (agent, canonical(ids), t, t + 60 * (minutes or limit), clip(note, 300)))
        append(self.db, t, "waiting", agent, dict(objects=ids, minutes=minutes or limit, note=clip(note, 300)))
        return dict(parked=ids)

    def finish(self, t, agent, summary=""):
        if not isinstance(summary, str):
            raise ValueError("summary is text")
        append(self.db, t, "agent_finished", agent, dict(summary=clip(summary, 600)))
        return dict(asleep=True)
