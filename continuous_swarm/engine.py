"""The event-driven scheduler. It starts agents only when something concerns them and never asks an agent the same thing twice.

An agent is ready, running, parked (in wait_for), asleep, or capped (it used its share). A session is a run of consecutive
steps; its end is a checkpoint that lets others run, and the agent then goes on from the same notebook and step history.
Everything needed to continue is in organization.sqlite, so a paused run can be started again."""
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
import fcntl
import json
import os
from pathlib import Path
import threading
import time

from contagion_pilot_v2.runtime import FailureLimit, Skipped  # noqa: F401
from epistemic_contagion.engine import NotSent
from research_swarm import store as ledger_store
from research_swarm.investigator import trace
from research_swarm.investigator.__main__ import charge, register
from . import market_lab, prompts, store
from .config import ROOT, version
from .market_lab import canonical
from .models import key
from .store import append, clip, notify, transaction
from .tools import ENDS, PRODUCTIVE, RESULT_BYTES, Tools

POLL = .25
CHANGES = ("task_created", "task_claimed", "task_assigned", "task_declined", "task_completed", "experiment_requested",
           "finding_published", "challenged", "challenge_answered", "message_sent", "report_edited")


class Stop(Exception):
    """An orderly pause: calls in flight are used, nothing new starts, and the run can be continued."""


class Engine:
    def __init__(self, directory, cfg, backend, runner=market_lab.isolated, ledger=None, admit=None, clock=time.time):
        self.dir, self.cfg, self.backend, self.runner, self.clock = Path(directory), cfg, backend, runner, clock
        state = (ROOT / "research_swarm/state").resolve()
        if state in [self.dir.resolve(), *self.dir.resolve().parents]:
            raise ValueError("research_swarm/state is reserved")
        offline = getattr(backend, "offline", False) is True
        if (ledger is None) != (admit is None) or (ledger is None and not offline):
            raise ValueError("a live backend needs both the shared ledger and an admission check")
        self.key = key(cfg)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.lock = (self.dir / "lock").open("a")
        fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.owned = ledger is None
        self.ledger = ledger_store.connect(self.dir / "ledger.sqlite") if self.owned else ledger
        self.admit = admit
        self.db = store.connect(self.dir / "organization.sqlite")
        self.tools = Tools(self.db, cfg)
        self.halt, self.first, self.guard = threading.Event(), None, threading.Lock()
        self.calls, self.jobs, self.reason = {}, {}, None
        if hasattr(backend, "halted"):
            backend.halted = self.halt.is_set

    # ---------- start, continue, end ----------
    def setup(self):
        cfg, db, now = self.cfg, self.db, self.clock()
        head = db.execute("SELECT body FROM events WHERE kind='run_started'").fetchone()
        if head:
            head = json.loads(head[0])
            if head["config"] != json.loads(canonical(cfg.public())) or head["version"] != version() \
                    or head["backend"] != self.backend.name:
                raise ValueError("this organization was started with other settings, code or backend")
            store.verify(db)
        register(self.ledger, self.key, dict(agents=cfg.agents, budget=cfg.budget, version=version(), arm="swarm"))
        self.hold()
        with transaction(db):
            if head:
                append(db, now, "run_continued", None, {})
                db.execute("UPDATE agents SET status='ready' WHERE status='running'")
                db.execute("UPDATE experiments SET status='queued' WHERE status='running'")
            else:
                append(db, now, "run_started", None, dict(
                    config=cfg.public(), version=version(), backend=self.backend.name, lab=market_lab.version(),
                    instructions={n: prompts.system(cfg, n) for n in cfg.names()},
                    directions={n: prompts.direction(cfg, n) for n in cfg.names()}))
                for n in cfg.names():
                    db.execute("INSERT INTO agents(name) VALUES(?)", (n,))
        self.started = now

    def hold(self):
        """A call without a receipt keeps its full reservation."""
        with ledger_store.transaction(self.ledger):
            for r in self.ledger.execute("SELECT * FROM calls WHERE status='pending' AND arm=?", (self.key,)).fetchall():
                self.uncertain(r)

    def uncertain(self, row):
        ledger_store.event(self.ledger, self.key, row["agent"], "uncertain", {"call": row["id"], "held": row["reserved"]})
        self.ledger.execute("UPDATE calls SET status='uncertain' WHERE id=?", (row["id"],))

    def run(self):
        self.pool = ThreadPoolExecutor(max_workers=self.cfg.concurrency)
        self.lab = ThreadPoolExecutor(max_workers=self.cfg.experiments)
        end = dict(reason="halted")
        try:
            self.setup()
            try:
                while self.tick():
                    busy = [*(f for _, _, _, f in self.calls.values()), *self.jobs.values()]
                    if busy:
                        wait(busy, timeout=POLL, return_when=FIRST_COMPLETED)
                end = dict(reason=self.reason)
            except BaseException as exc:
                self.halt.set()
                exc = self.first or exc
                end.update(trace.scrub(dict(error=trace.error(exc)), [os.environ.get(k) for k in trace.SECRETS]))
                end["settlement_errors"] = self.drain()
                raise exc
            finally:
                with transaction(self.db):
                    append(self.db, self.clock(), "run_paused", None, dict(end, tokens=self.spent()))
            return dict(end, digest=store.verify(self.db), tokens=self.spent())
        finally:
            self.halt.set()
            self.lab.shutdown(cancel_futures=True)
            self.pool.shutdown()
            self.hold()
            self.db.close()
            if self.owned:
                self.ledger.close()
            self.lock.close()

    def drain(self):
        """After a failure: record and charge calls already sent, and act on none of them."""
        problems = []
        for name, (step, call, carried, future) in list(self.calls.items()):
            del self.calls[name]
            try:
                self.receive("response_after_halt", name, step, call, future.result())
            except Exception as exc:
                problems.append(trace.scrub(dict(call=f"{name}.{step}", error=trace.error(exc)),
                                            [os.environ.get(k) for k in trace.SECRETS]))
        return problems

    # ---------- one pass ----------
    def tick(self):
        """One pass of the scheduler. False when the run is over or paused."""
        for name in [n for n, c in self.calls.items() if c[3].done()]:
            self.finish(name)
        for oid in [o for o, f in self.jobs.items() if f.done()]:
            self.job_done(oid, self.jobs.pop(oid))
        now = self.clock()
        if self.reason is None:
            if (self.dir / "STOP").exists():
                self.reason = "operator stop file"
            elif now - self.started > self.cfg.hours * 3600:
                self.reason = "time limit"
        if self.reason is not None:
            return bool(self.calls or self.jobs)
        for r in self.db.execute("SELECT id,spec FROM experiments WHERE status='queued' ORDER BY rowid").fetchall():
            if len(self.jobs) >= self.cfg.experiments:
                break
            with transaction(self.db):
                self.db.execute("UPDATE experiments SET status='running' WHERE id=?", (r["id"],))
            self.jobs[r["id"]] = self.lab.submit(self.runner, json.loads(r["spec"]))
        with transaction(self.db):
            for w in self.db.execute("SELECT * FROM waits WHERE deadline<=?", (now,)).fetchall():
                notify(self.db, now, w["agent"], f"your wait for {', '.join(json.loads(w['objects']))} reached its time limit", None)
            self.rouse(now)
            self.untangle(now)
            self.rouse(now)
        # Whoever has gone longest without a turn goes first, so nobody who is ready or has just been woken can be passed over twice.
        ready = [r["name"] for r in self.db.execute("SELECT name FROM agents WHERE status='ready' ORDER BY served, name")]
        refused = set()
        for name in ready:
            if len(self.calls) >= self.cfg.concurrency:
                break
            if self.cfg.max_steps and self.db.execute("SELECT sum(steps) FROM agents").fetchone()[0] >= self.cfg.max_steps:
                self.reason = "step limit reached"
                return bool(self.calls or self.jobs)
            try:
                outcome = self.start(name)
            except Stop as stop:
                self.reason = str(stop)
                return bool(self.calls or self.jobs)
            if outcome in ("lifetime", "daily"):
                if self.calls:              # a running call may settle for less than it reserved; keep this agent's place
                    break
                refused.add(outcome)        # it cannot fit now; a shorter call further down the line still may
        if refused and not self.calls:
            if self.jobs:                   # a finished experiment may wake someone whose call fits
                return True
            self.reason = f"{'daily' if 'daily' in refused else 'lifetime'} budget reached"
            return False
        if not self.calls and not self.jobs and not self.db.execute(
                "SELECT 1 FROM agents WHERE status='ready'").fetchone() and not self.db.execute(
                "SELECT 1 FROM experiments WHERE status='queued'").fetchone():
            return self.quiet(now)
        return True

    # ---------- waking ----------
    def rouse(self, now):
        for a in self.db.execute("""SELECT DISTINCT a.name, a.status FROM agents a JOIN inbox i ON i.agent=a.name
                                    WHERE a.status IN ('parked','asleep') AND i.seen=0 AND i.wake=1""").fetchall():
            why = [dict(reason=r["reason"], object=r["object"]) for r in self.db.execute(
                "SELECT * FROM inbox WHERE agent=? AND seen=0 AND wake=1", (a["name"],))]
            still = self.interrupt(a["name"], why)
            self.db.execute("UPDATE agents SET status='ready' WHERE name=?", (a["name"],))
            append(self.db, now, "woken", a["name"], dict(was=a["status"], why=why, still_watching=still))

    def interrupt(self, name, why):
        """End the agent's wait. If other news woke it, it is still told later when an object it waited for settles."""
        row = self.db.execute("SELECT objects FROM waits WHERE agent=? UNION ALL SELECT objects FROM interrupted WHERE agent=?",
                              (name, name)).fetchone()
        self.db.execute("DELETE FROM waits WHERE agent=?", (name,))
        self.db.execute("DELETE FROM interrupted WHERE agent=?", (name,))
        objects = json.loads(row[0]) if row else []
        if any(w["object"] is None for w in why) or any(self.tools.settled(name, o) for o in objects):
            return []           # the wait settled, ran out of time or was broken, and the agent is being told so
        if objects:
            self.db.execute("INSERT INTO interrupted VALUES(?,?)", (name, canonical(objects)))
        return objects

    def resolvers(self, agent, oid):
        """Who could settle this object. None means the system will, by finishing an experiment."""
        r = store.get(self.db, oid)
        if oid[0] == "X":
            return None
        if oid[0] == "M":
            return [n for n in self.cfg.names() if n != agent] if r["recipient"] == "all" else [r["recipient"]]
        return [r["owner"]] if r["owner"] else []

    def untangle(self, now):
        """Find waits that nobody awake can ever settle. A cycle of waiting agents is a deadlock. A wait on agents who are all
        asleep is stranded. In either case one waiter is told, which breaks it. Anything else is an ordinary wait."""
        waits = {r["agent"]: r for r in self.db.execute("SELECT * FROM waits")}
        if not waits:
            return
        status = {r["name"]: r["status"] for r in self.db.execute("SELECT name,status FROM agents")}
        edges = {a: {o: self.resolvers(a, o) for o in json.loads(w["objects"])} for a, w in waits.items()}
        alive = {n for n, s in status.items() if s in ("ready", "running")}
        while True:
            more = {a for a, e in edges.items() if a not in alive and any(v is None or set(v) & alive for v in e.values())}
            if not more:
                break
            alive |= more
        dead = [a for a in waits if a not in alive]
        if not dead:
            return
        after = {a: {n for v in edges[a].values() for n in v if n in dead} for a in dead}

        def reach(a):
            seen, todo = set(), list(after[a])
            while todo:
                n = todo.pop()
                if n not in seen:
                    seen.add(n)
                    todo += after[n]
            return seen
        ring = [a for a in dead if a in reach(a)]
        kind = "circular" if ring else "stranded"
        # A waiter behind someone else's dead wait is left alone: settling that one may settle this one too.
        one = max(ring or [a for a in dead if not after[a]], key=lambda a: (waits[a]["since"], a))
        circle = sorted(n for n in reach(one) if one in reach(n)) if ring else [one]
        detail = {a: {o: [f"{n} ({status[n]})" for n in v] for o, v in edges[a].items()} for a in circle}
        a = self.db.execute("SELECT * FROM agents WHERE name=?", (one,)).fetchone()
        if a["barren"] >= self.cfg.stall:
            self.db.execute("DELETE FROM waits WHERE agent=?", (one,))
            self.db.execute("UPDATE agents SET status='asleep' WHERE name=?", (one,))
            append(self.db, now, "wait_abandoned", one, dict(kind=kind, waits=detail))
            return
        append(self.db, now, "deadlock" if ring else "stranded_wait", one, dict(waits=detail))
        lines = "; ".join(f"{n} waits for " + ", ".join(f"{o} from {' or '.join(v) or 'nobody'}" for o, v in d.items())
                          for n, d in detail.items())
        notify(self.db, now, one, ("circular wait, which cannot end by itself: " if ring else
                                   "this wait cannot end, because nobody who could settle it is active: ") + lines, None)

    def quiet(self, now):
        """Nobody is working, waiting or due to wake: the organization is at rest, which is not a deadlock. One agent is told
        once. If the shared record has not changed since the last such notice, the run ends and that is its result."""
        db = self.db
        last = db.execute("SELECT max(seq) FROM events WHERE kind='quiescent'").fetchone()[0]
        unfinished = [r[0] for r in db.execute("SELECT id FROM tasks WHERE status<>'done'")] + \
                     [r[0] for r in db.execute("SELECT id FROM challenges WHERE status='open'")]
        able = [r["name"] for r in db.execute("SELECT name FROM agents WHERE status='asleep' ORDER BY served, name")]
        moved = last is None or db.execute(
            f"SELECT 1 FROM events WHERE seq>? AND kind IN ({','.join('?' * len(CHANGES))}) LIMIT 1", (last, *CHANGES)).fetchone()
        if not able or not moved:
            self.reason = "every agent used its share" if not able else \
                "quiescent with unfinished work" if unfinished else "quiescent"
            return False
        told = self.cfg.lead if self.cfg.lead in able else able[0]
        with transaction(db):
            append(db, now, "quiescent", None, dict(unfinished=unfinished, told=told))
            notify(db, now, told, "everyone is idle. Unfinished: " + (", ".join(unfinished[:20]) or "nothing") +
                   ". If nothing more is worth doing, finish; the run then ends", None)
        return True

    # ---------- a step ----------
    def spent(self, name=None):
        q, args = "SELECT coalesce(sum(charged),0) FROM calls WHERE arm=?", [self.key]
        if name:
            q, args = q + " AND agent=?", [*args, self.cfg.names().index(name)]
        return self.ledger.execute(q, args).fetchone()[0]

    def start(self, name):
        cfg, db = self.cfg, self.db
        if self.spent(name) >= cfg.share * cfg.budget:
            with transaction(db):
                db.execute("UPDATE agents SET status='capped' WHERE name=?", (name,))
                append(db, self.clock(), "share_used", name, dict(tokens=self.spent(name)))
            return "capped"
        external = 0
        if self.admit is not None:
            external = self.admit(self.note)
            if type(external) is not int or external < 0:
                raise ValueError("the admission check returned no usage reading")
        now = self.clock()
        text, carried, full = prompts.build(db, cfg, name, now, max(0, 1 - self.spent() / cfg.budget))
        request = dict(system=prompts.system(cfg, name), user=text, max_output_tokens=cfg.output_tokens)
        amount = len(request["system"].encode()) + len(text.encode()) + 512 + cfg.output_tokens
        index = cfg.names().index(name)
        room = getattr(self.admit, "room", lambda: None)()      # what the model group's own daily limit still allows
        if room is not None and amount > room:
            return "daily"
        call = ledger_store.reserve(self.ledger, self.key, index, amount, cfg.daily_cap, external, [], 0, self.clock())
        if isinstance(call, str):
            return call
        with transaction(db):
            a = db.execute("SELECT * FROM agents WHERE name=?", (name,)).fetchone()
            step = a["steps"] + 1
            if a["in_session"] == 0:
                append(db, now, "session_started", name, dict(session=a["session"] + 1))
                db.execute("UPDATE agents SET session=session+1,fresh=0 WHERE name=?", (name,))
            db.execute("UPDATE agents SET status='running',steps=?,in_session=in_session+1,served=? WHERE name=?", (step, now, name))
            db.execute("UPDATE tasks SET lease=? WHERE owner=? AND status='claimed'", (now + cfg.lease_minutes * 60, name))
            append(db, now, "step_started", name, dict(session=a["session"] + (a["in_session"] == 0), user=text, inbox=carried,
                                                       full=full, reserved=amount), f"{name}.{step}", dict(call=call, external=external))
        self.calls[name] = (step, call, (carried, full), self.pool.submit(self.send, index, step, request))
        return "started"

    def send(self, agent, step, request):
        if self.halt.is_set():
            raise NotSent("the run halted before this call was sent")
        try:
            return self.backend.reply(agent, step, request)
        except Skipped:
            raise
        except BaseException as exc:
            with self.guard:
                if self.first is None and not isinstance(exc, NotSent):
                    self.first = exc
            self.halt.set()
            raise

    def note(self, status, attempt, cause, **seconds):
        with transaction(self.db):
            append(self.db, self.clock(), "monitoring", None, dict(status=status, attempt=attempt, cause=cause, **seconds))

    def receive(self, kind, name, step, call, reply):
        """Log the raw reply before judging it, then charge exactly what the provider counted."""
        with transaction(self.db):
            append(self.db, self.clock(), kind, name, dict(reply), f"{name}.{step}")
        total = reply["usage"]["total_tokens"]
        if type(total) is not int or total < 1:
            raise ValueError("reply without a valid token count")
        charge(self.ledger, call, total)

    def finish(self, name):
        step, call, (carried, full), future = self.calls[name]
        exc = future.exception()
        if isinstance(exc, Skipped):
            del self.calls[name]
            return self.lose(name, step, call, exc)
        if exc is not None:
            with transaction(self.db):
                append(self.db, self.clock(), "response_unavailable", name, dict(error=type(exc).__name__, skipped=False), f"{name}.{step}")
            del self.calls[name]
            raise exc
        del self.calls[name]
        reply = future.result()
        self.receive("response", name, step, call, reply)
        now, db = self.clock(), self.db
        with transaction(db):
            db.executemany("UPDATE inbox SET seen=1 WHERE n=?", [(n,) for n in carried])
            learned = 0
            for o in full:
                learned += not store.knows(db, name, o)
                store.learn(db, name, o, True)
            news = [f"{r['reason']}{' ' + r['object'] if r['object'] else ''}" for r in
                    db.execute(f"SELECT * FROM inbox WHERE n IN ({','.join('?' * len(carried))}) ORDER BY n", carried)]
            intent, calls, results, made, ended = self.act(now, name, step, reply)
            body = dict(step=step, news=news, intent=intent, calls=calls, results=results, full=self.tools.full)
            self.close(now, name, step, body, fresh=learned + made, ended=ended)

    def act(self, now, name, step, reply):
        """Carry out a reply's requests in order. Each one stands or falls alone."""
        self.tools.begin()
        try:
            if reply.get("raw") is None:
                raise ValueError(f"no usable reply (finish reason: {reply.get('finish')}); keep replies shorter")
            data = json.loads(reply["raw"])
            canonical(data).encode()            # NaN, infinities and broken characters could not be stored
            if not isinstance(data, dict) or not isinstance(data.get("calls"), list) or not data["calls"]:
                raise ValueError('reply with {"intent":"...","calls":[{"tool":"...","args":{...}}]}')
        except (ValueError, RecursionError) as exc:
            append(self.db, now, "reply_rejected", name, dict(reason=clip(str(exc), 200)), f"{name}.{step}")
            return "", [], [f"error: {clip(str(exc), 200)}"], 0, None
        intent = clip(data["intent"], 600) if isinstance(data.get("intent"), str) else ""
        asked = [(c.get("tool"), c.get("args", {})) if isinstance(c, dict) else (None, None) for c in data["calls"][:20]]
        calls = [dict(tool=str(tool)[:40], args=clip(args, 1500) if len(canonical(args).encode()) > 1500 else args) for tool, args in asked]
        append(self.db, now, "step_intent", name, dict(intent=intent, calls=calls), f"{name}.{step}")
        results, made, ended = [], 0, None
        for i, (tool, args) in enumerate(asked):
            self.db.execute("SAVEPOINT request")
            kept = len(self.tools.full)
            try:
                if ended:
                    raise ValueError(f"not carried out: {ended} was the last call")
                if i >= self.cfg.calls:
                    raise ValueError(f"not carried out: at most {self.cfg.calls} calls per step")
                out = self.tools.apply(now, name, tool, args)
                self.db.execute("RELEASE request")
            except (ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError) as exc:
                self.db.execute("ROLLBACK TO request")
                self.db.execute("RELEASE request")
                del self.tools.full[kept:]
                out = dict(error=clip(str(exc), 300))
                append(self.db, now, "request_refused", name, dict(tool=str(tool)[:40], reason=out["error"]), f"{name}.{step}")
            else:
                made += tool in PRODUCTIVE and not str(out.get("note", "")).startswith("this exact")
                if tool in ENDS and "already_settled" not in out:
                    ended = tool
            results.append(out)
        used = 0
        for i, out in enumerate(results):       # reads are already bounded; this bounds everything else
            size = len(canonical(out).encode())
            if used + size > RESULT_BYTES + 1500:
                results[i] = clip(out, 200)
                shown = {o for o in self.tools.full if o in canonical(out)}
                self.tools.full = [o for o in self.tools.full if o not in shown]
                size = 200
            used += size
        return intent, calls, results, made, ended

    def close(self, now, name, step, body, fresh, ended=None, lost=False):
        """Save the step, then decide what the agent does next."""
        db = self.db
        a = db.execute("SELECT * FROM agents WHERE name=?", (name,)).fetchone()
        db.execute("INSERT INTO transcript VALUES(?,?,?,?)", (name, step, a["session"], canonical(body)))
        db.execute("UPDATE agents SET seen_at=?,fresh=fresh+? WHERE name=?", (now, fresh, name))
        if not (ended or lost or a["in_session"] >= self.cfg.steps):
            db.execute("UPDATE agents SET status='ready' WHERE name=?", (name,))
            return
        barren = 0 if a["fresh"] + fresh else a["barren"] + 1
        status, why = dict(wait_for=("parked", "waiting"), finish=("asleep", "finished")).get(ended, ("ready", "checkpoint"))
        if status == "ready" and barren >= self.cfg.stall:
            status, why = "asleep", "stalled"
        db.execute("UPDATE agents SET status=?,in_session=0,barren=?,served=? WHERE name=?", (status, barren, now, name))
        append(db, now, "session_ended", name, dict(session=a["session"], steps=a["in_session"], why="lost call" if lost else why,
                                                    new_things=a["fresh"] + fresh))

    def lose(self, name, step, call, exc):
        """A transient failure costs this step. Its reservation stays held, and the agent goes to the back of the queue."""
        with ledger_store.transaction(self.ledger):
            row = self.ledger.execute("SELECT * FROM calls WHERE id=? AND status='pending'", (call,)).fetchone()
            if row is None or row["charged"] != row["reserved"]:
                raise RuntimeError("a failed call must still hold its full reservation")
            self.uncertain(row)
        with transaction(self.db):
            now = self.clock()
            append(self.db, now, "response_unavailable", name, dict(error="Skipped", skipped=True, **exc.record), f"{name}.{step}")
            # The last step's results were shown in a prompt nobody answered: keep them for the next one.
            last = self.db.execute("SELECT body FROM transcript WHERE agent=? ORDER BY step DESC LIMIT 1", (name,)).fetchone()
            prior = json.loads(last[0]) if last else dict(results=[], full=[])
            self.close(now, name, step, dict(step=step, news=[], intent="(this step was lost: no reply arrived)", calls=[],
                                             results=prior["results"], full=prior["full"]), fresh=1, lost=True)

    # ---------- experiments ----------
    def job_done(self, oid, future):
        try:
            result, error = future.result(), None
        except Exception as exc:                # a failed experiment is an outcome, not a crash
            result, error = None, type(exc).__name__ if not isinstance(exc, RuntimeError) else str(exc)[:120]
        with transaction(self.db):
            self.tools.finish_experiment(self.clock(), oid, result, error)
