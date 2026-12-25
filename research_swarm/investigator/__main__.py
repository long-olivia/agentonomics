"""Versioned researcher workflow backed by the shared Agentonomics billing ledger."""
import argparse
import asyncio
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time

from research_swarm import store
from research_swarm.__main__ import HOME
from research_swarm.live import MAX_DAILY, MODEL, OUTPUT
from . import diagnostic as lab, work
from .replay import replay
from .trace import TracedGate

PROGRAM = """Study trust, autonomous coordination and institutional design using available evidence.
The initial diagnostic asks when reputation and reset costs change cooperation. You choose your
question and may challenge, shelve, or pursue alternatives. Receipts describe actual executions.
Proposals and citations create no new measurements. Return one JSON object with kind, text
(1-600 characters), refs (0-4 visible event IDs). question opens your own investigation; offer
leaves a follow-up open. claim (also renew), release, resolve and abandon require question:<visible ID>.
review needs a citation; hypothesis records an interpretation. search uses text as a literal query
or archive ID and returns matches next turn. wait sleeps until mail arrives. message requires
target:<peer ID> in a collaborative arm. primitive adds semantics and validation (each <=600 chars):
describe a missing capability, its information rules and an independent test. This is a proposal.
submit requires prediction and experiment. An experiment is a JSON object with primitive, control,
treatment, seeds. Every accepted job returns a controller receipt or a failure. You can disagree
without starting a job. Reviews and hypotheses can mark challenges:[cited IDs]. Use optional
question:<visible ID> on reviews, hypotheses, submissions and primitive proposals to link the work. Open questions and receipts can be found via search.
"""
PROFILES={"pilot":("low",OUTPUT),"extended":("medium",2048)}


def body(args,actor,view):
    effort,output=PROFILES[args.profile]
    choices=("Review, hypothesis, question and claim may also include prediction and experiment."
             if args.submission=="combined" else "Only submit accepts prediction and experiment.")
    state={"actor":actor,"population":args.agents,"collaboration":args.arm=="swarm",
           "owned":view["owned"],"records":view["records"]}
    if len(lab.canonical(state).encode()) > 18000:
        for r in state["records"]:
            for key in ("text","prediction","semantics","validation","attempt"):
                value=r["data"].get(key)
                if isinstance(value,str) and len(value.encode())>320:
                    r["data"][key]=value.encode()[:320].decode(errors="ignore")+"…"
    return dict(model=MODEL,reasoning_effort=effort,max_completion_tokens=output,
                response_format={"type":"json_object"},service_tier="default",store=False,
                messages=[{"role":"developer","content":PROGRAM+choices+"\n"+lab.CONTRACT},
                          {"role":"user","content":lab.canonical(state)}])


def fixture(args,actor,view):
    # Transport fixture: branch on delivered evidence. Never used by live investigators.
    records=view["records"]
    refs=[r["id"] for r in records if r["kind"]=="receipt"]
    if refs:
        return dict(kind="review",text="This paired result covers the specified seeds and window.",
                    refs=refs[:1])
    if not view["owned"] and not any(r["kind"] in {"submit","submission","review"} for r in records):
        spec=dict(primitive=lab.PRIMITIVE,control=dict(institution="C4",epsilon=0,K=.2),
                  treatment=dict(institution="C4",epsilon=0,K=.35),seeds=[0,1])
        return dict(kind="question" if args.submission=="combined" else "submit",
                    text="Does a higher reset fee change C4 delivery in the measured window?",
                    refs=[records[0]["id"]],experiment=spec,prediction="Delivery increases at the higher fee.")
    return dict(kind="wait",text="Wait for evidence.",refs=[])


def register(ledger,key,config):
    # Same SQLite database, controller flock, reservation transaction and UTC arithmetic as v1.
    with store.transaction(ledger):
        study=key.rsplit("/",1)[0]+"/"
        for peer in ledger.execute("SELECT * FROM arms WHERE instr(name,?)=1",(study,)):
            if peer["budget"]!=config["budget"] or peer["fingerprint"]!=config["version"]:
                raise ValueError("comparison budget or version mismatch")
            if "single" not in (peer["name"].split("/")[-1],config["arm"]) and peer["agents"]!=config["agents"]:
                raise ValueError("multi-agent populations must match")
        ledger.execute("INSERT OR IGNORE INTO arms VALUES(?,?,?,?)",
                       (key,config["agents"],config["budget"],config["version"]))


def charge(ledger,call,used):
    with store.transaction(ledger):
        row=ledger.execute("SELECT * FROM calls WHERE id=?",(call,)).fetchone()
        if used>row["reserved"]:
            ledger.execute("UPDATE calls SET charged=?,status='overrun' WHERE id=?",(used,call))
        elif row["status"]=="pending":
            ledger.execute("UPDATE calls SET charged=?,status='done' WHERE id=?",(used,call))
        else:
            raise RuntimeError("duplicate settlement")
        day=store.utc_day(time.time())
        if day!=row["day"]:
            ledger.execute("INSERT INTO crossing VALUES(?,?,?)",(call,day,used))
    if used>row["reserved"]:
        raise RuntimeError("provider usage exceeds reservation")


async def run(db,ledger,args,gate=None):
    if gate:
        asyncio.get_running_loop().set_default_executor(ThreadPoolExecutor(max_workers=args.agents+2))
    roster=deque(range(args.agents))
    counts=Counter()
    if gate and args.turns:
        # A finite live calibration cannot regain calls by restarting with the same grant.
        counts.update(dict(ledger.execute("SELECT agent,count(*) FROM calls WHERE arm=? GROUP BY agent",
                                          (args.key,))))
    pending={}
    busy=set()
    job_task=None
    blocked={}
    next_start=0.
    checked=0.

    async def turn(actor,call,view,request):
        trace={}
        try:
            if gate:
                raw,used=await asyncio.to_thread(gate.infer,request,trace)
            else:
                raw=lab.canonical(fixture(args,actor,view))
                used=(len(lab.canonical(request))+len(raw)+3)//4
                trace.update(outcome="fixture",response=dict(choices=[dict(index=0,finish_reason=None,content=raw)],
                                                              usage=dict(estimated_total_tokens=used)))
                await asyncio.sleep(0)
        finally:
            # Before any overrun stop or normalization, so failures and crashes stay visible.
            work.record_response(db,call,actor,trace)
        reserved=ledger.execute("SELECT reserved FROM calls WHERE id=?",(call,)).fetchone()[0]
        if used>reserved:
            charge(ledger,call,used)
        provided=raw
        if args.submission=="separate":
            try:
                action=json.loads(raw)
                if isinstance(action,dict) and action.get("kind")!="submit" and "experiment" in action:
                    raw='{"kind":"combined submission disabled"}'
            except (TypeError,ValueError,RecursionError):
                pass
        work.settle(db,call,actor,raw,view,used,args.arm=="swarm",provided)
        charge(ledger,call,used)

    async def job(row):
        try:
            result=await asyncio.to_thread(lab.isolated,json.loads(row["spec"]))
        except (RuntimeError,OSError,ValueError,TimeoutError,subprocess.TimeoutExpired) as exc:
            work.finish(db,row,error=type(exc).__name__)
        else:
            work.finish(db,row,result)

    try:
        while True:
            for task in list(pending):
                if task.done():
                    actor=pending.pop(task)
                    busy.remove(actor)
                    task.result()
                    counts[actor]+=1
                    blocked.clear()
            if job_task and job_task.done():
                job_task.result()
                job_task=None
            now=time.time()
            if gate and (now-checked>=15 or store.utc_day(now)!=store.utc_day(checked)):
                await asyncio.to_thread(gate.refresh)
                checked=gate.checked
                blocked.clear()
            if not job_task:
                row=db.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY id LIMIT 1").fetchone()
                if row:
                    job_task=asyncio.create_task(job(row))
            can_work=False
            for _ in range(len(roster)):
                actor=roster[0]
                roster.rotate(-1)
                if actor in busy or (args.turns and counts[actor]>=args.turns):
                    continue
                view=work.context(db,actor)
                if view is None:
                    continue
                can_work=True
                if actor in blocked or (gate and time.monotonic()<next_start):
                    continue
                if args.archive=="suggest":
                    row=db.execute("SELECT * FROM events WHERE kind='receipt' AND audience IN (-1,?) ORDER BY id DESC LIMIT 1",
                                   (actor,)).fetchone()
                    if row and row["id"] not in [r["id"] for r in view["records"]]:
                        item=work.packed(row)
                        item["data"]=lab.brief(item["data"])
                        view["records"].append(item)
                request=body(args,actor,view)
                amount=sum(len(m["content"].encode()) for m in request["messages"])+512+request["max_completion_tokens"]
                if amount>24000 or (gate and shutil.disk_usage(HOME).free<128*1024**2):
                    raise RuntimeError("admission resource limit")
                now=time.time()
                external=gate.ready(now) if gate else 0
                if gate and now%86400>=86280:
                    blocked[actor]="daily"
                    continue
                seen=[r["id"] for r in view["records"]]
                call=store.reserve(ledger,args.key,actor,amount,args.daily_cap,external,seen,view["cursor"],now)
                if isinstance(call,str):
                    blocked[actor]=call
                    continue
                work.event(db,"exposure",actor,actor,{"call":call,"shown":seen,"request":request})
                task=asyncio.create_task(turn(actor,call,view,request))
                pending[task]=actor
                busy.add(actor)
                next_start=time.monotonic()+.25
                if gate:
                    break
            if not pending and not job_task:
                if (not can_work and args.turns) or (blocked and set(blocked.values())=={"lifetime"}):
                    break
                if not gate and blocked:
                    break
            outstanding=set(pending)
            if job_task:
                outstanding.add(job_task)
            if outstanding:
                await asyncio.wait(outstanding,timeout=.25,return_when=asyncio.FIRST_COMPLETED)
            else:
                await asyncio.sleep(1 if can_work else 2)
    finally:
        # Already-issued calls may settle. No more admissions after a failure.
        await asyncio.gather(*pending, *([job_task] if job_task else []), return_exceptions=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("command",choices=["run","report","correct","replay","manifest"],nargs="?",default="run")
    p.add_argument("--study",default="diagnostic")
    p.add_argument("--arm",choices=["swarm","independent","single"],default="swarm")
    p.add_argument("--profile",choices=PROFILES,default="pilot")
    p.add_argument("--archive",choices=["on-demand","suggest"],default="on-demand")
    p.add_argument("--submission",choices=["combined","separate"],default="combined")
    p.add_argument("--agents",type=int)
    p.add_argument("--turns",type=int,default=4,help="per identity; 0 continues until budget or stop")
    p.add_argument("--budget",type=int,default=100000)
    p.add_argument("--daily-cap",type=int,default=MAX_DAILY)
    p.add_argument("--live",action="store_true")
    p.add_argument("--target",type=int)
    p.add_argument("--old",type=int)
    p.add_argument("--text")
    args=p.parse_args()
    os.umask(0o077)
    directory=HOME/"investigator"
    directory.mkdir(parents=True,exist_ok=True)
    if args.command=="replay":
        print(json.dumps(replay(HOME/"baselines/pilot2/live.sqlite",directory/"pilot2-replay-v1.sqlite")))
        return
    if args.agents is None:
        args.agents=1 if args.arm=="single" else 2
    if (not re.fullmatch("[a-z0-9-]{1,40}",args.study) or not 1<=args.agents<=100 or
        (args.arm=="single" and args.agents!=1) or args.turns<0 or args.budget<=0 or not 0<args.daily_cap<=MAX_DAILY):
        p.error("invalid study limits")
    config={k:getattr(args,k) for k in ("study","arm","agents","profile","submission","archive","budget")}
    config.update(version=work.fingerprint(),model=MODEL)
    if args.command=="manifest":
        print(json.dumps({"workflow":config,"turns":args.turns},indent=2))
        return
    mode="live" if args.live else "mock"
    args.key=f"investigator/{args.study}/{args.arm}"
    target=directory/f"{mode}-{args.study}-{args.arm}.sqlite"
    if args.command!="run" and not target.is_file():
        p.error("unknown study")
    db=work.connect(target)
    try:
        if args.command=="correct":
            with store.transaction(db):
                recipient=db.execute("SELECT 1 FROM actors WHERE id=?",(args.target,)).fetchone()
                old=db.execute("SELECT * FROM events WHERE id=? AND audience IN (-1,?)",(args.old,args.target)).fetchone()
                if not recipient or not old or old["kind"] not in work.SCIENTIFIC:
                    p.error("unknown recipient or inaccessible evidence")
                print(work.event(db,"revision",-1,args.target,dict(text=work.bounded(args.text,600),
                      supersedes=args.old),roots=[f"revision:{args.old}:{lab.digest(args.text)}"]))
        elif args.command=="run":
            with (HOME/(mode+".lock")).open("a") as lock:
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                ledger=store.connect(HOME/(mode+".sqlite"))
                try:
                    store.recover(ledger)
                    gate=None
                    if args.live:
                        stopped=ledger.execute("SELECT coalesce(max(ts),0) FROM events WHERE kind IN ('halt','uncertain')").fetchone()[0]
                        gate=TracedGate(directory/"authorization.json",args,stopped)
                        if gate.initial.get("workflow")!=config or gate.initial.get("turns")!=args.turns:
                            raise ValueError("investigator grant scope mismatch")
                    work.initialize(db,config)
                    register(ledger,args.key,config)
                    try:
                        asyncio.run(run(db,ledger,args,gate))
                    except BaseException as exc:
                        store.event(ledger,args.key,-1,"halt",{"reason":type(exc).__name__})
                        raise
                finally:
                    ledger.close()
        print(json.dumps(work.report(db) if args.command=="report" else work.summary(db)))
    finally:
        db.close()


if __name__=="__main__":
    main()
