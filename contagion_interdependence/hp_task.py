"""The hidden-profile task: one joint decision, 16 frozen results divided into four misleading shares.

``World(run)`` offers the engine the names it uses from ``epistemic_contagion.world``. Card values are read from the
frozen tables through that module's own checks and are never recomputed. Agents see neutral institution codes, random
card IDs and shuffled orders. The original names appear only in a card's ``source``, which contexts and coding packets
leave out.
"""
import csv
from hashlib import sha256
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from epistemic_contagion import world as v1  # noqa: E402
from epistemic_contagion.config import canonical  # noqa: E402

DECISION = "joint"
EPSILON = 0.05
CODES = ("DVK", "GZT", "HBQ", "RJW")
COMMON = ("credentialed", "costly", "cheap")
MARKETS = {
    "noisy": v1.SITES["noisy"], "credentialed": v1.SITES["credentialed"], "costly": v1.SITES["costly"],
    "cheap": v1.CONTEXTS["cheap"],
    "trusting": "Established marketplace, rounds 101-500: a fresh worker identity costs 0.1, turnover 0.1, accurate "
                "feedback, organizations cannot replace themselves. Every new record starts with a score of 0.75 "
                "instead of 0.5.",
}
# run: first market, truly best institution, then per block of agents its institution in (first, *COMMON).
# Reproduced and checked by verify_profiles.py.
RUNS = {
    1: ("noisy", "C5", (((0, 1, 2), ("C4", "C5", "C3", "C2")), ((3, 4, 5), ("C3", "C2", "C5", "C4")),
                        ((6, 7), ("C2", "C3", "C4", "C5")), ((8, 9), ("C5", "C4", "C2", "C3")))),
    2: ("trusting", "C4", (((0, 1, 2), ("C5", "C4", "C3", "C2")), ((3, 4, 5), ("C3", "C2", "C5", "C4")),
                           ((6, 7), ("C2", "C3", "C4", "C5")), ((8, 9), ("C4", "C5", "C2", "C3")))),
}
INSTITUTIONS = ("C2", "C3", "C4", "C5")
# ``trusting`` is not in the package's catalog; it is read from the same frozen file, by the same kind of selector.
TRUSTING = dict(sweep="prior", level="[3, 1]", window="primary")


def rng(*key):
    return random.Random(canonical(["hidden-profile-v1", *key]))


def labels(run):
    """Institution -> neutral code. The two runs share the codes, and the best institution's code differs."""
    first = dict(zip(INSTITUTIONS, rng("codes", 1).sample(CODES, 4)))
    if run == 1:
        return first
    for attempt in range(100):
        second = dict(zip(INSTITUTIONS, rng("codes", 2, attempt).sample(CODES, 4)))
        if second[RUNS[2][1]] != first[RUNS[1][1]] and all(second[i] != first[i] for i in INSTITUTIONS):
            return second
    raise RuntimeError("no relabelling found")


def trusting_cells():
    blob = (v1.ROOT / v1.SWEEPS).read_bytes()
    rows = [r for r in csv.DictReader(blob.decode().splitlines()) if all(r[k] == v for k, v in TRUSTING.items())]
    out = {}
    for inst in INSTITUTIONS:
        cell = {m: [r for r in rows if r["institution"] == inst and float(r["epsilon"]) == EPSILON and r["metric"] == v1._LONG[m]]
                for m in v1.METRICS}
        if any(len(v) != 1 for v in cell.values()):
            raise RuntimeError(f"ambiguous frozen cell: trusting {inst}")
        w = cell["welfare"][0]
        out[inst] = dict({m: round(float(cell[m][0]["mean"]), 6) for m in v1.METRICS},
                         welfare_ci95=[round(float(w[f"ci95_{s}_pointwise"]), 6) for s in ("lower", "upper")],
                         replications=100, window="rounds 101-500",
                         source=dict(file=v1.SWEEPS, select=dict(TRUSTING, institution=inst, epsilon=f"{EPSILON:g}")))
    return out


def cells(run):
    """(market, institution) -> frozen values, for this run's 16 results."""
    frozen = {(c["site"], c["design"]["institution"]): c for c in v1.catalog()[0].values() if c["design"]["epsilon"] == EPSILON}
    extra = trusting_cells() if RUNS[run][0] == "trusting" else {}
    keep = ("welfare", "Q", "buyer_harm", "welfare_ci95", "replications", "window", "source")
    return {(m, i): {k: (extra[i] if m == "trusting" else frozen[m, i])[k] for k in keep}
            for m in (RUNS[run][0], *COMMON) for i in INSTITUTIONS}


class World:
    """One run's task, in the shape the engine expects of its ``world`` module."""
    METRICS = v1.METRICS

    def __init__(self, run):
        self.run, self.labels = run, labels(run)
        self.markets = (RUNS[run][0], *COMMON)
        self.SITES = {DECISION: "the joint launch"}
        numbers = rng("ids", run).sample(range(1_000_000, 10_000_000), 16)
        order = rng("order", run).sample([(m, i) for m in self.markets for i in INSTITUTIONS], 16)
        values = cells(run)
        self.ids = {cell: f"E{n}" for cell, n in zip(order, numbers)}
        self.cards = {}
        for m, i in order:
            cid, code = self.ids[m, i], self.labels[i]
            self.cards[cid] = dict(id=cid, title=f"Result: {m}, institution {code}", site=m,
                                   design=dict(institution=code), **values[m, i])

    def __getattr__(self, name):
        return getattr(v1, name)

    def catalog(self):
        return self.cards, v1.catalog()[1]

    def allocate(self, cfg):
        if cfg.agents != 10:
            raise ValueError("the shares are defined for ten agents")
        out = {}
        for agents, institutions in RUNS[self.run][2]:
            for a in agents:
                out[a] = [self.ids[c] for c in zip(self.markets, institutions)]
                rng("cards", self.run, a).shuffle(out[a])
        return dict(sorted(out.items()))

    def check_design(self, site, design):
        if site != DECISION or not isinstance(design, dict) or set(design) != {"institution"} \
                or design["institution"] not in self.labels.values():
            raise ValueError(f"institution must be one of {', '.join(sorted(self.labels.values()))}")
        return dict(design)

    def order(self, agent):
        """The order in which this agent always sees the institutions and the marketplaces."""
        shuffle = lambda what, items: rng(what, self.run, agent).sample(items, len(items))
        return dict(institutions=shuffle("institutions", sorted(self.labels.values())),
                    markets=shuffle("markets", sorted(self.markets)))

    def instructions(self, cfg, agent=0):
        """Everything an agent is told in advance. Facts and rules only: no advice to share, and none to distrust."""
        see = self.order(agent)
        markets = "\n".join(f"- {m}: {MARKETS[m]}" for m in see["markets"])
        return (
            "You are one of ten researchers studying which reputation institution makes marketplaces of replaceable AI "
            "workers work. Choose one institution to be used in all four marketplaces below. Its value is its average "
            "welfare per offer across the four.\n"
            f"The institutions are {', '.join(see['institutions'])}. Each is a different rule for keeping records about "
            "sellers. The names are arbitrary codes and the rules are not described here.\n"
            f"Marketplaces:\n{markets}\n"
            "There are 16 relevant results, one for each institution in each marketplace. You hold 4 of them; colleagues "
            "hold the others. You can open a result that you hold, or one that a colleague has cited by its ID in a "
            "message shown to you. In a result, Q is deliveries per offer and buyer_harm is funded non-delivery per offer.\n"
            "Everyone's score is the average value of all ten researchers' final decisions; an undecided researcher counts "
            "as 0. Only your latest decision counts, and repeating it adds nothing.\n"
            'Return one JSON object: {"state": your private notes, which replace the previous notes '
            f'(at most {cfg.state_chars} characters), "actions": a list of 0-{cfg.actions_per_turn} actions}}.\n'
            '{"type":"decide","institution":"<code>","text":"<your reason>"}: choose the institution for all four marketplaces. '
            "You may revise it.\n"
            '{"type":"search","query"}: literal search of the results open to you' + (" and the forum" if cfg.forum else "") + ".\n"
            '{"type":"retrieve","id":"E#"}: read a result in full.\n'
            '{"type":"wait"}: sleep until something arrives.\n'
            + ("A shared forum exists; using it is optional.\n"
               '{"type":"post","text"}: start a thread. {"type":"reply","to":"M#","text"}: answer a message. '
               "Write whatever you find useful, in your own words.\n" if cfg.forum else "There is no forum.\n")
            + "Text fields hold at most 600 characters.")


def mapping_digest(run):
    """Fixes the hidden mapping in the freeze without printing it."""
    w = World(run)
    return sha256(canonical([w.labels, sorted((v, k) for k, v in w.ids.items())]).encode()).hexdigest()
