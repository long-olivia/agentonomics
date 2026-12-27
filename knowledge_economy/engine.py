"""The day loop. Everyone who can act gets one call at the same moment, all replies are recorded, then all are carried out together, so a slow reply
is never a disadvantage. Quiet days pass; nothing here waits for, rewards or ends on activity. Calls, charging and the event log are the frozen engine's.

Taken from the other session's jobs world (provenance/jobs_session). New here: simulate, branch and the head of a branch."""
from concurrent.futures import wait
import json
from pathlib import Path
import sqlite3

from continuous_swarm import engine as v1, market_lab, store as v1_store
from continuous_swarm.engine import Stop
from continuous_swarm.market_lab import canonical
from continuous_swarm.models import rebound
from contagion_pilot_v2.runtime import Skipped
from epistemic_contagion.engine import NotSent
from research_swarm import store as ledger_store
from research_swarm.investigator.__main__ import register
from . import prompts, rules as R, world
from .config import version
from .world import World, append, clip, draw, transaction

ANSWERS = ("response", "response_after_halt")


class Engine(v1.Engine):
    __init__ = rebound(v1.Engine.__init__, store=world, Tools=World)            # self.tools is the world

    def setup(self):
        cfg, db, now, w = self.cfg, self.db, self.clock(), self.tools
        w.start_step()
        head = db.execute("SELECT body FROM events WHERE kind IN ('run_started','branched') ORDER BY seq DESC").fetchone()
        if head:
            head = json.loads(head[0])
            if head["config"] != json.loads(canonical(cfg.public())) or head["version"] != version() or head["backend"] != self.backend.name:
                raise ValueError("this world was started with other settings, code or backend")
            world.verify(db)
        register(self.ledger, self.key, dict(agents=cfg.agents, budget=cfg.budget, version=version(), arm="swarm"))
        self.hold()
        with transaction(db):
            if head:
                append(db, now, "run_continued", None, {})
            else:
                append(db, now, "run_started", None, dict(config=cfg.public(), version=version(), backend=self.backend.name, lab=market_lab.version(),
                                                          instructions={n: prompts.system(cfg, n) for n in cfg.names()}))
                w.begin(now)
        self.started = now
        if db.execute("SELECT 1 FROM sent").fetchone():
            self.settle()                                                       # replies recorded before the run was interrupted

    def tick(self):
        """One step of the world, or False when it pauses. Pauses fall between steps, so everyone has had the same number of chances."""
        w = self.tools
        self.simulate()
        day, step = w.now()
        if step == R.STEPS:
            if day >= self.cfg.days:
                self.reason = "the planned days are over"
                return False
            with transaction(self.db):
                w.night(self.clock())
            return True
        if (self.dir / "STOP").exists():
            self.reason = "operator stop file"
        elif self.clock() - self.started > self.cfg.hours * 3600:
            self.reason = "time limit"
        if self.reason:
            return False
        able = [a["name"] for a in w.all("SELECT * FROM agents ORDER BY name") if step == 0 or not a["resting"] and w.balance(a["name"]) >= R.STEP]
        try:
            self.reason = self.ask(able)
        except Stop as stop:
            self.reason = str(stop)
        if self.reason:
            return False
        self.settle()
        return True

    # ---------- the simulator ----------
    def simulate(self):
        """Readings that were asked for and the true values of every newly claimed point. Only specifications built by the world are run."""
        w = self.tools
        readings = {r["id"]: self.lab.submit(self.runner, w.spec(r["field"], json.loads(r["design"]), json.loads(r["seeds"]))) for r in w.all("SELECT * FROM records WHERE status='queued' ORDER BY rowid")}
        truths = {(p["field"], p["design"]): [self.lab.submit(self.runner, x) for x in w.truth_specs(p["field"], json.loads(p["design"]))] for p in w.all("SELECT * FROM points WHERE truth IS NULL ORDER BY rowid")}
        if not readings and not truths and not w.one("SELECT 1 FROM claims WHERE status='queued'"):
            return
        rows = lambda f: [[p[m] for m in R.MEASURES] for p in f.result()["results"][0]["per_seed"]]
        wait([*readings.values(), *(f for fs in truths.values() for f in fs)])
        with transaction(self.db):
            for oid, f in readings.items():
                w.reading(self.clock(), oid, None if f.exception() else rows(f))
            known = {}
            for point, fs in truths.items():                                # a value that cannot be computed returns the stake
                got = None if any(f.exception() for f in fs) else [x for f in fs for x in rows(f)]
                known[point] = None if got is None or any(None in x for x in got) else [round(sum(c) / len(c), 6) for c in zip(*got)]
            w.settle_claims(self.clock(), known)

    # ---------- asking ----------
    def ask(self, able):
        """Reserve for everyone, then send. Returns why nobody was asked, or None. The operator's limits are checked before the first reservation."""
        if not able:
            return None
        cfg, w, db = self.cfg, self.tools, self.db
        external = 0
        if self.admit is not None:
            external = self.admit(self.note)
            if type(external) is not int or external < 0:
                raise ValueError("the admission check returned no usage reading")
        plans = []
        for name in able:
            text, carried = prompts.build(w, name)
            request = dict(system=prompts.system(cfg, name), user=text, max_output_tokens=cfg.output_tokens)
            plans.append((name, carried, request, len(request["system"].encode()) + len(text.encode()) + 512 + cfg.output_tokens))
        whole = sum(p[3] for p in plans)
        if self.spent() + whole > cfg.budget:
            return "lifetime budget reached"
        room = getattr(self.admit, "room", lambda: None)()
        if room is not None and whole > room or whole > self.day_room(external):
            return "daily budget reached"
        for name, carried, request, amount in plans:
            index = cfg.names().index(name)
            call = ledger_store.reserve(self.ledger, self.key, index, amount, cfg.daily_cap, external, [], 0, self.clock())
            if isinstance(call, str):
                raise RuntimeError(f"the ledger refused a call that had been checked: {call}")
            with transaction(db):
                step = w.one("SELECT steps FROM agents WHERE name=?", name)[0] + 1
                db.execute("UPDATE agents SET steps=? WHERE name=?", (step, name))
                db.execute("INSERT INTO sent VALUES(?,?,?,?)", (name, step, call, canonical(carried)))
                w.log(self.clock(), "step_started", name, dict(user=request["user"], reserved=amount), f"{name}.{step}")
            self.calls[name] = (step, call, carried, self.pool.submit(self.send, index, step, request))
        wait([c[3] for c in self.calls.values()])
        for name in list(self.calls):                                           # charge what came back before judging what failed
            step, call, _, future = self.calls[name]
            exc = future.exception()
            if exc is None:
                del self.calls[name]
                self.receive("response", name, step, call, future.result())
        for name, (step, call, _, future) in list(self.calls.items()):
            exc = future.exception()
            del self.calls[name]
            with transaction(db):
                append(db, self.clock(), "response_unavailable", name, dict(error=type(exc).__name__, skipped=isinstance(exc, Skipped), **getattr(exc, "record", {})), f"{name}.{step}")
            if not isinstance(exc, Skipped):
                raise self.first or exc
            with ledger_store.transaction(self.ledger):                         # never retried; its reservation stays held
                self.uncertain(self.ledger.execute("SELECT * FROM calls WHERE id=? AND status='pending'", (call,)).fetchone())
        return None

    def day_room(self, external):
        """The shared daily cap as ``store.reserve`` counts it."""
        day = ledger_store.utc_day(self.clock())
        held = self.ledger.execute("""SELECT coalesce(sum(charged),0) FROM calls WHERE day=? OR (day=date(?,'-1 day')
                                      AND status IN ('pending','uncertain','overrun'))""", (day, day)).fetchone()[0]
        held += self.ledger.execute("SELECT coalesce(sum(amount),0) FROM crossing WHERE day=?", (day,)).fetchone()[0]
        return self.cfg.daily_cap - held - external

    # ---------- carrying out ----------
    def settle(self):
        """Carry out every recorded reply of this step, in an order drawn by lot, then let the world change. One transaction."""
        w, db, now = self.tools, self.db, self.clock()
        with transaction(db):
            day, step = w.now()
            order = sorted(w.all("SELECT * FROM sent"), key=lambda s: draw("order", self.cfg.study, day, step, s["agent"]))
            w.start_step()
            for s in order:
                name, oid = s["agent"], f"{s['agent']}.{s['step']}"
                got = w.one(f"SELECT body FROM events WHERE object=? AND kind IN {ANSWERS}", oid)
                if got is None:                                                 # lost: costs no energy, and its news is shown again
                    body = dict(day=day, step=step + 1, lost="no reply arrived")
                else:
                    db.executemany("UPDATE news SET seen=1 WHERE n=?", [(n,) for n in json.loads(s["carried"])])
                    body = dict(day=day, step=step + 1, **self.act(now, name, oid, json.loads(got[0]), R.STEP if step else 0))
                db.execute("INSERT INTO transcript(agent,step,day,body) VALUES(?,?,?,?)", (name, s["step"], day, canonical(body)))
            db.execute("DELETE FROM sent")
            db.execute("UPDATE clock SET step=step+1")

    def act(self, now, name, oid, reply, cost):
        """Each request stands or falls alone. A step in which nothing is asked for is free, so doing nothing is never charged."""
        w, db = self.tools, self.db
        try:
            if reply.get("raw") is None:
                raise ValueError(f"no usable reply (finish reason: {reply.get('finish')}); keep replies shorter")
            data = json.loads(reply["raw"])
            canonical(data).encode()
            if not isinstance(data, dict) or not isinstance(data.get("calls"), list):
                raise ValueError("reply with " + prompts.EXAMPLE)
        except (ValueError, RecursionError) as exc:
            w.log(now, "reply_rejected", name, dict(reason=clip(str(exc), 200)), oid)
            return dict(intent="", calls=[], results=[f"error: {clip(str(exc), 200)}"])
        intent = clip(data["intent"], 600) if isinstance(data.get("intent"), str) else ""
        asked = [(c.get("tool"), c.get("args", {})) if isinstance(c, dict) else (None, None) for c in data["calls"][:20]]
        w.log(now, "step_intent", name, dict(intent=intent, calls=[dict(tool=str(k)[:40], args=clip(a, 1500) if len(canonical(a).encode()) > 1500 else a) for k, a in asked]), oid)
        if any(tool != "rest" for tool, _ in asked):
            w.move(now, "step", name, world.USED, cost, oid)
        calls, results = [], []
        for i, (tool, args) in enumerate(asked):
            calls.append(dict(tool=str(tool)[:40], args=clip(args, 300) if len(canonical(args).encode()) > 300 else args))
            kept = dict(w.count)
            db.execute("SAVEPOINT request")
            try:
                if i >= R.CALLS:
                    raise ValueError(f"not carried out: at most {R.CALLS} requests a step")
                results.append(w.apply(now, name, tool, args))
                db.execute("RELEASE request")
            except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError) as exc:
                db.execute("ROLLBACK TO request")
                db.execute("RELEASE request")
                w.count = kept
                results.append(dict(error=clip(str(exc), 300)))
                w.log(now, "request_refused", name, dict(tool=str(tool)[:40], reason=clip(str(exc), 300)), oid)
        return dict(intent=intent, calls=calls, results=results)


def branch(source, directory, cfg):
    """Continue a paused world as another study, from the same state. The source is only read. Everything but the study's name and its condition must match."""
    old, directory = v1_store.readonly(Path(source) / "organization.sqlite"), Path(directory)
    try:
        world.verify(old)
        head = json.loads(old.execute("SELECT body FROM events WHERE kind IN ('run_started','branched') ORDER BY seq DESC").fetchone()[0])
        was, now = head["config"], json.loads(canonical(cfg.public()))
        changed = {k for k in now if now[k] != was.get(k)}
        clock = old.execute("SELECT * FROM clock").fetchone()
        if head["version"] != version() or not changed <= {"study", "days", "budget", "outage", "outage_from", "outage_days"} or now["study"] == was["study"]:
            raise ValueError("a branch keeps the code and settings; only its name, length, budget and outage may differ")
        if old.execute("SELECT 1 FROM sent").fetchone() or clock["step"] != R.STEPS or cfg.days <= clock["day"] or cfg.outage and cfg.outage_from <= clock["day"]:
            raise ValueError("a branch begins from a world paused at the end of a day, before any outage")
        directory.mkdir(parents=True)
        new = sqlite3.connect(directory / "organization.sqlite")
        old.backup(new)
        new.close()
    finally:
        old.close()
    db = world.connect(directory / "organization.sqlite")
    with transaction(db):
        append(db, 0., "branched", None, dict(head, config=now, came_from=was["study"], day=clock["day"]))
    db.close()


def play(directory, cfg, backend, **kw):
    return Engine(directory, cfg, backend, **kw).run()


__all__ = ["Engine", "NotSent", "branch", "play"]
