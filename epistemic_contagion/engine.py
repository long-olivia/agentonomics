"""Discrete-event scheduler.

Agents run on independent seeded clocks. A turn reads its context at its start and acts at its
finish, so overlapping turns act on stale information. Model calls and experiments run in a
thread pool, but their effects settle in logical order: the event log depends on the seed and
on the raw replies, not on thread timing. Replaying recorded replies rebuilds the same log.

Every model call takes one path, in ``start``: admission check, reservation, dispatch. A backend that is not
declared ``offline`` runs only with a shared ledger and an admission check supplied by its runner. After any
failure nothing new is sent; replies already on their way are logged and charged but never acted on.
"""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import heapq
from hashlib import sha256
import itertools
import json
import os
from pathlib import Path
import re
import threading
import time

from research_swarm import store as ledger_store
from research_swarm.investigator import diagnostic as lab, trace, work
from research_swarm.investigator.__main__ import charge, register
from research_swarm.store import ROOT
from . import actions, context, log, world
from .config import canonical, digest, following

START, FINISH, DELIVER, JOB = range(4)
# Experiments never share threads with model calls. The queue limit counts experiments whose results are still
# due in logical time, so a refusal depends on the seed and replies, not on how fast this machine is. Each worker
# is already limited by diagnostic.isolated: 30 s wall, 10 s CPU, no file output, empty environment.
EXPERIMENT_WORKERS, EXPERIMENT_QUEUE = 4, 64


# What an admission check may report about its billing monitor. Causes are categories, never exception text.
MONITORING = {"failed": set(), "retrying": {"backoff_seconds"}, "recovered": {"paused_seconds"}, "gave_up": {"paused_seconds"}}
CAUSE = re.compile("timeout|network|http_429|http_5[0-9][0-9]|fatal")


class NotSent(RuntimeError):
    """The run halted before this admitted call left the process."""


def version():
    """This package's source plus the investigator workflow it depends on."""
    files = sorted(p for p in Path(__file__).parent.glob("*.py") if not p.name.startswith("test_"))
    return digest([work.fingerprint(), *[(p.name, sha256(p.read_bytes()).hexdigest()) for p in files]])


def request(cfg, view):
    return dict(system=world.instructions(cfg), user=canonical(view), max_output_tokens=cfg.output_tokens)


class Engine:
    """One study in one fresh directory. ``backend.reply(agent, turn, request)`` returns a dict with
    raw (text or None), usage, and finish.

    ``ledger`` is an open shared ledger; its owner must hold the controller lock for the whole run and close it.
    ``admit(note)`` runs on the scheduler thread before every reservation. It returns the usage the provider reports
    for today as a nonnegative integer, or raises to stop the run. While it runs, nothing else is admitted and
    logical time stands still. It reports monitor failures, retries and recoveries as they happen through
    ``note(status, attempt, cause, **seconds)``. Pass both or neither."""

    def __init__(self, directory, cfg, backend, runner=lab.isolated, ledger=None, admit=None):
        directory = Path(directory)
        state = (ROOT / "research_swarm/state").resolve()
        if state in [directory.resolve(), *directory.resolve().parents]:
            raise ValueError("research_swarm/state is reserved for the existing studies")
        offline = getattr(backend, "offline", False) is True
        if (ledger is None) != (admit is None) or (ledger is None and not offline):
            raise ValueError("a backend that is not offline needs both a shared ledger and an admission check")
        self.key = f"contagion/{cfg.study}/swarm"
        if ledger is not None:
            path = ledger.execute("PRAGMA database_list").fetchone()[2]
            if offline and path and state in Path(path).resolve().parents:
                raise ValueError("an offline backend may not write to the live ledger")
            if ledger.execute("SELECT 1 FROM calls WHERE arm=? LIMIT 1", (self.key,)).fetchone():
                raise ValueError("the shared ledger already holds calls for this study; runs are never resumed")
        directory.mkdir(parents=True, exist_ok=True)
        if (directory / "events.sqlite").exists():
            raise ValueError("this directory already holds a study; runs are never resumed or overwritten")
        self.cfg, self.backend, self.runner = cfg, backend, runner
        self.db = log.connect(directory / "events.sqlite")
        self.owned = ledger is None
        self.ledger = ledger_store.connect(directory / "ledger.sqlite") if self.owned else ledger
        self.admit = admit
        self.halt = threading.Event()       # set by the first failure, on whichever thread sees it
        self.heap, self.order = [], itertools.count()
        self.inflight, self.waiting, self.asleep = {}, deque(), set()
        self.jobs, self.due, self.stopped, self.now = {}, set(), None, 0.0
        self.version = version()
        self.follows = following(cfg)
        self.followers = {a: [] for a in range(cfg.agents)}
        for reader, authors in self.follows.items():
            for a in authors:
                self.followers[a].append(reader)

    def push(self, t, what, data):
        heapq.heappush(self.heap, (round(t, 6), next(self.order), what, data))

    def setup(self):
        cfg, db = self.cfg, self.db
        cards, hashes = world.catalog()
        register(self.ledger, self.key, dict(agents=cfg.agents, budget=cfg.budget, version=self.version, arm="swarm"))
        with log.transaction(db):
            log.append(db, 0, "run_started", None, dict(
                config=cfg.public(), version=self.version, evidence_sources=hashes, backend=self.backend.name,
                fixture=getattr(self.backend, "fixture", None),
                instructions=world.instructions(cfg), follows={str(k): v for k, v in self.follows.items()}))
            for c in cards.values():
                db.execute("INSERT INTO evidence VALUES(?,?,?,?)",
                           (c["id"], c["title"], canonical(c), canonical([f"cell:{digest(c['source'])}"])))
                log.append(db, 0, "evidence_registered", None, dict(card=c), c["id"])
            for agent, ids in world.allocate(cfg).items():
                db.execute("INSERT INTO agents(id) VALUES(?)", (agent,))
                for eid in ids:
                    actions.hold(db, agent, eid)
                log.append(db, 0, "evidence_assigned", agent, dict(evidence=ids))
        for agent in range(cfg.agents):
            self.push(cfg.rng("start", agent).uniform(0, cfg.interval), START, agent)

    def run(self):
        # At most ``concurrency`` calls are ever open, so an admitted call always finds a free thread.
        self.pool = ThreadPoolExecutor(max_workers=self.cfg.concurrency)
        self.lab = ThreadPoolExecutor(max_workers=EXPERIMENT_WORKERS)
        try:
            self.setup()
            end = dict(reason="halted")
            try:
                while self.heap:
                    self.now, _, what, data = heapq.heappop(self.heap)
                    (self.start, self.finish, self.deliver, self.job)[what](data)
                end = dict(reason=self.stopped or "complete")
            except BaseException as exc:
                self.halt.set()
                end.update(trace.scrub(dict(error=trace.error(exc)), self.secrets()))
                problems = self.drain()
                if problems:
                    end["settlement_errors"] = problems
                raise
            finally:
                with log.transaction(self.db):
                    log.append(self.db, self.now, "run_finished", None, end)
            return dict(reason=end["reason"], digest=log.verify(self.db))
        finally:
            self.halt.set()
            self.lab.shutdown(cancel_futures=True)
            self.pool.shutdown()
            self.hold()
            self.db.close()
            if self.owned:
                self.ledger.close()

    @staticmethod
    def secrets():
        return [os.environ.get(k) for k in trace.SECRETS]

    def hold(self):
        """Calls without a receipt keep their full reservation. Like store.recover, for this study's calls only."""
        with ledger_store.transaction(self.ledger):
            for r in self.ledger.execute("SELECT * FROM calls WHERE status='pending' AND arm=?", (self.key,)).fetchall():
                ledger_store.event(self.ledger, self.key, r["agent"], "uncertain", {"call": r["id"], "held": r["reserved"]})
            self.ledger.execute("UPDATE calls SET status='uncertain' WHERE status='pending' AND arm=?", (self.key,))

    def call(self, agent, turn, req):
        """Runs on a worker thread. The first failure stops every call that has not left yet."""
        if self.halt.is_set():
            raise NotSent("the run halted before this call was sent")
        try:
            return self.backend.reply(agent, turn, req)
        except BaseException:
            self.halt.set()
            raise

    def usage(self):
        """Usage reported from outside this ledger. Anything but a nonnegative integer refuses admission."""
        if self.admit is None:
            return 0
        value = self.admit(self.note)
        if type(value) is not int or value < 0:
            raise ValueError("the admission check returned no usage reading")
        return value

    def note(self, status, attempt, cause, **seconds):
        """Record a monitoring event at once, so a pause is in the log even if the process dies during it."""
        if status not in MONITORING or set(seconds) != MONITORING[status] or type(attempt) is not int or not 1 <= attempt <= 3 \
                or not isinstance(cause, str) or not CAUSE.fullmatch(cause) \
                or any(type(v) not in (int, float) or not 0 <= v < 86400 for v in seconds.values()):
            raise ValueError("invalid monitoring record")
        with log.transaction(self.db):
            log.append(self.db, self.now, "monitoring", None, dict(
                status=status, attempt=attempt, cause=cause, open_calls=len(self.inflight),
                **{k: round(v, 3) for k, v in seconds.items()}))

    def unavailable(self, agent, turn, exc):
        # The call may have been billed: its reservation stays held.
        with log.transaction(self.db):
            log.append(self.db, self.now, "response_unavailable", agent, dict(
                turn=turn, error=type(exc).__name__, **(dict(sent=False) if isinstance(exc, NotSent) else {})), f"T{agent}.{turn}")

    def receive(self, kind, agent, turn, call, reply):
        """Raw output first, before any validation; then settle it against its own reservation."""
        with log.transaction(self.db):
            log.append(self.db, self.now, kind, agent, dict(turn=turn, **reply), f"T{agent}.{turn}")
        self.settle_call(call, reply)

    def settle_call(self, call, reply):
        total = reply["usage"]["total_tokens"]
        if type(total) is not int or total < 1:
            raise ValueError("reply without a valid token count")
        charge(self.ledger, call, total)

    def drain(self):
        """After a halt: wait for calls already sent, log and charge them, and act on none of them."""
        due = [data for _, _, what, data in sorted(self.heap, key=lambda x: x[:2]) if what == FINISH]
        problems = []
        for agent in [*due, *(a for a in list(self.inflight) if a not in due)]:
            if agent not in self.inflight:
                continue
            turn, call, future = self.inflight.pop(agent)
            try:
                reply = future.result()
            except Exception as exc:
                attempt, args = self.unavailable, (agent, turn, exc)
            else:
                attempt, args = self.receive, ("response_after_halt", agent, turn, call, reply)
            try:
                attempt(*args)
            except Exception as exc:        # one bad receipt must not cost the others theirs
                problems.append(trace.scrub(dict(call=f"T{agent}.{turn}", error=trace.error(exc)), self.secrets()))
        return problems

    def turns(self, agent):
        return self.db.execute("SELECT turns FROM agents WHERE id=?", (agent,)).fetchone()[0]

    def start(self, agent):
        cfg = self.cfg
        if self.stopped or self.halt.is_set() or self.turns(agent) >= cfg.turns:
            return      # after a failure, the failed call's own finish event ends the run
        if len(self.inflight) >= cfg.concurrency:
            self.waiting.append(agent)
            return
        view, included = context.build(self.db, cfg, agent)
        req = request(cfg, view)
        # Same conservative bound as the investigator: prompt bytes, overhead and the full output cap.
        amount = len(req["system"].encode()) + len(req["user"].encode()) + 512 + cfg.output_tokens
        try:
            external = self.usage()
        except Exception as exc:
            with log.transaction(self.db):
                log.append(self.db, self.now, "admission_denied", agent, dict(
                    limit="admission check", error=type(exc).__name__, reserved=amount))
            raise
        if self.halt.is_set():
            return
        # One transaction sums settled calls, open reservations and outside usage, then adds this reservation.
        call = ledger_store.reserve(self.ledger, self.key, agent, amount, cfg.daily_cap, external, [], 0, time.time())
        if isinstance(call, str):
            if self.inflight:           # a settling call may release part of its reservation
                self.waiting.append(agent)
                return
            self.stopped = f"{call} budget reached"
            with log.transaction(self.db):
                log.append(self.db, self.now, "admission_denied", agent, dict(limit=call, reserved=amount))
            return
        turn = view["turn"]
        with log.transaction(self.db):
            context.record(self.db, agent, view, included)
            log.append(self.db, self.now, "context", agent, dict(
                turn=turn, included=included, reserved=amount, user=req["user"]), f"T{agent}.{turn}",
                dict(call=call, external=external))     # ledger link; metadata, so not part of the digest
        future = self.pool.submit(self.call, agent, turn, req)
        self.inflight[agent] = (turn, call, future)
        self.push(self.now + cfg.rng("latency", agent, turn).expovariate(1 / cfg.latency), FINISH, agent)

    def finish(self, agent):
        cfg, db = self.cfg, self.db
        turn, call, future = self.inflight.pop(agent)
        tid = f"T{agent}.{turn}"
        try:
            reply = future.result()
        except Exception as exc:
            self.unavailable(agent, turn, exc)
            raise                       # never retried; run() stops here
        self.receive("response", agent, turn, call, reply)
        news = wait = False
        with log.transaction(db):
            db.execute("UPDATE agents SET turns=turns+1 WHERE id=?", (agent,))
            for effect in self.settle(agent, tid, reply["raw"]):
                news |= effect.get("news", False)
                wait |= effect.get("wait", False)
                if "message" in effect:
                    self.send(agent, effect["message"])
                if "job" in effect:
                    self.submit(agent, effect["job"], effect["checking"])
        pending = news or db.execute("SELECT 1 FROM mail WHERE agent=? AND seen=0 LIMIT 1", (agent,)).fetchone() \
            or db.execute("SELECT 1 FROM results WHERE agent=? AND seen=0 LIMIT 1", (agent,)).fetchone()
        if wait and not pending:
            self.asleep.add(agent)
        else:
            self.push(self.now + cfg.rng("pause", agent, turn).expovariate(1 / cfg.interval), START, agent)
        while self.waiting and len(self.inflight) < cfg.concurrency:
            before = len(self.inflight)
            self.start(self.waiting.popleft())
            if len(self.inflight) == before and self.waiting and self.inflight:
                break                   # still no budget; wait for the next settlement

    def settle(self, agent, tid, raw):
        db, cfg = self.db, self.cfg
        def reject(index, action, exc):
            log.append(db, self.now, "action_rejected", agent, dict(
                turn=tid, index=index, action=action, reason=f"{type(exc).__name__}: {exc}"[:200]), tid)
        try:
            state, todo = actions.parse(raw, cfg)
        except (TypeError, ValueError, RecursionError) as exc:
            reject(None, None, exc)
            return
        if state is not None:
            db.execute("UPDATE agents SET state=? WHERE id=?", (state, agent))
            log.append(db, self.now, "state_updated", agent, dict(state=state), tid)
        for i, action in enumerate(todo):
            db.execute("SAVEPOINT action")
            try:
                if i >= cfg.actions_per_turn:
                    raise ValueError("too many actions in one turn")
                effect = actions.apply(db, cfg, self.now, agent, action)
            except (TypeError, ValueError, KeyError, AttributeError, OverflowError) as exc:
                db.execute("ROLLBACK TO action")
                db.execute("RELEASE action")
                reject(i, str(action)[:1200], exc)
                continue
            db.execute("RELEASE action")
            if effect:
                yield effect

    def send(self, author, n):
        """Schedule delivery to followers and, if enabled, to the author being addressed."""
        m = self.db.execute("SELECT * FROM messages WHERE n=?", (n,)).fetchone()
        direct = set()
        if m["parent"] and self.cfg.notify_parent:
            direct.add(self.db.execute("SELECT author FROM messages WHERE n=?", (m["parent"],)).fetchone()[0])
        direct.discard(author)
        by_delay = {}
        for reader in sorted(set(self.followers[author]) | direct):
            delay = self.cfg.rng("delay", n, reader).randint(1, self.cfg.delay_max)
            by_delay.setdefault(delay, []).append(reader)
        for delay, readers in sorted(by_delay.items()):
            self.push(self.now + delay, DELIVER, (n, readers, sorted(direct & set(readers))))

    def wake(self, agent):
        if agent in self.asleep:
            self.asleep.remove(agent)
            self.push(self.now + self.cfg.rng("wake", agent, self.turns(agent)).uniform(0, self.cfg.interval), START, agent)

    def deliver(self, data):
        n, readers, direct = data
        with log.transaction(self.db):
            self.db.executemany("INSERT OR IGNORE INTO mail(agent,message,direct) VALUES(?,?,?)",
                                [(r, n, int(r in direct)) for r in readers])
            log.append(self.db, self.now, "delivered", None, dict(recipients=readers), f"M{n}")
        for r in readers:
            self.wake(r)

    def submit(self, agent, spec, checking):
        """Identical specifications share one computation and one receipt."""
        key = canonical(spec)
        full = key not in self.jobs and len(self.due) >= EXPERIMENT_QUEUE
        if key not in self.jobs and not full:
            self.jobs[key] = self.lab.submit(self.runner, spec)
            self.due.add(key)
        self.push(self.now + self.cfg.job_delay, JOB, (agent, key, checking, full))

    def job(self, data):
        agent, key, checking, full = data
        db = self.db
        if full:
            result, error = None, "ExperimentQueueFull"
        else:
            self.due.discard(key)
            try:
                result, error = self.jobs[key].result(), None
            except Exception as exc:    # a failed measurement is an outcome, not a reason to stop
                result, error = None, type(exc).__name__
        with log.transaction(db):
            row = db.execute("SELECT evidence FROM jobs WHERE spec=?", (key,)).fetchone()
            if error:
                log.append(db, self.now, "experiment_failed", agent, dict(spec=json.loads(key), error=error))
                actions.result(db, agent, dict(kind="experiment_failed", error=error))
            else:
                eid = row[0] if row else f"X{db.execute('SELECT count(*)+1 FROM jobs').fetchone()[0]}"
                if not row:
                    card, roots, compute = world.receipt_card(eid, result, work.fingerprint())
                    db.execute("INSERT INTO evidence VALUES(?,?,?,?)", (eid, card["title"], canonical(card), canonical(roots)))
                    db.execute("INSERT INTO jobs VALUES(?,?)", (key, eid))
                    log.append(db, self.now, "evidence_registered", None, dict(card=card, roots=roots), eid, dict(compute=compute))
                actions.hold(db, agent, eid)
                log.append(db, self.now, "experiment_result", agent, dict(evidence=eid, reused=bool(row), checking=checking), eid)
                actions.result(db, agent, dict(kind="experiment", evidence=eid, checking=checking))
        self.wake(agent)
