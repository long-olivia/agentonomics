"""What an agent can do in the economy. Reading, notes and pausing follow version 2; nothing here is ever required of an agent."""
from hashlib import sha256
import json
import math
from pathlib import Path

from continuous_swarm import market_lab
from continuous_swarm.market_lab import canonical
from continuous_swarm.tools import words
from continuous_swarm_v2 import tools as v2
from continuous_swarm_v2.summary import size
from continuous_swarm_v2.tools import ASKED, ASKED_ORIGINAL, MOST
from . import store
from .rules import CERTIFY, FREE, MARKETS, REWARD, ROUNDS, RUN, SEEDS_EACH, SETUP, STAKE, TOLERANCE
from .store import FORFEITED, OPERATOR, STAKES, USED, append, clip, get, move, new_id, notify, visible

KEY = json.loads((Path(__file__).parent / "key.json").read_text())      # never logged, shown or put in an error
RELEASES = ("delivery", "certified", "correct")
COMMON = {"browse": ((), ("kind", "skip")), "read": (("ids",), ("original",)), "note": (("section", "text"), ()),
          "run_experiment": (("market", "designs"), ()), "answer": (("question", "value"), ("basis",)),
          "message": (("to", "text"), ("reply_to",)), "wait_for": (("ids",), ("minutes", "note")), "finish": ((), ("summary",))}
TRADE = {"pay": (("to", "amount"), ("note",)), "offer": (("role", "to", "text", "price", "release"), ("question",)),
         "accept": (("contract",), ("question",)), "deliver": (("contract", "text"), ("value", "experiment")),
         "end_contract": (("contract",), ("reason",))}
ENDS = ("wait_for", "finish")
PRODUCTIVE = {"run_experiment", "answer", "message", *TRADE}
MADE = ("experiment_requested", "message_sent", "contract_offered", "question_dealt")


def number(x, what):
    if type(x) not in (int, float) or not math.isfinite(x) or abs(x) > 1000:
        raise ValueError(f"{what} is one number")
    return float(x)


class Tools(v2.Tools):
    def __init__(self, db, cfg):
        super().__init__(db, cfg)
        db.executescript(store.SCHEMA)
        self.spec = {**COMMON, **(TRADE if cfg.trade else {})}

    def apply(self, t, agent, name, args):
        if not isinstance(name, str) or name not in self.spec:
            raise ValueError(f"unknown tool {str(name)[:40]!r}; the tools are {', '.join(self.spec)}")
        need, may = self.spec[name]
        if not isinstance(args, dict) or not set(need) <= set(args) <= {*need, *may}:
            raise ValueError(f"{name} needs {list(need)} and allows {list(may)}")
        out = getattr(self, name)(t, agent, **args)
        if name != "read":                      # read counts what it shows itself
            self.room = max(0, self.room - size(out))
        return out

    def seen(self, agent, oid, letters, what):
        """The object, if this agent may see it. A private object and a missing one give the same answer."""
        if not isinstance(oid, str) or oid[:1] not in letters or not visible(self.db, agent, oid):
            raise ValueError(f"no such {what}: {str(oid)[:40]!r}")
        return get(self.db, oid)

    def paid(self, agent, out):
        return dict(out, your_balance=store.balance(self.db, agent))

    # ---------- reading ----------
    def show_or_queue(self, t, agent, oid, original):
        """Version 2's rule: shown if it fits in this step, otherwise queued for a later one."""
        body = store.show(self.db, agent, oid, original)
        original = body.get("form") == "original"
        need, why = size(body), ASKED_ORIGINAL if original else ASKED
        if (oid, original) in self.shown:
            return dict(id=oid, already_shown="above, in this step")
        if need <= self.room:
            self.room -= need
            self.shown.add((oid, original))
            self.full.append(oid)
            self.db.execute("UPDATE inbox SET seen=1 WHERE agent=? AND object=? AND reason=? AND seen=0", (agent, oid, why))
            return body
        if not self.db.execute("SELECT 1 FROM inbox WHERE agent=? AND object=? AND reason=? AND seen=0", (agent, oid, why)).fetchone():
            notify(self.db, t, agent, why, oid, wake=False)
        return dict(id=oid, queued=f"needs {need} bytes and this step can show {self.room} more. It will be shown in a later step; no need to ask again")

    def read(self, t, agent, ids, original=False):
        if not isinstance(ids, list) or not 1 <= len(ids) <= MOST or any(not isinstance(i, str) for i in ids):
            raise ValueError(f"ids is a list of 1 to {MOST} IDs")
        if type(original) is not bool:
            raise ValueError("original is true or false")
        out = [self.show_or_queue(t, agent, i, original) if visible(self.db, agent, i) else dict(id=i[:40], error="no such object")
               for i in dict.fromkeys(ids)]
        append(self.db, t, "objects_read", agent, dict(
            shown={o["id"]: o.get("form", "whole") for o in out if not {"queued", "error", "already_shown"} & set(o)},
            queued=[o["id"] for o in out if "queued" in o], unknown=[o["id"] for o in out if "error" in o], original=original))
        return dict(objects=out, bytes_this_step_can_still_show=self.room)

    def browse(self, t, agent, kind=None, skip=0):
        kinds = dict(message="M", contract="K", experiment="X", question="Q")
        if kind is not None and kind not in kinds:
            raise ValueError(f"kind is one of {', '.join(kinds)}")
        if type(skip) is not int or skip < 0:
            raise ValueError("skip is how many of the newest to pass over")
        rows = self.db.execute(f"SELECT object FROM events WHERE kind IN ({','.join('?' * len(MADE))}) ORDER BY seq DESC", MADE).fetchall()
        ids = [r["object"] for r in rows if (kind is None or r["object"][0] == kinds[kind]) and visible(self.db, agent, r["object"])]
        out = dict(objects=[], more=0)
        for i, oid in enumerate(ids[skip:]):
            item = store.line(self.db, oid)
            if len(out["objects"]) == 25 or size(out) + size(item) + 20 > self.room:
                out["more"] = len(ids) - skip - i
                break
            out["objects"].append(item)
        return out

    # ---------- evidence and answers ----------
    def working(self, agent, market, but=None):
        """Has this agent an experiment in this market that did not fail?"""
        return self.db.execute("SELECT 1 FROM lab l JOIN experiments e ON e.id=l.id WHERE l.agent=? AND l.market=? AND e.status<>'failed' AND l.id IS NOT ?",
                               (agent, market, but)).fetchone() is not None

    def run_experiment(self, t, agent, market, designs):
        if not isinstance(market, str) or market not in MARKETS:
            raise ValueError(f"market is one of {', '.join(MARKETS)}")
        if not isinstance(designs, list) or not 1 <= len(designs) <= 4 or any(not isinstance(d, dict) or not set(d) <= set(FREE) for d in designs):
            raise ValueError(f"give 1 to 4 designs using only {', '.join(FREE)}; the market fixes the rest")
        oid, salt = new_id(self.db, "X", agent), 0
        while True:                             # fresh seeds the agent does not choose
            seeds = sorted({int(sha256(f"{self.cfg.study}|{oid}|{salt}|{i}".encode()).hexdigest(), 16) % 10_000 for i in range(SEEDS_EACH)})
            salt += 1
            if len(seeds) == SEEDS_EACH:
                spec = market_lab.validate(dict(designs=[dict(d, **MARKETS[market]) for d in designs], seeds=seeds, rounds=ROUNDS))
                if not self.db.execute("SELECT 1 FROM experiments WHERE spec=?", (canonical(spec),)).fetchone():
                    break
        setup, run, have = 0 if self.working(agent, market) else SETUP, RUN * len(designs), store.balance(self.db, agent)
        if have < setup + run:
            raise ValueError(f"this costs {setup + run} credits ({setup} setup, {run} to run) and you have {have}")
        self.db.execute("INSERT INTO experiments VALUES(?,?,?,?,?,?)", (oid, canonical(spec), "queued", agent, None, None))
        self.db.execute("INSERT INTO lab VALUES(?,?,?,?,?)", (oid, agent, market, setup, run))
        self.db.execute("INSERT INTO access VALUES(?,?,?)", (agent, oid, "bought"))
        append(self.db, t, "experiment_requested", agent, dict(market=market, spec=spec, setup=setup, run=run), oid)
        move(self.db, t, "setup", agent, USED, setup, oid)
        move(self.db, t, "run", agent, USED, run, oid)
        return self.paid(agent, dict(id=oid, status="queued", cost=setup + run, note="you will be told when it finishes; go on, or wait_for it"))

    def finish_experiment(self, t, oid, result=None, error=None):
        self.db.execute("UPDATE experiments SET status=?,result=? WHERE id=?",
                        ("done" if error is None else "failed", canonical(result) if error is None else error, oid))
        append(self.db, t, "experiment_finished", None, dict(error=error) if error else dict(result=result), oid)
        r = self.db.execute("SELECT * FROM lab WHERE id=?", (oid,)).fetchone()
        why = "this experiment finished"
        if error is not None:                   # a system failure costs the agent nothing
            back = r["run"]
            if not self.working(r["agent"], r["market"], oid):          # nothing else uses the setup, so the next experiment pays it again
                back += self.db.execute("SELECT coalesce(sum(setup),0) FROM lab WHERE agent=? AND market=?", (r["agent"], r["market"])).fetchone()[0]
                self.db.execute("UPDATE lab SET setup=0 WHERE agent=? AND market=?", (r["agent"], r["market"]))
            move(self.db, t, "refund", USED, r["agent"], back, oid)
            why = f"this experiment failed ({error}); {back} credits were refunded"
        notify(self.db, t, r["agent"], why, oid)
        return r["agent"]

    def answer(self, t, agent, question, value, basis=None):
        q, value = self.seen(agent, question, "Q", "question"), number(value, "value")
        if q["agent"] != agent:
            raise ValueError(f"{question} is not your question")
        if q["status"] != "open":
            raise ValueError(f"{question} is already answered; each question has one attempt")
        basis = [] if basis is None else basis
        if not isinstance(basis, list) or len(basis) > 6 or any(not isinstance(b, str) or not visible(self.db, agent, b) for b in basis):
            raise ValueError("basis is a list of up to 6 IDs you can see")
        move(self.db, t, "stake", agent, STAKES, STAKE, question)
        right = abs(value - KEY[q["bank"]]) <= TOLERANCE + 1e-9
        self.db.execute("UPDATE questions SET status=?,value=? WHERE id=?", ("correct" if right else "wrong", value, question))
        append(self.db, t, "answered", agent, dict(value=value, correct=right, basis=basis), question)
        if right:
            move(self.db, t, "stake_returned", STAKES, agent, STAKE, question)
            move(self.db, t, "reward", OPERATOR, agent, REWARD, question)
        else:
            move(self.db, t, "stake_lost", STAKES, FORFEITED, STAKE, question)
        for k in self.db.execute("SELECT * FROM contracts WHERE question=? AND release='correct' AND status IN ('offered','accepted','delivered')",
                                 (question,)).fetchall():
            delivered = k["status"] == "delivered"
            if delivered and right:
                move(self.db, t, "payment", f"escrow:{k['id']}", k["seller"], k["price"], k["id"])
                self.close(t, k["id"], "completed", None, f"{question} was answered correctly")
                notify(self.db, t, k["seller"], "the answer was right, so you were paid", k["id"])
                continue
            why = "the answer was wrong, so the price went back to the buyer" if delivered else f"{question} was answered before delivery"
            self.void(t, k, None, why)
            for name in sorted({k["recipient"], k["seller"]} - {agent, "any", None}):
                notify(self.db, t, name, f"this contract ended: {why}", k["id"], wake=k["status"] != "offered")
        return self.paid(agent, dict(id=question, correct=right))

    # ---------- talk ----------
    def message(self, t, agent, to, text, reply_to=None):
        text = words(text, 1200)
        if to != "all":
            self.peer(to)
        if to == agent:
            raise ValueError("use your notebook for notes to yourself")
        if reply_to is not None:
            self.seen(agent, reply_to, "M", "message")
        oid = new_id(self.db, "M", agent)
        self.db.execute("INSERT INTO messages VALUES(?,?,?,?,?,?)", (oid, agent, to, text, "[]", reply_to))
        store.learn(self.db, agent, oid, True)
        append(self.db, t, "message_sent", agent, dict(to=to, text=text, refs=[], reply_to=reply_to), oid)
        waiting = store.v1.watchers(self.db, reply_to) if reply_to else set()
        for name in (self.cfg.names() if to == "all" else [to]):
            if name != agent:
                notify(self.db, t, name, f"message from {agent}", oid, wake=to != "all" or name in waiting)
        return dict(id=oid)

    # ---------- trade ----------
    def pay(self, t, agent, to, amount, note=""):
        self.peer(to)
        if type(amount) is not int or amount < 1:
            raise ValueError("amount is a whole number of credits, at least 1")
        note = words(note, 300, "note") if note else ""
        n = self.db.execute("SELECT count(*) FROM entries WHERE kind='transfer'").fetchone()[0] + 1
        move(self.db, t, "transfer", agent, to, amount, f"pay{n}")
        append(self.db, t, "paid", agent, dict(to=to, amount=amount, note=note), f"pay{n}")
        notify(self.db, t, to, f"{agent} paid you {amount} credits" + (f": {note}" if note else ""), None)
        return self.paid(agent, dict(paid=amount, to=to))

    def buying(self, agent, question, release):
        """Checks the question a buyer names. Payment on a correct answer needs one."""
        if question is None:
            if release == "correct":
                raise ValueError("payment on a correct answer needs the buyer's question")
            return
        q = self.seen(agent, question, "Q", "question")
        if q["agent"] != agent or q["status"] != "open":
            raise ValueError(f"{question} is not an open question of yours")

    def escrow(self, t, oid, buyer, price, release):
        move(self.db, t, "escrow", buyer, f"escrow:{oid}", price + (CERTIFY if release == "certified" else 0), oid)

    def offer(self, t, agent, role, to, text, price, release, question=None):
        text = words(text, 800)
        if role not in ("buy", "sell") or release not in RELEASES:
            raise ValueError(f"role is buy or sell; release is one of {', '.join(RELEASES)}")
        if to != "any":
            self.peer(to)
        if to == agent:
            raise ValueError("you cannot contract with yourself")
        if type(price) is not int or not 0 <= price <= 10_000:
            raise ValueError("price is a whole number of credits")
        if role == "buy":
            self.buying(agent, question, release)
        elif question is not None:
            raise ValueError("when you sell, the buyer names the question on accepting")
        oid = new_id(self.db, "K", agent)
        buyer, seller = (agent, None) if role == "buy" else (None, agent)
        self.db.execute("INSERT INTO contracts VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (oid, agent, to, buyer, seller, text, price, release, question, "offered", None, None, None))
        store.learn(self.db, agent, oid, True)
        append(self.db, t, "contract_offered", agent, dict(role=role, to=to, text=text, price=price, release=release, question=question), oid)
        if buyer:
            self.escrow(t, oid, agent, price, release)
        if to != "any":
            notify(self.db, t, to, f"{agent} offers you this contract; you may accept it, end it or leave it", oid)
        return self.paid(agent, dict(id=oid, status="offered"))

    def accept(self, t, agent, contract, question=None):
        k = self.seen(agent, contract, "K", "contract")
        if k["status"] != "offered" or k["proposer"] == agent:
            raise ValueError(f"{contract} is not an open offer to you")
        if k["buyer"] is None:
            self.buying(agent, question, k["release"])
            self.escrow(t, contract, agent, k["price"], k["release"])
            self.db.execute("UPDATE contracts SET buyer=?,question=?,status='accepted' WHERE id=?", (agent, question, contract))
        elif question is not None:
            raise ValueError("the buyer names the question")
        else:
            self.db.execute("UPDATE contracts SET seller=?,status='accepted' WHERE id=?", (agent, contract))
        append(self.db, t, "contract_accepted", agent, dict(question=question), contract)
        notify(self.db, t, k["proposer"], f"{agent} accepted this contract", contract)
        return self.paid(agent, store.show(self.db, agent, contract))

    def deliver(self, t, agent, contract, text, value=None, experiment=None):
        k, text = self.seen(agent, contract, "K", "contract"), words(text, 1200)
        if k["seller"] != agent or k["status"] != "accepted":
            raise ValueError(f"{contract} is not waiting for your delivery")
        value = None if value is None else number(value, "value")
        if (k["release"] == "certified") != (experiment is not None):
            raise ValueError("a contract paid on certification needs experiment, the ID of a finished record; other contracts cannot carry one")
        if experiment is not None and self.seen(agent, experiment, "X", "experiment")["status"] != "done":
            raise ValueError(f"{experiment} is not finished")
        done = k["release"] != "correct"
        self.db.execute("UPDATE contracts SET status=?,delivery=?,value=?,experiment=? WHERE id=?",
                        ("completed" if done else "delivered", text, value, experiment, contract))
        append(self.db, t, "contract_delivered", agent, dict(buyer=k["buyer"], text=text, value=value, experiment=experiment,
                                                             question=k["question"]), contract)
        if experiment is not None:
            move(self.db, t, "certification", f"escrow:{contract}", USED, CERTIFY, contract)
            self.db.execute("INSERT OR IGNORE INTO access VALUES(?,?,?)", (k["buyer"], experiment, contract))
        if done:
            move(self.db, t, "payment", f"escrow:{contract}", agent, k["price"], contract)
            self.close(t, contract, "completed", None, "delivered")
        notify(self.db, t, k["buyer"], f"{agent} delivered under this contract", contract)
        if experiment is not None:
            notify(self.db, t, k["buyer"], f"certified record received under {contract}", experiment)
        return self.paid(agent, dict(id=contract, status="completed" if done else "delivered; you are paid if the buyer's answer is right"))

    def close(self, t, oid, status, agent, why):
        self.db.execute("UPDATE contracts SET status=? WHERE id=?", (status, oid))
        append(self.db, t, "contract_closed", agent, dict(status=status, why=why), oid)

    def void(self, t, k, agent, why):
        """End a contract without payment. Whatever the buyer had put in goes back."""
        held = store.balance(self.db, f"escrow:{k['id']}")
        if held:
            move(self.db, t, "escrow_returned", f"escrow:{k['id']}", k["buyer"], held, k["id"])
        self.close(t, k["id"], "ended", agent, why)

    def end_contract(self, t, agent, contract, reason=""):
        k = self.seen(agent, contract, "K", "contract")
        reason = words(reason, 300, "reason") if reason else ""
        if not (k["status"] == "offered" and agent in (k["proposer"], k["recipient"]) or
                k["status"] == "accepted" and agent in (k["buyer"], k["seller"])):
            raise ValueError(f"{contract} cannot be ended by you now")
        self.void(t, k, agent, reason or "no reason given")
        for name in sorted({k["proposer"], k["recipient"], k["buyer"], k["seller"]} - {agent, "any", None}):
            notify(self.db, t, name, f"{agent} ended this contract" + (f": {reason}" if reason else ""), contract)
        return self.paid(agent, dict(id=contract, status="ended"))

    # ---------- waiting ----------
    def due(self, agent, oid):
        """Who has to act before this wait can end. None means the system."""
        r = get(self.db, oid)
        others = [n for n in self.cfg.names() if n != agent]
        if oid[0] == "X":
            return None
        if oid[0] == "M":
            return others if r["recipient"] == "all" else [r["recipient"]]
        if r["status"] == "offered" and r["proposer"] == agent:
            return others if r["recipient"] == "any" else [r["recipient"]]
        if r["status"] == "accepted" and r["buyer"] == agent:
            return [r["seller"]]
        return [r["buyer"]] if r["status"] == "delivered" and r["seller"] == agent else []

    def settled(self, agent, oid):
        """Nothing more is due from anyone else."""
        if oid[0] == "X":
            return get(self.db, oid)["status"] in ("done", "failed")
        if oid[0] == "K":
            return not self.due(agent, oid)
        return self.db.execute("SELECT 1 FROM messages WHERE reply_to=? AND recipient IN ('all',?)", (oid, agent)).fetchone() is not None

    def wait_for(self, t, agent, ids, minutes=None, note=""):
        if not isinstance(ids, list) or not 1 <= len(ids) <= 6:
            raise ValueError("ids is a list of 1 to 6 IDs")
        limit = self.cfg.wait_minutes
        if minutes is not None and (type(minutes) not in (int, float) or not 0 < minutes <= limit):
            raise ValueError(f"minutes is a number up to {limit:g}")
        if not isinstance(note, str):
            raise ValueError("note is text")
        for i in ids:
            if i[:1] == "M" if isinstance(i, str) else False:
                if self.seen(agent, i, "M", "message")["sender"] != agent:
                    raise ValueError(f"{i} is not your message; you can only wait for replies to your own")
            else:
                self.seen(agent, i, "XK", "experiment, contract or message")
        ready = [i for i in ids if self.settled(agent, i)]
        if ready:
            return dict(already_settled=ready, note="no wait was needed")
        self.db.execute("DELETE FROM interrupted WHERE agent=?", (agent,))
        self.db.execute("INSERT OR REPLACE INTO waits VALUES(?,?,?,?,?)", (agent, canonical(ids), t, t + 60 * (minutes or limit), clip(note, 300)))
        append(self.db, t, "waiting", agent, dict(objects=ids, minutes=minutes or limit, note=clip(note, 300)))
        return self.pending(agent, dict(parked=ids))
