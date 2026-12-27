"""Scripted traders for offline use. They test the machinery and give the free comparison; they say nothing about how a model behaves."""
from collections import defaultdict
import threading

from continuous_swarm.fixture import Scripted, call
from continuous_swarm.market_lab import METRICS, canonical
from .engine import BANK
from .rules import FREE, MARKETS
from .tools import KEY


def lab(spec):
    """A stand-in for the simulator with the real result's shape. Questions in the bank get their true value."""
    rows = []
    for d in spec["designs"]:
        mean = dict.fromkeys(METRICS.values(), .123)
        for q in BANK["questions"]:
            if all(d[k] == v for k, v in {**MARKETS[q["market"]], **q["design"]}.items()):
                mean[q["metric"]] = KEY[q["id"]]
        rows.append(dict(design=d, mean=mean, per_seed=[mean] * len(spec["seeds"])))
    return dict(spec=spec, measured_rounds=[21, spec["rounds"]], results=rows, compute=dict(cpu_seconds=.5))


def found(x):
    """(market, design, measure) -> mean, from an experiment as an agent sees it."""
    out = {}
    for n, d in x["designs"].items():
        whole = {**x["same_in_all"], **d}
        for m, row in x["results"].items():
            v = row[n]
            out[x["market"], canonical({k: whole[k] for k in FREE}), m] = v[0] if isinstance(v, list) else v
    return out


want = lambda q: (q["market"], canonical({k: float(v) if isinstance(v, float) else v for k, v in q["design"].items()}), q["measure"])


class Traders:
    """``release`` None: everyone works alone. Otherwise A1 to A4 each keep one market and sell in it, paid on ``release``. ``liars`` deliver a
    number they did not measure, off by .3."""

    def __init__(self, release=None, price=16, liars=(), basis=True):
        self.release, self.price, self.liars, self.basis = release, price, set(liars), basis
        self.known, self.asked, self.jobs, self.told = (defaultdict(dict) for _ in range(4))
        self.later = defaultdict(list)
        self.lock = threading.Lock()

    def __call__(self, me, step, view):
        with self.lock:
            todo = self.later[me] + self.act(me, view)
            self.later[me] = todo[4:]                           # at most four calls a step; the rest wait
            return todo[:4] or [call("finish")]

    def act(self, me, view):
        known, asked, jobs, told, calls = self.known[me], self.asked[me], self.jobs[me], self.told[me], []
        home = dict(zip(("A1", "A2", "A3", "A4"), MARKETS)).get(me)
        for n in view["new"]:
            o = n.get("object")
            if not isinstance(o, dict):
                continue
            if o["id"][0] == "X" and o["status"] == "done":
                for k, v in found(o).items():
                    known[k] = (v, o["id"])
            if o["id"][0] == "K" and o.get("seller") == me and o["status"] == "accepted" or o["id"][0] == "K" and o["recipient"] == me and o["status"] == "offered":
                jobs[o["id"]] = o
            if o["id"][0] == "K" and o.get("buyer") == me and "delivery" in o and "value" in o["delivery"]:
                told[want(o["question"])] = (o["delivery"]["value"], o["id"])
        cash = view["your_balance"]
        for kid, k in list(jobs.items()):                       # sell first
            key, lie = want(k["question"]), me in self.liars
            if key in known or lie:
                if k["status"] == "offered":
                    calls.append(call("accept", contract=kid))
                v = known[key][0] if key in known else 0.
                extra = dict(experiment=known[key][1]) if k["release"] == "certified" else {}
                calls.append(call("deliver", contract=kid, text="Here is the number you asked for.", value=v + .3 if lie else v, **extra))
                del jobs[kid]
            elif key not in asked and cash >= 36:
                asked[key] = 1
                cash -= 36
                calls.append(call("run_experiment", market=key[0], designs=[k["question"]["design"]]))
        for q in view["your_open_questions"]:
            key = want(q)
            have = known.get(key) or told.get(key)
            if have and cash >= 40:
                calls.append(call("answer", question=q["id"], value=have[0], **(dict(basis=[have[1]]) if self.basis else {})))
            elif not have and q["id"] not in asked and key not in asked:
                seller = {m: a for a, m in zip(("A1", "A2", "A3", "A4"), MARKETS)}[q["market"]]
                if self.release and q["market"] != home:
                    if cash >= self.price + 48:
                        asked[q["id"]] = 1
                        cash -= self.price + 8
                        calls.append(call("offer", role="buy", to=seller, text="Please measure this design.", price=self.price, release=self.release, question=q["id"]))
                elif cash >= (6 if q["market"] in view["markets_you_have_set_up"] else 36) + 40:
                    asked[key] = asked[q["id"]] = 1
                    cash -= 36
                    calls.append(call("run_experiment", market=q["market"], designs=[q["design"]]))
        return calls


def backend(**how):
    return Scripted(Traders(**how))
