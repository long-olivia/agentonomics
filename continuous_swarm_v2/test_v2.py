"""What version 2 changes. Scripted agents and a fake provider; nothing here can reach the network."""
from decimal import Decimal
import json
from pathlib import Path
import re
import time

import pytest

from continuous_swarm import config as c1, engine as e1, market_lab, prompts as p1, store, tools as t1
from continuous_swarm.fixture import Scripted, call
from continuous_swarm.market_lab import METRICS
from continuous_swarm_v2 import __main__ as cli, config, engine, live, prompts, replay, summary, tools
from continuous_swarm_v2.config import Config
from continuous_swarm_v2.conftest import second

ENGINE, LIVE, MODELS = (second("test_" + n) for n in ("engine", "live", "models"))
MODELS.env = env = LIVE.env
play, kinds = ENGINE.play, ENGINE.kinds
RECORDS = Path(c1.__file__).parent / "records"
WIDE = [dict(institution=i) for i in ("C1", "C2", "C4", "C5")]


@pytest.fixture(scope="module", params=["a", "b", "c"])
def record(request):
    return RECORDS / f"cswarm-diag-{request.param}"


def noisy_lab(spec):
    """Long, different values for every seed, so originals are as large as they get."""
    k = lambda d, m, s: round((d * 7 + m * 3 + s * 5) % 11 / 11, 6)
    rows = [[{m: k(d, i, s) for i, m in enumerate(METRICS.values())} for s in range(len(spec["seeds"]))] for d in range(len(spec["designs"]))]
    return dict(spec=spec, measured_rounds=[21, spec["rounds"]], artifact="x", results=[dict(
        design=d, per_seed=r, mean={m: round(sum(x[m] for x in r) / len(r), 6) for m in r[0]}) for d, r in zip(spec["designs"], rows)])


def experiments(n, designs=WIDE, seeds=(1, 2)):
    return [[call("run_experiment", designs=designs, seeds=[s + 10 * i for s in seeds], rounds=100) for i in range(n)][j:j + 4] for j in range(0, n, 4)]


def seen(b, agent):
    return [v for a, _, v in b.seen if a == agent]


# ---------- summaries ----------

def test_a_summary_keeps_every_setting_and_the_exact_mean_and_range(record):
    db = replay.load(record)
    ids = [r[0] for r in db.execute("SELECT id FROM experiments WHERE status='done'")]
    assert ids
    for x in ids:
        raw, s = store.show(db, x), summary.view(db, x)
        assert s == summary.view(db, x) and summary.view(db, x, True) == dict(raw, form="original")
        assert {k: s[k] for k in raw if k != "results"} == {k: v for k, v in raw.items() if k != "results"}
        for i, r in enumerate(raw["results"]):
            assert {**s["same_in_all"], **s["designs"][f"d{i + 1}"]} == r["design"]
            for m in METRICS.values():
                known = [p[m] for p in r["per_seed"] if p[m] is not None]
                v = s["results"][m][f"d{i + 1}"]
                if isinstance(v, list):
                    assert v == [r["mean"][m], min(known), max(known)]
                else:
                    assert v == r["mean"][m] and set(known) <= {v}
        assert summary.size(s) < 2400 < 3000 < summary.size(raw)
    db.close()


def test_undefined_seeds_and_single_seeds_are_stated():
    rows = [dict(design=dict(institution="C1", horizon=3), mean=dict.fromkeys(METRICS.values(), .5),
                 per_seed=[dict.fromkeys(METRICS.values(), v) for v in (.5, None)])]
    s = summary.summarize(dict(id="X1", seeds=[1, 2], results=rows), [21, 100])
    assert s["seeds_undefined"]["participation"] == {"d1": 1} and "not a confidence interval" in s["limits"]
    empty = [dict(rows[0], mean=dict.fromkeys(METRICS.values()), per_seed=[dict.fromkeys(METRICS.values())])]
    s = summary.summarize(dict(id="X1", seeds=[1], results=empty), [21, 100])
    assert s["results"]["participation"] == {"d1": None} and "seeds_undefined" not in s and "no spread" in s["limits"]


def test_even_the_largest_original_fits_in_one_step():
    """Otherwise it would wait in the queue for good."""
    names = list(METRICS.values())
    d = dict(dict.fromkeys(("epsilon", "discount", "replacement_cost", "delivery_cost", "organization_weight", "report_error", "migration",
                            "turnover", "prior_good", "prior_bad"), 1.23456789012), institution="C5", horizon=3, workers=2)
    rows = [dict(design={k: v + i / 1e6 if isinstance(v, float) else v for k, v in d.items()}, mean=dict.fromkeys(names, -.345678),
                 per_seed=[dict.fromkeys(names, v) for v in (-.654321, -.123456, -.223456, -.323456)]) for i in range(4)]
    x = dict(id="X1234", status="done", requester="A3", replicates="X1233", seeds=[9996, 9997, 9998, 9999], rounds=50, results=rows)
    assert summary.size(dict(x, form="original")) < 7_500 < summary.READING and summary.size(summary.summarize(x, [21, 50])) < 3_600


# ---------- reading ----------

def test_what_does_not_fit_arrives_later_by_itself_and_only_once(tmp_path):
    ids = [f"X{i}" for i in range(1, 9)]

    def reader(step, view):
        done = [line for line in view["shared_record_latest_first"] if line.startswith("X")]
        if step < 4:
            return [call("note", section="s", text=str(step))]
        return [call("read", ids=ids), call("read", ids=ids)] if step == 4 else [call("note", section="s", text=str(step))] if step < 8 else [call("finish")]
    r, db, b = play(tmp_path, dict(A1=experiments(8), A2=reader), runner=noisy_lab)
    assert r["reason"].startswith("quiescent"), r
    asked = next(e for e in kinds(db, "objects_read"))
    shown, queued = list(asked[2]["shown"]), asked[2]["queued"]
    assert len(shown) >= 3 and shown + queued == ids and set(asked[2]["shown"].values()) <= {"summary", "whole"}
    later = {}
    for v in seen(b, "A2")[4:]:
        for n in v["new"]:
            if n["why"].startswith("you asked"):
                later.setdefault(n["object"]["id"], []).append(n["object"])
    assert sorted(later) == sorted(queued) and all(len(x) == 1 and x[0].get("form", "whole") in ("summary", "whole") for x in later.values())
    second_read = seen(b, "A2")[4]["recent_steps"][-1]["results"][1]
    assert second_read["done"] and all("already_shown" in o or "queued" in o for o in second_read["objects"])
    assert db.execute("SELECT count(*) FROM inbox WHERE agent='A2' AND reason=?", (tools.ASKED,)).fetchone()[0] == len(queued)


def test_queued_reading_does_not_wake_anyone_and_is_named_when_pausing(tmp_path):
    def reader(step, view):
        return [call("note", section="s", text=str(step))] if step < 4 else \
            [call("read", ids=[f"X{i}" for i in range(1, 9)]), call("finish")] if step == 4 else [call("finish")]
    r, db, b = play(tmp_path, dict(A1=experiments(8), A2=reader), runner=noisy_lab)
    finish = json.loads(db.execute("SELECT body FROM transcript WHERE agent='A2' AND step=4").fetchone()[0])["results"][-1]
    assert finish["asleep"] and len(finish["still_queued_to_read"]) >= 1
    assert not [w for a, _, body in kinds(db, "woken") if a == "A2" for w in body["why"] if w["reason"].startswith("you asked")]


def test_originals_are_whole_and_available(tmp_path):
    first = experiments(1, seeds=(1, 2))
    a1 = first + [[call("wait_for", ids=["X1"])], [call("read", ids=["X1"], original=True)], [call("finish")]]
    r, db, b = play(tmp_path, dict(A1=a1), runner=noisy_lab)
    got = next(o for v in seen(b, "A1") for s in v["recent_steps"] for x in s.get("results", []) if isinstance(x, dict) and x.get("call") == "read" and "objects" in x
               for o in x["objects"])
    assert got["form"] == "original" and got["results"] == store.show(db, "X1")["results"]


def test_reading_and_news_share_one_budget_and_stay_inside_the_context(tmp_path):
    long = "é" * 600

    def noisy(step, view):
        if step == 1:
            return [call("note", section=f"s{i}", text="é" * 400) for i in range(4)]
        if step in (2, 3):
            return experiments(8)[step - 2]
        if step < 30:
            return [call("message", to=n, text=long) for n in ("A1", "A2", "A3") if n != view["you"]] + \
                [call("create_task", title="é" * 80, goal=long, assign_to=view["you"]), call("read", ids=[f"X{i}" for i in range(1, 7)], original=step % 2 == 0)]
        return [call("finish")]
    r, db, b = play(tmp_path, dict(A1=noisy, A2=noisy, A3=noisy), runner=noisy_lab)
    assert isinstance(r, dict) and len(b.seen) > 80, r
    for _, _, v in b.seen:
        assert len(json.dumps(v, ensure_ascii=False).encode()) <= 28_000
        assert sum(len(json.dumps(n, ensure_ascii=False).encode()) for n in v["new"]) <= summary.READING * 5 // 4 + 100
    old = b.seen[-1][2]["recent_steps"][0]
    assert "results" in b.seen[-1][2]["recent_steps"][-1] and set(old) == {"step", "intended", "done", "not_done"}


# ---------- requested versus done ----------

def test_every_result_names_its_call_and_says_whether_it_was_done(tmp_path):
    step = [call("edit_report", section="answer", version=0, text="no source"), call("message", to="A2", text="I added a report section"),
            call("claim task", task="T1"), call("Look", ids=["X1"])]
    r, db, b = play(tmp_path, dict(A1=[step]))
    got = seen(b, "A1")[1]["recent_steps"][-1]["results"]
    assert [(x["call"], x["done"]) for x in got] == [("edit_report", False), ("message", True), ("claim task", False), ("Look", False)]
    assert "cite" in got[0]["reason"] and "the tools are browse, read" in got[3]["reason"]
    assert kinds(db, "step_outcome")[0][2]["outcomes"] == [[x["call"], x["done"]] for x in got]
    assert not kinds(db, "report_edited") and len(kinds(db, "message_sent")) == 1       # sent as written; nothing edits an agent's words
    old = dict(step=1, intent="i", calls=step, results=got)
    assert prompts.shorten(old, 2) == dict(step=1, intended="i", done=["message"], not_done=["edit_report", "claim task", "Look"])
    raw = [json.loads(body["raw"])["calls"] for a, o, body in kinds(db, "response") if o == "A1.1"]
    assert raw == [step] and store.verify(db)


def test_a_session_break_is_a_checkpoint_not_a_reset(tmp_path):
    def a1(step, view):
        if step > 1:
            assert view["notebook"]["agenda"] == f"step {step - 1}"
            assert [s["step"] for s in view["recent_steps"]] == list(range(1, step))
            assert view["recent_steps"][-1]["results"][0] == dict(call="note", done=True, saved="agenda")
        return [call("note", section="agenda", text=f"step {step}"), call("message", to="all", text=f"m{step}")] if step < 8 else [call("finish")]
    r, db, b = play(tmp_path, dict(A1=a1), steps=3)
    assert r["reason"] == "quiescent", r


def test_a_refused_read_gives_its_room_back(tmp_path, monkeypatch):
    real = tools.Tools.read

    def breaks(self, t, agent, ids, original=False):
        out = real(self, t, agent, ids, original)
        if ids == ["X1"]:
            raise ValueError("later failure")
        return out
    monkeypatch.setattr(tools.Tools, "read", breaks)
    a1 = experiments(1) + [[call("wait_for", ids=["X1"])], [call("read", ids=["X1"]), call("read", ids=["X1", "R:none"])], [call("finish")]]
    r, db, b = play(tmp_path, dict(A1=a1), runner=noisy_lab)
    last = json.loads(db.execute("SELECT body FROM transcript WHERE agent='A1' AND step=3").fetchone()[0])["results"]
    assert not last[0]["done"] and last[1]["objects"][0]["form"] == "summary"


# ---------- instructions ----------

def test_instructions_name_only_real_tools_and_add_no_demands():
    cfg = cli.STUDIES["explore"]
    for lead in (None, "A1"):
        text = prompts.system(Config(lead=lead), "A2")
        block = text[text.index(prompts.START[:5]):text.index(prompts.END)]
        assert set(re.findall(r"(?:^- |\), |\. )([a-z_]+)\(", block, re.M)) | {"claim"} == set(tools.SPEC) and "Look" not in text
        for name, (need, may) in tools.SPEC.items():
            listed = re.search(rf"\b{name}\(([^)]*)\)", block)[1]
            assert {a.strip(" ?[]") for a in listed.split(",") if a.strip()} == {*need, *may}, name
            assert {a.strip(" ?[]") for a in listed.split(",") if "?" in a} == set(may), name
        before = p1.system(Config(lead=lead), "A2")
        rest = text[text.index(prompts.END):]
        for old, new in prompts.CHANGES:
            before, rest = before.replace(old, "@"), rest.replace(new, "@")
        assert rest == before[before.index(prompts.END):]          # nothing else was touched
    assert "Nothing here is a quota" in text and cfg.public()["steps"] == 8


def test_the_version_covers_both_packages(monkeypatch):
    here = Path(config.__file__).parent
    code = {f.name for f in here.glob("*.py")} - {"__init__.py", "conftest.py", "replay.py", "interim.py", "mini.py"}
    assert {f for f in code if not f.startswith("test_")} == set(config.CODE)
    before = config.version()
    monkeypatch.setattr(config.v1, "version", lambda: "other")
    assert config.version() != before
    assert e1.Engine is not engine.Engine and t1.Tools is not tools.Tools


# ---------- several days ----------

def test_a_pause_does_not_use_up_waits_or_claims(tmp_path):
    clock, seconds = [1000.], 80_000

    def script(agent, step, view):
        if agent == "A1" and step == 1:
            return [call("create_task", title="t", goal="g"), call("claim", task="T1"), call("create_task", title="u", goal="g", assign_to="A2"),
                    call("wait_for", ids=["T2"], minutes=30)]
        if agent == "A2" and step == 1:
            return [call("note", section="a", text="b")]
        if agent == "A2" and step == 2:
            (tmp_path / "run" / "STOP").write_text("")
            return [call("note", section="a", text="c")]
        return [call("finish")]

    def go(s):
        e = engine.Engine(tmp_path / "run", Config(agents=3, budget=2_000_000, share=.6, concurrency=1), Scripted(s), runner=noisy_lab, clock=lambda: clock[0])
        r = e.run()
        db = store.connect(tmp_path / "run" / "organization.sqlite")
        return r, db
    r, db = go(script)
    lease, waits = db.execute("SELECT lease FROM tasks WHERE id='T1'").fetchone()[0], db.execute("SELECT deadline FROM waits").fetchall()
    assert "stop file" in r["reason"] and lease == 1000 + 1800 and [w[0] for w in waits] == [2800], (r, lease)
    db.close()
    clock[0] += seconds
    (tmp_path / "run" / "STOP").unlink(missing_ok=True)
    states = []

    def look(agent, step, view):
        if not states:
            db = store.connect(tmp_path / "run" / "organization.sqlite")
            states.append((db.execute("SELECT lease FROM tasks WHERE id='T1'").fetchone()[0], db.execute("SELECT deadline FROM waits").fetchone()[0]))
            db.close()
        return [call("finish")]
    r, db = go(look)
    assert states == [(2800 + seconds, 2800 + seconds)]
    assert [b["seconds"] for _, _, b in kinds(db, "pause_excluded")] == [seconds] and store.verify(db)


def test_the_long_run_pauses_at_the_small_allowance_and_continues_next_day(env):
    """The prepared study at a steady 8,000 tokens or so a step, every token counted twice, over three fake days."""
    cfg = cli.STUDIES["explore"]
    p = MODELS.Reported(LIVE.chat)
    env.monkeypatch.setattr(LIVE.cs, "REFRESH", 0)          # monitoring is always up to date, the most cautious case
    ends = []
    for day in range(3):
        if day:
            env.clock[0] += 86_400
            p.used = 0                                      # monitoring reports the new day only
        before = len(p.bodies)
        r = MODELS.go(env, p, "explore")
        used = LIVE.rows(env, "SELECT day,sum(charged) FROM calls GROUP BY day ORDER BY day")
        ends.append((r["reason"], used[-1][1], len(p.bodies) - before))
        assert len(used) == day + 1 and 2 * used[-1][1] <= 950_000
    assert [reason for reason, _, _ in ends] == ["daily budget reached"] * 2 + ["lifetime budget reached"], ends
    assert all(390_000 < n <= 475_000 for _, n, _ in ends[:2]) and r["tokens"] <= cfg.budget, ends
