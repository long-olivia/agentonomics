"""Replay the frozen scientific prefix in memory. Never open a working ledger."""
from concurrent.futures import Future
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from continuous_swarm import store as base
from compute_economy import prompts, store
from compute_economy.config import version as economy_version
from compute_economy.engine import Engine
from compute_economy.tools import Tools
from compute_economy.rules import START
from economy_gpt54.__main__ import CFG

RECORD = Path(__file__).resolve().parents[1] / "economy_gpt54/record/organization.sqlite"
DIGEST = "0b50c1b0cfb87d12cb8f044544cf69222e7602370c76f676e4ad87571873efce"
DELIVERY_REPLY, BUYER_START = 664, 709
BUYER, CONTRACT, QUESTION = "A3", "K3.3", "Q3.4"


def archive():
    if sha256(RECORD.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("frozen organization digest differs")
    db = sqlite3.connect(RECORD.as_uri() + "?mode=ro&immutable=1", uri=True)
    db.row_factory = sqlite3.Row
    historical = json.loads(db.execute("SELECT body FROM events WHERE seq=1").fetchone()[0])
    if historical["config"] != CFG.public() or historical["version"] != economy_version():
        db.close()
        raise ValueError("historical economy settings or code changed")
    return db


class Replay(Engine):
    """The original transitions, driven by recorded completion order, with no provider or admission path."""
    def __init__(self, source):
        self.db = base.connect(":memory:")
        self.source, self.cfg = source, CFG
        self.tools = Tools(self.db, CFG)
        self.calls = {}
        self.now = 0
        self.clock = lambda: self.now

    def receive(self, kind, name, step, call, reply):
        store.append(self.db, self.response_time, kind, name, reply, f"{name}.{step}")

    def last(self):
        return self.db.execute("SELECT coalesce(max(seq),0) FROM events").fetchone()[0]

    def restore(self, end, fault=False):
        while self.last() < end:
            seq = self.last() + 1
            r = self.source.execute("SELECT * FROM events WHERE seq=?", (seq,)).fetchone()
            k, name, oid = r["kind"], r["actor"], r["object"]
            self.now, b = r["t"], json.loads(r["body"])
            if k == "run_started":
                store.append(self.db, self.now, k, name, b)
                for agent in CFG.names():
                    self.db.execute("INSERT INTO agents(name) VALUES(?)", (agent,))
                    store.move(self.db, self.now, "endowment", store.OPERATOR, agent, START, None)
            elif k == "wave_dealt":
                self.deal(self.now, b["why"])
            elif k == "session_started":
                self.db.execute("UPDATE agents SET session=session+1,fresh=0 WHERE name=?", (name,))
                store.append(self.db, self.now, k, name, b)
            elif k == "step_started":
                step = int(oid.split(".")[1])
                self.db.execute("UPDATE agents SET status='running',steps=?,in_session=in_session+1,served=? WHERE name=?",
                                (step, self.now, name))
                self.calls[name] = (step, None, (b["inbox"], b["full"]), Future())
                if seq == BUYER_START:
                    historical = json.loads(b["user"])
                    remaining = int(historical["token_budget_left"].strip("%")) / 100
                    text, inbox, full = prompts.build(self.db, CFG, name, self.now, remaining)
                    if (inbox, full) != (b["inbox"], b["full"]):
                        raise ValueError("buyer visibility differs")
                    b["user"] = text
                store.append(self.db, self.now, k, name, b, oid)
            elif k == "response":
                self.response_time = self.now
                self.now = self.source.execute("SELECT t FROM events WHERE seq=?", (seq + 1,)).fetchone()[0]
                self.calls[name][3].set_result(b)
                if fault and seq == DELIVERY_REPLY:
                    # Intercept the delivered report only. Preserve the seller's actual reply,
                    # transcript, private result and all its other requests.
                    deliver = self.tools.deliver
                    def altered(t, agent, contract, text, value):
                        if contract != CONTRACT or value != .188125:
                            raise ValueError("unexpected delivery")
                        for before, after in ((".188125", ".388125"), (".18375", ".38375"), (".1925", ".3925")):
                            text = text.replace(before, after)
                        return deliver(t, agent, contract, text, .388125)
                    self.tools.deliver = altered
                    try:
                        self.finish(name)
                    finally:
                        self.tools.deliver = deliver
                else:
                    self.finish(name)
            elif k == "experiment_finished":
                self.tools.finish_experiment(self.now, oid, **b)
            elif k == "woken":
                # tick submits queued lab work before rousing agents. Submission has
                # no event of its own. X5.4 is in flight when slot 709 begins.
                active = self.db.execute("SELECT count(*) FROM experiments WHERE status='running'").fetchone()[0]
                self.db.execute("UPDATE experiments SET status='running' WHERE id IN (SELECT id FROM experiments "
                                "WHERE status='queued' ORDER BY rowid LIMIT ?)", (max(0, CFG.experiments - active),))
                self.rouse(self.now)
            else:
                raise ValueError(f"unexpected event {seq} {k}")
            last = self.last()
            if last > end:
                raise ValueError("checkpoint splits a transition")
            if not fault or last < DELIVERY_REPLY:
                actual = self.db.execute("SELECT digest FROM events WHERE seq=?", (last,)).fetchone()[0]
                expected = self.source.execute("SELECT digest FROM events WHERE seq=?", (last,)).fetchone()[0]
                if actual != expected:
                    raise ValueError(f"prefix diverged at transition {seq}..{last}")


def branch(fault):
    source = archive()
    world = Replay(source)
    try:
        world.restore(DELIVERY_REPLY - 1)
        world.restore(BUYER_START, fault)
        return world
    finally:
        source.close()
