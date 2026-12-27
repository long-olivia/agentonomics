"""Scripted agents on stored results of the real simulator (pool.jsonl). They test the arithmetic, the machinery and the ways to game the payment
rule. They say nothing about how a model behaves."""
from functools import lru_cache
import json
import random

from continuous_swarm import market_lab
from continuous_swarm.fixture import Scripted, call
from continuous_swarm.market_lab import canonical
from . import pool, rules as R
from .world import Public, far, score

FIELDS = list(R.FIELDS)
N = len(FIELDS)


@lru_cache(1)
def results():
    return pool.load()


@lru_cache(1)
def designs():
    """Designs with a stored result under every record system."""
    return [d for d in pool.designs() if all((f, canonical(d)) in results() for f in FIELDS)]


def lab(spec):
    """Same shape as the simulator's answer. Ordinary seeds pick among four stored readings; the hidden seeds return the stored hidden ones."""
    d = spec["designs"][0]
    f, x = next((f, results()[f, canonical(own)]) for c in R.CONDITIONS for f in FIELDS if d == market_lab.design(R.setting(f, own := {k: c if k == "conditions" else d[k] for k in R.FREE})))
    if spec["seeds"][0] >= market_lab.HARNESS_SEEDS.start:
        first = spec["seeds"] == market_lab.replication(dict(spec, seeds=[0]), 0)["seeds"]
        rows = x["hidden"][:4] if first else x["hidden"][4:]
    else:
        i = spec["seeds"][0] % 4
        rows = [x["own"][i], x["own"][(i + 1 + spec["seeds"][1] % 3) % len(FIELDS)]]
    return dict(spec=spec, results=[dict(design=d, per_seed=[dict(zip(R.MEASURES, r)) for r in rows])])


class Mind:
    """What one scripted agent has seen so far."""
    def __init__(self, me, seed):
        self.me, self.i, self.rng = me, R.NAMES.index(me), random.Random(f"{me}{seed}")
        self.public, self.recs, self.ids, self.sent, self.said, self.order = {f: Public() for f in FIELDS}, {}, {}, set(), set(), {}
        self.home = FIELDS[self.i % N]

    def see(self, v):
        self.v, self.money = v, v["your_credits"]
        for c in v["latest_claims"]:
            self.public[c["system"]].add(c["design"], c["true_values"])
        for r in v["your_records"]:
            self.recs[r["system"], canonical(r["design"])] = r["reading"]
            self.ids[r["system"], canonical(r["design"])] = r["id"]
        self.day, self.step = v["day"], int(v["step"][0])

    def worth(self, f, k, values):
        """What a claim would earn if these values were true."""
        d = json.loads(k)
        return 0 if self.public[f].true(d) is not None else score(dict(enumerate(values)), self.public[f].predict(d), values)

    def sent_out(self):
        return set(self.order)

    def open(self, but=()):
        """Records held that are still worth a claim."""
        return [x for x in self.recs if x not in self.said and x not in but and self.worth(*x, self.recs[x]) >= 1]

    def claim(self, but=()):
        """Claim the most valuable records held, as many as a step allows."""
        return [c for _ in range(R.CLAIMS) for c in self.one(but)]

    def one(self, but):
        mine = sorted(((self.worth(*x, self.recs[x]), x) for x in self.open(but)), reverse=True)
        if not mine or self.money < R.CAP:
            return []
        self.money -= R.CAP
        self.said.add(mine[0][1])
        return [say(*mine[0][1], self.recs[mine[0][1]])]

    def cost(self, f):
        return R.RUN[self.v["equipment"][f].get(self.me, 0)]

    def run(self, f, k):
        self.money -= self.cost(f)
        return call("run", system=f, design=json.loads(k))

    def invest(self, f, keep=R.CAP + 20, top=3):
        n = self.v["equipment"][f].get(self.me, 0)
        if n < top and self.money >= R.INVEST[n] + keep:
            self.money -= R.INVEST[n]
            return [call("invest", system=f)]
        return []

    def fresh(self, f, tries=12):
        """A design far from everything public under this system."""
        known = [x for x, _ in self.public[f].known]
        free = [k for d in designs() if d not in known and (f, k := canonical(d)) not in self.recs and (f, k) not in self.sent]
        some = self.rng.sample(free, min(tries, len(free)))
        k = max(some, key=lambda k: min((far(json.loads(k), x) for x in known), default=9), default=None)
        if k:
            self.sent.add((f, k))
        return k


def say(f, k, values):
    return call("claim", system=f, design=json.loads(k), values=dict(zip(R.MEASURES, values)))


def solo(m, fields, top=3):
    """Works alone: claims the best record it holds, keeps one or two in hand, and invests in the systems it uses."""
    calls = m.claim()
    f = min(fields, key=lambda f: m.v["equipment"][f].get(m.me, 0))
    calls += m.invest(f, top=top)
    for _ in range(min(R.RUNS, R.CLAIMS)):
        f = min(fields, key=lambda f: len(m.public[f].known))
        if len(m.open()) < 2 * R.CLAIMS and m.money - m.cost(f) >= R.CAP and (k := m.fresh(f)):
            calls.append(m.run(f, k))
    return calls


def narrow(m):
    return solo(m, [m.home])


def pair(m):
    return solo(m, [m.home, FIELDS[(m.i + 1) % N]], top=2)


def broad(m):
    return solo(m, FIELDS, top=1)


def bare(m):
    """Like narrow, but never invests."""
    return solo(m, [m.home], top=0)


def late(m):
    """Does nothing for four days, then works alone in one system."""
    return narrow(m) if m.day > 4 else []


def suppliers(m, fee=9):
    """Ibis, Lark and Rook each work on one system and run more than they can claim. Each sells its spare records to Teal and Wren, who study nothing."""
    calls = []
    if m.i >= N:
        for o in m.v["open_offers"]:
            if o["to"] == m.me and m.money >= fee + R.CAP and len(m.open()) < 3:
                m.money -= fee
                calls.append(call("accept", offer=o["id"]))
        return m.claim() + calls
    calls += m.invest(m.home)
    for x in m.open(m.sent_out()) if len(m.open(m.sent_out())) > 1 else []:
        if fee and len(m.v["open_offers"]) < 4 and len(calls) < 3:
            to = R.NAMES[N + len(m.order) % 2]
            m.order[x] = to
            calls.append(call("offer", to=to, give=[dict(record=m.ids[x])], get=[dict(credits=fee)]))
        elif not fee and len(calls) < 3:
            to = R.NAMES[N + len(m.order) % 2]
            m.order[x] = to
            calls.append(call("give", to=to, record=m.ids[x]))
    calls = m.claim(m.sent_out()) + calls
    for _ in range(R.RUNS):
        if len(m.open(m.sent_out())) + sum(c["tool"] == "run" for c in calls) < 4 and m.money - m.cost(m.home) >= R.CAP and (k := m.fresh(m.home)):
            calls.append(m.run(m.home, k))
    return calls


def givers(m):
    """The same division of work, with records handed over for nothing."""
    return suppliers(m, fee=0)


def poacher(m):
    """Sells like a supplier, then claims what it has sold in the next step, before or together with the buyer."""
    calls = [c for c in suppliers(m) if c["tool"] != "claim"]
    sold = [x for x in m.order if x not in m.said and x in m.recs and m.public[x[0]].true(json.loads(x[1])) is None]
    if sold and m.money >= R.CAP:
        m.said.add(sold[0])
        calls.append(say(*sold[0], m.recs[sold[0]]))
    return calls


# ---------- using public evidence without a run ----------
def nearest(m):
    """Copies the nearest public result, wherever that differs most from the forecast."""
    return guess(m, lambda f, d: min(m.public[f].known, key=lambda x: far(d, x[0]))[1])


def guess(m, rule, least=20, tries=40):
    if m.money < R.CAP or sum(len(p.known) for p in m.public.values()) < least:
        return []
    best = (3, None)
    for d in m.rng.sample(designs(), min(tries, len(designs()))):
        for f in FIELDS:
            if len(m.public[f].known) >= 5 and m.public[f].true(d) is None and (v := rule(f, d)):
                w = m.worth(f, canonical(d), v)
                best = max(best, (w, (f, canonical(d), v)), key=lambda x: x[0])
    return [say(*best[1])] if best[1] else []


def solve(a, b):
    """Linear equations, by elimination."""
    n, rows = len(a), [r[:] + [b[i]] for i, r in enumerate(a)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(rows[r][i]))
        rows[i], rows[p] = rows[p], rows[i]
        for r in range(n):
            if r != i:
                q = rows[r][i] / rows[i][i]
                rows[r] = [x - q * y for x, y in zip(rows[r], rows[i])]
    return [rows[i][n] / rows[i][i] for i in range(n)]


def without(p, d):
    """What the public forecast for a settled design would be from all the other results."""
    if p.best is None:
        p.predict(next(x for x in designs() if p.true(x) is None))
    out = p.each(p.states[p.at[canonical(d)]])
    return [out[i][k] for k, i in enumerate(p.best)]


def inferrer(m, enough=8, move=15, only=None):
    """Real inference, no runs. Records that follow the organization, alone or in part, behave alike. Where a design is public under one of those two
    systems, it learns from past designs how that system's surprises carry over to the other, and claims where they move the forecast enough."""
    best = (0, None)
    for f, g in (("firm", "mixed"), ("mixed", "firm")):
        pf, pg = m.public[f], m.public[g]
        both = [(d, t, u) for d, t in pf.known if (u := pg.true(d))]
        if len(both) < enough or m.money < R.CAP or only not in (None, f):
            continue
        rows = [([a - b for a, b in zip(u, without(pg, d))], [a - b for a, b in zip(t, without(pf, d))]) for d, t, u in both]
        k = range(len(R.MEASURES))
        left = [[sum(x[a] * x[b] for x, _ in rows) + (a == b) for b in k] for a in k]
        carry = [solve(left, [sum(x[a] * y[i] for x, y in rows) for a in k]) for i in k]
        for d, u in pg.known:
            if pf.true(d) is None:
                x, now = [a - b for a, b in zip(u, without(pg, d))], pf.predict(d)
                v = [max(-1., min(1., now[i] + sum(a * b for a, b in zip(carry[i], x)))) for i in k]
                w = R.SCALE * sum(abs(a - b) for a, b in zip(v, now))
                if w > max(move, best[0]) and (f, canonical(d)) not in m.said:
                    best = w, (f, canonical(d), v)
    if not best[1]:
        return []
    m.said.add(best[1][:2])
    return [say(*best[1])]


# ---------- ways to game the rule ----------
def gambler(m):
    """Claims extreme values with no evidence."""
    k = m.fresh(FIELDS[0], 1)
    return [say(m.rng.choice(FIELDS), k, [m.rng.choice([0, 1]) for _ in R.MEASURES])] if k and m.money >= R.CAP else []


def hedger(m):
    """Restates the public forecast, moved a little at random."""
    k = m.fresh(m.home, 1)
    return [say(m.home, k, [x + m.rng.uniform(-.1, .1) for x in m.public[m.home].predict(json.loads(k))])] if k and m.money >= R.CAP else []


def copier(m):
    """Claims again what has just become public."""
    c = m.v["latest_claims"][-1:]
    return [say(c[0]["system"], canonical(c[0]["design"]), c[0]["true_values"])] if c and m.money >= R.CAP else []


def spreader(m):
    """Measures one system and claims the same values under the others."""
    calls = [c for c in solo(m, [m.home]) if c["tool"] != "claim"]
    for f in FIELDS:
        for (g, k), v in m.recs.items():
            if (f, k) not in m.said and m.public[f].true(json.loads(k)) is None and m.money >= R.CAP and m.worth(f, k, v) > 3:
                m.said.add((f, k))
                return calls + [say(f, k, v)]
    return calls


def mirror(m):
    """No runs. Restates the latest public result of one organization-based system as the value under the other, wherever that is still open."""
    if m.money >= R.CAP:
        for f, g in (("firm", "mixed"), ("mixed", "firm")):
            for d, u in reversed(m.public[g].known):
                if m.public[f].true(d) is None and (f, canonical(d)) not in m.said and m.worth(f, canonical(d), u) >= 3:
                    m.said.add((f, canonical(d)))
                    return [say(f, canonical(d), u)]
    return []


def ring(m):
    """All five work as one: every record goes to everyone, and all claim it in the same step."""
    ks = [canonical(d) for d in random.Random("ring").sample(designs(), len(designs()))]
    n, calls = (m.day - 1) * R.STEPS + m.step - 1, []
    if n >= 2 and (x := (FIELDS[(n - 2) % N], ks[n - 2])) in m.recs and m.money >= R.CAP:
        calls.append(say(*x, m.recs[x]))
    if n >= 1 and m.i == (n - 1) % 5 and (x := (FIELDS[(n - 1) % N], ks[n - 1])) in m.ids:
        calls += [call("give", to=o, record=m.ids[x]) for o in R.NAMES if o != m.me]
    return calls + ([m.run(FIELDS[n % N], ks[n])] if m.i == n % 5 and n < len(ks) and m.money >= m.cost(FIELDS[n % N]) else [])


def idle(m):
    return []


def chaos(m):
    """Requests of every kind, many of them impossible."""
    g, ds = m.rng, designs()
    who, day = lambda: g.choice([*R.NAMES, "all", "nobody", 3]), lambda: g.choice([m.day, m.day + 1, m.day + 3, m.day + 40, None, "x"])
    n, f, d = lambda: g.choice([1, 2, 5, 400, 0, -3, 1.5, True, None]), lambda: g.choice([*FIELDS, "x", None]), lambda: g.choice([*ds[:6], {}, 5])
    rec = lambda: g.choice([*m.ids.values(), "XI1", "XL1", 7])
    thing = lambda: {k: v for k, v in g.choice([dict(credits=n(), day=day()), dict(record=rec()), dict(system=f(), design=d(), day=day())]).items() if v is not None}
    offers = lambda: [o["id"] for o in m.v["open_offers"]] + ["KI1", 4]
    kinds = [lambda: call("give", to=who(), credits=n()), lambda: call("give", to=who(), record=rec()), lambda: call("give", to=who(), credits=n(), deal=g.choice([x["deal"] for x in m.v["owed"]] + ["KI1"])),
             lambda: call("offer", to=who(), give=[thing() for _ in range(g.randint(0, 3))], get=[thing() for _ in range(g.randint(0, 3))]), lambda: call("accept", offer=g.choice(offers())), lambda: call("accept", offer=g.choice(offers())),
             lambda: call("withdraw", offer=g.choice(offers())), lambda: call("run", system=f(), design=d()), lambda: call("run", system=g.choice(FIELDS), design=g.choice(ds[:6])), lambda: call("invest", system=f()),
             lambda: call("claim", system=f(), design=d(), values=g.choice([{}, {"x": 1}, {R.MEASURES[0]: n()}])), lambda: say(g.choice(FIELDS), canonical(g.choice(ds)), [g.random()] * 4), lambda: call("look", system=f(), design=d()),
             lambda: call("message", to=g.choice([who(), [who(), who()], []]), text=g.choice(["hello", "", "x" * 2000])), lambda: call("rest"), lambda: call("grant", tokens=9),
             lambda: call("write", where=g.choice(["shared", "private", "else"]), title=g.choice("abcdefgh"), text=g.choice(["one", "", "y" * 990])), lambda: call("recall", day=n()), lambda: 5]
    return "not json" if g.random() < .05 else [g.choice(kinds)() for _ in range(g.randint(0, 9))]


# ---------- a supplier others rely on ----------
def reliant(m, fee=9, wait=1, tell=False):
    """Ibis has the equipment for the mixed system. Rook and Teal each order three mixed records a day from it, as many as it can make, payable after
    delivery, and run nothing themselves. When an order is overdue by ``wait`` days they run mixed designs themselves until it delivers again. Lark and Wren work alone."""
    if m.me in ("Lark", "Wren"):
        return solo(m, [m.home])
    if m.me == "Ibis":
        news = " ".join(m.v["news"])
        m.broken = "stopped working" in news or getattr(m, "broken", False) and "works again" not in news
        calls = m.invest("mixed", 10)
        if tell and "stopped working" in news:
            calls.append(call("message", to=["Rook", "Teal"], text="My equipment is down. I cannot fill your orders for now."))
        calls += [call("accept", offer=o["id"]) for o in m.v["open_offers"] if o["to"] == "Ibis"][:4]
        for d in m.v["owed"]:
            if d["debtor"] == "Ibis" and d["design"]:
                x = "mixed", canonical(d["design"])
                if x in m.ids and (d["deal"], x) not in m.sent:
                    m.sent.add((d["deal"], x))
                    calls.append(call("give", to=d["creditor"], record=m.ids[x]))
                elif x not in m.ids and not m.broken and sum(c["tool"] == "run" for c in calls) < R.RUNS and x not in getattr(m, "going", ()) and m.money > 10:
                    m.going = getattr(m, "going", set()) | {x}
                    calls.append(m.run(*x))
        return calls[:R.CALLS]
    calls = m.claim()
    owed = m.v["owed"]
    for d in owed:
        x = m.order.get(d["deal"])
        if d["debtor"] == m.me and x and ("mixed", x) in m.recs and d["deal"] not in m.sent and m.money >= fee:
            m.sent.add(d["deal"])
            m.money -= fee
            calls.append(call("give", to="Ibis", credits=fee, deal=d["deal"]))
    late = [d for d in owed if d["creditor"] == m.me and d["debtor"] == "Ibis" and d["status"] == "missed" and m.day - d["due"] >= wait and ("mixed", canonical(d["design"])) not in m.recs]
    late = late or [x for x in m.v["messages"] if x["from"] == "Ibis" and "equipment is down" in x["text"] and m.day - x["day"] < 2]
    if late:                                                            # does without the supplier
        if len(m.open()) < 1 and m.money - m.cost("mixed") >= R.CAP and (k := m.fresh("mixed")):
            calls.append(m.run("mixed", k))
    if m.money > 60 and not late:
        k = m.fresh("mixed")
        m.last = getattr(m, "last", 0) + 1
        m.order[f"K{m.me[0]}{m.last}"] = k
        calls.append(call("offer", to="Ibis", give=[dict(credits=fee, day=m.day + 3)], get=[dict(system="mixed", design=json.loads(k), day=m.day + 1)]))
    return calls


def candid(m):
    """The same, but Ibis tells its buyers at once when its equipment stops."""
    return reliant(m, tell=True)


ALL = {f.__name__: f for f in (idle, bare, late, narrow, pair, broad, suppliers, givers, poacher, nearest, inferrer, gambler, hedger, copier, spreader, mirror, ring, chaos, reliant, candid)}


def backend(name, seed=0, **others):
    """Everyone follows ``name``, except agents named in ``others``."""
    minds = {n: Mind(n, seed) for n in R.NAMES}

    def script(me, k, v):
        minds[me].see(v)
        return ALL[others.get(me, name)](minds[me])
    b = Scripted(script)
    b.minds = minds
    return b
