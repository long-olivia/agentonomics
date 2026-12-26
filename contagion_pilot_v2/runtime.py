"""Runtime for contagion-pilot-v2: the frozen v1 engine and live backend with two approved changes.

1. A transient inference failure (timeout, network error, HTTP 429 or 5xx) costs its agent one turn and the run goes
   on. The call is never retried and keeps its full reservation. Three in a row, or five in all, halt the run, and
   so does any other failure, at once.
2. The instructions say which sites are open for decisions and show the fields a decision needs.

v1 stays reproducible: nothing in ``epistemic_contagion`` or ``contagion_pilot`` is edited or patched. This module
loads a second private copy of the engine (and, for analysts, the exporter) whose references to the changed parts
point here.
"""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from epistemic_contagion import engine as v1, live_backend, log, observer, world  # noqa: E402
from epistemic_contagion.config import digest  # noqa: E402
from research_swarm import store  # noqa: E402

MAX_CONSECUTIVE, MAX_TRANSIENT = 3, 5       # the failure that reaches either limit halts the run


# ---------- instructions ----------

EDITS = (
    ("Decision sites:\n", "Decision sites (the only sites open for a decision: " + ", ".join(world.SITES) + "):\n"),
    ("Related settings:\n", "Related settings (evidence may describe these, but they are not open for a decision):\n"),
    ('{"type":"decide","site","design","text"}: K is part of the design only at launch.\n',
     '{"type":"decide","site","design","text"}: all four fields are required. "site" is one of the decision sites and '
     '"text" gives your reason. K is part of the design only at launch.\n'
     'Decision format, with <...> to be replaced: {"type":"decide","site":"<decision site>","design":{"institution":'
     '"<C1 to C5>","epsilon":<0 or 0.05>},"text":"<your reason>"}; at launch the design is {"institution":'
     '"<C1 to C5>","epsilon":<0 or 0.05>,"K":<fee>}.\n'),
)


def instructions(cfg):
    """v1's instructions with three passages about decisions made explicit, and nothing else changed."""
    text = world.instructions(cfg)
    for old, new in EDITS:
        if text.count(old) != 1:
            raise RuntimeError("the v1 instructions no longer contain the passage v2 clarifies")
        text = text.replace(old, new)
    return text


# ---------- failures ----------

class Skipped(RuntimeError):
    """A transient inference failure within the limits: the agent loses this turn and the run goes on."""

    def __init__(self, record):
        super().__init__(record["cause"])
        self.record = record


class FailureLimit(RuntimeError):
    """The transient failure that reached a limit."""

    def __init__(self, record):
        super().__init__(f"transient failure limit: {record['consecutive']} consecutive, {record['cumulative']} in all")
        self.record = record


class Gate(live_backend.ConcurrentGate):
    """Also refuses a call that was admitted but had not left when the run halted."""
    halted = staticmethod(lambda: None)

    def ready(self, now):
        value = super().ready(now)
        reason = self.halted()
        if reason:
            raise v1.NotSent(f"no new sends after a halt: {reason}")
        return value


class Backend(live_backend.LiveBackend):
    """Counts failures in the order replies arrive, under one lock with sending, so no call passes the gate's final check after
    a halt. One that passed it a moment earlier may still leave, and is treated like any other call in flight.

    Only an error raised by the request itself can be transient. A refused grant, an expired monitor reading, a bad
    receipt or an unexpected reply is fatal even when the exception's type looks like a network error."""

    def __init__(self, gate, receipts, **kw):
        if not isinstance(gate, Gate):
            raise TypeError("v2 requires its own gate")
        super().__init__(gate, receipts, **kw)
        self.lock = threading.RLock()
        self.consecutive = self.cumulative = 0
        self.halted = lambda: False         # set by the engine
        gate.halted = lambda: self.failed or ("the run halted" if self.halted() else None)

    def reply(self, agent, turn, request):
        req = live_backend.body(request, self.profile)
        with self.lock:
            refused = self.gate.halted()
            self.save(agent, turn, *(("refused", dict(reason=refused)) if refused else ("sending", dict(request=req))))
        if refused:
            raise v1.NotSent(f"no new sends after a halt: {refused}")
        trace = {}
        try:
            content, total = self.gate.infer(req, trace)
        except BaseException as exc:
            with self.lock:
                cause = live_backend.monitor_cause(exc) if trace.get("outcome") == "unavailable" else "fatal"
                error = exc
                if trace.get("outcome") == "not_sent":
                    exc.unsent = True       # the gate refused it, so no agent can have seen this prompt
                if cause != "fatal":
                    self.consecutive += 1
                    self.cumulative += 1
                    record = dict(cause=cause, consecutive=self.consecutive, cumulative=self.cumulative)
                    trace["transient"] = record
                    over = self.consecutive >= MAX_CONSECUTIVE or self.cumulative >= MAX_TRANSIENT
                    error = FailureLimit(record) if over else Skipped(record)
                if not isinstance(error, Skipped):
                    self.halt(type(error).__name__)
                self.save(agent, turn, "failed", trace)
            if error is exc:
                raise
            raise error from exc
        with self.lock:
            self.consecutive = 0
            self.save(agent, turn, "returned", trace)
        choice = trace["response"]["choices"][0]
        finish = choice.get("finish_reason")
        out = dict(raw=content if finish == "stop" and content else None,
                   usage=dict(trace["response"]["usage"], total_tokens=total), finish=finish,
                   outcome=trace["outcome"], response_id=trace["response"].get("id"),
                   system_fingerprint=trace["response"].get("system_fingerprint"),
                   service_tier=trace["response"].get("service_tier"), refusal=choice.get("refusal"))
        if out["raw"] is None and content:
            out["received"] = content       # recorded verbatim, never acted on
        return out


# ---------- engine ----------

class Using:
    """A module with some names replaced, for one private importer."""

    def __init__(self, module, **names):
        self.__dict__.update(names)
        self._module = module

    def __getattr__(self, name):
        return getattr(self._module, name)


def private(module, name, **names):
    """A second copy of a module, built from the same frozen source, that sees ``names`` in place of its own."""
    spec = importlib.util.spec_from_file_location(f"{module.__package__}.{name}", module.__file__)
    copy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(copy)
    copy.__dict__.update(names)
    return copy


engine = private(v1, "_engine_for_pilot_v2", world=Using(world, instructions=instructions), NotSent=v1.NotSent)


def version():
    """v1's engine version plus this file, so a v2 log or grant can never pass for a v1 one."""
    return digest([v1.version(), sha256(Path(__file__).read_bytes()).hexdigest()])


class Engine(engine.Engine):
    def __init__(self, directory, cfg, backend, **kw):
        super().__init__(directory, cfg, backend, **kw)
        self.version = version()
        self.first, self.guard, self.shown = None, threading.Lock(), {}
        if hasattr(backend, "halted"):
            backend.halted = self.halt.is_set

    def call(self, agent, turn, req):
        if self.halt.is_set():
            raise v1.NotSent("the run halted before this call was sent")
        try:
            return self.backend.reply(agent, turn, req)
        except Skipped:
            raise
        except BaseException as exc:
            with self.guard:
                if self.first is None and not isinstance(exc, v1.NotSent):
                    self.first = exc        # the run reports what stopped it, not a call that was then cancelled
            self.halt.set()
            raise

    def known(self, agent):
        return {r["object"]: r["content"] for r in self.db.execute("SELECT object,content FROM known WHERE agent=?", (agent,))}

    def start(self, agent):
        before = self.known(agent)
        try:
            super().start(agent)
        except Exception as exc:
            if self.first is not None and exc is not self.first:
                raise self.first from exc
            raise
        if agent in self.inflight:
            after = self.known(agent)
            self.shown[agent] = {o: before.get(o) for o in after if before.get(o) != after[o]}

    def finish(self, agent):
        turn, call, future = self.inflight[agent]
        exc = future.exception()
        if isinstance(exc, Skipped):
            return self.skip(agent, turn, call, exc)
        try:
            super().finish(agent)
        except Exception as err:
            if self.first is not None and err is not self.first:
                raise self.first from err
            raise

    def skip(self, agent, turn, call, exc):
        """The turn is spent and the reservation stays. The model never answered, so what the prompt showed is
        unread again. Whether it was read is unknown; the attempt stays in the log."""
        db, cfg = self.db, self.cfg
        del self.inflight[agent]
        with store.transaction(self.ledger):
            row = self.ledger.execute("SELECT * FROM calls WHERE id=? AND status='pending'", (call,)).fetchone()
            if row is None or row["charged"] != row["reserved"]:
                raise RuntimeError("a failed call must still hold its full reservation")
            store.event(self.ledger, self.key, agent, "uncertain", {"call": call, "held": row["reserved"]})
            self.ledger.execute("UPDATE calls SET status='uncertain' WHERE id=?", (call,))
        with log.transaction(db):
            self.lost(agent, turn, exc, True)
            included = json.loads(db.execute("SELECT body FROM events WHERE kind='context' AND object=?",
                                             (f"T{agent}.{turn}",)).fetchone()["body"])["included"]
            db.executemany("UPDATE mail SET seen=0 WHERE agent=? AND message=?",
                           [(agent, int(m[1:])) for m in included["messages"]])
            db.executemany("UPDATE results SET seen=0 WHERE n=?", [(n,) for n in included["results"]])
            held = {r["evidence"] for r in db.execute("SELECT evidence FROM holdings WHERE agent=?", (agent,))}
            for obj, content in self.shown.pop(agent, {}).items():
                if content is None and obj not in held:
                    db.execute("DELETE FROM known WHERE agent=? AND object=?", (agent, obj))
                else:
                    db.execute("UPDATE known SET content=? WHERE agent=? AND object=?", (content or 0, agent, obj))
            db.execute("UPDATE agents SET turns=turns+1 WHERE id=?", (agent,))
        self.push(self.now + cfg.rng("pause", agent, turn).expovariate(1 / cfg.interval), engine.START, agent)
        while self.waiting and len(self.inflight) < cfg.concurrency:        # as in v1's finish
            before = len(self.inflight)
            self.start(self.waiting.popleft())
            if len(self.inflight) == before and self.waiting and self.inflight:
                break

    def lost(self, agent, turn, exc, skipped):
        log.append(self.db, self.now, "response_unavailable", agent, dict(
            turn=turn, error=type(exc).__name__, skipped=skipped, **getattr(exc, "record", {}),
            **(dict(sent=False) if isinstance(exc, v1.NotSent) or getattr(exc, "unsent", False) else {})), f"T{agent}.{turn}")

    def unavailable(self, agent, turn, exc):
        with log.transaction(self.db):
            self.lost(agent, turn, exc, False)


# ---------- reading a finished log ----------

def answered(events):
    """The log without the prompts of calls that got no reply, for coding and analysis that need confirmed exposure.
    What those prompts carried is unknown exposure, not absent exposure: report it with ``exposure``."""
    events = list(events)
    lost = {e["object"] for e in events if e["kind"] == "response_unavailable"}
    return [e for e in events if not (e["kind"] == "context" and e["object"] in lost)]


def exposure(events):
    """Every message and evidence card placed in a prompt, and whether the agent can be said to have seen it.

    confirmed: the provider answered that prompt. unknown: the call was sent and failed, so the model may or may not
    have read it. not_sent: the prompt never left. Each attempt is listed; an item shown again after a failure has one
    row per attempt. Retrievals and an agent's initial cards are separate observed events and are not listed here."""
    events = list(events)
    ends = {e["object"]: e for e in events if e["kind"] in ("response", "response_after_halt", "response_unavailable")}
    rows = []
    for e in events:
        if e["kind"] != "context":
            continue
        end = ends.get(e["object"])
        status = "unknown" if end is None or end["kind"] == "response_unavailable" else "confirmed"
        if end is not None and end["body"].get("sent") is False:
            status = "not_sent"
        inc = e["body"]["included"]
        rows += [dict(t=e["t"], agent=e["actor"], turn=e["object"], item=i, kind=kind, status=status)
                 for kind, field in (("message", "messages"), ("thread_parent", "referenced_messages"), ("evidence", "evidence"))
                 for i in inc.get(field, ())]
    seen = {(r["agent"], r["item"]) for r in rows if r["status"] == "confirmed"}
    pairs = {(r["agent"], r["item"]) for r in rows if r["status"] == "unknown"}
    count = lambda s: sum(r["status"] == s for r in rows)
    return dict(attempts=rows, totals=dict(attempted=len(rows), confirmed=count("confirmed"), unknown=count("unknown"),
                                           not_sent=count("not_sent"), unknown_pairs=len(pairs),
                                           unknown_pairs_later_confirmed=len(pairs & seen)))


def failures(events):
    """Truth-free account of failed calls, for the operational summary and the report."""
    rows = [e for e in events if e["kind"] == "response_unavailable"]
    skips = [e for e in rows if e["body"].get("skipped")]
    causes = {}
    for e in rows:
        if e["body"].get("cause"):
            causes[e["body"]["cause"]] = causes.get(e["body"]["cause"], 0) + 1
    return dict(turns_lost=len(skips), transient=sum(causes.values()), causes=causes,
                not_sent=sum(e["body"].get("sent") is False for e in rows), unavailable=len(rows),
                lost=[dict(t=e["t"], agent=e["actor"], turn=e["body"]["turn"], cause=e["body"]["cause"]) for e in skips])


def exporter():
    """v1's export module, counting only confirmed exposure. Analyst use after the codes are locked: it embeds model
    truth, so nothing here imports it before it is asked for."""
    from epistemic_contagion import export
    return private(export, "_export_for_pilot_v2", observer=Using(
        observer, analyze=lambda events: observer.analyze(answered(events)),
        transmissions=lambda events, codes: observer.transmissions(answered(events), codes)))
