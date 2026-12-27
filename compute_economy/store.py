"""The economy's state beside version 1's tables: questions, contracts, who may see which record, and a double-entry ledger.

Every credit moves in one append-only row with a payer and a payee, so credits cannot appear or vanish. An account is an agent, or
  operator         creates credits: endowments and rewards
  used             credits spent on resources: setup, experiments, certification
  forfeited        stakes lost on wrong answers
  stake, escrow:K  held for an answer or a contract"""
import json

from continuous_swarm import store as v1
from continuous_swarm.market_lab import canonical
from continuous_swarm.store import append, clip, events, knows, learn, notify, transaction, verify  # noqa: F401
from continuous_swarm_v2.summary import view as display
from .rules import CERTIFY, FREE, TOLERANCE  # noqa: F401

SCHEMA = """
CREATE TABLE IF NOT EXISTS questions(id TEXT PRIMARY KEY, bank TEXT, agent TEXT, wave INT, market TEXT, design TEXT, metric TEXT, status TEXT, value REAL);
CREATE TABLE IF NOT EXISTS contracts(id TEXT PRIMARY KEY, proposer TEXT, recipient TEXT, buyer TEXT, seller TEXT, text TEXT, price INT, release TEXT,
 question TEXT, status TEXT, delivery TEXT, value REAL, experiment TEXT);
CREATE TABLE IF NOT EXISTS lab(id TEXT PRIMARY KEY, agent TEXT, market TEXT, setup INT, run INT);
CREATE TABLE IF NOT EXISTS access(agent TEXT, object TEXT, source TEXT, PRIMARY KEY(agent,object)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS entries(n INTEGER PRIMARY KEY, t REAL, kind TEXT, payer TEXT, payee TEXT, amount INT CHECK(amount>0), object TEXT);
CREATE TRIGGER IF NOT EXISTS entries_u BEFORE UPDATE ON entries BEGIN SELECT RAISE(ABORT,'immutable entry'); END;
CREATE TRIGGER IF NOT EXISTS entries_d BEFORE DELETE ON entries BEGIN SELECT RAISE(ABORT,'immutable entry'); END;
"""
OPERATOR, USED, FORFEITED, STAKES = "operator", "used", "forfeited", "stake"


def balance(db, account):
    return db.execute("SELECT coalesce(sum(CASE WHEN payee=? THEN amount ELSE 0 END),0)-coalesce(sum(CASE WHEN payer=? THEN amount ELSE 0 END),0) "
                      "FROM entries WHERE payer=? OR payee=?", (account,) * 4).fetchone()[0]


def move(db, t, kind, payer, payee, amount, obj):
    """The only way credits move. No account but the operator's can go below zero."""
    if type(amount) is not int or amount < 0 or payer == payee:
        raise ValueError("credits move in whole, positive amounts between two accounts")
    if amount == 0:
        return
    if payer != OPERATOR and (have := balance(db, payer)) < amount:
        raise ValueError(f"this needs {amount} credits and you have {have}")
    db.execute("INSERT INTO entries(t,kind,payer,payee,amount,object) VALUES(?,?,?,?,?,?)", (t, kind, payer, payee, amount, obj))
    append(db, t, "credits_moved", None, dict(kind=kind, payer=payer, payee=payee, amount=amount), obj)


def new_id(db, letter, agent):
    """Numbered per agent, so that an ID says nothing about how much others are doing."""
    table, column = dict(X=("lab", "agent"), M=("messages", "sender"), K=("contracts", "proposer"), Q=("questions", "agent"))[letter]
    n = db.execute(f"SELECT count(*) FROM {table} WHERE {column}=?", (agent,)).fetchone()[0]
    return f"{letter}{agent[1:]}.{n + 1}"


def get(db, oid):
    if isinstance(oid, str) and oid[:1] in ("Q", "K"):
        return db.execute(f"SELECT * FROM {'questions' if oid[0] == 'Q' else 'contracts'} WHERE id=?", (oid,)).fetchone()
    return v1.get(db, oid) if isinstance(oid, str) and oid[:1] in ("X", "M") else None


def visible(db, agent, oid):
    """Private unless shared. An experiment: its buyer and whoever received a certified record. A contract: its parties, or everyone while
    it is an open offer to anyone. A question: its owner and whoever can see a contract that names it."""
    r = get(db, oid)
    if r is None:
        return False
    if oid[0] == "M":
        return r["recipient"] in ("all", agent) or r["sender"] == agent
    if oid[0] == "X":
        return db.execute("SELECT 1 FROM access WHERE agent=? AND object=?", (agent, oid)).fetchone() is not None
    if oid[0] == "K":
        return agent in (r["proposer"], r["recipient"], r["buyer"], r["seller"]) or r["recipient"] == "any" and r["status"] == "offered"
    return r["agent"] == agent or any(visible(db, agent, k["id"]) for k in db.execute("SELECT id FROM contracts WHERE question=?", (oid,)))


def question(r):
    return dict(id=r["id"], market=r["market"], design=json.loads(r["design"]), measure=r["metric"], within=TOLERANCE)


def show(db, agent, oid, original=False):
    """An object as this agent may see it."""
    r = get(db, oid)
    if oid[0] == "Q":
        mine = r["agent"] == agent and r["status"] != "open"
        return dict(question(r), **(dict(status=r["status"], your_answer=r["value"]) if mine else {}))
    if oid[0] == "K":
        out = {k: r[k] for k in ("id", "proposer", "recipient", "buyer", "seller", "text", "price", "release", "status") if r[k] is not None}
        if r["question"]:
            out["question"] = question(get(db, r["question"]))
        if r["delivery"] is not None:
            got = dict(text=r["delivery"], value=r["value"], certified_record=r["experiment"])
            out["delivery"] = {k: v for k, v in got.items() if v is not None}
        return out
    if oid[0] == "X":
        return dict(display(db, oid, original), market=market(db, oid))
    return display(db, oid)


def market(db, oid):
    return db.execute("SELECT market FROM lab WHERE id=?", (oid,)).fetchone()[0]


def line(db, oid):
    """One line, for lists."""
    r = get(db, oid)
    if oid[0] == "Q":
        text = f"question, {r['status']}, {r['market']}, {r['metric']}, {r['design']}"
    elif oid[0] == "K":
        text = f"contract, {r['status']}, {r['proposer']} to {r['recipient']}, seller {r['seller'] or 'open'}, buyer {r['buyer'] or 'open'}, " \
               f"price {r['price']}, paid on {r['release']}: {r['text']}"
    elif oid[0] == "X":
        designs = json.loads(r["spec"])["designs"]
        text = f"experiment, {r['status']}, {market(db, oid)}: " + "; ".join(canonical({k: d[k] for k in FREE}) for d in designs)
        return f"{oid} {clip(text, 460)}"
    else:
        text = f"{r['sender']} to {r['recipient']}: {r['text']}"
    return f"{oid} {clip(' '.join(text.split()), 260)}"
