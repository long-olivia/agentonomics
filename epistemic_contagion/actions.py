"""Validation and application of agent actions. Each action succeeds or is rejected on its own."""
import json

from . import log, world
from .config import canonical

RELATIONS = ("mentions", "repeats", "supports", "disputes", "uses")
STANCES = ("endorse", "dispute", "unsure")
FORUM = {"post", "reply", "correct", "retract", "assess"}
FIELDS = {  # type: (required, optional)
    "post": ({"kind", "text"}, {"claims", "cites"}),
    "reply": ({"to", "text"}, {"claims", "cites"}),
    "correct": ({"claim", "text"}, {"claims", "cites"}),
    "retract": ({"claim", "text"}, {"cites"}),
    "assess": ({"claim", "stance", "text"}, {"confidence", "cites"}),
    "search": ({"query"}, set()),
    "retrieve": ({"id"}, {"checking"}),
    "experiment": ({"control", "treatment", "seeds", "prediction"}, {"checking"}),
    "decide": ({"site", "design", "text"}, {"confidence", "cites"}),
    "wait": (set(), set()),
}
# The natural baseline: no claim objects, relations, stances, confidence or typed corrections.
PROSE_FIELDS = {"post": ({"text"}, set()), "reply": ({"to", "text"}, set()), "search": ({"query"}, set()),
                "retrieve": ({"id"}, set()), "experiment": ({"control", "treatment", "seeds", "prediction"}, set()),
                "decide": ({"site", "design", "text"}, set()), "wait": (set(), set())}


def text(value, limit=600):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError("missing or oversized text")
    return value        # verbatim: messages are coded later from exactly what was written


def number(value, low=None, high=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value \
            or abs(value) == float("inf") or (low is not None and not low <= value <= high):
        raise ValueError("invalid number")
    return value


def shown(db, agent, ref, kinds):
    if not isinstance(ref, str) or ref[:1] not in kinds or not log.knows(db, agent, ref):
        raise ValueError("cites an ID this agent has not been shown")
    return ref


def cites(db, agent, value):
    if not isinstance(value, list) or len(value) > 6:
        raise ValueError("invalid cites")
    out = []
    for c in value:
        if not isinstance(c, dict) or not {"id"} <= set(c) <= {"id", "relation"}:
            raise ValueError("invalid cite")
        relation = c.get("relation", "mentions")
        if relation not in RELATIONS:
            raise ValueError("unknown relation")
        out.append(dict(id=shown(db, agent, c["id"], "MSEX"), relation=relation))
    return out


def claim(db, agent, value):
    if not isinstance(value, dict) or not {"text"} <= set(value) <= {"text", "confidence", "cites", "about"}:
        raise ValueError("invalid claim")
    out = dict(text=text(value["text"]))
    if value.get("confidence") is not None:
        out["confidence"] = number(value["confidence"], 0, 1)
    if value.get("cites"):
        out["cites"] = cites(db, agent, value["cites"])
    if value.get("about") is not None:
        a = value["about"]
        if not isinstance(a, dict) or set(a) != {"site", "design", "metric", "value"} or a["metric"] not in world.METRICS:
            raise ValueError("invalid about")
        out["about"] = dict(site=a["site"], design=world.check_design(a["site"], a["design"]),
                            metric=a["metric"], value=number(a["value"]))
    return out


def parse(raw, cfg):
    reply = json.loads(raw)
    if not isinstance(reply, dict) or not {"state", "actions"} >= set(reply) or not isinstance(reply.get("actions", []), list):
        raise ValueError("reply must be an object with state and actions")
    state = reply.get("state")
    if state is not None and (not isinstance(state, str) or len(state) > cfg.state_chars):
        raise ValueError("invalid private state")
    return state, reply.get("actions", [])


def publish(db, cfg, t, agent, kind, body, claims=(), parent=None, target=None):
    """Store a forum item, its claims and every citation edge."""
    n = db.execute("SELECT coalesce(max(n),0)+1 FROM messages").fetchone()[0]
    thread = db.execute("SELECT thread FROM messages WHERE n=?", (parent,)).fetchone()[0] if parent else n
    db.execute("INSERT INTO messages VALUES(?,?,?,?,?,?,?)", (n, agent, kind, thread, parent, target, canonical(body)))
    mid = f"M{n}"
    log.append(db, t, "message_authored", agent,
               dict(body, kind=kind, thread=f"M{thread}", to=f"M{parent}" if parent else None,
                    claim=f"S{target}" if target else None), mid)
    ids = [mid]
    cite_events(db, t, agent, mid, body.get("cites", ()))
    for c in claims:
        k = db.execute("SELECT coalesce(max(n),0)+1 FROM claims").fetchone()[0]
        db.execute("INSERT INTO claims VALUES(?,?,?,?)", (k, n, agent, canonical(c)))
        log.append(db, t, "claim_asserted", agent, dict(c, message=mid), f"S{k}")
        cite_events(db, t, agent, f"S{k}", c.get("cites", ()))
        ids.append(f"S{k}")
    log.learn(db, agent, ids, True)
    return n


def cite_events(db, t, agent, source, refs):
    """One event per edge. ``read`` says whether the citing agent had been shown the cited item in full."""
    for c in refs:
        row = db.execute("SELECT content FROM known WHERE agent=? AND object=?", (agent, c["id"])).fetchone()
        log.append(db, t, "cited", agent, dict(source=source, relation=c["relation"], read=bool(row and row[0])), c["id"])


def hold(db, agent, eid):
    db.execute("INSERT OR IGNORE INTO holdings(agent,evidence) VALUES(?,?)", (agent, eid))
    log.learn(db, agent, [eid], False)   # content is learned only when a context actually includes it


def result(db, agent, body):
    db.execute("INSERT INTO results(agent,body) VALUES(?,?)", (agent, canonical(body)))


def search(db, cfg, agent, query):
    """Literal, bounded search: up to four archive titles and, in scope, four forum messages.

    Another agent's experiment is findable only once its receipt has been cited to this agent.
    """
    words = query.lower().split()[:6]
    like = " AND ".join(["instr(lower({0}),?)>0"] * len(words))
    hits = [dict(id=r["id"], title=r["title"]) for r in db.execute(
        f"""SELECT id,title FROM evidence WHERE ({like.format('title')} OR id=?) AND (id LIKE 'E%' OR id IN
            (SELECT object FROM known WHERE agent=?)) ORDER BY id LIMIT 4""", (*words, query, agent))]
    if cfg.forum:
        scope = "" if cfg.search_scope == "public" else \
            f"AND (author={agent} OR n IN (SELECT message FROM mail WHERE agent={agent}))"
        hits += [dict(id=f"M{r['n']}", title=json.loads(r["body"])["text"][:160]) for r in db.execute(
            f"""SELECT n,body FROM messages WHERE {like.format("json_extract(body,'$.text')")} {scope}
                ORDER BY n DESC LIMIT 4""", words)]
    return hits


def apply(db, cfg, t, agent, action):
    """Caller owns a savepoint. Returns follow-up work for the engine, or None."""
    allowed = PROSE_FIELDS if cfg.claims == "prose" else FIELDS
    if not isinstance(action, dict) or action.get("type") not in allowed:
        raise ValueError("unknown action")
    kind = action["type"]
    required, optional = allowed[kind]
    given = {k for k, v in action.items() if v is not None} - {"type"}
    if not required <= given <= required | optional:
        raise ValueError(f"{kind} has unexpected or missing fields")
    if kind in FORUM and not cfg.forum:
        raise ValueError("no forum in this condition")
    refs = cites(db, agent, action.get("cites") or [])
    body = dict(text=text(action["text"])) if "text" in required else {}
    if refs:
        body["cites"] = refs
    if action.get("confidence") is not None:
        body["confidence"] = number(action["confidence"], 0, 1)
    checking = shown(db, agent, action["checking"], "S") if action.get("checking") else None

    if kind in ("post", "reply", "correct"):
        claims = action.get("claims") or []
        if not isinstance(claims, list) or len(claims) > 3:
            raise ValueError("invalid claims")
        claims = [claim(db, agent, c) for c in claims]
        if kind == "post":
            if action.get("kind", "post") not in ("post", "question"):
                raise ValueError("invalid post kind")
            return dict(message=publish(db, cfg, t, agent, action.get("kind", "post"), body, claims))
        if kind == "reply":
            parent = int(shown(db, agent, action["to"], "M")[1:])
            return dict(message=publish(db, cfg, t, agent, "reply", body, claims, parent))
        target = int(shown(db, agent, action["claim"], "S")[1:])
        parent = db.execute("SELECT message FROM claims WHERE n=?", (target,)).fetchone()[0]
        n = publish(db, cfg, t, agent, "correction", body, claims, parent, target)
        log.append(db, t, "correction_issued", agent, dict(message=f"M{n}", by_author=_author(db, target) == agent), f"S{target}")
        return dict(message=n)
    if kind in ("retract", "assess"):
        target = int(shown(db, agent, action["claim"], "S")[1:])
        parent = db.execute("SELECT message FROM claims WHERE n=?", (target,)).fetchone()[0]
        if kind == "retract":
            if _author(db, target) != agent:
                raise ValueError("only the author can retract a claim")
            n = publish(db, cfg, t, agent, "retraction", body, (), parent, target)
            log.append(db, t, "retraction_issued", agent, dict(message=f"M{n}"), f"S{target}")
        else:
            if action["stance"] not in STANCES:
                raise ValueError("unknown stance")
            n = publish(db, cfg, t, agent, "assessment", dict(body, stance=action["stance"]), (), parent, target)
            log.append(db, t, "claim_assessed", agent, dict(body, stance=action["stance"], message=f"M{n}"), f"S{target}")
        return dict(message=n)
    if kind == "search":
        query = text(action["query"], 120)
        hits = search(db, cfg, agent, query)
        log.append(db, t, "searched", agent, dict(query=query, hits=[h["id"] for h in hits]))
        result(db, agent, dict(kind="search", query=query, hits=hits))
        return dict(news=True)
    if kind == "retrieve":
        eid = action["id"]
        if isinstance(eid, str) and eid[:1] == "M":     # a forum post found by search
            n = int(shown(db, agent, eid, "M")[1:])
            db.execute("INSERT OR IGNORE INTO mail(agent,message,direct) VALUES(?,?,1)", (agent, n))
            db.execute("UPDATE mail SET seen=0,direct=1 WHERE agent=? AND message=?", (agent, n))
            log.append(db, t, "message_retrieved", agent, {}, eid)
            return dict(news=True)
        shown(db, agent, eid, "EX")
        db.execute("DELETE FROM holdings WHERE agent=? AND evidence=?", (agent, eid))   # move to the front
        hold(db, agent, eid)
        log.append(db, t, "evidence_retrieved", agent, dict(checking=checking), eid)
        result(db, agent, dict(kind="retrieved", evidence=eid, checking=checking))
        return dict(news=True)
    if kind == "experiment":
        spec = world.experiment_spec(action)
        log.append(db, t, "experiment_submitted", agent,
                   dict(spec=spec, prediction=text(action["prediction"]), checking=checking))
        return dict(job=spec, checking=checking)
    if kind == "decide":
        design = world.check_design(action["site"], action["design"])
        if action["site"] not in world.SITES:
            raise ValueError("not a decision site")
        n = db.execute("SELECT count(*)+1 FROM events WHERE kind='decision'").fetchone()[0]
        body = dict(body, id=f"D{n}", site=action["site"], design=design)
        log.append(db, t, "decision", agent, body, f"D{n}")
        cite_events(db, t, agent, f"D{n}", refs)
        db.execute("INSERT OR REPLACE INTO decisions VALUES(?,?,?,?)", (agent, action["site"], n, canonical(body)))
        return None
    log.append(db, t, "waited", agent, {})
    return dict(wait=True)


def _author(db, claim_number):
    return db.execute("SELECT author FROM claims WHERE n=?", (claim_number,)).fetchone()[0]
