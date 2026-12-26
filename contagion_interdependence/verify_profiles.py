"""Reproduce the hidden-profile arithmetic from the frozen result tables. Offline; reads no run and no agent output."""
import csv
from fractions import Fraction
from itertools import combinations, permutations, product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "artifacts"
INST = ("C2", "C3", "C4", "C5")
# Who follows whom: contagion_pilot/PROTOCOL.md section 5.
FOLLOWS = {0: (1, 2, 8, 9), 1: (0, 2, 3, 9), 2: (0, 1, 3, 4), 3: (1, 2, 6, 9), 4: (2, 3, 5, 6),
           5: (3, 4, 6, 7), 6: (4, 5, 7, 8), 7: (5, 6, 8, 9), 8: (0, 5, 6, 9), 9: (0, 1, 7, 8)}
COMMON = ("credentialed", "costly", "cheap")
# Per portfolio: best institution, then each block of agents and its institution in (first, *COMMON).
PORTFOLIOS = {
    "P": ("noisy", "C5", (((0, 1, 2), ("C4", "C5", "C3", "C2")), ((3, 4, 5), ("C3", "C2", "C5", "C4")),
                          ((6, 7), ("C2", "C3", "C4", "C5")), ((8, 9), ("C5", "C4", "C2", "C3")))),
    "Q": ("trusting", "C4", (((0, 1, 2), ("C5", "C4", "C3", "C2")), ((3, 4, 5), ("C3", "C2", "C5", "C4")),
                             ((6, 7), ("C2", "C3", "C4", "C5")), ((8, 9), ("C4", "C5", "C2", "C3"))))}


def rows(path):
    with (ROOT / path).open() as f:
        yield from csv.DictReader(f)


def settings():
    """Mean welfare per offer at epsilon 0.05, rounds 101-500, for every frozen market setting."""
    out, sd = {}, {}
    def put(name, r):
        out.setdefault(name, {})[r["institution"]] = Fraction(r["mean"])
        sd.setdefault(name, {})[r["institution"]] = float(r["sd"])
    for r in rows("supported-secondary-2026-12-24/analysis/all_sweeps_all_windows.csv"):
        if (r["window"], r["metric"], float(r["epsilon"])) == ("primary", "welfare_per_offer", .05):
            put({("e", "0.1"): "noisy", ("k", "0.5"): "costly", ("k", "0.1"): "cheap", ("prior", "[3, 1]"): "trusting"}
                .get((r["sweep"], r["level"]), f"{r['sweep']}={r['level']}"), r)
    for r in rows("primary-production-2026-12-24/analysis/all_cells_all_windows.csv"):
        if (r["window"], r["metric"], float(r["experimentation"])) == ("primary", "welfare_per_offer", .05):
            cell = (r["migration"], r["involuntary_replacement"], r["voluntary_replacement_enabled"])
            put("credentialed" if cell == ("0.25", "0.1", "False") else f"primary{cell}", r)
    for r in rows("final-deferred-2026-12-24/analysis/all_cell_outcomes.csv"):
        if (r["window"], r["metric"], float(r["epsilon"])) == ("measurement", "welfare", .05):
            put(f"{r['experiment']}={r['level']}", r)
    return out, sd


def average(W, markets):
    return {i: sum(W[m][i] for m in markets) / len(markets) for i in INST}


def choose(W, cards):
    """The rule assumed throughout: the institution with the highest average among the cards seen."""
    seen = {}
    for m, i in cards:
        seen.setdefault(i, []).append(W[m][i])
    return max(sorted(seen), key=lambda i: sum(seen[i]) / len(seen[i]))


def check(name, W, sd):
    first, best, blocks = PORTFOLIOS[name]
    markets = (first, *COMMON)
    avg = average(W, markets)
    order = sorted(INST, key=avg.get, reverse=True)
    assert order[0] == best
    se = sum(sd[m][i] ** 2 / 100 for m in markets for i in order[:2]) ** .5 / 4
    print(f"\n{name}: {markets}\n  averages", {i: round(float(avg[i]), 3) for i in INST},
          "margin", round(float(avg[order[0]] - avg[order[1]]), 3), "approx. SE", f"{se:.4f}",
          "guess", round(float(sum(avg.values()) / 4), 3))
    shares = [frozenset(zip(markets, s)) for _, s in blocks]
    assert len(frozenset().union(*shares)) == 16 and all(len({i for _, i in s}) == 4 for s in shares)
    for (agents, s), share in zip(blocks, shares):
        own = {i: W[m][i] for m, i in share}
        assert choose(W, share) != best
        print("  agents", agents, s, "picks", choose(W, share), round(float(avg[choose(W, share)]), 3),
              "lead over the best institution's card", round(float(max(v for i, v in own.items() if i != best) - own[best]), 4))
    for n in (2, 3, 4):
        print(f"  shares combined {n}: loss", [round(float(avg[best] - avg[choose(W, frozenset().union(*c))]), 3) for c in combinations(shares, n)])
    hold = {a: share for (agents, _), share in zip(blocks, shares) for a in agents}
    team = lambda h: sum(avg[choose(W, c)] for c in h.values()) / 10
    base = team(hold)
    alone = [team({r: c | hold[a] if a in FOLLOWS[r] else c for r, c in hold.items()}) - base for a in range(10)]
    print("  team average alone", round(float(base), 3), "| one agent posting: gain", round(float(min(alone)), 3), "to", round(float(max(alone)), 3), "mean", round(float(sum(alone) / 10), 3))
    assert min(alone) > 0
    direct = sum(any(hold[f] == s for f in FOLLOWS[a]) for a in range(10) for s in shares if s != hold[a])
    print("  shares an agent lacks: from a direct contact", direct, "| only by relay", 30 - direct)
    for hop in (1, 2):
        hold = {a: hold[a].union(*(hold[f] for f in FOLLOWS[a])) for a in hold}
        print(f"  team average after {hop} hop(s)", round(float(team(hold)), 3), "| agents holding all 16:", sum(len(c) == 16 for c in hold.values()))
    grids = [s for s in product(permutations(INST), repeat=4) if s[0] < s[1] < s[2] < s[3] and all(len({r[c] for r in s}) == 4 for c in range(4))]
    leads = [min(max(W[m][i] for m, i in zip(markets, r) if i != best) - W[markets[r.index(best)]][best] for r in g) for g in grids]
    print("  Latin splits", len(grids), "| none point to the best:", sum(x > 0 for x in leads), "| largest possible smallest lead", round(float(max(leads)), 4))


if __name__ == "__main__":
    W, sd = settings()
    print(len(W), "frozen settings; largest winning margin for each institution over all four-market sets:")
    top = {}
    for ms in combinations(sorted(W), 4):
        avg = average(W, ms)
        a, b = sorted(INST, key=avg.get, reverse=True)[:2]
        top[a] = max(top.get(a, 0), avg[a] - avg[b])
    print(" ", {i: round(float(top.get(i, 0)), 4) for i in INST})
    for name in PORTFOLIOS:
        check(name, W, sd)
