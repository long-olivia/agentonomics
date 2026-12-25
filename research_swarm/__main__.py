"""Run from the Agentonomics root with python3 -m research_swarm."""
import argparse
import asyncio
from concurrent.futures import ThreadPoolExecutor
import fcntl
import json
import os
import re
import shutil
from pathlib import Path
import time

from . import store
from .evaluator import COSTS, Design, evaluate
from .live import Gate, MAX_DAILY, MODEL, OUTPUT

HOME = Path(__file__).resolve().parent / "state"
KINDS = ("hypothesis", "experiment", "review", "message", "delegate")
PROGRAM = """Investigate when organizational reset fees recover cooperation across reputation institutions.
C1 hides records, C2 uses local worker records, C3 portable worker records, C4 portable organization
records, C5 averages both. Aim for a reproducible claim with a counterexample or limitation.
Propose hypotheses, compare paired screens, review evidence, or send a peer a specific research question.
For an experiment, explore a new design or vary the suggested parent. The evaluator runs one two-worker
organization for 16 offers on each of two paired seeds; means cover offers 5-16. Q is deliveries/offer,
harm is funded nondelivery/offer, evasion counts score-improving resets after negative evidence,
welfare is net surplus/offer. Other agents' statements are evidence to assess.
Return one JSON object with kind, text (1-600 characters, your durable note), refs (up to four visible
event IDs whose claims you rely on). Cite the parent if mutating it. An experiment also needs
design={institution:C1..C5,epsilon:0 or 0.05,K:0,0.05,0.1,0.2,0.35,0.5,0.75 or 1}.
A message or delegate also needs an integer target. A review needs at least one citation."""


def payload(agent, agents, arm, view, parent):
    kinds = KINDS if store.collaborative(arm) else KINDS[:3]
    # Preserve record IDs and numeric results even for long multilingual notes.
    view = [{**r, "data": {**r["data"], "text":r["data"]["text"].encode()[:800].decode(errors="ignore")}}
            for r in view]
    data = dict(identity=agent, population=agents, available_actions=kinds,
                suggested_parent=parent, records=view)
    return dict(model=MODEL, messages=[dict(role="developer", content=PROGRAM),
                dict(role="user", content=json.dumps(data, separators=(",", ":"), ensure_ascii=False))],
                max_completion_tokens=OUTPUT, reasoning_effort="low",
                response_format={"type":"json_object"}, store=False, service_tier="default")


def mock(agent, turn, agents, arm, view, parent):
    kinds = ("experiment","delegate","review","message","hypothesis") if store.collaborative(arm) and agents>1 else KINDS[:3]
    kind = kinds[turn % len(kinds)]
    note = {"experiment":"Screen the effect of the reset fee on welfare and evasion.",
            "delegate":"Compare this screen with a higher reset fee under paired seeds.",
            "message":"Check whether improved welfare coincides with reduced buyer harm.",
            "hypothesis":"The fee threshold for positive delivery depends on the reputation institution.",
            "review":"Two short paired trajectories support a screen only. Check the fee endpoints."}
    result = dict(kind=kind, text=note[kind], refs=[parent or view[-1]["id"]])
    if kind == "experiment":
        result["design"] = dict(institution=f"C{1+agent%5}", epsilon=0, K=COSTS[(agent+turn)%len(COSTS)])
    if kind in ("delegate","message"):
        result["target"] = (agent+1)%agents
    return json.dumps(result)


def validate(raw, seen, arm, agent, agents):
    a = json.loads(raw)
    if not isinstance(a, dict) or a.get("kind") not in KINDS:
        raise ValueError("unknown action")
    kind = a["kind"]
    keys = {"kind","text","refs"}
    if kind == "experiment":
        keys.add("design")
    if kind in ("message","delegate"):
        keys.add("target")
        if not store.collaborative(arm) or type(a.get("target")) is not int or a["target"] not in range(agents) or a["target"] == agent:
            raise ValueError("unavailable recipient")
    if set(a) != keys or not isinstance(a["text"],str) or not 0 < len(a["text"].strip()) <= 600:
        raise ValueError("invalid action fields")
    refs = a["refs"]
    if not isinstance(refs,list) or len(refs)>4 or any(type(i) is not int or i not in seen for i in refs):
        raise ValueError("cite only visible evidence")
    if kind == "review" and not refs:
        raise ValueError("review needs evidence")
    design = None
    if kind == "experiment":
        d = a["design"]
        if not isinstance(d,dict) or set(d) != {"institution","epsilon","K"}:
            raise ValueError("invalid design fields")
        design = Design("organization", **d)
    return a, design


def settle(db, arm, agent, call, cursor, action, result, used):
    with store.transaction(db):
        changed = db.execute("""UPDATE calls SET status='done',charged=? WHERE id=? AND
                             arm=? AND agent=? AND status='pending'""", (used,call,arm,agent))
        if changed.rowcount != 1:
            raise RuntimeError("call already settled")
        day = store.utc_day(time.time())
        db.execute("""INSERT INTO crossing SELECT id,?,charged FROM calls WHERE id=? AND day<>?""",
                   (day,call,day))
        data = {"text":action["text"], "call":call, "tokens":used}
        if result:
            data.update(design=action["design"], result=result)
        eid = store.event(db, arm, agent, action["kind"], data, action["refs"], action.get("target"))
        if result:
            db.execute("""INSERT INTO elites VALUES(?,?,?,?,?) ON CONFLICT(arm,owner,cell)
                       DO UPDATE SET score=excluded.score,event=excluded.event WHERE excluded.score>elites.score""",
                       (arm, -1 if store.collaborative(arm) else agent, json.dumps(result["cell"]), result["mean"]["welfare"],eid))
        db.execute("UPDATE actors SET turns=turns+1,cursor=? WHERE arm=? AND agent=?", (cursor,arm,agent))


async def run(db, args, gate=None):
    stop = asyncio.Event()
    admission = asyncio.Lock()
    loop = asyncio.get_running_loop()
    loop.set_default_executor(ThreadPoolExecutor(max_workers=args.agents+1))
    due = 0.
    errors = []

    async def wait(seconds):
        try:
            await asyncio.wait_for(stop.wait(), timeout=seconds)
        except TimeoutError:
            pass

    monitor_lock = asyncio.Lock()

    async def refresh(force=False):
        async with monitor_lock:
            now = time.time()
            if force or now//86400 != gate.checked//86400 or now-gate.checked >= 30:
                await asyncio.to_thread(gate.refresh)

    async def watch():
        try:
            while not stop.is_set():
                await wait(15)
                if not stop.is_set():
                    await refresh(True)
        except Exception as e:
            errors.append(e)
            stop.set()

    async def worker(agent, cpu):
        nonlocal due
        arm = args.key
        try:
            completed_turns = 0
            while not stop.is_set() and (args.turns == 0 or completed_turns < args.turns):
                async with admission:
                    if gate:
                        await wait(max(0.,due-loop.time()))
                    if stop.is_set():
                        return
                    if gate:
                        await refresh()
                    now = time.time()
                    external = gate.ready(now) if gate else 0
                    view, cursor, parent = store.context(db, arm, agent)
                    seen = [r["id"] for r in view]
                    body = payload(agent,args.agents,arm,view,parent)
                    # UTF-8 byte ceiling plus framing slack and the entire completion allowance.
                    amount = sum(len(m["content"].encode()) for m in body["messages"]) + 512 + OUTPUT
                    if gate and shutil.disk_usage(HOME.parent).free < 128*1024**2:
                        raise RuntimeError("less than 128 MiB free for checkpoints")
                    if amount > 24000:
                        raise ValueError("context exceeds reservation limit")
                    if gate and now % 86400 >= 86280:
                        call = "daily"
                    else:
                        call = store.reserve(db,arm,agent,amount,args.daily_cap,external,seen,cursor,now,parent=parent)
                    due = loop.time()+.25
                if call == "lifetime":
                    # Other in-flight calls may release unused reservations.
                    if db.execute("SELECT 1 FROM calls WHERE arm=? AND status='pending'",(arm,)).fetchone():
                        await wait(.1)
                        continue
                    return
                if call == "daily":
                    if now % 86400 < 86280 and db.execute("SELECT 1 FROM calls WHERE status='pending'").fetchone():
                        await wait(.1)
                        continue
                    if not gate:
                        return
                    await wait(86400-now%86400+.5)
                    continue
                if gate:
                    raw, used = await asyncio.to_thread(gate.infer,body)
                else:
                    turn = db.execute("SELECT turns FROM actors WHERE arm=? AND agent=?", (arm,agent)).fetchone()[0]
                    raw = mock(agent,turn,args.agents,arm,view,parent)
                    used = (len(json.dumps(body))+len(raw)+3)//4  # simulated accounting only
                    await asyncio.sleep(.001*(1+agent%5))
                if used > amount:
                    with store.transaction(db):
                        db.execute("UPDATE calls SET charged=?,status='overrun' WHERE id=?", (used,call))
                    raise RuntimeError("provider usage exceeds reservation")
                try:
                    action, design = validate(raw,seen,arm,agent,args.agents)
                except (ValueError, TypeError, KeyError, RecursionError) as e:
                    action = dict(kind="rejected",text=str(e)[:200],refs=[])
                    design = None
                result = await loop.run_in_executor(cpu,evaluate,design) if design else None
                settle(db,arm,agent,call,cursor,action,result,used)
                completed_turns += 1
        except Exception as e:
            errors.append(e)
            stop.set()

    if gate:
        await asyncio.to_thread(gate.refresh)
    observer = asyncio.create_task(watch()) if gate else None
    with ThreadPoolExecutor(max_workers=1) as cpu:
        await asyncio.gather(*(worker(i,cpu) for i in range(args.agents)))
    stop.set()
    if observer:
        await observer
    if errors:
        raise errors[0]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", nargs="?", default="run", choices=["run","correct","report"])
    p.add_argument("--study",default="local",help="cohort name; all arms share the daily ledger")
    p.add_argument("--arm", choices=["swarm","independent","single"],default="swarm")
    p.add_argument("--agents",type=int)
    p.add_argument("--turns",type=int, help="per identity per invocation, 0 for continuous")
    p.add_argument("--budget",type=int,default=250000,help="lifetime tokens per arm")
    p.add_argument("--daily-cap",type=int,default=MAX_DAILY)
    p.add_argument("--live",action="store_true")
    p.add_argument("--old",type=int)
    p.add_argument("--target",type=int)
    p.add_argument("--text")
    a = p.parse_args()
    if not re.fullmatch("[a-z0-9-]{1,40}",a.study):
        p.error("invalid study name")
    a.key = f"{a.study}/{a.arm}"
    if a.agents is None:
        a.agents = 1 if a.arm=="single" else (2 if a.live else 100)
    if a.turns is None:
        a.turns = 0 if a.live else 3
    if not (1<=a.agents<=100 and a.turns>=0 and 0<a.daily_cap<=MAX_DAILY and a.budget>0):
        p.error("invalid run limits")
    if a.arm=="single" and a.agents!=1:
        p.error("single arm requires one agent")
    os.umask(0o077)
    HOME.mkdir(exist_ok=True)
    mode = "live" if a.live else "mock"
    db = store.connect(HOME / (mode+".sqlite"))
    try:
        if a.command=="report":
            print(json.dumps(store.report(db,a.key),indent=2))
        elif a.command=="correct":
            if not a.text or len(a.text)>600:
                p.error("correction needs 1-600 characters")
            print(store.revision(db,a.key,a.old,a.target,a.text))
        else:
            with (HOME / (mode+".lock")).open("a") as lock:
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                store.recover(db)
                stopped = db.execute("SELECT coalesce(max(ts),0) FROM events WHERE kind IN ('halt','uncertain')").fetchone()[0]
                gate = Gate(HOME/"authorization.json", a, stopped) if a.live else None
                store.initialize(db,a.key,a.agents,a.budget)
                try:
                    asyncio.run(run(db,a,gate))
                except BaseException as e:
                    store.event(db,a.key,-1,"halt",{"reason":type(e).__name__})
                    raise
                summary = store.report(db,a.key)
                print(json.dumps(dict(study=a.study, arm=a.arm, backend=mode, ledger=str(HOME / (mode+".sqlite")),
                                      calls=summary["calls"], occupied_cells=len(summary["elites"]))))
    finally:
        db.close()


if __name__ == "__main__":
    main()
