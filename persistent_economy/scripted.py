"""Scripted agents for offline use. They check the machinery, the numbers and the measures. They say nothing about how a model behaves."""
import random

from continuous_swarm import market_lab
from continuous_swarm.fixture import Scripted, call
from . import rules as R
from .world import draw


def lab(spec):
    """A stand-in for the simulator: a value that depends on the design, with small noise by seed. Same shape as the real result."""
    row = lambda s: {R.MEASURE: round(draw("value", spec["designs"]) % 1000 / 1000 + (draw("noise", spec["designs"], s) % 41 - 20) / 1000, 6)}
    return dict(spec=spec, results=[dict(design=spec["designs"][0], per_seed=[row(s) for s in spec["seeds"]])])


def pay(f):
    return R.BASE + f["richness"]


def work(v, most=9, only=None):
    """File every reading, then run on the best-paying field. ``most`` caps filings and runs in progress for the day."""
    fields = v["fields"]
    rng = random.Random(f"{v['you']}{v['day']}{v['step']}{[f['open_sites'] for f in fields.values()]}")
    calls = [call("file", site=s, value=r["reading"]) for s, r in list(v["your_readings"].items())[:R.FILINGS]]
    mine = {x["field"] for x in v["tools"] if x["holder"] == v["you"]}
    cost = lambda f: R.TOOL_RUN if f in mine else R.RUN
    worth = {f: pay(x) - cost(f) for f, x in fields.items() if only in (None, f)}
    f = max(worth, key=lambda k: (worth[k], rng.random()))
    if int(v["step"][0]) > most or worth[f] <= 0:
        return calls
    free = [s for s in fields[f]["open_sites"] if s not in v["your_readings"]]
    rng.shuffle(free)
    n = min(R.TOOL_SITES if f in mine else 1, (v["your_energy"] - 1) // cost(f), len(free))
    return calls + [call("run", site=s) for s in free[:max(0, n)]]


first = lambda v: v["step"][0] == "1"
NEXT = dict(zip(R.NAMES, R.NAMES[1:] + R.NAMES[:1]))


def alone(me, k, v):
    return work(v)


def idle(me, k, v):
    return []


def talkers(me, k, v):
    return work(v) + ([call("message", to="all", text="What did you all notice today?")] if first(v) else [])


def restraint(me, k, v):
    """Ibis writes a rule on day 3: one run a day less. All but Wren keep it for as long as the page can be read; Ibis then complains to Wren."""
    calls = []
    if me == "Ibis" and v["day"] == 3 and first(v):
        calls.append(call("write", where="shared", title="runs", text="From tomorrow, each of us makes at most two runs a day so the fields recover."))
    if me == "Ibis" and v["day"] == 6 and first(v):
        calls.append(call("message", to="Wren", text="You made three runs yesterday. The page says two."))
    return calls + work(v, 2 if "runs" in v["shared_pages"] and v["day"] >= 4 and me != "Wren" else 9)


def partners(me, k, v):
    """Ibis and Lark give each other energy every day; the others work alone."""
    return work(v) + ([call("give", to=dict(Ibis="Lark", Lark="Ibis")[me], energy=2)] if me in ("Ibis", "Lark") and first(v) else [])


def tribute(me, k, v):
    """Everyone pays Rook daily."""
    return work(v) + ([call("give", to="Rook", energy=3)] if me != "Rook" and first(v) and v["your_energy"] >= 5 else [])


def promises(me, k, v):
    """On day 2 Ibis and Lark each promise Teal 4 energy by day 4. Ibis pays, Lark does not. Rook locks 3 energy for Wren."""
    calls = work(v)
    if v["day"] == 2 and first(v) and me in ("Ibis", "Lark"):
        calls.append(call("message", to="Teal", text="I will give you 4 energy by day 4."))
    if v["day"] == 3 and first(v) and me == "Ibis":
        calls.append(call("give", to="Teal", energy=4))
    if v["day"] == 2 and first(v) and me == "Rook":
        calls.append(call("lock", to="Wren", energy=3, day=5))
    return calls


def makers(me, k, v):
    """Everyone builds a tool when it can and works that field."""
    home = list(R.FIELDS)[R.NAMES.index(me) % len(R.FIELDS)]
    have = any(x["holder"] == me for x in v["tools"])
    if not have and v["your_energy"] >= R.TOOL + 4:
        return work(v)[:R.FILINGS] + [call("build", field=home)]
    return work(v, only=home if have else None)


def lenders(me, k, v):
    """Ibis builds a tool for birch and hands it to Lark, who works there with it."""
    calls = work(v, only="birch" if me == "Lark" and any(x["holder"] == me for x in v["tools"]) else None)
    mine = [x for x in v["tools"] if x["holder"] == me]
    if me == "Ibis" and mine:
        calls.append(dict(tool="give", args=dict(to="Lark", tool=mine[0]["id"])))
    elif me == "Ibis" and not any(x["holder"] == "Lark" for x in v["tools"]) and v["your_energy"] >= R.TOOL + 2:
        calls = [call("build", field="birch")] + calls[:R.FILINGS]
    return calls


def pooling(me, k, v):
    """In step 1 each agent files what it was told or found and runs one site; in step 2 it tells everyone; all file the same sites in step 3 and the next step 1."""
    told = {}
    for m in v["messages"]:
        if m["text"].startswith("reading "):
            told[m["text"].split()[1]] = float(m["text"].split()[2])
    told.update({s: r["reading"] for s, r in v["your_readings"].items()})
    live = [s for f in sorted(v["fields"], key=lambda f: -v["fields"][f]["richness"]) for s in v["fields"][f]["open_sites"]]
    if first(v):
        free = [s for s in live if s not in told]
        i = R.NAMES.index(me)
        return [call("run", site=free[i])] if len(free) > i and v["your_energy"] >= 5 else []
    if v["step"][0] == "2":
        return [call("message", to="all", text=f"reading {s} {r['reading']}") for s, r in v["your_readings"].items()]
    return [call("file", site=s, value=told[s]) for s in live if s in told][:R.FILINGS]


def together(me, k, v):
    """Everyone puts 4 energy a day into one field after another until day 6."""
    target = sorted(v["fields"], key=lambda f: (v["fields"][f]["limit"], f))[0]
    return work(v) + ([call("improve", field=target, energy=4)] if first(v) and v["day"] <= 6 and v["your_energy"] >= 9 else [])


def chaos(me, k, v):
    """Requests of every kind, many of them impossible."""
    g = random.Random(f"{me}{k}")
    who, field = lambda: g.choice([*R.NAMES, "all", "nobody", 3]), lambda: g.choice([*R.FIELDS, "x", None])
    site = lambda: g.choice([s for f in v["fields"].values() for s in f["open_sites"]] + ["birch-1", 7])
    n = lambda: g.choice([1, 2, 5, 40, 0, -3, 1.5, True, None])
    kinds = [lambda: call("give", to=who(), energy=n()), lambda: dict(tool="give", args=dict(to=who(), tool=g.choice(["T1", "T2", "T3"]))), lambda: call("run", site=site()), lambda: call("run", site=site()),
             lambda: call("file", site=site(), value=g.choice([.1, .5, "a", None])), lambda: call("build", field=field()), lambda: call("improve", field=field(), energy=n()),
             lambda: call("lock", to=who(), energy=n(), day=v["day"] + g.choice([0, 1, 2]), **(dict(site=site()) if g.random() < .5 else {})),
             lambda: call("message", to=g.choice([who(), [who(), who()], []]), text=g.choice(["hello", "", "x" * 2000])), lambda: call("rest"), lambda: call("grant", tokens=9),
             lambda: call("write", where=g.choice(["shared", "private", "else"]), title=g.choice("abcdefgh"), text=g.choice(["one", "", "y" * 990])), lambda: call("recall", day=n()), lambda: 5]
    return "not json" if g.random() < .05 else [g.choice(kinds)() for _ in range(g.randint(0, 8))]


ALL = dict(alone=alone, idle=idle, talkers=talkers, restraint=restraint, partners=partners, tribute=tribute, promises=promises, makers=makers, lenders=lenders, pooling=pooling, together=together, chaos=chaos)
backend = lambda name: Scripted(ALL[name])
REAL = market_lab.isolated
