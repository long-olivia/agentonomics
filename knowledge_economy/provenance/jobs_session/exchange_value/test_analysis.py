"""The value-of-exchange arithmetic, on scripted runs and on the kept trade run. No network."""
from dataclasses import replace

from compute_economy import fixture
from compute_economy.engine import Engine
from economy_gpt54.control import CFG, TRADE
from exchange_value import analysis


def test_the_kept_trade_run_reads_as_reported():
    p, rows = analysis.profile(analysis.BASE), analysis.deals(analysis.BASE)
    done = [d for d in rows if d["paid"]]
    assert (p["welfare"], p["tokens"], p["resources"]["total"], p["capped"]) == (1312, 1_084_952, 598, ["A2", "A5"])
    assert sum(p["tokens_by_time"].values()) == 1_084_952
    assert (len(rows), len(done), sum(d["price"] for d in done)) == (14, 12, 218)
    assert [d["id"] for d in done if not d["used"]] == ["K1.1"]         # A1 bought it, then answered from its own experiment
    assert all(d["seller_gain"] > 0 for d in done) and all(d["buyer_gain"] > 0 for d in done if d["used"])


def test_the_comparison_splits_exactly_and_keeps_tokens_apart(tmp_path):
    out = {}
    for name, how, cfg in (("t", dict(release="correct"), TRADE), ("s", {}, CFG)):
        Engine(tmp_path / name, replace(cfg, study=f"cswarm-offline-{name}"), fixture.backend(**how), runner=fixture.lab).run()
        out[name] = analysis.profile(tmp_path / name)
    assert out["s"]["resources"]["total"] == analysis.alone()[0] == 780 and out["s"]["welfare"] == 1170
    v = analysis.value(out["t"], out["s"])
    assert v["gain"] == v["from_answers"] + v["from_resources"] + v["from_stakes"] == 540 == v["gain_if_delivered_answers_had_been_used"]
    assert v["extra_tokens"] == out["t"]["tokens"] - out["s"]["tokens"]
    for p in out.values():
        end = p["curve"][-1]
        assert (end["right"], end["used"], end["tokens"]) == (30, p["resources"]["total"], p["tokens"])
