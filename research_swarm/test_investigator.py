"""Offline investigator contracts. Provider tests use a fake gate and private temp ledger."""
import asyncio
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import time
from types import SimpleNamespace

import pytest

from research_swarm import store
from research_swarm.evaluator import Design,evaluate
from research_swarm.investigator import diagnostic as lab, work
from research_swarm.investigator import __main__ as engine
from research_swarm.investigator.replay import BASELINE_SHA,replay

SPEC=dict(primitive=lab.PRIMITIVE,control=dict(institution="C4",epsilon=0,K=.2),
          treatment=dict(institution="C4",epsilon=0,K=.35),seeds=[0,1])


def settings(**kw):
    base=dict(study="test",agents=2,budget=200000,profile="pilot",submission="combined",archive="on-demand",
              arm="swarm",model=engine.MODEL,version="test-version")
    return dict(base,**kw)


@pytest.fixture
def db(tmp_path):
    c=work.connect(tmp_path/"science")
    work.initialize(c,settings())
    yield c
    c.close()


def turn(db,actor,kind,refs=None,shared=True,**fields):
    view=work.context(db,actor)
    action=dict(kind=kind,text=fields.pop("text","A research note."),refs=refs or [],**fields)
    call=db.execute("SELECT count(*)+1 FROM turns").fetchone()[0]
    work.settle(db,call,actor,json.dumps(action),view,10,shared)
    return db.execute("SELECT e.* FROM turns t JOIN events e ON e.id=t.action WHERE call=?",(call,)).fetchone()


def test_comparison_and_overlap(db):
    a=turn(db,0,"review",[1],experiment=SPEC,prediction="Q rises")
    b=turn(db,1,"hypothesis",[1],experiment=dict(SPEC,seeds=[1,0]),prediction="Q falls")
    assert (a["kind"],b["kind"])==("review","hypothesis")
    assert work.summary(db)["jobs"]=={"queued":1}
    job=db.execute("SELECT * FROM jobs").fetchone()
    measured=lab.isolated(SPEC)
    for side in ["control","treatment"]:
        old=evaluate(Design("organization",**SPEC[side]))
        assert [p[side]["Q"] for p in measured["pairs"]]==[s["Q"] for s in old["samples"]]
    assert measured["mean_difference"]["welfare"]==pytest.approx(1)
    work.finish(db,job,measured)
    work.finish(db,job,measured)
    for i in (0,1):
        view=work.context(db,i)
        receipt=next(r for r in view["records"] if r["kind"]=="receipt")
        turn(db,i,"review",[receipt["id"]],challenges=[receipt["id"]])
    turn(db,0,"review",[1],experiment=SPEC,prediction="repeat")
    assert work.summary(db)["jobs"]=={"done":1}
    assert work.summary(db)["events"]["delivery"]==3
    assert work.summary(db)["paired_shock_families"]==2
    refs=db.execute("SELECT roots FROM events WHERE kind='receipt'").fetchone()[0]
    assert len(json.loads(refs))==6
    turn(db,1,"submit",experiment=dict(SPEC,seeds=[2,3]),prediction="generalizes")
    assert work.summary(db)["jobs"]=={"done":1,"queued":1}


def test_owned_followup_disagreement_and_handoff(db):
    q=turn(db,0,"offer")["id"]
    assert turn(db,1,"claim",question=q)["kind"]=="claim"
    assert turn(db,0,"claim",question=q)["kind"]=="rejected"
    assert turn(db,1,"review",[q],question=q,challenges=[q],experiment=SPEC,prediction="uncertain")["kind"]=="review"
    job=db.execute("SELECT * FROM jobs").fetchone()
    work.finish(db,job,error="timeout")
    for i in (0,1):
        assert any(r["kind"]=="failed" for r in work.context(db,i)["records"])
    assert turn(db,1,"release",question=q)["kind"]=="release"
    assert turn(db,0,"claim",question=q)["kind"]=="claim"
    db.execute("UPDATE questions SET expires=0 WHERE id=?",(q,))
    turn(db,1,"search",text=str(q))
    assert turn(db,1,"claim",question=q)["kind"]=="claim"
    assert turn(db,1,"abandon",question=q)["kind"]=="abandon"


def test_visibility_archive_and_sleep(db):
    old=1
    revision=work.event(db,"revision",-1,0,dict(text="targeted correction",supersedes=old),roots=["new"])
    assert not work.search(db,1,"targeted")
    assert revision not in [r["id"] for r in work.context(db,1)["records"]]
    turn(db,0,"hypothesis",refs=[revision],text="Private premise",shared=False)
    assert not work.search(db,1,"Private premise")
    assert turn(db,1,"review",[revision])["kind"]=="rejected"
    assert turn(db,0,"message",shared=False,target=1)["kind"]=="rejected"
    archived=work.search(db,0,"Twenty organizations")[0]
    assert archived not in [r["id"] for r in work.context(db,0)["records"]]
    turn(db,0,"search",text="Twenty organizations")
    assert archived in [r["id"] for r in work.context(db,0)["records"]]
    turn(db,0,"wait")
    assert work.context(db,0) is None
    turn(db,1,"message",target=0)
    assert work.context(db,0) is not None


def test_unsupported_primitive_and_repeated_reviews(db):
    a=turn(db,0,"primitive",text="Delayed clearing",semantics="Orders reserve one unit until clearing",
           validation="Compare two competing orders with an exhaustive state oracle.")
    assert a["kind"]=="primitive"
    assert turn(db,0,"review",[1],experiment=dict(SPEC,primitive="exec"),prediction="x")["kind"]=="declined"
    for _ in range(200):
        turn(db,0,"review",[1],text="Needs independent replication.")
    report=work.report(db)
    repeats=[r for r in report["archive"] if r.get("exact_repeat_of")]
    assert len(repeats)==199 and report["paired_shock_families"]==0 and not report["jobs"]
    assert not [r for r in report["archive"] if r["kind"]=="receipt"]


def test_frozen_replay(tmp_path):
    path=engine.HOME/"baselines/pilot2/live.sqlite"
    if not path.exists():
        pytest.skip("private Pilot 2 snapshot absent on this checkout")
    before=sha256(path.read_bytes()).hexdigest()
    target=tmp_path/"replay"
    r=replay(path,target)
    assert replay(path,target)==r
    assert r["events"]==dict(dispatch=200,hypothesis=8,proposal=1,receipt=1,rejected=1,review=190,source=1)
    assert r["paired_shock_families"]==2 and r["accounted_tokens"]==289355
    c=work.connect(target)
    records=work.report(c)["archive"]
    c.close()
    assert {x["kind"] for x in records if x["data"]["original_event"]==48}=={"proposal","receipt"}
    assert sum(bool(x.get("exact_repeat_of")) for x in records if x["kind"]=="review")==5
    assert before==sha256(path.read_bytes()).hexdigest()==BASELINE_SHA


@pytest.mark.parametrize("arm,n",[("single",1),("independent",2),("swarm",100)])
def test_scheduler_and_checkpoint(tmp_path,arm,n,monkeypatch):
    config=settings(arm=arm,agents=n,budget=3000000)
    args=SimpleNamespace(**config,turns=3,daily_cap=7000000,key="investigator/test/"+arm)
    path=tmp_path/"science"
    db=work.connect(path)
    ledger=store.connect(tmp_path/"billing")
    work.initialize(db,config)
    engine.register(ledger,args.key,config)
    monkeypatch.setattr(engine.TracedGate,"infer",lambda *a:pytest.fail("network"))
    asyncio.run(engine.run(db,ledger,args))
    db.close()
    db=work.connect(path)
    work.initialize(db,config)
    assert work.summary(db)["jobs"]=={"done":n if arm=="independent" else 1}
    assert db.execute("SELECT count(DISTINCT actor) FROM turns").fetchone()[0]==n
    assert ledger.execute("SELECT sum(charged) FROM calls").fetchone()[0]==work.summary(db)["accounted_tokens"]
    if arm=="independent":
        for receipt in db.execute("SELECT id,audience FROM events WHERE kind='receipt'"):
            assert receipt["id"] not in work.search(db,1-receipt["audience"],str(receipt["id"]))
    with pytest.raises(ValueError):
        work.initialize(db,dict(config,profile="extended"))
    db.close()
    ledger.close()


def test_concurrent_legacy_and_versioned_admission(tmp_path):
    path=tmp_path/"billing"
    c=store.connect(path)
    store.initialize(c,"old/swarm",2,20000)
    engine.register(c,"investigator/new/swarm",settings(budget=20000))
    c.close()
    def attempt(key):
        db=store.connect(path)
        try:
            return store.reserve(db,key,0,9000,10000,0,[],0,100)
        finally:
            db.close()
    with ThreadPoolExecutor(2) as pool:
        result=list(pool.map(attempt,["old/swarm","investigator/new/swarm"]))
    assert result.count("daily")==1
    db=store.connect(path)
    store.recover(db)
    assert db.execute("SELECT charged,status FROM calls").fetchone()[:]==(9000,"uncertain")
    db.close()


def test_profile_is_independent_of_workflow(db):
    args=SimpleNamespace(**settings())
    v=work.context(db,0)
    pilot=engine.body(args,0,v)
    args.submission="separate"
    other=engine.body(args,0,v)
    assert pilot["reasoning_effort"]==other["reasoning_effort"]=="low"
    assert pilot["max_completion_tokens"]==other["max_completion_tokens"]==768
    args.profile="extended"
    extended=engine.body(args,0,v)
    assert extended["messages"]==other["messages"] and extended["max_completion_tokens"]==2048


def test_recovery_between_scientific_commit_and_billing(tmp_path):
    config=settings()
    study=tmp_path/"science"
    budget=tmp_path/"ledger"
    db=work.connect(study)
    ledger=store.connect(budget)
    work.initialize(db,config)
    key="investigator/test/swarm"
    engine.register(ledger,key,config)
    v=work.context(db,0)
    call=store.reserve(ledger,key,0,10000,100000,0,[1],0,time.time())
    raw=dict(kind="question",text="Does C4 recover?",refs=[1],experiment=SPEC,prediction="Q rises")
    work.settle(db,call,0,json.dumps(raw),v,800,True)
    db.close()
    ledger.close()
    db=work.connect(study)
    ledger=store.connect(budget)
    store.recover(ledger)
    assert ledger.execute("SELECT charged,status FROM calls").fetchone()[:]==(10000,"uncertain")
    row=db.execute("SELECT * FROM jobs").fetchone()
    work.finish(db,row,lab.isolated(SPEC))
    with pytest.raises(sqlite3.IntegrityError):
        work.settle(db,call,0,json.dumps(raw),v,800,True)
    assert work.summary(db)["events"]["submission"]==1
    assert work.summary(db)["events"]["receipt"]==1
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("DELETE FROM events")
    db.close()
    ledger.close()


def test_worker_boundary_and_failed_receipt(db,monkeypatch):
    import subprocess
    turn(db,0,"submit",experiment=SPEC,prediction="positive difference")
    row=db.execute("SELECT * FROM jobs").fetchone()
    def timeout(command,**options):
        assert options["env"]=={} and "-IB" in command
        assert options["timeout"]<=30 and not options.get("shell")
        assert json.loads(options["input"])==SPEC
        raise subprocess.TimeoutExpired(command,30)
    monkeypatch.setattr(subprocess,"run",timeout)
    with pytest.raises(subprocess.TimeoutExpired):
        lab.isolated(SPEC)
    work.finish(db,row,error="TimeoutExpired")
    assert work.summary(db)["paired_shock_families"]==0
    assert any(r["kind"]=="failed" for r in work.context(db,0)["records"])


def test_live_driver_requires_monitor_and_stops_on_failure(tmp_path,monkeypatch):
    ledger=store.connect(tmp_path/"ledger")
    db=work.connect(tmp_path/"science")
    config=settings()
    args=SimpleNamespace(**config,key="investigator/test/swarm",turns=20,daily_cap=100000)
    engine.register(ledger,args.key,config)
    work.initialize(db,config)
    monkeypatch.setattr(engine,"HOME",tmp_path)
    class Provider:
        checked=0
        def refresh(self):
            self.checked=time.time()
        def ready(self,now):
            assert self.checked
            return 0
        def infer(self,request,trace):
            assert request["max_completion_tokens"]==768
            trace.update(outcome="unavailable",error="RuntimeError: provider authorization revoked")
            raise RuntimeError("provider authorization revoked")
    with pytest.raises(RuntimeError,match="revoked"):
        asyncio.run(engine.run(db,ledger,args,Provider()))
    assert ledger.execute("SELECT count(*) FROM calls").fetchone()[0]==1
    assert work.summary(db)["accounted_tokens"]==0
    (r,)=work.responses(db)
    assert (r["outcome"],r["validation"])==("unavailable",None) and "revoked" in r["trace"]["error"]
    store.recover(ledger)
    assert ledger.execute("SELECT status FROM calls").fetchone()[0]=="uncertain"
    db.close()
    ledger.close()


def test_full_receipt_is_retrievable(db):
    turn(db,0,"submit",experiment=SPEC,prediction="positive")
    job=db.execute("SELECT * FROM jobs").fetchone()
    work.finish(db,job,lab.isolated(SPEC))
    receipt,=work.search(db,0,"receipt")
    assert "pairs" not in next(r for r in work.context(db,0)["records"] if r["id"]==receipt)["data"]
    turn(db,0,"search",text=str(receipt))
    full=next(r for r in work.context(db,0)["records"] if r["id"]==receipt)
    assert len(full["data"]["pairs"])==2


def test_replay_correction_challenge_vs_citation(db):
    work.event(db,"revision",-1,0,{"text":"Narrow the scope.","supersedes":1},roots=["revision:new"])
    view=work.context(db,0)
    shown=[r["id"] for r in view["records"]]
    work.event(db,"exposure",0,0,{"call":5,"shown":shown})
    challenge=turn(db,0,"review",[1],challenges=[1])
    props=work.report(db)["revision_citations"]
    report=next(iter(props.values()))
    assert report["downstream"]==[{"event":challenge["id"],"challenged_refs":[1],"after_direct_exposure":True}]
    assert set(report["first_direct_exposure"])=={0}


def test_finite_live_calibration_cannot_restart_its_call_allowance(tmp_path,monkeypatch):
    cfg=settings(agents=1,arm="single")
    args=SimpleNamespace(**cfg,key="investigator/test/single",turns=1,daily_cap=100000)
    ledger=store.connect(tmp_path/"ledger")
    db=work.connect(tmp_path/"study")
    work.initialize(db,cfg)
    engine.register(ledger,args.key,cfg)
    monkeypatch.setattr(engine,"HOME",tmp_path)
    class Provider:
        def refresh(self):
            self.checked=time.time()
        def ready(self,now):
            return 0
        def infer(self,request,trace):
            return json.dumps(dict(kind="hypothesis",text="A",refs=[])),640
    asyncio.run(engine.run(db,ledger,args,Provider()))
    asyncio.run(engine.run(db,ledger,args,Provider()))
    assert ledger.execute("SELECT count(*),sum(charged) FROM calls").fetchone()[:]==(1,640)
    ledger.close()
    db.close()


def test_stale_simultaneous_claims_have_one_owner(tmp_path):
    path=tmp_path/"study"
    db=work.connect(path)
    work.initialize(db,settings(agents=3))
    q=turn(db,0,"offer")["id"]
    views={i:work.context(db,i) for i in (1,2)}
    def attempt(i):
        c=work.connect(path)
        try:
            action=dict(kind="claim",text="Investigating",refs=[],question=q)
            work.settle(c,100+i,i,json.dumps(action),views[i],10,True)
        finally:
            c.close()
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(attempt,[1,2]))
    assert work.summary(db)["events"]["claim"]==1
    assert work.summary(db)["events"]["rejected"]==1
    assert work.summary(db)["questions"][0]["owner"] in (1,2)
    db.close()


# --- Response trace preservation (no provider traffic; fake HTTP layer) ---------------------

KEY="sk-proj-FAKE-0123456789abcdef"
ADMIN="sk-admin-FAKE-0123456789abcdef"


def completion(content,finish="stop",**extra):
    usage=dict(prompt_tokens=500,completion_tokens=140,total_tokens=640,
               prompt_tokens_details=dict(cached_tokens=0),
               completion_tokens_details=dict(reasoning_tokens=64))
    return dict(id="chatcmpl-test",object="chat.completion",created=1,model=engine.MODEL,
                system_fingerprint="fp_test",service_tier="default",usage=usage,
                choices=[dict(index=0,finish_reason=finish,message=dict(role="assistant",content=content,refusal=None))],
                **extra)


def traced(monkeypatch,tmp_path,replies):
    from research_swarm import live
    from research_swarm.investigator import trace as tracing
    monkeypatch.setenv("OPENAI_API_KEY",KEY)
    monkeypatch.setenv("OPENAI_ADMIN_KEY",ADMIN)
    monkeypatch.setenv("OPENAI_ORG_ID","org-FAKEORGANIZATION")
    monkeypatch.setenv("OPENAI_PROJECT_ID","proj_FAKEPROJECT")
    sent=[]
    def fake(path,key,org,project=None,body=None):
        assert path=="chat/completions" and key==KEY
        sent.append(body)
        reply=replies.pop(0)
        if isinstance(reply,Exception):
            raise reply
        return reply
    monkeypatch.setattr(live,"request",fake)
    class Gate(tracing.TracedGate):
        def __init__(self):
            self.key,self.org,self.project=KEY,"org-FAKEORGANIZATION","proj_FAKEPROJECT"
            self.checked=0
        def refresh(self):
            self.checked=time.time()
        def ready(self,now):
            return 0
    monkeypatch.setattr(engine,"HOME",tmp_path)
    return Gate(),sent


def live_study(tmp_path,submission,agents=1,turns=1):
    cfg=settings(agents=agents,arm="single" if agents==1 else "swarm",submission=submission)
    args=SimpleNamespace(**cfg,key=f"investigator/test/{cfg['arm']}",turns=turns,daily_cap=100000)
    ledger=store.connect(tmp_path/"ledger")
    db=work.connect(tmp_path/"study")
    work.initialize(db,cfg)
    engine.register(ledger,args.key,cfg)
    return args,ledger,db


def secrets_absent(db,tmp_path):
    dump="\n".join(db.iterdump())
    for secret in (KEY,ADMIN,"org-FAKEORGANIZATION","proj_FAKEPROJECT","Authorization","Bearer"):
        assert secret not in dump


def test_separate_condition_preserves_original_reply_before_rewrite(tmp_path,monkeypatch):
    original=json.dumps(dict(kind="review",text="Test the fee.",refs=[1],experiment=SPEC,prediction="Q rises"))
    leak=completion(original,headers={"Authorization":"Bearer "+KEY},api_key=KEY)
    gate,sent=traced(monkeypatch,tmp_path,[leak])
    args,ledger,db=live_study(tmp_path,"separate")
    asyncio.run(engine.run(db,ledger,args,gate))
    (r,)=work.responses(db)
    assert r["outcome"]=="valid_receipt" and r["finish_reason"]=="stop"
    assert r["trace"]["response"]["choices"][0]["content"]==original
    assert r["trace"]["response"]["usage"]["completion_tokens_details"]=={"reasoning_tokens":64}
    assert "headers" not in r["trace"]["response"] and "api_key" not in r["trace"]["response"]
    v=r["validation"]
    assert v["status"]=="rejected" and "unknown action" in v["reason"]
    assert v["normalized"]=='{"kind":"combined submission disabled"}'
    assert work.summary(db)["jobs"]=={}
    assert ledger.execute("SELECT charged,status FROM calls").fetchone()[:]==(640,"done")
    exposure=db.execute("SELECT body FROM events WHERE kind='exposure'").fetchone()[0]
    assert json.loads(exposure)["call"]==r["call"]
    assert "responses" in work.report(db)
    secrets_absent(db,tmp_path)
    ledger.close(); db.close()


@pytest.mark.parametrize("content,finish,reason",[
    ('{"kind":"review","text":"trunc',"length","JSONDecodeError"),
    (None,"content_filter","TypeError"),
])
def test_malformed_and_truncated_replies_are_kept_verbatim(tmp_path,monkeypatch,content,finish,reason):
    gate,_=traced(monkeypatch,tmp_path,[completion(content,finish)])
    args,ledger,db=live_study(tmp_path,"combined")
    asyncio.run(engine.run(db,ledger,args,gate))
    (r,)=work.responses(db)
    assert r["finish_reason"]==finish and r["trace"]["response"]["choices"][0]["content"]==content
    assert r["validation"]["status"]=="rejected" and r["validation"]["reason"].startswith(reason)
    assert r["validation"]["normalized"] is None
    ledger.close(); db.close()


def test_combined_condition_accepts_and_links_action(tmp_path,monkeypatch):
    reply=json.dumps(dict(kind="question",text="Does C4 recover?",refs=[1],experiment=SPEC,prediction="Q rises"))
    gate,_=traced(monkeypatch,tmp_path,[completion(reply)])
    args,ledger,db=live_study(tmp_path,"combined")
    asyncio.run(engine.run(db,ledger,args,gate))
    (r,)=work.responses(db)
    turn_row=db.execute("SELECT action FROM turns WHERE call=?",(r["call"],)).fetchone()
    assert r["validation"]==dict(status="accepted",reason=None,action=turn_row[0],normalized=None)
    assert work.summary(db)["jobs"]=={"done":1}
    ledger.close(); db.close()


def test_provider_error_and_bad_receipt_are_recorded_without_secrets(tmp_path,monkeypatch):
    gate,_=traced(monkeypatch,tmp_path,[RuntimeError("provider HTTP 429 "+KEY)])
    args,ledger,db=live_study(tmp_path,"combined")
    with pytest.raises(RuntimeError,match="429"):
        asyncio.run(engine.run(db,ledger,args,gate))
    (r,)=work.responses(db)
    assert r["outcome"]=="unavailable" and r["validation"] is None and "[redacted]" in r["trace"]["error"]
    secrets_absent(db,tmp_path)
    ledger.close(); db.close()
    for f in tmp_path.glob("study*"): f.unlink()
    for f in tmp_path.glob("ledger*"): f.unlink()
    bad=completion('{"kind":"wait","text":"w","refs":[]}')
    bad["usage"]["total_tokens"]=1
    gate,_=traced(monkeypatch,tmp_path,[bad])
    args,ledger,db=live_study(tmp_path,"combined")
    with pytest.raises(ValueError,match="incomplete token receipt"):
        asyncio.run(engine.run(db,ledger,args,gate))
    (r,)=work.responses(db)
    assert r["outcome"]=="invalid_receipt" and r["trace"]["response"]["usage"]["total_tokens"]==1
    store.recover(ledger)
    assert ledger.execute("SELECT status FROM calls").fetchone()[0]=="uncertain"
    ledger.close(); db.close()


def test_traced_gate_matches_legacy_acceptance(monkeypatch,tmp_path):
    from research_swarm import live
    cases=[completion("{}"),dict(completion("{}"),model="other"),
           dict(completion("{}"),usage=dict(prompt_tokens=1,completion_tokens=1,total_tokens=3))]
    for case in cases:
        outcomes=[]
        for cls in ("legacy","traced"):
            gate,_=traced(monkeypatch,tmp_path,[json.loads(json.dumps(case))])
            call=(lambda b:live.Gate.infer(gate,b)) if cls=="legacy" else gate.infer
            try:
                outcomes.append(call({}))
            except Exception as exc:
                outcomes.append((type(exc),str(exc)))
        assert outcomes[0]==outcomes[1]


def test_trace_survives_crash_before_settlement_and_restart(tmp_path,monkeypatch):
    reply=json.dumps(dict(kind="hypothesis",text="A",refs=[]))
    gate,_=traced(monkeypatch,tmp_path,[completion(reply),completion(reply)])
    args,ledger,db=live_study(tmp_path,"combined",turns=2)
    def crash(*a,**k):
        raise KeyboardInterrupt
    monkeypatch.setattr(work,"settle",crash)
    with pytest.raises(KeyboardInterrupt):
        asyncio.run(engine.run(db,ledger,args,gate))
    ledger.close(); db.close()
    monkeypatch.undo()
    gate,_=traced(monkeypatch,tmp_path,[completion(reply)])
    ledger=store.connect(tmp_path/"ledger"); db=work.connect(tmp_path/"study")
    store.recover(ledger)
    asyncio.run(engine.run(db,ledger,args,gate))
    first,second=work.responses(db)
    assert first["outcome"]=="valid_receipt" and first["validation"] is None
    assert second["validation"]["status"]=="accepted"
    assert [r[0] for r in ledger.execute("SELECT status FROM calls ORDER BY id")]==["uncertain","done"]
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("DELETE FROM responses")
    ledger.close(); db.close()
