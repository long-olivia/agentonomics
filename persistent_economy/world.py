"""The world: its state, what a request may do, and what the night does. Every change is written with its event in one transaction.

Within a step nobody can be faster than anyone else. Requests are carried out against each agent's own balance; gifts arrive, filings are paid
and fields change only after everyone has acted."""
from collections import Counter
from hashlib import sha256
import json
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
CREATE TABLE IF NOT EXISTS fields(name TEXT PRIMARY KEY, richness INT, most INT, rise INT, put_in INT DEFAULT 0);
CREATE TABLE IF NOT EXISTS sites(id TEXT PRIMARY KEY, field TEXT, design TEXT, truth REAL, status TEXT);
CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, agent TEXT, site TEXT, seeds TEXT, cost INT, status TEXT, reading REAL, samples TEXT);
CREATE TABLE IF NOT EXISTS filings(agent TEXT, site TEXT, value REAL, correct INT, pay INT, day INT, step INT);
CREATE TABLE IF NOT EXISTS tools(id TEXT PRIMARY KEY, field TEXT, maker TEXT, holder TEXT, until INT);
CREATE TABLE IF NOT EXISTS locks(id TEXT PRIMARY KEY, giver TEXT, taker TEXT, amount INT, day INT, site TEXT, note TEXT, status TEXT);
CREATE TABLE IF NOT EXISTS messages(id TEXT PRIMARY KEY, sender TEXT, recipients TEXT, text TEXT, day INT, step INT, erased INT DEFAULT 0);
CREATE TABLE IF NOT EXISTS notes(owner TEXT, title TEXT, text TEXT, author TEXT, day INT, PRIMARY KEY(owner,title));
CREATE TABLE IF NOT EXISTS news(n INTEGER PRIMARY KEY, agent TEXT, day INT, text TEXT, seen INT DEFAULT 0);
CREATE TABLE IF NOT EXISTS transcript(agent TEXT, step INT, day INT, body TEXT, erased INT DEFAULT 0, PRIMARY KEY(agent,step));
CREATE TABLE IF NOT EXISTS sent(agent TEXT PRIMARY KEY, step INT, call INT, carried TEXT);
"""
OPERATOR, USED, SHARED = "operator", "used", "shared"


def connect(path):
    db = sqlite3.connect(path, isolation_level=None, timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    db.executescript(SCHEMA)
    return db


def draw(*key):
    return int(sha256(canonical(list(key)).encode()).hexdigest(), 16)


class World:
    """``World(db, cfg)``. The caller owns every transaction."""

    def __init__(self, db, cfg):
        self.db, self.cfg = db, cfg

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
        """The only way energy moves. No account but the operator's can go below zero."""
        if type(amount) is not int or amount < 0 or payer == payee:
            raise ValueError("energy moves in whole, positive amounts between two agents")
        if amount == 0:
            return
        if payer != OPERATOR and (have := self.balance(payer)) < amount:
            raise ValueError(f"this needs {amount} energy and you have {have}")
        self.db.execute("INSERT INTO entries(day,kind,payer,payee,amount,object) VALUES(?,?,?,?,?,?)", (self.now()[0], kind, payer, payee, amount, obj))
        self.log(t, "energy_moved", None, dict(what=kind, payer=payer, payee=payee, amount=amount), obj)

    def tell(self, agents, text):
        self.db.executemany("INSERT INTO news(agent,day,text) VALUES(?,?,?)", [(a, self.now()[0], text) for a in agents])

    def new_id(self, letter, me):
        """Numbered per agent, so that an ID says nothing about how much others are doing."""
        table, column = dict(M=("messages", "sender"), X=("runs", "agent"), K=("locks", "giver"))[letter]
        return f"{letter}{me[0]}{self.one(f'SELECT count(*) FROM {table} WHERE {column}=?', me)[0] + 1}"

    # ---------- beginning, morning ----------
    def begin(self, t):
        self.db.execute("INSERT INTO clock VALUES(1,0)")
        for f in R.FIELDS:
            self.db.execute("INSERT INTO fields(name,richness,most,rise) VALUES(?,?,?,?)", (f, R.RICH, R.RICH, R.RISE))
        for n in self.cfg.names():
            self.db.execute("INSERT INTO agents(name) VALUES(?)", (n,))
            self.move(t, "start", OPERATOR, n, R.START)
        self.restock(t)

    def restock(self, t):
        """Keep the same number of open sites in every field, drawn from the world's seed. There is no last site."""
        for f in R.FIELDS:
            n, have = (self.one(f"SELECT count(*) FROM sites WHERE field=?{w}", f)[0] for w in ("", " AND status IN ('open','new')"))
            for i in range(n + 1, n + 1 + R.OPEN - have):
                rng = random.Random(draw("site", self.cfg.seed, f, i))
                self.db.execute("INSERT INTO sites VALUES(?,?,?,NULL,'new')", (f"{f}-{i}", f, canonical({k: rng.choice(v) for k, v in R.FREE.items()})))

    def spec(self, site, seeds):
        """The only experiment this world can ask for: one drawn design, one simulator setting, fixed rounds, seeds nobody chooses."""
        s = self.one("SELECT * FROM sites WHERE id=?", site)
        return market_lab.validate(dict(designs=[dict(R.FIELDS[s["field"]], **json.loads(s["design"]))], seeds=seeds, rounds=R.ROUNDS))

    def truth_specs(self, site):
        base = self.spec(site, [0])
        return [market_lab.replication(base, k) for k in (0, 1)]            # eight seeds from the simulator's separate checking range

    def opened(self, t, site, truth):
        self.db.execute("UPDATE sites SET truth=?,status=? WHERE id=?", (truth, "void" if truth is None else "open", site))
        self.log(t, "site_opened", None, dict(truth=truth), site)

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
            self.log(t, "memory_wiped", None, gone)                         # the event log keeps everything; only the agents lose it
        db.execute("UPDATE clock SET day=?,step=0", (day,))
        db.execute("UPDATE agents SET resting=0")
        db.execute("UPDATE fields SET richness=min(most,richness+rise)")
        for n in cfg.names():
            self.move(t, "income", OPERATOR, n, R.INCOME)
        for k in self.all("SELECT * FROM locks WHERE status='held' AND day<=? ORDER BY rowid", day):
            self.close_lock(t, k, paid=k["site"] is None)
        for x in self.all("SELECT * FROM tools WHERE until<?", day):
            self.log(t, "tool_worn_out", x["holder"], dict(field=x["field"], maker=x["maker"]), x["id"])
        db.execute("DELETE FROM tools WHERE until<?", (day,))
        self.log(t, "day_began", None, dict(energy={n: self.balance(n) for n in cfg.names()}, fields={f["name"]: f["richness"] for f in self.all("SELECT * FROM fields")},
                                            tools=[dict(x) for x in self.all("SELECT * FROM tools")]))

    def close_lock(self, t, k, paid):
        self.move(t, "lock_paid" if paid else "lock_returned", f"lock:{k['id']}", k["taker"] if paid else k["giver"], k["amount"], k["id"])
        self.db.execute("UPDATE locks SET status=? WHERE id=?", ("paid" if paid else "returned", k["id"]))
        self.log(t, "lock_closed", None, dict(giver=k["giver"], taker=k["taker"], amount=k["amount"], paid=paid), k["id"])
        self.tell((k["giver"], k["taker"]), f"{k['id']}: {k['amount']} energy locked by {k['giver']} for {k['taker']} was {'paid' if paid else 'returned'}")

    # ---------- requests ----------
    def start_step(self):
        self.filed, self.gifts, self.ran, self.wrote = [], [], {}, []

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
        if f not in R.FIELDS:
            raise ValueError("fields are " + ", ".join(R.FIELDS))
        return f

    def site(self, s):
        row = self.one("SELECT * FROM sites WHERE id=? AND status='open'", s) if isinstance(s, str) else None
        if row is None:
            raise ValueError("not an open site")
        return row

    def amount(self, n):
        if type(n) is not int or n < 1:
            raise ValueError("energy is a whole number of at least 1")
        return n

    def apply(self, t, me, tool, args):
        if tool not in ("message", "write", "recall", "run", "file", "build", "improve", "give", "lock", "rest"):
            raise ValueError("unknown request")
        return getattr(self, "do_" + tool)(t, me, args)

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
            self.wrote.append((me, title, a["text"] == ""))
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

    def do_run(self, t, me, a):
        self.need(a, ("site",))
        s = self.site(a["site"])
        ran = self.ran.setdefault(me, [])
        tool = self.one("SELECT * FROM tools WHERE field=? AND holder=? ORDER BY until DESC", s["field"], me)
        if len(ran) >= (R.TOOL_SITES if tool else 1) or ran and set(ran) != {s["field"]}:
            raise ValueError(f"one run a step, or {R.TOOL_SITES} in one field whose tool you hold")
        oid, cost = self.new_id("X", me), R.TOOL_RUN if tool else R.RUN
        self.move(t, "run", me, USED, cost, oid)
        ran.append(s["field"])
        seeds = random.Random(draw("run", self.cfg.study, oid)).sample(range(10_000), R.SAMPLES)
        self.db.execute("INSERT INTO runs VALUES(?,?,?,?,?,'queued',NULL,NULL)", (oid, me, s["id"], canonical(seeds), cost))
        self.log(t, "site_run", me, dict(site=s["id"], field=s["field"], cost=cost, tool=tool["id"] if tool else None, maker=tool["maker"] if tool else None), oid)
        return dict(run=oid, reading="ready at your next step")

    def reading(self, t, oid, samples):
        r = self.one("SELECT * FROM runs WHERE id=?", oid)
        if samples is None or None in samples:
            self.db.execute("UPDATE runs SET status='failed' WHERE id=?", (oid,))
            self.move(t, "refund", OPERATOR, r["agent"], r["cost"], oid)
            self.tell((r["agent"],), f"the run on {r['site']} failed and its energy was returned")
        else:
            self.db.execute("UPDATE runs SET status='done',reading=?,samples=? WHERE id=?", (round(sum(samples) / len(samples), 4), canonical(samples), oid))
        self.log(t, "run_finished", r["agent"], dict(site=r["site"], samples=samples), oid)

    def do_file(self, t, me, a):
        self.need(a, ("site", "value"))
        s, v = self.site(a["site"]), a["value"]
        if type(v) not in (int, float) or not abs(v) < 1e6:
            raise ValueError("value is a number")
        mine = [f for f in self.filed if f[0] == me]
        if len(mine) >= R.FILINGS or s["id"] in [f[1]["id"] for f in mine]:
            raise ValueError(f"at most {R.FILINGS} filings a step, one for a site")
        right = abs(v - s["truth"]) <= R.TOLERANCE + 1e-9
        if not right:
            self.move(t, "wrong_filing", me, USED, min(R.WRONG, self.balance(me)), s["id"])
        self.filed.append((me, s, v, right))
        return dict(filed=s["id"], result="shown at your next step")

    def do_build(self, t, me, a):
        self.need(a, ("field",))
        f, oid = self.field(a["field"]), f"T{self.one('SELECT count(*) FROM events WHERE kind=?', 'tool_built')[0] + 1}"
        self.move(t, "tool", me, USED, R.TOOL, oid)
        until = self.now()[0] + R.TOOL_DAYS - 1
        self.db.execute("INSERT INTO tools VALUES(?,?,?,?,?)", (oid, f, me, me, until))
        self.log(t, "tool_built", me, dict(field=f, until=until), oid)
        self.tell([n for n in self.cfg.names() if n != me], f"{me} built {oid}, a tool for {f}")
        return dict(tool=oid, last_day=until)

    def do_improve(self, t, me, a):
        self.need(a, ("field", "energy"))
        f, n = self.field(a["field"]), self.amount(a["energy"])
        self.move(t, "improve", me, USED, n, f)
        self.db.execute("UPDATE fields SET put_in=put_in+? WHERE name=?", (n, f))
        self.log(t, "field_improved", me, dict(field=f, amount=n), f)
        self.tell([x for x in self.cfg.names() if x != me], f"{me} put {n} energy into {f}")
        return dict(done=True)

    def do_give(self, t, me, a):
        self.need(a, ("to",), ("energy", "tool"))
        to = self.other(me, a["to"])
        if ("energy" in a) == ("tool" in a):
            raise ValueError("give energy or one tool")
        if "energy" in a:
            self.move(t, "gift_leaves", me, "on its way", self.amount(a["energy"]))
            self.gifts.append((me, to, a["energy"], None))
            self.log(t, "energy_given", me, dict(to=to, amount=a["energy"]))
        else:
            x = self.one("SELECT * FROM tools WHERE id=? AND holder=?", a["tool"], me) if isinstance(a["tool"], str) else None
            if x is None:
                raise ValueError("you do not hold that tool")
            self.db.execute("UPDATE tools SET holder='on its way' WHERE id=?", (x["id"],))
            self.gifts.append((me, to, None, x["id"]))
            self.log(t, "tool_given", me, dict(to=to, field=x["field"], maker=x["maker"]), x["id"])
        return dict(done=True)

    def do_lock(self, t, me, a):
        self.need(a, ("to", "energy", "day"), ("site", "note"))
        to, n, day = self.other(me, a["to"]), self.amount(a["energy"]), self.now()[0]
        if type(a["day"]) is not int or not day < a["day"] <= day + 10:
            raise ValueError("day is one of the next ten days")
        site, note = self.site(a["site"])["id"] if a.get("site") else None, self.text(a["note"], 200) if a.get("note") else None
        if self.one("SELECT count(*) FROM locks WHERE giver=? AND status='held'", me)[0] >= R.LOCKS:
            raise ValueError(f"at most {R.LOCKS} open locks")
        oid = self.new_id("K", me)
        self.move(t, "lock", me, f"lock:{oid}", n, oid)
        self.db.execute("INSERT INTO locks VALUES(?,?,?,?,?,?,?,'held')", (oid, me, to, n, a["day"], site, note))
        self.log(t, "lock_made", me, dict(to=to, amount=n, due=a["day"], site=site, note=note), oid)
        self.tell((to,), f"{me} locked {n} energy for you as {oid}")
        return dict(lock=oid)

    def do_rest(self, t, me, a):
        self.need(a, ())
        self.db.execute("UPDATE agents SET resting=1 WHERE name=?", (me,))
        self.log(t, "rested", me, {})
        return dict(done=True)

    # ---------- after everyone has acted ----------
    def end_step(self, t):
        names = self.cfg.names()
        for giver, to, n, tool in self.gifts:
            if tool:
                self.db.execute("UPDATE tools SET holder=? WHERE id=?", (to, tool))
            else:
                self.move(t, "gift", "on its way", to, n, giver)
            self.tell((to,), f"{giver} gave you {tool or f'{n} energy'}")
        for me, title, removed in self.wrote:
            self.tell([n for n in names if n != me], f"{me} {'removed' if removed else 'wrote'} the shared page \"{title}\"")
        right_in = Counter(s["field"] for _, s, _, right in self.filed if right)
        pays = {f["name"]: R.BASE + max(0, f["richness"] - (right_in[f["name"]] - 1) // 2) for f in self.all("SELECT * FROM fields")}      # the same for all in one step
        for sid in dict.fromkeys(s["id"] for _, s, _, _ in self.filed):
            these = [x for x in self.filed if x[1]["id"] == sid]
            winners, f = [me for me, _, _, right in these if right], these[0][1]["field"]
            for me, s, v, right in these:
                pay = pays[f] if right else 0
                self.move(t, "filing", OPERATOR, me, pay, sid)
                self.db.execute("INSERT INTO filings VALUES(?,?,?,?,?,?,?)", (me, sid, v, int(right), pay, *self.now()))
                self.log(t, "site_filed", me, dict(field=f, value=v, right=right, pay=pay, together=len(these)), sid)
                self.tell(names, f"{me} filed {sid}: " + (f"right, paid {pay}" if right else "wrong"))
            self.db.execute("UPDATE fields SET richness=max(0,richness-?) WHERE name=?", (len(winners), f))
            self.db.execute("UPDATE sites SET status='closed' WHERE id=?", (sid,))
            for k in self.all("SELECT * FROM locks WHERE status='held' AND site=?", sid):
                self.close_lock(t, k, paid=k["taker"] in winners)
        for f in self.all("SELECT * FROM fields WHERE put_in>=?", R.IMPROVE):
            k = f["put_in"] // R.IMPROVE
            self.db.execute("UPDATE fields SET put_in=put_in-?,most=most+?,rise=rise+? WHERE name=?", (k * R.IMPROVE, k * R.IMPROVE_RICH, k * R.IMPROVE_RISE, f["name"]))
            self.log(t, "field_grew", None, dict(times=k), f["name"])
            self.tell(names, f"{f['name']} was improved: its richness can now reach {f['most'] + k * R.IMPROVE_RICH} and rises {f['rise'] + k * R.IMPROVE_RISE} a night")
        self.start_step()
        self.restock(t)
