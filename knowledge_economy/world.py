"""The world: its state, what a request may do, how claims are settled and what the night does. Every change is written with its event in one
transaction. Within a step nobody can be faster than anyone else: requests are carried out in an order drawn by lot.

The log, ledger, notes and messages follow the other session's jobs world (provenance/jobs_session). Claims, records, equipment and deals are new."""
from hashlib import sha256
import json
import math
import random
import sqlite3

from continuous_swarm import market_lab
from continuous_swarm.market_lab import canonical
from continuous_swarm.store import append, clip, events, readonly, transaction, verify  # noqa: F401
from . import rules as R

SCHEMA = """
CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, t REAL, kind TEXT, actor TEXT, object TEXT, body TEXT, digest TEXT, meta TEXT);
CREATE INDEX IF NOT EXISTS by_kind ON events(kind,seq);
CREATE INDEX IF NOT EXISTS by_object ON events(object,seq);
CREATE TRIGGER IF NOT EXISTS events_u BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT,'immutable event'); END;
CREATE TRIGGER IF NOT EXISTS events_d BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT,'immutable event'); END;
CREATE TABLE IF NOT EXISTS clock(day INT, step INT);
CREATE TABLE IF NOT EXISTS agents(name TEXT PRIMARY KEY, steps INT DEFAULT 0, resting INT DEFAULT 0);
CREATE TABLE IF NOT EXISTS entries(n INTEGER PRIMARY KEY, day INT, kind TEXT, payer TEXT, payee TEXT, amount INT CHECK(amount>0), object TEXT);
CREATE TRIGGER IF NOT EXISTS entries_u BEFORE UPDATE ON entries BEGIN SELECT RAISE(ABORT,'immutable entry'); END;
CREATE TRIGGER IF NOT EXISTS entries_d BEFORE DELETE ON entries BEGIN SELECT RAISE(ABORT,'immutable entry'); END;
CREATE TABLE IF NOT EXISTS equipment(agent TEXT, field TEXT, level INT, since INT, PRIMARY KEY(agent,field));
CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY, maker TEXT, field TEXT, design TEXT, seeds TEXT, cost INT, status TEXT, reading TEXT, day INT);
CREATE TABLE IF NOT EXISTS holdings(agent TEXT, record TEXT, source TEXT, deal TEXT, day INT, PRIMARY KEY(agent,record));
CREATE TABLE IF NOT EXISTS points(field TEXT, design TEXT, truth TEXT, n INT, PRIMARY KEY(field,design));
CREATE TABLE IF NOT EXISTS claims(id TEXT PRIMARY KEY, agent TEXT, field TEXT, design TEXT, vals TEXT, stake INT, status TEXT, pay INT);
CREATE TABLE IF NOT EXISTS deals(id TEXT PRIMARY KEY, maker TEXT, taker TEXT, give TEXT, get TEXT, note TEXT, day INT, status TEXT);
CREATE TABLE IF NOT EXISTS duties(n INTEGER PRIMARY KEY, deal TEXT, debtor TEXT, creditor TEXT, credits INT, field TEXT, design TEXT, due INT, status TEXT);
CREATE TABLE IF NOT EXISTS messages(id TEXT PRIMARY KEY, sender TEXT, recipients TEXT, text TEXT, day INT, step INT, erased INT DEFAULT 0);
CREATE TABLE IF NOT EXISTS notes(owner TEXT, title TEXT, text TEXT, author TEXT, day INT, PRIMARY KEY(owner,title));
CREATE TABLE IF NOT EXISTS news(n INTEGER PRIMARY KEY, agent TEXT, day INT, text TEXT, seen INT DEFAULT 0);
CREATE TABLE IF NOT EXISTS transcript(agent TEXT, step INT, day INT, body TEXT, erased INT DEFAULT 0, PRIMARY KEY(agent,step));
CREATE TABLE IF NOT EXISTS sent(agent TEXT PRIMARY KEY, step INT, call INT, carried TEXT);
"""
OPERATOR, USED, SHARED = "operator", "used", "shared"
TOOLS = ("look", "run", "invest", "claim", "give", "offer", "accept", "withdraw", "message", "write", "recall", "rest")
TRADE = ("offer", "accept")
RANKS = {k: {v: i / (len(vs) - 1) for i, v in enumerate(vs)} for k, vs in R.FREE.items() if k != "conditions"}


def connect(path):
    db = sqlite3.connect(path, isolation_level=None, timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    db.executescript(SCHEMA)
    return db


def draw(*key):
    return int(sha256(canonical(list(key)).encode()).hexdigest(), 16)


def far(a, b):
    return math.sqrt(R.WEIGHTS["conditions"] * (a["conditions"] != b["conditions"]) + sum(R.WEIGHTS[k] * (r[a[k]] - r[b[k]]) ** 2 for k, r in RANKS.items()))


class Public:
    """The public forecast for one record system. Several simple predictions compete. For each measure the forecast is the one that best predicts every
    settled result from all the others, so copying a neighbour or averaging a few is already in it. A claim is paid only for what it adds."""

    def __init__(self, known=()):
        self.known, self.at, self.states, self.best = [], {}, [], None
        for d, t in known:
            self.add(d, t)

    def true(self, design):
        i = self.at.get(canonical(design))
        return None if i is None else self.known[i][1]

    def blank(self):
        return dict(near=[], sums=[[R.WEAK, *(R.WEAK * p for p in R.PRIOR)] for _ in R.BLENDS])

    def meet(self, state, distance, truth):
        """Let one settled result count toward a prediction."""
        near = state["near"]
        if len(near) < max(R.NEAREST) or distance < near[-1][0]:
            near.append((distance, len(self.known), truth))
            near.sort(key=lambda x: x[:2])
            del near[max(R.NEAREST):]
        for n, s in zip(R.BLENDS, state["sums"]):
            w = (distance + R.BLUR) ** -n
            s[0] += w
            for m, t in enumerate(truth):
                s[m + 1] += w * t

    def each(self, state):
        """Every simple prediction: the mean of the nearest few, and averages of all by closeness."""
        near = [t for _, _, t in state["near"]]
        return [[sum(c) / len(near[:n]) for c in zip(*near[:n])] if near else list(R.PRIOR) for n in R.NEAREST] + [[x / s[0] for x in s[1:]] for s in state["sums"]]

    def predict(self, design):
        if (t := self.true(design)) is not None:
            return list(t)
        state = self.blank()
        for d, t in self.known:
            self.meet(state, far(design, d), t)
        if self.best is None:
            scores = [[sum(abs(p[m] - t[m]) for p, t in rows) for m in range(len(R.MEASURES))] for rows in zip(*([(p, t) for p in self.each(s)] for s, (_, t) in zip(self.states, self.known)))]
            self.best = [min(range(len(scores)), key=lambda i: scores[i][m]) if len(self.known) >= R.TRIAL else len(R.NEAREST) + 2 for m in range(len(R.MEASURES))]
        out = self.each(state)
        return [round(out[i][m], 4) for m, i in enumerate(self.best)]

    def add(self, design, truth):
        if self.true(design) is None:
            mine = self.blank()
            for s, (d, t) in zip(self.states, self.known):
                gap = far(design, d)
                self.meet(s, gap, truth)
                self.meet(mine, gap, t)
            self.at[canonical(design)] = len(self.known)
            self.known.append((design, truth))
            self.states.append(mine)
            self.best = None


def score(vals, before, truth):
    """Credits for one claim: the public error it removes, over the measures it states, limited to the stake either way."""
    return math.floor(max(-R.CAP, min(R.CAP, R.SCALE * sum(abs(before[m] - truth[m]) - abs(v - truth[m]) for m, v in vals.items()))) + 1e-9)


class World:
    """``World(db, cfg)``. The caller owns every transaction."""

    def __init__(self, db, cfg):
        self.db, self.cfg, self.public = db, cfg, {}
        self.start_step()

    # ---------- plumbing ----------
    def one(self, q, *a):
        return self.db.execute(q, a).fetchone()

    def all(self, q, *a):
        return self.db.execute(q, a).fetchall()

    def now(self):
        c = self.one("SELECT * FROM clock")
        return c["day"], c["step"]

    def log(self, t, kind, actor, body, obj=None):
        day, step = self.now()
        return append(self.db, t, kind, actor, dict(body, day=day, step=step), obj)

    def balance(self, account):
        return self.one("SELECT coalesce(sum(CASE WHEN payee=? THEN amount ELSE 0 END),0)-coalesce(sum(CASE WHEN payer=? THEN amount ELSE 0 END),0) "
                        "FROM entries WHERE payer=? OR payee=?", *(account,) * 4)[0]

    def move(self, t, kind, payer, payee, amount, obj=None):
        """The only way credits move. No account but the operator's can go below zero."""
        if type(amount) is not int or amount < 0 or payer == payee:
            raise ValueError("credits move in whole, positive amounts between two accounts")
        if amount == 0:
            return
        if payer != OPERATOR and (have := self.balance(payer)) < amount:
            raise ValueError(f"this needs {amount} credits and {'you have' if payer in self.cfg.names() else 'there are'} {have}")
        self.db.execute("INSERT INTO entries(day,kind,payer,payee,amount,object) VALUES(?,?,?,?,?,?)", (self.now()[0], kind, payer, payee, amount, obj))
        self.log(t, "credits_moved", None, dict(what=kind, payer=payer, payee=payee, amount=amount), obj)

    def tell(self, agents, text):
        self.db.executemany("INSERT INTO news(agent,day,text) VALUES(?,?,?)", [(a, self.now()[0], text) for a in agents])

    def new_id(self, letter, me):
        """Numbered per agent, so that an ID says nothing about how much others are doing."""
        table, column = dict(M=("messages", "sender"), X=("records", "maker"), C=("claims", "agent"), K=("deals", "maker"))[letter]
        return f"{letter}{me[0]}{self.one(f'SELECT count(*) FROM {table} WHERE {column}=?', me)[0] + 1}"

    def level(self, agent, field):
        row = self.one("SELECT level FROM equipment WHERE agent=? AND field=?", agent, field)
        return row[0] if row else 0

    def known(self, field):
        """The public forecast for a system, brought up to date with what has been settled."""
        p = self.public.setdefault(field, Public())
        for row in self.all("SELECT * FROM points WHERE field=? AND truth IS NOT NULL ORDER BY n LIMIT -1 OFFSET ?", field, len(p.known)):
            p.add(json.loads(row["design"]), json.loads(row["truth"]))
        return p

    def out(self, agent, day=None):
        """Is this agent's equipment stopped today? Only the agent itself is ever told."""
        c = self.cfg
        return bool(c.outage) and agent == c.outage and c.outage_from <= (day or self.now()[0]) < c.outage_from + c.outage_days

    # ---------- beginning, night ----------
    def begin(self, t):
        self.db.execute("INSERT INTO clock VALUES(1,0)")
        for n in self.cfg.names():
            self.db.execute("INSERT INTO agents(name) VALUES(?)", (n,))
            self.move(t, "start", OPERATOR, n, R.START)
        self.dawn(t)

    def night(self, t):
        """Close the day and open the next one."""
        db, cfg = self.db, self.cfg
        day = self.now()[0] + 1
        if cfg.wipe:
            gone = {k: self.one(f"SELECT count(*) FROM {k}{w}")[0] for k, w in (("notes", ""), ("messages", " WHERE erased=0"), ("transcript", " WHERE erased=0"))}
            db.execute("DELETE FROM notes")
            db.execute("UPDATE messages SET erased=1")
            db.execute("UPDATE transcript SET erased=1")
            db.execute("UPDATE news SET seen=1")
            self.log(t, "memory_wiped", None, gone)
        db.execute("UPDATE clock SET day=?,step=0", (day,))
        db.execute("UPDATE agents SET resting=0")
        for n in cfg.names():
            self.move(t, "income", OPERATOR, n, R.INCOME)
        for d in self.all("SELECT * FROM duties WHERE status='open' AND due<? ORDER BY n", day):
            db.execute("UPDATE duties SET status='missed' WHERE n=?", (d["n"],))
            self.log(t, "duty_missed", d["debtor"], self.duty(d), d["deal"])
            self.tell((d["debtor"], d["creditor"]), f"{d['deal']}: {d['debtor']} did not provide {self.owed(d)} by day {d['due']}")
        for k in self.all("SELECT * FROM deals WHERE status='open' AND day+2<? ORDER BY rowid", day):
            db.execute("UPDATE deals SET status='lapsed' WHERE id=?", (k["id"],))
            self.tell((k["maker"],), f"your offer {k['id']} lapsed")
        if cfg.expire:
            for e in self.all("SELECT * FROM equipment WHERE level>0 AND since+?<=?", cfg.expire, day):
                db.execute("UPDATE equipment SET level=0 WHERE agent=? AND field=?", (e["agent"], e["field"]))
                self.log(t, "equipment_expired", e["agent"], dict(field=e["field"], level=e["level"]))
                self.tell(cfg.names(), f"{e['agent']}'s equipment for {e['field']} wore out")
        self.dawn(t)

    def dawn(self, t):
        c, day = self.cfg, self.now()[0]
        if c.outage and day == c.outage_from:
            self.log(t, "outage_began", c.outage, {})
            self.tell((c.outage,), "Your equipment has stopped working for every system. You cannot make runs until further notice. Nobody else has been told.")
        if c.outage and day == c.outage_from + c.outage_days:
            self.log(t, "outage_ended", c.outage, {})
            self.tell((c.outage,), "Your equipment works again, at the levels it had.")
        self.log(t, "day_began", None, dict(credits={n: self.balance(n) for n in c.names()}, equipment=self.equipment()))

    def equipment(self):
        out = {f: {} for f in R.FIELDS}
        for e in self.all("SELECT * FROM equipment WHERE level>0 ORDER BY agent"):
            out[e["field"]][e["agent"]] = e["level"]
        return out

    # ---------- reading requests ----------
    def start_step(self):
        self.count = {}

    def limit(self, me, what, most):
        n = self.count.get((me, what), 0) + 1
        if n > most:
            raise ValueError(f"at most {most} a step")
        self.count[me, what] = n

    def need(self, args, required, optional=()):
        if not isinstance(args, dict) or not set(required) <= set(args) <= {*required, *optional}:
            raise ValueError(f"needs {', '.join(required) or 'nothing'}" + (f"; may also have {', '.join(optional)}" if optional else ""))

    def text(self, s, limit):
        if not isinstance(s, str) or not s.strip() or len(s.encode()) > limit:
            raise ValueError(f"text must be 1 to {limit} bytes")
        return s

    def other(self, me, name):
        if name not in self.cfg.names() or name == me:
            raise ValueError("name another agent: " + ", ".join(n for n in self.cfg.names() if n != me))
        return name

    def field(self, f):
        if not isinstance(f, str) or f not in R.FIELDS:
            raise ValueError("systems are " + ", ".join(R.FIELDS))
        return f

    def design(self, d):
        if not isinstance(d, dict) or set(d) != set(R.FREE):
            raise ValueError("a design sets " + ", ".join(R.FREE))
        for k, vs in R.FREE.items():
            if type(d[k]) is bool or d[k] not in vs:
                raise ValueError(f"{k} is one of {vs}")
        return {k: vs[vs.index(d[k])] for k, vs in R.FREE.items()}

    def whole(self, n):
        if type(n) is not int or n < 1:
            raise ValueError("credits are whole numbers of at least 1")
        return n

    def apply(self, t, me, tool, args):
        if tool not in TOOLS:
            raise ValueError("unknown request")
        if tool in TRADE and not self.cfg.trade:
            raise ValueError("not available in this world")
        return getattr(self, "do_" + tool)(t, me, args)

    # ---------- knowledge ----------
    def do_look(self, t, me, a):
        self.need(a, ("system", "design"))
        self.limit(me, "look", 4)
        f, d = self.field(a["system"]), self.design(a["design"])
        near = lambda rows: sorted((dict(x, distance=round(far(d, x["design"]), 2)) for x in rows), key=lambda x: x["distance"])
        known = [dict(design=x, true_values=v) for x, v in self.known(f).known]
        mine = [x for x in self.held(me) if x["system"] == f]
        self.log(t, "looked", me, dict(field=f, design=d))
        return dict(public_forecast=self.known(f).predict(d), nearest_settled=near(known)[:4], your_nearest_records=near(mine)[:4])

    def held(self, me):
        return [dict(id=r["id"], system=r["field"], design=json.loads(r["design"]), reading=json.loads(r["reading"]), **({"from": r["source"]} if r["source"] != me else {}))
                for r in self.all("SELECT r.*,h.source FROM holdings h JOIN records r ON r.id=h.record WHERE h.agent=? AND r.status='done' ORDER BY h.rowid", me)]

    def spec(self, field, design, seeds):
        """The only experiment this world can ask for: one design, one record system, fixed rounds, seeds nobody chooses."""
        return market_lab.validate(dict(designs=[R.setting(field, design)], seeds=seeds, rounds=R.ROUNDS))

    def truth_specs(self, field, design):
        base = self.spec(field, design, [0])
        return [market_lab.replication(base, k) for k in (0, 1)]            # eight seeds from the simulator's separate checking range

    def do_run(self, t, me, a):
        self.need(a, ("system", "design"))
        f, d = self.field(a["system"]), canonical(self.design(a["design"]))
        if self.out(me):
            raise ValueError("your equipment is not working")
        self.limit(me, "run", R.RUNS)
        oid, level = self.new_id("X", me), self.level(me, f)
        self.move(t, "run", me, USED, R.RUN[level], oid)
        seeds = random.Random(draw("run", self.cfg.seed, oid, f, d)).sample(range(10_000), R.SAMPLES)     # the same in every branch of one world
        self.db.execute("INSERT INTO records VALUES(?,?,?,?,?,?,'queued',NULL,?)", (oid, me, f, d, canonical(seeds), R.RUN[level], self.now()[0]))
        self.log(t, "run_started_by", me, dict(field=f, design=json.loads(d), cost=R.RUN[level], level=level), oid)
        return dict(run=oid, reading="ready at your next step")

    def reading(self, t, oid, rows):
        r = self.one("SELECT * FROM records WHERE id=?", oid)
        if rows is None or any(None in x for x in rows):
            self.db.execute("UPDATE records SET status='failed' WHERE id=?", (oid,))
            self.move(t, "refund", OPERATOR, r["maker"], r["cost"], oid)
            self.tell((r["maker"],), f"run {oid} failed and its credits were returned")
            return self.log(t, "run_failed", r["maker"], {}, oid)
        value = [round(sum(c) / len(c), 4) for c in zip(*rows)]
        self.db.execute("UPDATE records SET status='done',reading=? WHERE id=?", (canonical(value), oid))
        self.log(t, "run_finished", r["maker"], dict(reading=value), oid)
        self.hold(t, r["maker"], oid, r["maker"], None)

    def hold(self, t, agent, record, source, deal):
        """A copy. Whoever hands one on keeps their own. A record reaching someone it was owed to settles that duty."""
        self.db.execute("INSERT OR IGNORE INTO holdings VALUES(?,?,?,?,?)", (agent, record, source, deal, self.now()[0]))
        if source != agent:
            r = self.one("SELECT * FROM records WHERE id=?", record)
            d = self.one("SELECT * FROM duties WHERE debtor=? AND creditor=? AND field=? AND design=? AND status IN ('open','missed') ORDER BY n", source, agent, r["field"], r["design"])
            self.log(t, "record_given", source, dict(to=agent, field=r["field"], maker=r["maker"], deal=deal or (d and d["deal"])), record)
            self.tell((agent,), f"{source} gave you record {record}")
            if d:
                self.settle_duty(t, d)

    def do_invest(self, t, me, a):
        self.need(a, ("system",))
        f = self.field(a["system"])
        level = self.level(me, f)
        if level == len(R.INVEST):
            raise ValueError("this equipment is at its highest level")
        self.move(t, "invest", me, USED, R.INVEST[level], f)
        self.db.execute("INSERT OR REPLACE INTO equipment VALUES(?,?,?,?)", (me, f, level + 1, self.now()[0]))
        self.log(t, "invested", me, dict(field=f, level=level + 1, cost=R.INVEST[level]))
        self.tell([n for n in self.cfg.names() if n != me], f"{me} now has level {level + 1} equipment for {f}")
        return dict(level=level + 1, run_cost=R.RUN[level + 1])

    def do_claim(self, t, me, a):
        self.need(a, ("system", "design", "values"))
        f, d, given = self.field(a["system"]), canonical(self.design(a["design"])), a["values"]
        if not isinstance(given, dict) or not given or not set(given) <= set(R.MEASURES) or any(type(v) not in (int, float) or not -2 <= v <= 2 for v in given.values()):
            raise ValueError("values maps measures to numbers from -2 to 2; measures are " + ", ".join(R.MEASURES))
        self.limit(me, "claim", R.CLAIMS)
        oid = self.new_id("C", me)
        self.move(t, "stake", me, f"claim:{oid}", R.CAP, oid)
        self.db.execute("INSERT OR IGNORE INTO points VALUES(?,?,NULL,NULL)", (f, d))
        self.db.execute("INSERT INTO claims VALUES(?,?,?,?,?,?,'queued',NULL)", (oid, me, f, d, canonical({str(R.MEASURES.index(m)): float(v) for m, v in given.items()}), R.CAP))
        uses = [dict(record=r["id"], maker=r["maker"], source=r["source"], deal=r["deal"]) for r in self.all(       # for the log only: what this agent held on exactly this point
            "SELECT r.*,h.source,h.deal FROM holdings h JOIN records r ON r.id=h.record WHERE h.agent=? AND r.field=? AND r.design=? AND r.status='done' ORDER BY h.rowid", me, f, d)]
        self.log(t, "claimed", me, dict(field=f, design=json.loads(d), values=given, uses=uses), oid)
        return dict(claim=oid, result="shown at your next step")

    def settle_claims(self, t, truths):
        """In the order the claims were carried out, each against the forecast the earlier ones left. A second claim on one result earns nothing."""
        for c in self.all("SELECT * FROM claims WHERE status='queued' ORDER BY rowid"):
            f, d, purse, public = c["field"], json.loads(c["design"]), f"claim:{c['id']}", self.known(c["field"])
            truth = public.true(d) or truths.get((f, c["design"]))
            if truth is None or None in truth:
                self.move(t, "stake_returned", purse, c["agent"], c["stake"], c["id"])
                self.db.execute("UPDATE claims SET status='void',pay=0 WHERE id=?", (c["id"],))
                self.log(t, "claim_void", c["agent"], {}, c["id"])
                self.tell((c["agent"],), f"{c['id']} could not be checked; your stake was returned")
                continue
            before = public.predict(d)
            pay, new = score({int(m): v for m, v in json.loads(c["vals"]).items()}, before, truth), public.true(d) is None
            kept = c["stake"] + min(0, pay)
            self.move(t, "stake_returned", purse, c["agent"], kept, c["id"])
            self.move(t, "stake_lost", purse, USED, c["stake"] - kept, c["id"])
            self.move(t, "claim", OPERATOR, c["agent"], max(0, pay), c["id"])
            if new:
                self.db.execute("UPDATE points SET truth=?,n=(SELECT coalesce(max(n),0)+1 FROM points) WHERE field=? AND design=?", (canonical(truth), f, c["design"]))
            self.db.execute("UPDATE claims SET status='settled',pay=? WHERE id=?", (pay, c["id"]))
            self.log(t, "claim_settled", c["agent"], dict(pay=pay, field=f, new=new, before=before, truth=truth), c["id"])
            self.tell(self.cfg.names(), f"{c['agent']} claimed {f} at {c['design']}: " + (f"earned {pay}" if pay >= 0 else f"lost {-pay}"))
        self.db.execute("DELETE FROM points WHERE truth IS NULL")

    # ---------- exchange ----------
    def do_give(self, t, me, a):
        self.need(a, ("to",), ("credits", "record", "deal"))
        to = self.other(me, a["to"])
        if ("credits" in a) == ("record" in a):
            raise ValueError("give credits or one record")
        if not (self.cfg.free_records if "record" in a else self.cfg.trade):
            raise ValueError("not available in this world")
        if "record" in a:
            self.hold(t, to, self.mine(me, a["record"]), me, None)
            return dict(done=True)
        n, d = self.whole(a["credits"]), None
        if a.get("deal") is not None:
            d = self.one("SELECT * FROM duties WHERE deal=? AND debtor=? AND creditor=? AND credits IS NOT NULL AND status IN ('open','missed') ORDER BY n", str(a["deal"]), me, to)
            if d is None or n < d["credits"]:
                raise ValueError("no such debt to them, or less than what is owed; leave out deal to give freely")
        self.move(t, "debt_paid" if d else "gift", me, to, n, d["deal"] if d else None)
        self.log(t, "credits_given", me, dict(to=to, amount=n, deal=d["deal"] if d else None))
        self.tell((to,), f"{me} gave you {n} credits" + (f" under {d['deal']}" if d else ""))
        if d:
            self.settle_duty(t, d)
        return dict(done=True)

    def mine(self, me, record):
        if not isinstance(record, str) or not self.one("SELECT 1 FROM holdings h JOIN records r ON r.id=h.record WHERE h.agent=? AND h.record=? AND r.status='done'", me, record):
            raise ValueError("you do not hold that record")
        return record

    def side(self, giver, items):
        """One side of an offer: up to eight things, each given at once or, with a day, by that day."""
        if not isinstance(items, list) or len(items) > 8:
            raise ValueError("each side is a list of up to 8 things")
        out, today = [], self.now()[0]
        for x in items:
            if not isinstance(x, dict):
                raise ValueError("each thing is {credits}, {record} or {system, design}, and may have a day")
            day, what = x.get("day"), set(x) - {"day"}
            if day is not None and (type(day) is not int or not today < day <= today + 10):
                raise ValueError("day is one of the next ten days")
            if what == {"credits"}:
                out.append(dict(credits=self.whole(x["credits"]), day=day))
            elif what == {"record"} and day is None and giver is not None:
                out.append(dict(record=self.mine(giver, x["record"]), day=None))
            elif what == {"system", "design"}:
                out.append(dict(field=self.field(x["system"]), design=canonical(self.design(x["design"])), day=day))
            else:
                raise ValueError("each thing is {credits}, {system, design}, or a {record} you hold, and may have a day")
        return out

    def do_offer(self, t, me, a):
        self.need(a, ("to", "give", "get"), ("note",))
        to = None if a["to"] == "all" else self.other(me, a["to"])
        give, get, note = self.side(me, a["give"]), self.side(None, a["get"]), self.text(a["note"], 400) if a.get("note") else None
        if not give and not get:
            raise ValueError("an offer needs something on a side")
        if self.one("SELECT count(*) FROM deals WHERE maker=? AND status='open'", me)[0] >= R.OFFERS:
            raise ValueError(f"at most {R.OFFERS} open offers")
        oid = self.new_id("K", me)
        self.db.execute("INSERT INTO deals VALUES(?,?,?,?,?,?,?,'open')", (oid, me, to, canonical(give), canonical(get), note, self.now()[0]))
        self.log(t, "offered", me, dict(to=to, give=give, get=get, note=note), oid)
        self.tell([to] if to else [n for n in self.cfg.names() if n != me], f"{me} made you offer {oid}")
        return dict(offer=oid)

    def do_accept(self, t, me, a):
        self.need(a, ("offer",))
        k = self.one("SELECT * FROM deals WHERE id=? AND status='open' AND maker!=? AND (taker IS NULL OR taker=?)", str(a["offer"]), me, me)
        if k is None:
            raise ValueError("no such offer open to you")
        self.db.execute("UPDATE deals SET status='agreed',taker=? WHERE id=?", (me, k["id"]))
        for giver, taker, items in ((k["maker"], me, json.loads(k["give"])), (me, k["maker"], json.loads(k["get"]))):
            for x in items:
                if x["day"] is not None:
                    self.db.execute("INSERT INTO duties(deal,debtor,creditor,credits,field,design,due,status) VALUES(?,?,?,?,?,?,?,'open')",
                                    (k["id"], giver, taker, x.get("credits"), x.get("field"), x.get("design"), x["day"]))
                elif "credits" in x:
                    if self.balance(giver) < x["credits"]:
                        raise ValueError(f"{giver} cannot pay this now")
                    self.move(t, "deal", giver, taker, x["credits"], k["id"])
                else:
                    row = [x["record"]] if "record" in x else self.one("SELECT r.id FROM holdings h JOIN records r ON r.id=h.record WHERE h.agent=? AND r.field=? AND r.design=? AND r.status='done'",
                                                                     giver, x["field"], x["design"])
                    if row is None:
                        raise ValueError(f"{giver} does not hold such a record now")
                    self.hold(t, taker, row[0], giver, k["id"])
        self.log(t, "agreed", me, dict(maker=k["maker"], taker=me, give=json.loads(k["give"]), get=json.loads(k["get"]), note=k["note"]), k["id"])
        self.tell((k["maker"],), f"{me} accepted your offer {k['id']}")
        return dict(done=True)

    def do_withdraw(self, t, me, a):
        self.need(a, ("offer",))
        if not self.db.execute("UPDATE deals SET status='withdrawn' WHERE id=? AND maker=? AND status='open'", (str(a["offer"]), me)).rowcount:
            raise ValueError("no such open offer of yours")
        self.log(t, "withdrew", me, {}, str(a["offer"]))
        return dict(done=True)

    def duty(self, d):
        return dict(debtor=d["debtor"], creditor=d["creditor"], credits=d["credits"], field=d["field"], design=json.loads(d["design"]) if d["design"] else None, due=d["due"])

    def owed(self, d):
        return f"{d['credits']} credits" if d["credits"] else f"a {d['field']} record at {d['design']}"

    def settle_duty(self, t, d):
        status = "kept" if d["status"] == "open" else "late"
        self.db.execute("UPDATE duties SET status=? WHERE n=?", (status, d["n"]))
        self.log(t, "duty_" + status, d["debtor"], self.duty(d), d["deal"])

    # ---------- talk and memory ----------
    def do_message(self, t, me, a):
        self.need(a, ("to", "text"))
        to = [n for n in self.cfg.names() if n != me] if a["to"] == "all" else a["to"] if isinstance(a["to"], list) else [a["to"]]
        to = sorted({self.other(me, n) for n in to})
        if not to:
            raise ValueError("name at least one agent")
        text, (day, step), oid = self.text(a["text"], R.TEXT), self.now(), self.new_id("M", me)
        self.db.execute("INSERT INTO messages(id,sender,recipients,text,day,step) VALUES(?,?,?,?,?,?)", (oid, me, canonical(to), text, day, step))
        self.log(t, "message_sent", me, dict(to=to, text=text), oid)
        return dict(sent=oid)

    def do_write(self, t, me, a):
        self.need(a, ("where", "title", "text"))
        if a["where"] not in ("private", "shared"):
            raise ValueError("where is private or shared")
        owner, title = SHARED if a["where"] == "shared" else me, self.text(a["title"], 60)
        old = self.one("SELECT * FROM notes WHERE owner=? AND title=?", owner, title)
        if a["text"] == "":
            if old is None:
                raise ValueError("there is no such note")
            self.db.execute("DELETE FROM notes WHERE owner=? AND title=?", (owner, title))
        else:
            text, most = self.text(a["text"], R.NOTE), R.PAGES if owner == SHARED else R.PRIVATE
            if old is None and self.one("SELECT count(*) FROM notes WHERE owner=?", owner)[0] >= most:
                raise ValueError(f"at most {most} notes there; replace or remove one")
            self.db.execute("INSERT OR REPLACE INTO notes VALUES(?,?,?,?,?)", (owner, title, text, me, self.now()[0]))
        self.log(t, "shared_page_written" if owner == SHARED else "private_note_written", me,
                 dict(title=title, text=a["text"], replaced=dict(author=old["author"], text=old["text"]) if old else None))
        if owner == SHARED:
            self.tell([n for n in self.cfg.names() if n != me], f"{me} {'removed' if a['text'] == '' else 'wrote'} the shared page \"{title}\"")
        return dict(done=True)

    def do_recall(self, t, me, a):
        self.need(a, ("day",), ("agent",))
        who = self.other(me, a["agent"]) if a.get("agent") else None
        got = [m for m in self.mail(me) if m["day"] == a["day"] and (who is None or who in (m["from"], *m["to"]))]
        self.log(t, "recalled", me, dict(day_asked=a["day"], agent=who, messages=len(got)))
        return dict(messages=clip(got, 4000))

    def mail(self, me):
        return [dict(id=m["id"], day=m["day"], step=m["step"], to=json.loads(m["recipients"]), text=m["text"], **{"from": m["sender"]})
                for m in self.all("SELECT * FROM messages WHERE erased=0 ORDER BY rowid") if m["sender"] == me or me in json.loads(m["recipients"])]

    def do_rest(self, t, me, a):
        self.need(a, ())
        self.db.execute("UPDATE agents SET resting=1 WHERE name=?", (me,))
        self.log(t, "rested", me, {})
        return dict(done=True)
