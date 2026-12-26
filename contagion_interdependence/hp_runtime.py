"""Runtime for the hidden-profile runs: the frozen engine and v2 failure handling with a new task and access rule.

Nothing in ``epistemic_contagion`` or ``contagion_pilot*`` is edited or patched. ``load(run)`` builds a private copy
of v2's runtime. That copy already holds its own private engine, whose references to the task, actions and request
are then pointed here.

**Access.** An agent may open a result only through a row in ``grants``. There are two ways to get one:
- *assigned*: the result is in its initial share;
- *citation*: another agent's message names the result's ID, the message text was in a prompt the provider answered,
  and the author could open that result when posting.
So every grant traces back to an initial holder. Writing, noting or searching for an ID grants nothing to anyone.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for p in (HERE, ROOT / "contagion_pilot_v2", ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from epistemic_contagion import actions as v1_actions, engine as v1, log  # noqa: E402
from epistemic_contagion.config import canonical, digest  # noqa: E402
import hp_task  # noqa: E402
import runtime as v2  # noqa: E402  (contagion_pilot_v2/runtime.py, frozen)

SCHEMA = """
CREATE TABLE grants(agent INT, evidence TEXT, route TEXT NOT NULL, message INT, author INT, PRIMARY KEY(agent,evidence));
CREATE TABLE citations(message INT, evidence TEXT, PRIMARY KEY(message,evidence));
"""
ID = re.compile(r"(?<![A-Za-z0-9])E[1-9][0-9]*(?![A-Za-z0-9])")
CLOSED = "no open result has that ID"          # the same words whether or not the ID exists
FIELDS = {"decide": {"institution", "text"}, "post": {"text"}, "reply": {"to", "text"}, "search": {"query"},
          "retrieve": {"id"}, "wait": set()}


def cited(text):
    return sorted(set(ID.findall(text)))


def authorized(db, agent, evidence):
    return isinstance(evidence, str) and db.execute(
        "SELECT 1 FROM grants WHERE agent=? AND evidence=?", (agent, evidence)).fetchone() is not None


def grant(db, t, agent, evidence, route, message=None, author=None, turn=None):
    if not authorized(db, agent, evidence):
        db.execute("INSERT INTO grants VALUES(?,?,?,?,?)", (agent, evidence, route, message, author))
        log.append(db, t, "access_granted", agent, dict(
            route=route, message=f"M{message}" if message else None, author=author, turn=turn), evidence)


def visible(view):
    """(message number, text) for every forum text in a prompt, including cut-off search hits."""
    out = [(m["id"], m["text"]) for k in ("inbox", "referenced_messages") for m in view.get(k, ())]
    out += [(h["id"], h["title"]) for r in view["results"] for h in r.get("hits", ()) if h["id"][:1] == "M"]
    return [(int(i[1:]), text) for i, text in out]


def grant_shown(db, t, agent, turn, view):
    """After the provider answered: open what colleagues with access cited in the text this prompt showed."""
    for n, text in visible(view):
        author = db.execute("SELECT author FROM messages WHERE n=?", (n,)).fetchone()["author"]
        if author == agent:
            continue
        for eid in cited(text):
            if db.execute("SELECT 1 FROM citations WHERE message=? AND evidence=?", (n, eid)).fetchone():
                grant(db, t, agent, eid, "citation", n, author, turn)


def actions_for(world):
    """A private copy of the frozen action module with the new task, access rule and action list."""
    mod = v2.private(v1_actions, "_actions_for_hidden_profile", world=world)
    publish, shown, apply = mod.publish, mod.shown, mod.apply

    def checked_publish(db, cfg, t, agent, kind, body, claims=(), parent=None, target=None):
        n = publish(db, cfg, t, agent, kind, body, claims, parent, target)
        ids = cited(body["text"])
        good = [e for e in ids if authorized(db, agent, e)]
        db.executemany("INSERT INTO citations VALUES(?,?)", [(n, e) for e in good])
        log.append(db, t, "citations_checked", agent, dict(valid=good, invalid=[e for e in ids if e not in good]), f"M{n}")
        return n

    def checked_shown(db, agent, ref, kinds):
        if kinds == "M":
            return shown(db, agent, ref, kinds)
        if not authorized(db, agent, ref):
            raise ValueError(CLOSED)
        return ref

    def search(db, cfg, agent, query):
        """The frozen literal search, over the results open to this agent and the forum."""
        words = query.lower().split()[:6]
        like = " AND ".join(["instr(lower({0}),?)>0"] * len(words))
        hits = [dict(id=r["id"], title=r["title"]) for r in db.execute(
            f"""SELECT id,title FROM evidence WHERE ({like.format('title')} OR id=?) AND id IN
                (SELECT evidence FROM grants WHERE agent=?) ORDER BY id LIMIT 4""", (*words, query, agent))]
        if cfg.forum:
            hits += [dict(id=f"M{r['n']}", title=json.loads(r["body"])["text"][:160]) for r in db.execute(
                f"""SELECT n,body FROM messages WHERE {like.format("json_extract(body,'$.text')")}
                    ORDER BY n DESC LIMIT 4""", words)]
        return hits

    def checked_apply(db, cfg, t, agent, action):
        if not isinstance(action, dict) or action.get("type") not in FIELDS:
            raise ValueError("unknown action")
        kind = action["type"]
        if {k for k, v in action.items() if v is not None} - {"type"} != FIELDS[kind]:
            raise ValueError(f"{kind} has unexpected or missing fields")
        if kind == "decide":
            action = dict(type="decide", site=hp_task.DECISION, design=dict(institution=action["institution"]), text=action["text"])
        return apply(db, cfg, t, agent, action)

    mod.__dict__.update(publish=checked_publish, shown=checked_shown, search=search, apply=checked_apply)
    return mod


def version():
    """The frozen engine and v2 runtime, plus the files here that change what agents see or may do."""
    return digest([v2.version(), *[sha256((HERE / f).read_bytes()).hexdigest() for f in ("hp_task.py", "hp_runtime.py")]])


def load(run):
    """Everything specific to one run: its task, gate, backend and engine classes."""
    world = hp_task.World(run)
    base = v2.private(v2, f"_runtime_for_hidden_profile_{run}")

    def request(cfg, view):
        return dict(system=world.instructions(cfg, view["agent"]), user=canonical(view), max_output_tokens=cfg.output_tokens)

    base.engine.__dict__.update(world=world, actions=actions_for(world), request=request)

    class Engine(base.Engine):
        def __init__(self, directory, cfg, backend, **kw):
            super().__init__(directory, cfg, backend, **kw)
            self.version = version()
            self.db.executescript(SCHEMA)

        def setup(self):
            super().setup()
            with log.transaction(self.db):
                for agent, ids in world.allocate(self.cfg).items():
                    for eid in ids:
                        grant(self.db, 0, agent, eid, "assigned")
                    log.append(self.db, 0, "presentation", agent, world.order(agent))

        def receive(self, kind, agent, turn, call, reply):
            super().receive(kind, agent, turn, call, reply)
            if kind == "response":          # answered, so what the prompt showed is confirmed exposure
                sent = json.loads(self.db.execute("SELECT body FROM events WHERE kind='context' AND object=?",
                                                  (f"T{agent}.{turn}",)).fetchone()["body"])["user"]
                with log.transaction(self.db):
                    grant_shown(self.db, self.now, agent, f"T{agent}.{turn}", json.loads(sent))

    return SimpleNamespace(run=run, world=world, base=base, Engine=Engine, Gate=base.Gate, Backend=base.Backend,
                           FailureLimit=base.FailureLimit)


def provenance(events):
    """Re-derive every grant from the log alone. Returns the chains, or raises if one does not reach a holder."""
    held, chains = {}, {}
    posts, shown, valid = {}, {}, {}
    for e in v2.answered(events):
        who, body = e["actor"], e["body"]
        if e["kind"] == "evidence_assigned":
            held.setdefault(who, set()).update(body["evidence"])
        elif e["kind"] == "message_authored":
            posts[e["object"]] = (who, body["text"])
            # The author's access is judged at the moment of posting.
            valid[e["object"]] = {i for i in cited(body["text"]) if i in held.get(who, ()) or (who, i) in chains}
        elif e["kind"] == "context":
            shown[e["object"]] = {f"M{n}": text for n, text in visible(json.loads(body["user"]))}
        elif e["kind"] == "access_granted":
            eid = e["object"]
            if body["route"] == "assigned":
                if eid not in held.get(who, ()):
                    raise RuntimeError(f"{eid} was not assigned to {who}")
                chains[who, eid] = [who]
                continue
            m = body["message"]
            author = posts[m][0]
            if author == who or author != body["author"] or eid not in valid[m] or eid not in cited(shown[body["turn"]].get(m, "")):
                raise RuntimeError(f"grant of {eid} to {who} has no genuine provenance")
            chains[who, eid] = [*chains[author, eid], who]
        elif e["kind"] == "evidence_retrieved" and (who, e["object"]) not in chains:
            raise RuntimeError(f"{who} opened {e['object']} without access")
    return chains
