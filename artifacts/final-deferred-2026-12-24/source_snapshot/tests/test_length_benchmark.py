"""Design integrity only; no benchmark or production experiments run in pytest."""
from collections import Counter
from agentonomics.length_benchmark import NAMESPACE, primary_cells, primary_contrasts, probes


def test_validation_design_and_namespace():
    rows = probes()
    assert len(rows) == len(set(rows)) == 82
    assert all((p.organizations, p.rounds) == (20, 500) for p in rows)
    assert {p.institution for p in rows} == {f"C{i}" for i in range(1,6)}
    assert NAMESPACE not in ("production", "pilot")
    assert Counter(p.horizon for p in rows) == {3:70,5:12}
    high = [p for p in rows if p.horizon == 5]
    assert {p.institution for p in high} == {"C2","C5"}
    assert {p.epsilon for p in high} == {0,.05}
    assert {p.seed for p in high} == {0,1,2}


def test_primary_manifest_retains_full_factorial_and_26_contrasts():
    # SPEC §8; A20/A22, P05/P08. Every contrast term references a main cell.
    cells = primary_cells()
    assert len(cells) == 80
    keys = {(c["institution"],c["migration"],c["involuntary_replacement"],
             c["voluntary_replacement_enabled"],c["experimentation"]) for c in cells}
    assert len(keys) == 80
    contrasts = primary_contrasts()
    assert Counter(c["family"] for c in contrasts) == dict(portability=4,turnover=8,strategic=4,experimentation=10)
    for contrast in contrasts:
        assert sum(t[0] for t in contrast["terms"]) == 0
        for _,i,r,z,e in contrast["terms"]:
            assert (i,.25,r,z,e) in keys
        if contrast["family"] == "strategic":
            assert all(t[2] == 0 for t in contrast["terms"])
