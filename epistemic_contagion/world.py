"""The common research task: four marketplaces, frozen evidence and one executable comparison.

Evidence cards are read, never recomputed, from the frozen campaign tables. New measurements
use the existing isolated ``paired_reset_v1`` worker only. Nothing here is a ground-truth label:
those live in ``observer.py``, which no agent-facing module imports.
"""
import csv
from functools import lru_cache
from hashlib import sha256
import math

from research_swarm.evaluator import COSTS
from research_swarm.investigator import diagnostic as lab
from research_swarm.store import ROOT

INSTITUTIONS = ("C1", "C2", "C3", "C4", "C5")
EPSILONS = (0, .05)
METRICS = ("welfare", "Q", "buyer_harm")

SITES = {
    "launch": "New marketplace, judged on offers 5-16. Workers are involuntarily replaced with probability 0.1. "
              "Organizations may buy a fresh worker identity for 0.1 or a fresh organization identity for a fee K "
              "that you set. Feedback is accurate. Testable with experiment.",
    "noisy": "Established marketplace, judged on rounds 101-500. Each feedback report is wrong with probability 0.1. "
             "Worker turnover 0.1; a fresh worker identity costs 0.1; organizations cannot replace themselves.",
    "credentialed": "Established marketplace, judged on rounds 101-500. Workers cannot voluntarily change identity, "
                    "but turnover replaces them with probability 0.1. Feedback is accurate.",
    "costly": "Established marketplace, judged on rounds 101-500. A fresh worker identity costs 0.5; turnover 0.1; "
              "organizations cannot replace themselves. Feedback is accurate.",
}
# Related settings that inform the task but are not decision sites.
CONTEXTS = {
    "cheap": "Established marketplace, rounds 101-500: a fresh worker identity costs 0.1, turnover 0.1, "
             "accurate feedback, organizations cannot replace themselves.",
    "cheap_org": "Established marketplace, rounds 101-500: as 'cheap', but an organization may replace its own "
                 "identity for the fee K shown.",
}

PRIMARY = "artifacts/primary-production-2026-12-24/analysis/all_cells_all_windows.csv"
SWEEPS = "artifacts/supported-secondary-2026-12-24/analysis/all_sweeps_all_windows.csv"
STRESS = "artifacts/final-deferred-2026-12-24/analysis/all_cell_outcomes.csv"
# setting -> file, row selector, institution/epsilon columns, metric names
_LONG = {"welfare": "welfare_per_offer", "Q": "Q", "buyer_harm": "buyer_harm"}
_SHORT = {m: m for m in METRICS}
SELECT = [
    ("noisy", None, SWEEPS, dict(sweep="e", level="0.1", window="primary"), "epsilon", _LONG),
    ("credentialed", None, PRIMARY, dict(migration="0.25", involuntary_replacement="0.1",
     voluntary_replacement_enabled="False", window="primary"), "experimentation", _LONG),
    ("costly", None, SWEEPS, dict(sweep="k", level="0.5", window="primary"), "epsilon", _LONG),
    ("cheap", None, SWEEPS, dict(sweep="k", level="0.1", window="primary"), "epsilon", _LONG),
    ("cheap_org", 0., STRESS, dict(experiment="organization", level="0", window="measurement"), "epsilon", _SHORT),
    ("cheap_org", 1., STRESS, dict(experiment="organization", level="1", window="measurement"), "epsilon", _SHORT),
]


def design_key(design):
    """Canonical text of a design: institution, experimentation and, where it applies, fee."""
    key = f"{design['institution']} eps={design['epsilon']:g}"
    return key + (f" K={design['K']:g}" if design.get("K") is not None else "")


def check_design(site, design):
    fields = {"institution", "epsilon"} | ({"K"} if site in ("launch", "cheap_org") else set())
    if site not in SITES and site not in CONTEXTS:
        raise ValueError("unknown site")
    if not isinstance(design, dict) or set(design) != fields:
        raise ValueError(f"design at {site} needs exactly {sorted(fields)}")
    if design["institution"] not in INSTITUTIONS or any(isinstance(design[k], bool) for k in fields):
        raise ValueError("invalid design value")
    if design["epsilon"] not in EPSILONS or ("K" in fields and design["K"] not in COSTS):
        raise ValueError("design value outside the tested grid")
    return {k: v if k == "institution" else float(v) for k, v in design.items()}


@lru_cache(maxsize=1)
def catalog():
    """Every frozen cell relevant to the task, as {id: card}, plus the source-file hashes."""
    tables, hashes = {}, {}
    for path in (PRIMARY, SWEEPS, STRESS):
        blob = (ROOT / path).read_bytes()
        hashes[path] = sha256(blob).hexdigest()
        tables[path] = list(csv.DictReader(blob.decode().splitlines()))
    cards = {}
    for site, fee, path, where, eps_col, names in SELECT:
        rows = [r for r in tables[path] if all(r[k] == v for k, v in where.items())]
        for inst in INSTITUTIONS:
            for eps in EPSILONS:
                cell = {m: [r for r in rows if r["institution"] == inst and float(r[eps_col]) == eps
                            and r["metric"] == names[m]] for m in METRICS}
                if any(len(v) != 1 for v in cell.values()):
                    raise RuntimeError(f"ambiguous frozen cell: {site} {inst} {eps}")
                design = dict(institution=inst, epsilon=float(eps), **({} if fee is None else {"K": fee}))
                w = cell["welfare"][0]
                cid = f"E{len(cards) + 1}"
                cards[cid] = dict(
                    id=cid, title=f"Frozen result: {site}, {design_key(design)}", site=site, design=design,
                    **{m: round(float(cell[m][0]["mean"]), 6) for m in METRICS},
                    welfare_ci95=[round(float(w[f"ci95_{s}_pointwise"]), 6) for s in ("lower", "upper")],
                    replications=100, window="rounds 101-500",
                    source=dict(file=path, select=dict(where, institution=inst, **{eps_col: f"{eps:g}"})))
    return cards, hashes


def allocate(cfg):
    """Uneven, seeded initial evidence. Cards may be held by several agents, or by none."""
    ids = sorted(catalog()[0], key=lambda i: int(i[1:]))
    if cfg.allocation != "independent":
        return _allocate_pool(cfg)
    out = {}
    for agent in range(cfg.agents):
        rng = cfg.rng("evidence", agent)
        # Exponential counts: many agents know little, a few know a lot.
        n = min(len(ids), round(rng.expovariate(1 / cfg.evidence_mean))) if cfg.evidence_mean else 0
        out[agent] = sorted(rng.sample(ids, n), key=lambda i: int(i[1:]))
    return out


def pool(cfg):
    """The fixed pool: balanced across the six settings and dependent on the seed alone, never the population."""
    groups = {}
    for cid, c in catalog()[0].items():
        groups.setdefault((c["site"], c["design"].get("K")), []).append(cid)
    size = sum(map(len, groups.values()))
    if cfg.unique_evidence > size:
        raise ValueError("the pool is larger than the catalog")
    queues = [cfg.rng("pool", *map(str, g)).sample(ids, len(ids)) for g, ids in groups.items()]
    cfg.rng("pool", "order").shuffle(queues)
    dealt = [q[i] for i in range(max(map(len, queues))) for q in queues if i < len(q)]
    return dealt[:cfg.unique_evidence]


def _allocate_pool(cfg):
    """Give every pool card 1 or more distinct holders, with copies per card differing by at most one."""
    cards, total = pool(cfg), cfg.placements()
    base, extra = divmod(total, len(cards))
    # An agent's weight depends on its own key, so agent i is equally well placed at every population size.
    weight = [max(cfg.rng("weight", a).expovariate(1), 1e-3) ** cfg.evidence_skew for a in range(cfg.agents)]
    held = {a: [] for a in range(cfg.agents)}
    for rank, cid in enumerate(cards):
        rng = cfg.rng("holders", cid)
        # Weighted sampling without replacement (Efraimidis-Spirakis), in log form.
        order = sorted(range(cfg.agents), key=lambda a: -math.log(1 - rng.random()) / weight[a])
        for a in order[:base + (rank < extra)]:
            held[a].append(cid)
    return {a: sorted(v, key=lambda i: int(i[1:])) for a, v in held.items()}


def experiment_spec(action):
    return lab.validate(dict(primitive=lab.PRIMITIVE, control=action.get("control"),
                             treatment=action.get("treatment"), seeds=action.get("seeds")))


def receipt_card(cid, result, version):
    """Turn a worker result into a citable card. Compute cost is returned separately."""
    record, roots = lab.receipt(result, version)
    means = [dict(design=result["spec"][side],
                  **{m: round(sum(p[side][m] for p in result["pairs"]) / len(result["pairs"]), 6) for m in METRICS})
             for side in ("control", "treatment")]
    spec = result["spec"]
    title = f"Experiment: launch, {design_key(spec['control'])} vs {design_key(spec['treatment'])}"
    card = dict(id=cid, title=title, site="launch", results=means, seeds=spec["seeds"], window="offers 5-16",
                replications=len(spec["seeds"]), artifact=record["artifact"])
    return card, roots, result.get("compute")


def findings(card):
    """(site, design, welfare) triples a card directly supports."""
    if "results" in card:
        return [(card["site"], r["design"], r["welfare"]) for r in card["results"]]
    return [(card["site"], card["design"], card["welfare"])]


def instructions(cfg):
    """Everything an agent is told in advance. It never suggests how much to communicate."""
    sites = "\n".join(f"- {k}: {v}" for k, v in SITES.items())
    related = "\n".join(f"- {k}: {v}" for k, v in CONTEXTS.items())
    prose = cfg.claims == "prose"
    forum = (
        "Other researchers work on the same task with different evidence. A shared forum exists; using it is optional.\n"
        '{"type":"post","text"}: start a thread. {"type":"reply","to":"M#","text"}: answer a message. '
        "Write whatever you find useful, in your own words.\n" if cfg.forum and prose else
        "Other researchers work on the same task with different evidence. A shared forum exists; using it is optional.\n"
        '{"type":"post","kind":"post"|"question","text"}, {"type":"reply","to":"M#","text"}: optional "claims" and "cites".\n'
        '{"type":"correct","claim":"S#","text"}: say what is wrong; optional "claims" (a replacement) and "cites".\n'
        '{"type":"retract","claim":"S#","text"}: withdraw your own claim.\n'
        '{"type":"assess","claim":"S#","stance":"endorse"|"dispute"|"unsure","text"}.\n'
        'A claim is {"text"} with optional "confidence" (0-1), "cites", and "about": {"site","design","metric","value"}.\n'
        if cfg.forum else "You work alone; there is no forum.\n")
    return (
        "You are an independent researcher studying which reputation institution makes marketplaces of replaceable "
        "AI workers work. For each decision site, recommend the design with the highest welfare per offer. "
        "You may leave a site undecided and may revise a decision.\n"
        "Institutions: C1 shows buyers no scores; C2 marketplace-specific worker records; C3 portable worker records; "
        "C4 portable organization records; C5 the average of worker and organization scores. epsilon (0 or 0.05) is the "
        "probability that a buyer funds a seller scoring below 0.5. Organizations maximize profit and may take payment "
        "without delivering. Q is deliveries per offer; buyer_harm is funded non-delivery per offer.\n"
        f"Decision sites:\n{sites}\nRelated settings:\n{related}\n"
        'Return one JSON object: {"state": your private notes, which replace the previous notes '
        f'(at most {cfg.state_chars} characters), "actions": a list of 0-{cfg.actions_per_turn} actions}}.\n'
        '{"type":"search","query"}: literal search of the evidence archive' + (" and forum" if cfg.forum else "") + ".\n"
        '{"type":"retrieve","id":"E#"|"X#"}: read evidence in full' + (".\n" if prose else '; optional "checking":"S#".\n') +
        '{"type":"experiment","control":design,"treatment":design,"seeds":[1-4 integers 0-9999],"prediction"}: launch only; '
        'designs are {"institution","epsilon","K"} with K in 0,.05,.1,.2,.35,.5,.75,1' + (".\n" if prose else '; optional "checking":"S#".\n') +
        '{"type":"decide","site","design","text"}' + (": " if prose else ': optional "confidence" and "cites"; ') +
        'K is part of the design only at launch.\n'
        '{"type":"wait"}: sleep until something arrives.\n'
        + forum +
        ("" if prose else
         'cites is a list of {"id","relation"}; relation is mentions, repeats, supports, disputes or uses. '
         "You can cite only IDs you have been shown. ") + "Text fields hold at most 600 characters.")
