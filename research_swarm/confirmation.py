"""Analyst-only held-out confirmation for the coord200 calibration. Never shown to investigators.

Runs the same paired_reset_v1 measurement (namespace, window, metrics, planner) on the frozen
panel of seeds 10000-10099, which the investigator contract rejects. Not part of the workflow
fingerprint; frozen instead by research_swarm/calibration-200/SHA256SUMS.

  python3 -m research_swarm.confirmation verify
  python3 -m research_swarm.confirmation confirm CLAIMS.json > confirmation.json
  python3 -m research_swarm.confirmation packet COMBINED.report.json SEPARATE.report.json OUTDIR
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import random
import secrets
import sys

from agentonomics.statistics import estimate
from agentonomics.stress_analysis import aggregate
from research_swarm.evaluator import Design, NAMESPACE, ROUND_COUNT, trajectory
from research_swarm.investigator import diagnostic as lab

FROZEN = Path(__file__).with_name("calibration-200")
PANEL = FROZEN/"confirmation_panel.json"
ASSERTIONS = ("increase", "decrease", "no_difference")


def verify():
    """Check every frozen protocol file against SHA256SUMS before any confirmation run."""
    lines = (FROZEN/"SHA256SUMS").read_text().splitlines()
    for line in lines:
        digest, name = line.split("  ", 1)
        if sha256((FROZEN.parent.parent/name).read_bytes()).hexdigest() != digest:
            raise RuntimeError(f"frozen confirmation file changed: {name}")
    panel = json.loads(PANEL.read_text())
    seeds = panel["seeds"]
    if len(set(seeds)) != len(seeds) or min(seeds) <= 9999:
        raise RuntimeError("panel must be distinct seeds above 9999")
    for seed in (seeds[0], seeds[-1]):
        try:
            lab.validate(dict(primitive=lab.PRIMITIVE, control=dict(institution="C4", epsilon=0, K=.2),
                              treatment=dict(institution="C4", epsilon=0, K=.35), seeds=[seed]))
        except ValueError:
            continue
        raise RuntimeError("investigators could submit a panel seed")
    if (panel["namespace"], panel["offers"], panel["metrics"]) != (NAMESPACE, [5, ROUND_COUNT], list(lab.METRICS)):
        raise RuntimeError("panel evaluation rule differs from paired_reset_v1")
    return panel


def verdict(differences, assertion, margin):
    """Predeclared decision rule on per-seed paired differences (treatment minus control)."""
    est = estimate(differences)
    lo, hi = est["ci95_pointwise"]
    if assertion == "increase":
        survives = lo > 0
    elif assertion == "decrease":
        survives = hi < 0
    elif assertion == "no_difference":
        survives = -margin <= lo and hi <= margin
    else:
        raise ValueError("unknown assertion")
    return dict(estimate=est, survives=survives)


def measure(spec, seeds):
    pairs = []
    for seed in seeds:
        pair = {"seed": seed}
        for side in ("control", "treatment"):
            result = aggregate(trajectory(Design("organization", **spec[side]), seed), 1, ROUND_COUNT,
                               {"screen": (5, ROUND_COUNT)})
            if pair.setdefault("draws", result["audit"]["draw_sha256"]) != result["audit"]["draw_sha256"]:
                raise RuntimeError("paired shock mismatch")
            pair[side] = {k: result["screen"]["metrics"][k] for k in lab.METRICS}
        pair["difference"] = {k: pair["treatment"][k] - pair["control"][k] for k in lab.METRICS}
        pairs.append(pair)
    return pairs


def confirm(claim, panel):
    """claim: {id, control, treatment, metric, assertion[, margin][, value]} from blinded extraction."""
    if claim.get("assertion") not in ASSERTIONS or claim.get("metric") not in lab.METRICS:
        raise ValueError("claim needs a predeclared metric and assertion")
    # Reuse the investigator contract for design canonicalization only.
    spec = lab.validate(dict(primitive=lab.PRIMITIVE, control=claim["control"],
                             treatment=claim["treatment"], seeds=[0]))
    margin = panel["equivalence_margin"]
    if claim["assertion"] == "no_difference" and "margin" in claim:
        if not 0 < claim["margin"] <= margin:
            raise ValueError("a claimed margin may only be stricter than the panel margin")
        margin = claim["margin"]
    pairs = measure(spec, panel["seeds"])
    out = verdict([p["difference"][claim["metric"]] for p in pairs], claim["assertion"], margin)
    if "value" in claim:
        lo, hi = out["estimate"]["ci95_pointwise"]
        m = panel["equivalence_margin"]
        out["magnitude_preserved"] = lo - m <= claim["value"] <= hi + m
    return dict(claim=claim["id"], spec=dict(control=spec["control"], treatment=spec["treatment"]),
                metric=claim["metric"], assertion=claim["assertion"], margin=margin, pairs=pairs, **out)


CLAIMLIKE = {"review", "hypothesis", "question", "offer", "primitive", "submission", "submit"}


def packet(reports, rng):
    """Blind both studies: drop condition, study, action kind and event IDs; shuffle together."""
    items, key = [], {}
    for condition, report in reports.items():
        token = {}
        archive = list(report["archive"])
        # The report archive omits dedicated submit actions (separate condition). Recover their
        # accepted public text from the response trace so both conditions are scored alike.
        for r in report.get("responses", []):
            v = r.get("validation") or {}
            try:
                action = json.loads(r["trace"]["response"]["choices"][0]["content"])
            except (KeyError, IndexError, TypeError, ValueError):
                continue
            if v.get("status") == "accepted" and v.get("normalized") is None and isinstance(action, dict) \
                    and action.get("kind") == "submit":
                archive.append(dict(id=v["action"], kind="submit", author=r["actor"], refs=action.get("refs", []),
                                    data={k: action[k] for k in ("text", "prediction") if k in action}))
        for item in archive:
            token[item["id"]] = secrets.token_hex(6)
        authors = {}
        for item in archive:
            if item["kind"] in ("receipt", "failed"):
                body = {k: item["data"][k] for k in ("spec", "mean_difference", "pairs", "error") if k in item["data"]}
                entry = dict(token=token[item["id"]], type="measurement", content=body)
            elif item["kind"] in CLAIMLIKE or item["kind"] == "source":
                d = item["data"]
                text = {k: d[k] for k in ("text", "prediction", "semantics", "validation", "spec") if k in d}
                author = authors.setdefault(item["author"], secrets.token_hex(4)) if item["author"] >= 0 else "source"
                entry = dict(token=token[item["id"]], type="source" if item["kind"] == "source" else "statement",
                             author=author, content=text,
                             cites=[token[r] for r in item["refs"] if r in token])
            else:
                continue
            items.append(entry)
            key[entry["token"]] = dict(condition=condition, event=item["id"], kind=item["kind"])
    rng.shuffle(items)
    return items, key


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["verify", "confirm", "packet"])
    p.add_argument("paths", nargs="*")
    a = p.parse_args()
    panel = verify()
    if a.command == "verify":
        print(json.dumps(dict(ok=True, protocol=panel["protocol"], seeds=[panel["seeds"][0], panel["seeds"][-1]],
                              workflow=panel["workflow_version"])))
    elif a.command == "confirm":
        claims = json.loads(Path(a.paths[0]).read_text())
        print(json.dumps(dict(protocol=panel["protocol"], results=[confirm(c, panel) for c in claims]), indent=1))
    else:
        combined, separate, out = a.paths
        out = Path(out)
        out.mkdir(mode=0o700)
        reports = {c: json.loads(Path(f).read_text()) for c, f in (("combined", combined), ("separate", separate))}
        items, key = packet(reports, random.SystemRandom())
        (out/"packet.json").write_text(json.dumps(items, indent=1))
        (out/"key.json").write_text(json.dumps(key, indent=1))
        print(json.dumps(dict(items=len(items), packet=str(out/"packet.json"),
                              key=str(out/"key.json"), note="Give adjudicators packet.json only.")), file=sys.stderr)


if __name__ == "__main__":
    main()
