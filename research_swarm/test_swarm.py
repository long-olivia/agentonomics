"""Offline contracts for the controller, provider boundary and real evaluator."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from types import SimpleNamespace

import pytest

from agentonomics.reset_planning import ReferenceResetPlanner
from agentonomics.stress_analysis import aggregate
from agentonomics.stress_stream import StressConfig, iter_logs, run as frozen_run
from research_swarm import live, store
from research_swarm import __main__ as controller
from research_swarm.evaluator import Design, NAMESPACE, ROUND_COUNT, evaluate, trajectory

ARM = "study/swarm"


def args(arm=ARM, n=2, turns=4):
    return SimpleNamespace(key=arm, agents=n, turns=turns, daily_cap=7_000_000)


@pytest.fixture
def db(tmp_path):
    conn = store.connect(tmp_path/"test.sqlite")
    yield conn
    conn.close()


def test_100_async_checkpoint_and_immutable_provenance(db, monkeypatch):
    def network_forbidden(*a,**kw):
        pytest.fail("mock crossed network boundary")
    monkeypatch.setattr(live, "request", network_forbidden)
    store.initialize(db, ARM, 100, 4_000_000)
    asyncio.run(controller.run(db,args(n=100,turns=3)))
    rows = list(db.execute("SELECT * FROM events ORDER BY id"))
    outstanding = peak = 0
    calls = {}
    for r in rows:
        data = json.loads(r["data"])
        if r["kind"] == "dispatch":
            outstanding += 1
            peak = max(peak,outstanding)
            calls[data["call"]] = set(data["seen"])
        if r["kind"] in controller.KINDS:
            outstanding -= 1
            assert set(json.loads(r["refs"])) <= calls[data["call"]]
    assert (peak,outstanding) == (100,0)
    assert db.execute("SELECT count(*) FROM actors WHERE turns=3").fetchone()[0] == 100
    for sql in ["DELETE FROM events","UPDATE events SET refs='[]'"]:
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(sql)
    path = db.execute("PRAGMA database_list").fetchone()["file"]
    reopened = store.connect(path)
    store.initialize(reopened,ARM,100,4_000_000)
    asyncio.run(controller.run(reopened,args(n=100,turns=2)))
    assert reopened.execute("SELECT count(*) FROM actors WHERE turns=5").fetchone()[0] == 100
    assert reopened.execute("SELECT count(DISTINCT kind) FROM events WHERE agent>=0").fetchone()[0] == 6
    reopened.close()


def test_concurrent_reservation_and_midnight(tmp_path):
    path = tmp_path/"budget.sqlite"
    db = store.connect(path)
    store.initialize(db,ARM,100,5000)
    def attempt(i):
        conn = store.connect(path)
        try:
            return store.reserve(conn,ARM,i,100,1100,100,[],0,86399)
        finally:
            conn.close()
    with ThreadPoolExecutor(16) as pool:
        outcomes = list(pool.map(attempt,range(100)))
    assert outcomes.count("daily") == 90
    store.recover(db)
    assert store.reserve(db,ARM,0,1,1100,100,[],0,86400) == "daily"  # ambiguous calls carry a day
    assert isinstance(store.reserve(db,ARM,0,1000,2100,100,[],0,86400),int)
    assert store.reserve(db,ARM,1,1,1100,100,[],0,86401) == "daily"
    assert db.execute("SELECT sum(charged) FROM calls").fetchone()[0] == 2000
    db.close()


def test_process_death_holds_request(tmp_path):
    path = tmp_path/"crash.sqlite"
    db = store.connect(path)
    store.initialize(db,ARM,1,5000)
    script = """from research_swarm import store
import sys,os
db=store.connect(sys.argv[1])
store.reserve(db,'study/swarm',0,4000,7000000,0,[1],1,86400)
os._exit(17)"""
    assert subprocess.run([sys.executable,"-c",script,str(path)]).returncode == 17
    store.recover(db)
    store.recover(db)
    assert db.execute("SELECT count(*) FROM events WHERE kind='uncertain'").fetchone()[0] == 1
    assert tuple(db.execute("SELECT charged,status FROM calls").fetchone()) == (4000,"uncertain")
    assert store.reserve(db,ARM,0,1001,7000000,0,[],0,86401) == "lifetime"
    assert db.execute("SELECT cursor FROM actors").fetchone()[0] == 0
    db.close()


@pytest.mark.parametrize("i,k", [("C1",0),("C2",1),("C3",0),("C4",0),("C4",1),("C5",1)])
def test_evaluator_against_reference_trajectories(tmp_path,i,k):
    design = Design("organization",i,.05,k)
    path = tmp_path/"reference.gz"
    frozen_run(StressConfig("organization",i,.05,k),0,path,namespace=NAMESPACE,rounds=ROUND_COUNT,
               population=1,planner_class=ReferenceResetPlanner)
    reference = aggregate(iter_logs(path),1,ROUND_COUNT,{"screen":(5,ROUND_COUNT)})
    measured = evaluate(design)
    for key in measured["mean"]:
        assert measured["samples"][0][key] == pytest.approx(reference["screen"]["metrics"][key])
    assert measured["samples"][0]["draws"] == reference["audit"]["draw_sha256"]


def test_new_fee_reproduces_reference_and_cell_elitism(db):
    design = Design("organization","C5",0,.35)
    a = list(trajectory(design,0))
    b = list(trajectory(design,0,ReferenceResetPlanner))
    assert [(r["action"],r["delivery"],r["welfare"]) for r in a] == [
        (r["action"],r["delivery"],r["welfare"]) for r in b]
    store.initialize(db,ARM,1,100000)
    action = dict(kind="experiment",text="fee",refs=[1],design={"institution":"C5","epsilon":0,"K":.35})
    for score in (.2,.1,.3,.3):
        call=store.reserve(db,ARM,0,100,100000,0,[1],1,100)
        controller.settle(db,ARM,0,call,1,action,dict(cell=[1,2],mean={"welfare":score}),10)
    row = db.execute("SELECT score,event FROM elites").fetchone()
    assert row["score"] == .3
    assert row["event"] == db.execute("SELECT id FROM events WHERE kind='experiment' ORDER BY id LIMIT 1 OFFSET 2").fetchone()[0]


def test_targeted_revision_during_work_and_transitive_reliance(db, monkeypatch):
    store.initialize(db,ARM,3,100000)
    original = controller.mock
    delivered = []
    def during(agent,turn,agents,arm,view,parent):
        if not delivered:
            delivered.append(store.revision(db,ARM,1,1,"Read the zero-variance qualification in the memo."))
        return original(agent,turn,agents,arm,view,parent)
    monkeypatch.setattr(controller,"mock",during)
    asyncio.run(controller.run(db,args(n=3,turns=4)))
    revision = delivered[0]
    dispatch = list(db.execute("SELECT agent,seen FROM calls WHERE agent=1"))
    assert any(revision in json.loads(r["seen"]) for r in dispatch)
    relay = store.event(db,ARM,1,"message",{"text":"Qualification"},[revision],recipient=2)
    artifact = store.event(db,ARM,0,"hypothesis",{"text":"old claim"},[1])
    child = store.event(db,ARM,2,"review",{"text":"follow-up"},[artifact])
    view,_,_ = store.context(db,ARM,2)
    assert {relay,revision} <= {r["id"] for r in view}
    store.event(db,ARM,2,"dispatch",{"seen":[relay]})
    data = store.report(db,ARM)["corrections"][0]
    assert {1,2} <= set(data["first_exposure_seconds"])
    assert data["first_citation_seconds"][1] >= 0
    assert {artifact,child} <= set(data["downstream_old_citations"])


@pytest.mark.parametrize("mode,n",[("independent",4),("single",1)])
def test_baselines(db, mode,n):
    key = "study/"+mode
    store.initialize(db,ARM,4,100000)
    with pytest.raises(ValueError):
        store.initialize(db,key,n,120000)
    store.initialize(db,key,n,100000)
    asyncio.run(controller.run(db,args(key,n,5)))
    for r in db.execute("SELECT * FROM calls WHERE arm=?", (key,)):
        for eid in json.loads(r["seen"]):
            seen=db.execute("SELECT arm,agent FROM events WHERE id=?", (eid,)).fetchone()
            assert seen["arm"]==key and seen["agent"] in (-1,r["agent"])
    assert db.execute("SELECT count(DISTINCT owner) FROM elites WHERE arm=?", (key,)).fetchone()[0]==n


@pytest.mark.parametrize("action",[
    dict(kind="shell",text="ls",refs=[]), dict(kind="review",text="x",refs=[100]),
    dict(kind="hypothesis",text="x",refs=[],score=999),
    dict(kind="experiment",text="x",refs=[],design=dict(institution="C5",epsilon=0,K=100)),
    dict(kind="message",target=0,text="x",refs=[]),
])
def test_closed_action_boundary(action):
    with pytest.raises(ValueError):
        controller.validate(json.dumps(action),[1],ARM,0,2)


def test_gate_cost_usage_expiry_and_revocation(tmp_path, monkeypatch):
    now=172900
    monkeypatch.setattr(live.time,"time",lambda:now)
    for name in ("OPENAI_ORG_ID","OPENAI_PROJECT_ID","OPENAI_API_KEY","OPENAI_ADMIN_KEY"):
        monkeypatch.setenv(name,"test")
    monkeypatch.setenv("OPENAI_PROJECT_ID","proj_test")
    a=SimpleNamespace(arm="swarm",study="study",agents=2,budget=10000,daily_cap=30000)
    grant=dict(model=live.MODEL,organization="test",project="proj_test",arm="swarm",study="study",
               agents=2,budget=10000,daily_cap=30000,eligible=True,sharing_verified=True,
               unattended=True,issued=now-1,expires=now+120)
    path=tmp_path/"grant"
    path.write_text(json.dumps(grant))
    gate=live.Gate(path,a,0)
    cost=0
    billed_project="proj_other"
    def request(path,*args):
        if path.startswith("organization/costs"):
            return {"has_more":False,"data":[{"start_time":d,"results":[{"project_id":billed_project,"amount":{"currency":"usd","value":cost}}]}
                                               for d in (86400,172800)]}
        return {"has_more":False,"data":[{"start_time":172800,"results":[{"input_tokens":10,"output_tokens":4}]}]}
    monkeypatch.setattr(live,"request",request)
    gate.refresh()
    assert gate.ready(now)==14
    with pytest.raises(RuntimeError):
        gate.ready(now+60)
    cost=.01
    gate.refresh()
    assert gate.ready(now)==14
    billed_project=None
    with pytest.raises(RuntimeError):
        gate.refresh()
    billed_project="proj_test"
    with pytest.raises(RuntimeError):
        gate.refresh()
    path.write_text(json.dumps(dict(grant,unattended=False)))
    with pytest.raises(ValueError):
        gate.ready(now)
    path.write_text(json.dumps(dict(grant,expires=now)))
    with pytest.raises(ValueError):
        gate.ready(now)


def test_controller_sleeps_and_rechecks_at_utc_reset(db,monkeypatch):
    # Jump the wall clock only when a worker asks to sleep to midnight.
    now = [172799.]
    monkeypatch.setattr(controller,"time",SimpleNamespace(time=lambda:now[0]))
    original = asyncio.wait_for
    sleeps = []
    async def jump(awaitable,timeout):
        if 1 <= timeout < 2:
            sleeps.append(timeout)
            awaitable.close()
            now[0] += timeout
            raise TimeoutError
        return await original(awaitable,timeout)
    monkeypatch.setattr(asyncio,"wait_for",jump)
    class Provider:
        days = []
        def refresh(self):
            self.checked=now[0]
            self.days.append(store.utc_day(self.checked))
        def ready(self,t):
            assert self.days[-1]==store.utc_day(t)
            return 0
        def infer(self,body):
            return json.dumps(dict(kind="hypothesis",text="Inspect both fee endpoints.",refs=[1])),22
    gate=Provider()
    store.initialize(db,ARM,1,20000)
    asyncio.run(controller.run(db,args(n=1,turns=1),gate))
    assert sleeps == [1.5]
    assert gate.days == ["1970-01-02","1970-01-03"]
    assert tuple(db.execute("SELECT day,status,charged FROM calls").fetchone())==("1970-01-03","done",22)


def test_controller_stops_on_provider_failure(db):
    import time
    class Provider:
        def refresh(self):
            self.checked=time.time()
        def ready(self,t):
            return 0
        def infer(self,body):
            raise RuntimeError("provider HTTP 401")
    store.initialize(db,ARM,2,50000)
    with pytest.raises(RuntimeError,match="401"):
        asyncio.run(controller.run(db,args(),Provider()))
    assert db.execute("SELECT count(*) FROM calls").fetchone()[0] == 1
    store.recover(db)
    assert db.execute("SELECT status FROM calls").fetchone()[0]=="uncertain"


@pytest.mark.parametrize("cell,cost",[(16,0),(26,1)])
def test_matches_first_controller_in_frozen_production_stream(monkeypatch,cell,cost):
    from itertools import islice
    from research_swarm import evaluator
    from agentonomics.stress_stream import encode

    path=store.ROOT/"artifacts/final-deferred-2026-12-24/events/000"/f"{cell}.stress.gz"
    recorded=islice((r for r in iter_logs(path) if r["controller"]=="org-1"),ROUND_COUNT)
    monkeypatch.setattr(evaluator,"NAMESPACE","production")
    replay=trajectory(Design("organization","C4",0,cost),0)
    assert [encode(r) for r in replay] == [encode(r) for r in recorded]
