"""Bounded agent context. The inclusion record is taken from the final, trimmed view."""
import json
import re

from . import log
from .config import canonical

OWN_CLAIMS = 4
RESULTS = 3
REFERENCED = 4
HELD_IDS = 40


def message_view(db, n):
    m = db.execute("SELECT * FROM messages WHERE n=?", (n,)).fetchone()
    claims = [claim_view(r) for r in db.execute("SELECT * FROM claims WHERE message=? ORDER BY n", (n,))]
    out = dict(id=f"M{n}", author=m["author"], kind=m["kind"], **json.loads(m["body"]))
    if m["parent"]:
        out["to"] = f"M{m['parent']}"
    if m["claim"]:
        out["claim"] = f"S{m['claim']}"
    if claims:
        out["claims"] = claims
    return out


def claim_view(row):
    return dict(id=f"S{row['n']}", author=row["author"], **json.loads(row["body"]))


def card(db, eid):
    body = json.loads(db.execute("SELECT body FROM evidence WHERE id=?", (eid,)).fetchone()[0])
    body.pop("source", None)    # file and row selector stay in the log; the ID is enough to cite
    return body


def build(db, cfg, agent):
    """Return (view, included, mail rows shown, result rows shown). Reads only; the caller records it.

    Every query is limited, so cost does not grow with population or history.
    """
    me = db.execute("SELECT * FROM agents WHERE id=?", (agent,)).fetchone()
    order = "DESC" if cfg.inbox_order == "newest" else "ASC"
    # Mail addressed to this agent comes first. Message type (including correction) gives no priority.
    mail = [r["message"] for r in db.execute(
        f"SELECT message FROM mail WHERE agent=? AND seen=0 ORDER BY direct DESC, message {order} LIMIT ?",
        (agent, cfg.inbox_limit))]
    unread = db.execute("SELECT count(*) FROM mail WHERE agent=? AND seen=0", (agent,)).fetchone()[0]
    results = list(db.execute("SELECT * FROM results WHERE agent=? AND seen=0 ORDER BY n LIMIT ?", (agent, RESULTS)))
    # Cards that just arrived, then cards never yet shown (so a large initial allocation is not lost), then newest.
    arrived = canonical([b["evidence"] for r in results if (b := json.loads(r["body"])).get("evidence")])
    held = [r["evidence"] for r in db.execute(
        """SELECT h.evidence FROM holdings h JOIN known k ON k.agent=h.agent AND k.object=h.evidence WHERE h.agent=?
           ORDER BY h.evidence IN (SELECT value FROM json_each(?)) DESC, k.content, h.n DESC LIMIT ?""",
        (agent, arrived, cfg.evidence_limit + HELD_IDS))]
    held, other = held[:cfg.evidence_limit], held[cfg.evidence_limit:]
    inbox = [message_view(db, n) for n in mail]
    shown_claims = {c["id"] for m in inbox for c in m.get("claims", ())}
    wanted = []
    for m in inbox:
        cited = [c["id"] for c in m.get("cites", ())] + [x["id"] for c in m.get("claims", ()) for x in c.get("cites", ())]
        for ref in [m.get("claim"), *cited]:
            if ref and ref[0] == "S" and ref not in shown_claims and ref not in wanted:
                wanted.append(ref)
    referenced = [claim_view(db.execute("SELECT * FROM claims WHERE n=?", (int(c[1:]),)).fetchone())
                  for c in wanted[:REFERENCED]]
    own = [claim_view(r) for r in db.execute("SELECT * FROM claims WHERE author=? ORDER BY n DESC LIMIT ?",
                                             (agent, OWN_CLAIMS))]
    view = dict(
        agent=agent, turn=me["turns"] + 1, turns_left=cfg.turns - me["turns"] - 1, state=me["state"],
        decisions=[json.loads(r["body"]) for r in db.execute(
            "SELECT body FROM decisions WHERE agent=? ORDER BY site", (agent,))],
        results=[dict(json.loads(r["body"]), n=r["n"]) for r in results],
        evidence=[card(db, e) for e in held], other_evidence_held=other, own_claims=own)
    if cfg.forum:
        view.update(inbox=inbox, referenced_claims=referenced, unread=unread)
    if cfg.forum and cfg.claims == "prose":
        # Without claim objects, the agent sees its own recent posts and the messages its mail replies to.
        del view["own_claims"], view["referenced_claims"]
        mine = [message_view(db, r["n"]) for r in db.execute(
            "SELECT n FROM messages WHERE author=? ORDER BY n DESC LIMIT ?", (agent, OWN_CLAIMS))]
        have = {m["id"] for m in inbox + mine}
        parents = list(dict.fromkeys(m["to"] for m in inbox if m.get("to") and m["to"] not in have))
        view.update(own_messages=mine, referenced_messages=[message_view(db, int(p[1:])) for p in parents[:REFERENCED]])
    # Trim the least essential material first. Untouched mail and results stay unread.
    while len(canonical(view).encode()) > cfg.context_bytes:
        for part in ("referenced_claims", "referenced_messages", "own_claims", "own_messages", "inbox", "evidence", "results"):
            if view.get(part):
                view[part].pop()
                break
        else:
            raise RuntimeError("context cap leaves no room for the private state")
    kept = view.get("inbox", [])
    included = dict(
        messages=[m["id"] for m in kept],
        claims=sorted({c["id"] for m in kept for c in m.get("claims", ())} | {c["id"] for c in view.get("own_claims", ())}
                      | {c["id"] for c in view.get("referenced_claims", ())}, key=lambda c: int(c[1:])),
        evidence=[e["id"] for e in view["evidence"]], results=[r["n"] for r in view["results"]],
        unread_left=unread - len(kept))
    if "referenced_messages" in view:
        included["referenced_messages"] = [m["id"] for m in view["referenced_messages"]]
    return view, included


def mentioned(view):
    """IDs visible in the final view, split into those shown in full and those shown only as references."""
    full = {e["id"] for e in view["evidence"]}
    claims = list(view.get("own_claims", ())) + list(view.get("referenced_claims", ()))
    posts = [m for k in ("inbox", "own_messages", "referenced_messages") for m in view.get(k, ())]
    for m in posts:
        full.add(m["id"])
        claims += m.get("claims", [])
    full |= {c["id"] for c in claims}
    refs = {x["id"] for holder in [*claims, *posts, *view["decisions"]] for x in holder.get("cites", ())}
    refs |= {v for m in posts for k in ("to", "claim") if (v := m.get(k))}
    refs |= {h["id"] for r in view["results"] for h in r.get("hits", ())} | {r["evidence"] for r in view["results"]
                                                                            if r.get("evidence")}
    # IDs written in prose count as shown, so evidence named in a free-text post can be followed up.
    prose = " ".join([h["text"] for h in [*claims, *posts, *view["decisions"]]]
                     + [h["title"] for r in view["results"] for h in r.get("hits", ())])
    refs |= set(re.findall(r"\b[EXMS][1-9][0-9]{0,6}\b", prose))
    return full, refs - full


TABLE = {"E": ("evidence", "id"), "X": ("evidence", "id"), "M": ("messages", "n"), "S": ("claims", "n"), "D": None}


def exists(db, ref):
    if not TABLE[ref[0]]:
        return True
    table, column = TABLE[ref[0]]
    return db.execute(f"SELECT 1 FROM {table} WHERE {column}=?", (ref if column == "id" else int(ref[1:]),)).fetchone() is not None


def record(db, agent, view, included):
    """Mark exactly what was shown. Caller owns the transaction."""
    db.executemany("UPDATE mail SET seen=1 WHERE agent=? AND message=?",
                   [(agent, int(m[1:])) for m in included["messages"]])
    db.executemany("UPDATE results SET seen=1 WHERE n=?", [(n,) for n in included["results"]])
    full, refs = mentioned(view)
    log.learn(db, agent, sorted(full), True)
    log.learn(db, agent, sorted(r for r in refs if exists(db, r)), False)   # a made-up ID stays unusable
