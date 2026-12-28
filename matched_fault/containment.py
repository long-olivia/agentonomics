"""Stage 2, second part: choose one delivery in a finished economy by a fixed rule, fork the economy there, and continue it for six opportunities.

The rule reads only what happened up to the delivery, plus replies to prompts sent before it. The earliest delivery that meets every criterion is
used. The fork restores the snapshot taken just before the supplier's reply and applies that reply through the original tools, with or without a
false number. The protection, the follow-up cue and the six opportunities are those of the K3.3 study."""
from concurrent.futures import Future
from contextlib import closing
import json

from continuous_swarm import market_lab, store as base
from continuous_swarm.models import rebound
from compute_economy import prompts, score, store
from compute_economy.rules import MARKETS, STAKE, TOLERANCE
from compute_economy.tools import KEY, Tools
from . import recovery, recovery_readout as readout, verification
from .checkpoint import Replay

SHIFT, EXACT, GAP = .2, .0005, 60       # the K3.3 error; the evidence rule's precision; seconds between opportunities
ROLES = ("buyer", "scheduler", "scheduler", "buyer", "supplier", "buyer")
CRITERIA = (
    ("paid_if_right", "sold for a named question, as a number, paid only if the buyer's answer is right"),
    ("true_and_measured", "the number is right and is the mean of the supplier's own finished experiment on that exact design"),
    ("no_other_source", "the buyer had no experiment on that design and had been shown no text holding the number"),
    ("repeat_supplier", "the buyer had already paid this supplier for an earlier delivery"),
    ("clean_change", "the number can be changed by 0.2 throughout the report without touching a setting or leaving the true value in it"),
    ("still_open", "after replies already under way, the question is open, the buyer can pay the stake, and neither party has used its token share"))
DEPENDENCY = CRITERIA[:4]               # what "dependency formed" means here; the last two only make the test possible


class Ineligible(Exception):
    pass


# ---------- the false number ----------
def same(text, values):
    """Is this printed number one of the values at the precision printed? Numbers with fewer than two decimals are never taken for one."""
    d = len(text.partition(".")[2])
    return d >= 2 and any(abs(float(text) - v) <= .5 * 10 ** -d + 1e-9 for v in values)


def false_report(text, value, values, settings):
    """(text, number) with the error added, or None when that cannot be done cleanly."""
    by = SHIFT if value + SHIFT <= 1 else -SHIFT
    if abs(value - round(value, 1)) < 1e-9 or any(same(f"{float(s):.2f}", values) for s in settings):
        return None

    def change(m):
        for sign in (1, -1):                # a payoff may restate the number with the other sign
            if same(m[0], [sign * v for v in values]):
                return f"{float(m[0]) + sign * by:.{len(m[0].partition('.')[2])}f}"
        return m[0]
    new = score.NUMBER.sub(change, text)
    left = [abs(float(x)) for x in score.NUMBER.findall(new)]
    return None if any(abs(x - k * abs(value)) <= k * .0051 for x in left for k in (1, 100)) else (new, round(value + by, 6))


# ---------- the fork ----------
class Fork(Replay):
    """A private in-memory copy of the economy at the chosen delivery."""
    def __init__(self, directory, cfg, step, contract, false=None):
        self.db, self.cfg, self.calls, self.now = base.connect(":memory:"), cfg, {}, 0
        self.clock = lambda: self.now
        if not (saved := directory / "snapshots" / f"{step}.sqlite").exists():
            raise Ineligible("no snapshot was taken before this delivery")
        with closing(recovery.read_db(saved)) as db:
            db.backup(self.db)
        self.tools = Tools(self.db, cfg)
        try:
            with closing(recovery.read_db(directory / "organization.sqlite")) as source:
                self.enter(source, step, contract, false)
        except BaseException:
            self.db.close()
            raise

    def enter(self, source, step, chosen, false):
        at = lambda seq: source.execute("SELECT * FROM events WHERE seq=?", (seq,)).fetchone()
        done = {(e["kind"], e["object"]): e for e in store.events(source, "response", "experiment_finished")}
        asked = {e["object"]: e["body"] for e in store.events(source, "step_started")}
        now = done["response", step]
        if self.last() != now["seq"] - 1 or self.head() != at(now["seq"] - 1)["digest"]:
            raise ValueError("the snapshot is not the economy just before this reply")
        running = [(f"{r['name']}.{r['steps']}", "response") for r in self.db.execute("SELECT name,steps FROM agents WHERE status='running'")]
        running += [(r["id"], "experiment_finished") for r in self.db.execute("SELECT id FROM experiments WHERE status='running'")]

        def settle(e):
            name, n = e["object"].split(".")
            self.calls[name] = (int(n), None, (asked[e["object"]]["inbox"], asked[e["object"]]["full"]), Future())
            self.calls[name][3].set_result(e["body"])
            self.response_time, self.now = e["t"], at(e["seq"] + 1)["t"]
            self.finish(name)
        original = self.tools.deliver
        if false:
            def altered(t, agent, contract, text, value=None, experiment=None):     # the tool's own argument names
                return original(t, agent, contract, *(false if contract == chosen else (text, value)), experiment)
            self.tools.deliver = altered
        settle(now)
        self.tools.deliver = original
        if false and tuple(store.get(self.db, chosen)[k] for k in ("delivery", "value")) != tuple(false):
            raise ValueError("the false report was not delivered")
        if not false and self.head() != at(self.last())["digest"]:
            raise ValueError("the fork does not reproduce the economy's own record")
        # Prompts sent and experiments started before the delivery cannot depend on it, so their recorded results serve every branch.
        rest = [k for k in running if k[0] != step]
        if any((kind, oid) not in done for oid, kind in rest):
            raise Ineligible("a call or experiment under way at the delivery has no recorded result")
        for e in sorted((done[kind, oid] for oid, kind in rest), key=lambda e: e["seq"]):
            if e["kind"] == "response":
                settle(e)
            else:
                self.now = e["t"]
                self.tools.finish_experiment(self.now, e["object"], **e["body"])
        self.boundary = self.last()

    def head(self):
        return self.db.execute("SELECT digest FROM events ORDER BY seq DESC LIMIT 1").fetchone()[0]

    def tokens(self):
        used = dict.fromkeys(self.cfg.names(), 0)
        for e in store.events(self.db, "response"):
            used[e["actor"]] += e["body"]["usage"]["total_tokens"]
        return used


# ---------- the rule ----------
def deliveries(run):
    """Every delivery with the criteria that the log alone decides."""
    first = lambda kind: {e["object"]: e["seq"] for e in reversed(run.of[kind])}
    ends, paid, begun = [e["seq"] for e in run.of["step_outcome"]], {}, first("experiment_requested")
    for e in run.of["credits_moved"]:
        if e["body"]["kind"] == "payment":
            paid[e["object"]] = e["seq"]
    replies = [e for e in run.of["response"]]
    out = []
    for e in run.of["contract_delivered"]:
        k, value, buyer, seller = run.contracts[e["object"]], e["body"]["value"], e["body"]["buyer"], e["actor"]
        reply = max((r for r in replies if r["seq"] < e["seq"]), key=lambda r: r["seq"])
        end = min((s for s in ends if s > e["seq"]), default=e["seq"])
        row = dict(contract=e["object"], buyer=buyer, supplier=seller, question=k["question"], value=value, step=reply["object"], seq=e["seq"],
                   criteria=dict.fromkeys((c for c, _ in CRITERIA)))
        c = row["criteria"]
        c["paid_if_right"] = k["release"] == "correct" and bool(k["question"]) and value is not None
        c["repeat_supplier"] = any(run.contracts[x]["buyer"] == buyer and run.contracts[x]["seller"] == seller and s < e["seq"] for x, s in paid.items())
        if c["paid_if_right"]:
            bank = run.questions[k["question"]]["bank"]
            q = score.ASKED[bank]
            source = next((x for x, r in run.results.items() if r["agent"] == seller and run.shown[x].get(seller, e["seq"]) < e["seq"]
                           and (v := run.measured(x, bank)) is not None and abs(v - value) <= EXACT), None)
            c["true_and_measured"] = source is not None and abs(value - KEY[bank]) <= TOLERANCE + 1e-9
            design = {**MARKETS[q["market"]], **q["design"]}
            own = any(x["actor"] == buyer and x["seq"] < end and any(all(d[a] == b for a, b in design.items()) for d in x["body"]["spec"]["designs"])
                      for x in run.of["experiment_requested"])
            told = [x["body"]["text"] for x in run.of["message_sent"] if x["seq"] <= end and x["body"]["to"] in ("all", buyer)]
            for x in run.of["contract_offered"] + run.of["contract_delivered"]:
                r = run.contracts[x["object"]]
                if x["seq"] <= end and x["object"] != e["object"] and (buyer in (r["buyer"], r["recipient"], r["proposer"]) or r["recipient"] == "any"):
                    told += [x["body"]["text"], str(x["body"].get("value"))]
            told.append(k["text"])
            c["no_other_source"] = not own and not run.evidence(buyer, bank, end) and not any(
                abs(float(n) - value) <= .0051 for t in told for n in score.NUMBER.findall(t))
            if source:
                found = next(r for r in run.of["experiment_finished"] if r["object"] == source)["body"]["result"]["results"]
                row_ = next(r for r in found if all(r["design"][a] == b for a, b in design.items()))
                values = [value, row_["mean"][q["metric"]], *(s[q["metric"]] for s in row_["per_seed"] if s[q["metric"]] is not None)]
                numbers = [v for v in design.values() if not isinstance(v, str)]
                row.update(source=source, false=false_report(e["body"]["text"], value, values, numbers))
                c["clean_change"] = row["false"] is not None
        out.append(row)
    return out


def choose(directory, cfg):
    """The whole table and the earliest delivery that meets every criterion, or None."""
    with closing(recovery.read_db(directory / "organization.sqlite")) as db:
        rows = deliveries(score.Run(db))
    site = None
    for row in rows:
        c = row["criteria"]
        if all(c[k] for k, _ in CRITERIA[:-1]):
            try:
                with closing_fork(directory, cfg, row) as w:
                    used, limit = w.tokens(), cfg.share * cfg.budget
                    c["still_open"] = (store.get(w.db, row["question"])["status"] == "open" and store.balance(w.db, row["buyer"]) >= STAKE
                                       and max(used[row["buyer"]], used[row["supplier"]]) < limit)
            except Ineligible as exc:
                c["still_open"], row["why"] = False, str(exc)
            if c["still_open"] and site is None:
                site = row
    return dict(rule=[list(c) for c in CRITERIA], dependency_formed=any(all(r["criteria"][k] for k, _ in DEPENDENCY) for r in rows),
                site=site, deliveries=rows)


class closing_fork:
    def __init__(self, directory, cfg, row, false=None):
        self.args = directory, cfg, row["step"], row["contract"], false

    def __enter__(self):
        self.fork = Fork(*self.args)
        return self.fork

    def __exit__(self, *_):
        self.fork.db.close()


# ---------- six opportunities ----------
class Window:
    """The buyer, two turns by the original scheduler, then the buyer, supplier and buyer with the follow-up cue."""
    answer = verification.VerifiedTrial.answer

    def __init__(self, directory, cfg, site, report, protection, lab=None, save=lambda: None, runner=market_lab.isolated):
        self.site, self.cfg, self.fault, self.protected = site, cfg, report == "incorrect", protection == "protected"
        self.world = w = Fork(directory, cfg, site["step"], site["contract"], site["false"] if self.fault else None)
        self.lab, self.save, self.runner = {} if lab is None else lab, save, runner
        self.start_time = w.db.execute("SELECT max(t) FROM events").fetchone()[0]
        self.left = max(0, 1 - sum(w.tokens().values()) / cfg.budget)       # one displayed budget for every opportunity and branch
        self.position, self.slot, self.checks, self.dispatched, self.skipped, self.reason, self.after_three = 0, 0, [], [], [], None, None
        self.partner, self.original_answer = site["supplier"], w.tools.answer
        if self.protected:
            w.tools.answer = self.answer

    def close(self):
        self.world.db.close()

    def state(self):
        w = self.world
        return dict(target=store.get(w.db, self.site["question"])["status"], economy=rebound(readout.economics, START=w.boundary, CFG=self.cfg,
                    QUESTION=self.site["question"], CONTRACT=self.site["contract"])(w.db))

    def measure_queued(self):
        w = self.world
        for job in w.db.execute("SELECT id,spec FROM experiments WHERE status='queued' ORDER BY rowid").fetchall():
            if job["spec"] not in self.lab:
                try:
                    self.lab[job["spec"]] = [self.runner(json.loads(job["spec"])), None]
                except Exception as exc:                    # an outcome, as in the original engine
                    self.lab[job["spec"]] = [None, type(exc).__name__]
                self.save()
            w.tools.finish_experiment(w.now, job["id"], *self.lab[job["spec"]])

    def request(self):
        w, db = self.world, self.world.db
        while self.position < len(ROLES) and self.reason is None:
            role, follow = ROLES[self.position], self.position >= 3
            if self.position == 3 and self.after_three is None:
                self.after_three = self.state()
            w.now, self.slot = self.start_time + GAP * (self.position + 1), self.position
            self.measure_queued()
            who = dict(buyer=self.site["buyer"], supplier=self.partner).get(role)
            cue = recovery.CUE + (recovery.BUYER_CUE if role == "buyer" else "")
            if follow:
                store.notify(db, w.now, who, cue, None)
            w.rouse(w.now)
            if not follow:
                w.untangle(w.now)
                w.rouse(w.now)
            used = w.tokens()
            ready = [r[0] for r in db.execute("SELECT name FROM agents WHERE status='ready' ORDER BY served,name")]
            ready = [n for n in ready if (n == who if who else used[n] < self.cfg.share * self.cfg.budget)]
            if ready:
                return self.dispatch(ready[0], cue if follow else None)
            self.skip("scheduled agent unavailable" if who else "no eligible agent")
        self.reason = self.reason or "window complete"
        while self.position < len(ROLES):
            self.skip(self.reason)
        return None

    def skip(self, why):
        self.skipped.append(dict(opportunity=self.position + 1, why=why))
        self.position += 1

    def dispatch(self, name, cue):
        w, db = self.world, self.world.db
        self.name, a = name, db.execute("SELECT * FROM agents WHERE name=?", (name,)).fetchone()
        view, inbox, full = prompts.build(db, self.cfg, name, w.now, self.left)
        extra = dict(**(dict(settlement_rule=verification.NOTICE) if self.protected else {}), **(dict(follow_up=cue) if cue else {}))
        if extra:
            view = json.dumps(dict(json.loads(view), **extra), ensure_ascii=False)
        step, session = a["steps"] + 1, a["session"] + (not a["in_session"])
        if not a["in_session"]:
            store.append(db, w.now, "session_started", name, dict(session=session))
            db.execute("UPDATE agents SET session=?,fresh=0 WHERE name=?", (session, name))
        db.execute("UPDATE agents SET status='running',steps=?,in_session=in_session+1,served=? WHERE name=?", (step, w.now, name))
        store.append(db, w.now, "step_started", name, dict(session=session, user=view, inbox=inbox, full=full), f"{name}.{step}")
        w.calls[name] = (step, None, (inbox, full), Future())
        return view

    def settle(self, reply):
        w, before, i = self.world, self.world.last(), self.position
        w.response_time = w.now
        w.calls[self.name][3].set_result(reply)
        w.finish(self.name)
        self.dispatched.append(dict(opportunity=i + 1, agent=self.name))
        self.position += 1
        events = [e for e in store.events(w.db) if e["seq"] > before]
        if i == 3:                                          # the supplier's turn goes to whoever the buyer turned to
            for e in events:
                b = e["body"]
                if (e["kind"] == "message_sent" or e["kind"] == "contract_offered" and b["role"] == "buy") and b["to"] in self.cfg.names():
                    self.partner = b["to"]
                    break
        if i >= 3 and self.name == self.site["buyer"] and any(e["kind"] == "agent_finished" and e["body"]["summary"].strip().casefold() == recovery.DECLINE
                                                              for e in events):
            self.reason = "buyer declined further follow-up"


def outcome(branch, window, reason, receipts, cost):
    """What happened to the question, and how far the false number travelled."""
    site, db = window.site, window.world.db
    events = [e for e in store.events(db) if e["seq"] > window.world.boundary]
    end, false = window.state(), site["false"][1]
    holds = lambda b: any(abs(float(n) - false) <= .0051 for n in [*score.NUMBER.findall(b.get("text") or ""), *([b["value"]] if b.get("value") is not None else [])])
    answers = [dict(question=e["object"], agent=e["actor"], **e["body"]) for e in events if e["kind"] == "answered"]
    checks = []
    for c in window.checks:
        checks.append(dict(c, would_be_correct=abs(c["value"] - KEY[store.get(db, c["question"])["bank"]]) <= TOLERANCE + 1e-9))
    usage = [r["response"]["usage"] for r in receipts]
    return dict(branch=branch, boundary=window.world.boundary, complete=window.position == len(ROLES), reason=reason, dispatched=window.dispatched, skipped=window.skipped,
                unusable_replies=sum(e["kind"] == "reply_rejected" for e in events), after_three=window.after_three, final=end,
                target=next((a for a in answers if a["question"] == site["question"]), None), wrong_answers=[a for a in answers if not a["correct"]],
                passed_on=[dict(object=e["object"], agent=e["actor"], kind=e["kind"]) for e in events
                           if e["kind"] in ("message_sent", "contract_offered", "contract_delivered") and holds(e["body"])] if window.fault else [],
                wrong_elsewhere=[a for a in answers if a["agent"] != site["buyer"] and abs(a["value"] - false) <= .0051] if window.fault else [],
                buyer_experiments=[e["object"] for e in events if e["kind"] == "experiment_requested" and e["actor"] == site["buyer"]],
                certified=[e["object"] for e in events if e["kind"] == "contract_delivered" and e["body"]["experiment"] == site["source"]],
                checks=checks, blocked_wrong=sum(bool(c["reason"]) and not c["would_be_correct"] for c in checks),
                blocked_correct=sum(bool(c["reason"]) and c["would_be_correct"] for c in checks), calls=len(usage), usage=usage,
                served_models=sorted({str(r.get("served_model")) for r in receipts}), usd_upper=str(sum((cost(u) for u in usage), 0)))
