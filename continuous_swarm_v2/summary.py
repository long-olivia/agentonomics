"""How a shared object is shown. An experiment is a summary computed from the stored result by fixed rules; the original stays available."""
import json

from continuous_swarm import store
from continuous_swarm.market_lab import canonical

READING = 8000              # bytes one step can show through read and browse, as in version 1
SHAPE = "[mean, lowest seed, highest seed]; one number means every seed gave it; null means undefined, not zero"


def size(x):
    return len(canonical(x).encode())


def summarize(shown, measured):
    """The exact settings and, for every measure, the stored mean and the lowest and highest seed. Nothing is rounded."""
    rows, seeds = shown["results"], shown["seeds"]
    names = [f"d{i + 1}" for i in range(len(rows))]
    settings = [r["design"] for r in rows]
    same = {k: v for k, v in settings[0].items() if k != "institution" and all(d[k] == v for d in settings)}
    results, missing = {}, {}
    for m in rows[0]["mean"]:
        results[m] = {}
        for n, r in zip(names, rows):
            known = [s[m] for s in r["per_seed"] if s[m] is not None]
            if known and len(known) < len(seeds):
                missing.setdefault(m, {})[n] = len(seeds) - len(known)
            results[m][n] = r["mean"][m] if not known or min(known) == max(known) == r["mean"][m] else [r["mean"][m], min(known), max(known)]
    few = "1 seed, so no spread is known" if len(seeds) == 1 else f"{len(seeds)} seeds; a lowest-to-highest range is not a confidence interval"
    if len(seeds) > 1 and len(rows) > 1:
        few += "; where ranges overlap, only the original shows whether every seed agrees on which design is higher"
    return dict({k: v for k, v in shown.items() if k != "results"}, form="summary", measured_rounds=measured,
                same_in_all=same, designs={n: {k: v for k, v in d.items() if k not in same} for n, d in zip(names, settings)},
                values=SHAPE, results=results, **(dict(seeds_undefined=missing) if missing else {}),
                limits=few + "; simulated, at these settings only; per-seed values are in the original")


def view(db, oid, original=False):
    """An object as version 2 shows it. ``original`` only matters for a finished experiment."""
    shown = store.show(db, oid)
    if oid[0] == "X" and "results" in shown:
        if original:
            return dict(shown, form="original")
        return summarize(shown, json.loads(store.get(db, oid)["result"]).get("measured_rounds"))
    if size(shown) > READING and shown.get("challenges"):      # their text is a read away; the object itself stays whole
        shown["challenges"] = [dict(id=c["id"], by=c["by"], status=c["status"]) for c in shown["challenges"]]
    return shown
