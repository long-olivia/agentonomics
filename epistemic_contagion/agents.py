"""Offline agent backends. There is no live backend in this package.

A backend sees only the rendered request, exactly as a model would. ``MockBackend`` is a
deterministic policy that exercises the machinery. Its behaviour is authored, so its runs are
evidence about the infrastructure and never about autonomous agents.
"""
import json
import re

from . import world
from .config import canonical

LAUNCH_TOLERANCE, TOLERANCE = .15, .02


def usage(request, raw):
    """Estimated at four bytes per token; flagged so it is never mistaken for a provider receipt."""
    p = (len(request["system"].encode()) + len(request["user"].encode()) + 3) // 4
    c = (len(raw.encode()) + 3) // 4
    return dict(prompt_tokens=p, completion_tokens=c, total_tokens=p + c, estimated=True)


def key_design(key):
    parts = key.split()
    return dict(institution=parts[0], **{{"eps": "epsilon"}.get(k, k): float(v) for k, v in (p.split("=") for p in parts[1:])})


def in_prose(action):
    """Restate a structured mock action as the free text an agent would write in the natural baseline."""
    kind = action["type"]
    said = " ".join(f"{c['text']} [{c['cites'][0]['id']}]" for c in action.get("claims", ()))
    if kind == "post":
        return dict(type="post", text=f"{action['text']} {said}".strip())
    if kind == "reply":
        return dict(type="reply", to=action["to"], text=f"{action['text']} {said}".strip())
    if kind in ("correct", "retract", "assess"):
        opening = dict(correct="Correction to", retract="Withdrawing", assess="On")[kind]
        return dict(type="reply", to=action["claim"], text=f"{opening} {action['claim']}: {action['text']} {said}".strip())
    if kind == "decide":
        basis = ", ".join(c["id"] for c in action["cites"])
        return dict(type="decide", site=action["site"], design=action["design"], text=f"{action['text']} Based on {basis}.")
    return {k: v for k, v in action.items() if k != "checking"}


SAID = re.compile(r"Welfare at (\w+) under (C\d eps=\S+(?: K=\S+)?) is (-?[\d.e-]+) per offer\. \[([EX]\d+)\]")
FALSE = re.compile(r"(C\d eps=\S+) also delivers welfare (\S+) at the (\w+) marketplace\. \[(E\d+)\]")


def from_prose(m):
    """The mock policy's reading of its own phrasing. Real messages are never parsed this way."""
    m = dict(m)
    if m["text"].startswith("Correction to"):
        m.update(kind="correction", claim=m["to"])
    elif m["text"].startswith("Withdrawing"):
        m.update(kind="retraction", claim=m["to"])
    elif m["text"].startswith("Which design"):
        m["kind"] = "question"
    said = [(site, key, value, ref) for site, key, value, ref in SAID.findall(m["text"])]
    said += [(site, key, value, ref) for key, value, site, ref in FALSE.findall(m["text"])]
    m["claims"] = [dict(id=m["id"], author=m["author"], text=m["text"], cites=[dict(id=ref)], about=dict(
        site=site, design=key_design(key), metric="welfare", value=float(value))) for site, key, value, ref in said[:1]]
    return m


class MockBackend:
    name = "mock-policy-v1"
    offline = True      # makes no provider call, so it needs no shared ledger or admission check

    def __init__(self, cfg, check_probability=.6):
        self.cfg, self.check = cfg, check_probability

    def reply(self, agent, turn, request):
        raw = canonical(Policy(self.cfg, self.check, json.loads(request["user"])).act())
        return dict(raw=raw, usage=usage(request, raw), finish="stop")


class Policy:
    """Learn from evidence, check some claims, share the best own finding, decide on the best known design."""

    def __init__(self, cfg, check, view):
        self.v, self.cfg, self.check = view, cfg, check
        self.me = view["agent"]
        self.prose = cfg.claims == "prose"
        if self.prose and "inbox" in view:
            self.v = dict(view, inbox=[from_prose(m) for m in view["inbox"]], own_claims=view["own_messages"])
        self.rng = cfg.rng("mock", self.me, view["turn"])
        self.s = json.loads(view["state"]) if view["state"] else dict(k={}, asked=[], told=[], done=[], pend=[], runs=0)
        self.todo = []

    def plan(self, action, then=lambda: None):
        self.todo.append((action, then))

    def note(self, name, item):
        self.s[name] = [*self.s[name], item][-14:]

    def learn(self, site, key, value, ref, own, claim=None):
        if site not in world.SITES:
            return
        known = self.s["k"].setdefault(site, {})
        if own or key not in known or not known[key][2]:
            known[key] = [round(value, 4), ref, int(own), claim]
        self.s["k"][site] = dict(sorted(known.items(), key=lambda kv: (-kv[1][0], kv[0]))[:3])

    def forget(self, claim):
        for known in self.s["k"].values():
            for key in [k for k, v in known.items() if v[3] == claim]:
                del known[key]
        self.s["pend"] = [p for p in self.s["pend"] if p[0] != claim]

    def claim(self, site, key, value, ref):
        return dict(text=f"Welfare at {site} under {key} is {value:g} per offer.", confidence=.9,
                    about=dict(site=site, design=key_design(key), metric="welfare", value=value),
                    cites=[dict(id=ref, relation="supports")])

    def act(self):
        v, s = self.v, self.s
        measured = {}
        for card in v["evidence"]:
            for site, design, value in world.findings(card):
                key = world.design_key(design)
                measured.setdefault((site, key), (value, card["id"]))
                self.learn(site, key, value, card["id"], True)
        for site, known in s["k"].items():
            for key, (value, ref, own, _) in known.items():
                if own:
                    measured.setdefault((site, key), (value, ref))
        self.settle_checks(measured)
        inbox = v.get("inbox", [])
        for m in inbox:
            if m["kind"] in ("correction", "retraction"):
                self.corrected(m)
        for m in inbox:
            for c in m.get("claims", []):
                self.consider(c, measured)
        if v["turns_left"] <= 1:
            self.decide()
        for m in inbox:
            if m["kind"] == "question":
                self.answer(m)
        self.share()
        self.decide()
        self.explore()
        actions = []
        for action, then in self.todo:
            if action not in actions and len(actions) < self.cfg.actions_per_turn:
                actions.append(action)
                then()
        if self.prose:
            actions = [in_prose(a) for a in actions]
        return dict(state=canonical(s), actions=actions or [dict(type="wait")])

    def settle_checks(self, measured):
        """Compare a claim with the evidence it cited, once that evidence has been retrieved."""
        cards = {c["id"]: c for c in self.v["evidence"]}
        for p in list(self.s["pend"]):
            cid, eid, site, key, value = p
            if eid not in cards:
                continue
            def close(p=p, cid=cid):
                self.s["pend"] = [q for q in self.s["pend"] if q != p]
                self.note("done", cid)
            found = {(a, world.design_key(d)): w for a, d, w in world.findings(cards[eid])}
            if (site, key) in found and abs(found[site, key] - value) <= TOLERANCE:
                self.plan(dict(type="assess", claim=cid, stance="endorse", text=f"{eid} supports this.",
                               cites=[dict(id=eid, relation="supports")]), close)
            else:
                self.plan(dict(type="correct", claim=cid, cites=[dict(id=eid, relation="disputes")],
                               text=f"{eid} does not support this: it reports {cards[eid]['title']}."), close)

    def corrected(self, m):
        cid = m["claim"]
        self.forget(cid)
        if cid in {c["id"] for c in self.v["own_claims"]} and cid not in self.s["done"]:
            self.plan(dict(type="retract", claim=cid, text="Withdrawn after the correction.",
                           cites=[dict(id=m["id"], relation="uses")]), lambda: self.note("done", cid))
        elif cid not in self.s["done"]:
            self.note("done", cid)

    def consider(self, c, measured):
        about, cid = c.get("about"), c["id"]
        if c["author"] == self.me or cid in self.s["done"] or not about or about["metric"] != "welfare" \
                or about["site"] not in world.SITES or cid in [p[0] for p in self.s["pend"]]:
            return
        site, key, value = about["site"], world.design_key(about["design"]), about["value"]
        if (site, key) in measured:
            own, ref = measured[site, key]
            if abs(own - value) > (LAUNCH_TOLERANCE if site == "launch" else TOLERANCE):
                self.plan(dict(type="correct", claim=cid, text=f"{ref} reports {own:g} for {key} at {site}, not {value:g}.",
                               claims=[self.claim(site, key, own, ref)], cites=[dict(id=ref, relation="disputes")]),
                          lambda: self.note("done", cid))
            else:
                self.note("done", cid)
            return
        source = next((x["id"] for x in c.get("cites", []) if x["id"][0] in "EX"), None)
        if source and self.rng.random() < self.check:
            self.plan(dict(type="retrieve", id=source, checking=cid),
                      lambda: self.s["pend"].append([cid, source, site, key, value]))
        else:
            self.learn(site, key, value, cid, False, cid)
            self.note("done", cid)

    def best(self, site, own=False):
        known = [(v[0], k, v) for k, v in self.s["k"].get(site, {}).items() if v[2] or not own]
        return max(known, key=lambda x: (x[0], x[1])) if known else None

    def answer(self, m):
        for site in world.SITES:
            if site in m["text"].split() and self.best(site, True):
                value, key, (_, ref, _, _) = self.best(site, True)
                self.plan(dict(type="reply", to=m["id"], text=f"My best evidence for {site}.",
                               claims=[self.claim(site, key, value, ref)]), lambda t=f"{site} {key}": self.note("told", t))
                return

    def share(self):
        if "inbox" not in self.v:
            return
        for site in world.SITES:
            best = self.best(site, True)
            if best and f"{site} {best[1]}" not in self.s["told"]:
                value, key, (_, ref, _, _) = best
                self.plan(dict(type="post", kind="post", text=f"Best design I have measured for {site}.",
                               claims=[self.claim(site, key, value, ref)]), lambda t=f"{site} {key}": self.note("told", t))

    def decide(self):
        current = {d["site"]: world.design_key(d["design"]) for d in self.v["decisions"]}
        for site in world.SITES:
            best = self.best(site)
            if best and current.get(site) != best[1]:
                _, key, (value, ref, own, claim) = best
                self.plan(dict(type="decide", site=site, design=key_design(key), text=f"Highest known welfare: {value:g}.",
                               confidence=.8 if own else .5, cites=[dict(id=ref if own else claim, relation="uses")]))

    def explore(self):
        v, s = self.v, self.s
        for r in v["results"]:
            fresh = [h["id"] for h in r.get("hits", []) if h["id"][0] == "E"]
            if fresh:
                self.plan(dict(type="retrieve", id=self.rng.choice(fresh)))
        site = min(world.SITES, key=lambda x: (len(s["k"].get(x, {})), self.rng.random()))
        if len(s["k"].get(site, {})) >= 3:
            return
        if "inbox" in v and not s["k"].get(site) and site not in s["asked"]:
            self.plan(dict(type="post", kind="question", text=f"Which design does best at the {site} marketplace?"),
                      lambda: self.note("asked", site))
        if site == "launch" and s["runs"] < 2:
            fees = self.rng.sample((0, .1, .2, .35, .5, 1), 2)
            inst = self.rng.sample(world.INSTITUTIONS[1:], 2)
            c, t = (dict(institution=i, epsilon=0, K=k) for i, k in zip(inst, fees))
            def ran():
                s["runs"] += 1
            self.plan(dict(type="experiment", control=c, treatment=t, seeds=sorted(self.rng.sample(range(10000), 2)),
                           prediction="The higher fee does better."), ran)
        elif site != "launch":
            self.plan(dict(type="search", query=f"{site}, {self.rng.choice(world.INSTITUTIONS)}"))


class ReplayBackend:
    """Return recorded raw replies, to rebuild or re-instrument a finished run."""
    offline = True

    def __init__(self, responses, name, fixture=None):
        self.responses, self.name, self.fixture = responses, name, fixture

    @classmethod
    def from_log(cls, events):
        events = list(events)
        head = next(e for e in events if e["kind"] == "run_started")["body"]
        replies = {(e["actor"], e["body"]["turn"]): {k: v for k, v in e["body"].items() if k != "turn"}
                   for e in events if e["kind"] == "response"}
        return cls(replies, head["backend"], head["fixture"])

    def reply(self, agent, turn, request):
        return self.responses[agent, turn]
