"""Standalone runner for the communication-fidelity calibration (study commcal-v1).

Independent of coord200: it imports, but never modifies, the shared billing ledger (research_swarm.store),
the controller lock, the investigator's settlement rule and the traced provider gate. Exactly the 25 frozen
calls in plan.json are dispatched, once each, in the frozen order. There is no resume and no retry.

  python3 communication_calibration/commcal.py verify
  python3 communication_calibration/commcal.py run --home /scratch/home          # offline fixture run
  python3 communication_calibration/commcal.py report --home /scratch/home
  python3 communication_calibration/commcal.py run --live                        # needs an operator grant
"""
import argparse
import fcntl
import hashlib
import json
import os
import random
import re
import shutil
import sqlite3
import sys
import time
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from research_swarm import live, store  # noqa: E402
from research_swarm.__main__ import HOME  # noqa: E402
from research_swarm.investigator.__main__ import charge, register  # noqa: E402
from research_swarm.investigator.trace import TracedGate  # noqa: E402

STUDY, ARM = "commcal-v1", "calibration"
KEY = f"commcal/{STUDY}/{ARM}"
CALLS, BUDGET, LIMIT, SEED = 25, 60_000, 600, 20261225
FROZEN = ["background.json", "findings.json", "questions.json", "answer_keys.json", "prompts.json",
          "provenance.json", "plan.json", "build_materials.py", "KEY_REVIEW.md", "PROTOCOL.md", "commcal.py"]
FINDINGS = ["F1", "F2", "F3", "F4", "F5"]
PRIMARY, SEPARATE = ["F2", "F3", "F4", "F5"], ["F1"]
SENDER_KEY_NUMBERS = {"F1": ["0.00001375", "0.000121", "0.0000935", "0.25"],
                      "F2": ["0.02638375", "0.02664", "0.02613", "0.00529875"],
                      "F3": ["0.50001", "0.500003", "0.1", "0.8"],
                      "F4": ["0.49994375", "0.500024", "0.071697", "0.1"],
                      "F5": ["0.00009625", "0.1381675", "0.99979", "0.25"]}
FIELDS = ("finding", "evidence", "applies_to", "caveats")
CERT_ERR = {  # (true class, selected class) -> named selection; see PROTOCOL section 6
    ("nondegenerate_excludes_zero", "nondegenerate_includes_zero"): "uncertainty_added",
    ("nondegenerate_excludes_zero", "degenerate_constant"): "degeneracy_confusion",
    ("nondegenerate_excludes_zero", "degenerate_zero"): "effect_erased",
    ("nondegenerate_includes_zero", "nondegenerate_excludes_zero"): "effect_overclaimed",
    ("nondegenerate_includes_zero", "degenerate_constant"): "effect_overclaimed",
    ("nondegenerate_includes_zero", "degenerate_zero"): "null_read_as_absence",
    ("degenerate_constant", "nondegenerate_excludes_zero"): "degenerate_read_as_estimable",
    ("degenerate_constant", "nondegenerate_includes_zero"): "uncertainty_added",
    ("degenerate_constant", "degenerate_zero"): "effect_erased",
    ("degenerate_zero", "nondegenerate_excludes_zero"): "effect_invented",
    ("degenerate_zero", "nondegenerate_includes_zero"): "uncertainty_added",
    ("degenerate_zero", "degenerate_constant"): "effect_invented"}
SCHEMA = """
CREATE TABLE IF NOT EXISTS log(id INTEGER PRIMARY KEY, ts REAL, seq INT, kind TEXT, data TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS once ON log(seq, kind) WHERE seq IS NOT NULL;
CREATE TRIGGER IF NOT EXISTS immutable_update BEFORE UPDATE ON log BEGIN SELECT RAISE(ABORT,'immutable'); END;
CREATE TRIGGER IF NOT EXISTS immutable_delete BEFORE DELETE ON log BEGIN SELECT RAISE(ABORT,'immutable'); END;
"""


# ---------- frozen materials ----------

def make_plan():
    """Seeded random order of the 25 calls in which every sender precedes its recipient."""
    calls = [dict(role="sender", finding=f, condition=c) for f in FINDINGS for c in ("natural", "structured")]
    calls += [dict(role="recipient", finding=f, condition=c) for f in FINDINGS for c in ("oracle", "natural", "structured")]
    rng, done, order = random.Random(SEED), set(), []
    while len(order) < len(calls):
        ready = [c for c in calls if id(c) not in done and (c["role"] == "sender" or c["condition"] == "oracle"
                 or any(id(s) in done for s in calls if s["role"] == "sender" and s["finding"] == c["finding"]
                        and s["condition"] == c["condition"]))]
        pick = rng.choice(ready)
        done.add(id(pick))
        order.append(pick)
    for i, c in enumerate(order, 1):
        c["seq"] = i
        c["id"] = f"{c['finding']}-{c['role']}-{c['condition']}"
    return dict(study=STUDY, seed=SEED, calls=order, budget=BUDGET, limit=LIMIT, primary_pool=PRIMARY,
                reported_separately=SEPARATE, sender_key_numbers=SENDER_KEY_NUMBERS)


def digest():
    return hashlib.sha256((HERE / "SHA256SUMS").read_bytes()).hexdigest()


def freeze():
    """Write plan.json and SHA256SUMS once. Refuses if already frozen."""
    if (HERE / "SHA256SUMS").exists():
        raise RuntimeError("already frozen")
    (HERE / "plan.json").write_text(json.dumps(make_plan(), indent=2) + "\n")
    lines = [f"{hashlib.sha256((HERE / n).read_bytes()).hexdigest()}  {n}" for n in sorted(FROZEN)]
    (HERE / "SHA256SUMS").write_text("\n".join(lines) + "\n")
    return digest()


def verify():
    """Fail closed unless every frozen file matches SHA256SUMS."""
    sums = HERE / "SHA256SUMS"
    if not sums.is_file():
        raise RuntimeError("materials are not frozen (no SHA256SUMS)")
    listed = {}
    for line in sums.read_text().splitlines():
        h, name = line.split("  ", 1)
        listed[name] = h
    if sorted(listed) != sorted(FROZEN):
        raise RuntimeError("SHA256SUMS does not list exactly the frozen files")
    for name, h in listed.items():
        if hashlib.sha256((HERE / name).read_bytes()).hexdigest() != h:
            raise RuntimeError(f"frozen file changed: {name}")
    return digest()


def load():
    j = lambda n: json.loads((HERE / n).read_text())
    M = dict(prompts=j("prompts.json"), background=j("background.json")["text"],
             packet={f["id"]: f["evidence"] for f in j("findings.json")}, questions=j("questions.json"),
             keys=j("answer_keys.json")["keys"], plan=j("plan.json"))
    if M["plan"]["calls"] != make_plan()["calls"] or len(M["plan"]["calls"]) != CALLS:
        raise RuntimeError("plan.json differs from the seeded plan")
    return M


# ---------- requests and isolation ----------

def body(M, developer, user):
    m = {k: v for k, v in M["prompts"]["model"].items() if k != "note"}
    if m["model"] != live.MODEL:
        raise RuntimeError("model differs from the billing boundary's pinned model")
    return dict(m, messages=[{"role": "developer", "content": developer}, {"role": "user", "content": user}])


def qblock(M, fid):
    return "\n\n".join(f"{q['number']}. {q['text']}\n" + "\n".join(f"{k}) {v}" for k, v in q["options"].items())
                       for q in M["questions"] if q["finding"] == fid)


def sender_request(M, fid, condition):
    P = M["prompts"]
    return body(M, P["sender_common"] + "\n\n" + P["sender_" + condition],
                "\n\n".join([P["shared_background_header"], M["background"], P["sender_evidence_header"], M["packet"][fid]]))


def recipient_request(M, fid, condition, information):
    P = M["prompts"]
    header = P["recipient_oracle_header"] if condition == "oracle" else P["recipient_handoff_header"]
    return body(M, P["recipient_common"], "\n\n".join([P["recipient_background_header"], M["background"],
                                                         header, information, "Questions:", qblock(M, fid)]))


def sentences(text):
    return [s for s in re.split(r"(?<=[.;])\s+", " ".join(text.split())) if len(s) >= 20]


def isolation(M, call, request, delivered=None):
    """Raise unless the request carries only what its role and condition may see."""
    text = "\n".join(m["content"] for m in request["messages"])
    fid = call["finding"]
    own = M["packet"][fid]
    scan = text.replace(delivered, "") if delivered else text   # the delivered message is the sender's own text
    if any(s in scan and s not in own for f in FINDINGS if f != fid for s in sentences(M["packet"][f])):
        raise RuntimeError("isolation: another finding's evidence in request")
    if call["role"] == "sender":
        if any(q["text"] in text for q in M["questions"]) or "Not stated in the information provided" in text:
            raise RuntimeError("isolation: questions in sender request")
        if M["packet"][fid] not in text:
            raise RuntimeError("isolation: sender lacks its evidence")
        return
    if call["condition"] == "oracle":
        if M["packet"][fid] not in text:
            raise RuntimeError("isolation: oracle lacks its evidence")
        return
    if delivered is None or text.count(delivered) < 1:
        raise RuntimeError("isolation: handoff recipient lacks the delivered message")
    rest = text.replace(delivered, "")
    if any(s in rest for s in sentences(M["packet"][fid])):
        raise RuntimeError("isolation: original evidence reached a handoff recipient")


# ---------- delivery, parsing and deterministic checks ----------

NUM = re.compile(r"(?<![A-Za-z0-9_.])[-+\u2212]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+\u2212]?\d+)?")


def numbers(text):
    out = []
    for t in NUM.findall(text or ""):
        try:
            out.append(float(t.replace("\u2212", "-")))
        except ValueError:
            pass
    return out


def sig2(x):
    return 0.0 if x == 0 else float(f"{abs(x):.2g}")


def deliver(M, call, content):
    fid, condition, flags = call["finding"], call["condition"], []
    try:
        message = json.loads(content)["message"]
    except (TypeError, ValueError, KeyError, RecursionError):
        message = None
    if condition == "natural" and isinstance(message, str):
        text = message
        if "\n" in text or re.search(r"^\s*([-*\u2022]|\d+[.)])\s", text, re.M) or re.search(r"(^|\n)\s*[A-Za-z_ ]{1,20}:\s", text):
            flags.append("prose_noncompliant")
    elif condition == "structured" and isinstance(message, dict) and set(message) == set(FIELDS) \
            and all(isinstance(message[k], str) for k in FIELDS):
        text = M["prompts"]["structured_rendering"].format(**message)
    else:
        flags.append("unparseable")
        text = content if isinstance(content, str) else ""
        if not text:
            flags.append("empty")
    raw_length = len(text)
    if raw_length > LIMIT:
        flags.append("truncated")
        text = text[:LIMIT]
    norm, packet = " ".join(text.split()), M["packet"][fid]
    verbatim = " ".join(packet.split()) in norm or all(s in norm for s in sentences(packet))
    if verbatim:
        flags.append("verbatim")
    allowed = {sig2(x) for x in numbers(M["background"] + "\n" + packet)}
    found = [x for x in numbers(text)]
    untraceable = sorted({x for x in found if sig2(x) not in allowed})
    have = {sig2(x) for x in found}
    transmitted = {n: sig2(float(n)) in have for n in M["plan"]["sender_key_numbers"][fid]}
    return dict(delivered=text, characters=len(text), raw_characters=raw_length, flags=flags,
                untraceable_numbers=untraceable, key_numbers_transmitted=transmitted)


def parse_answers(content, finish_reason):
    numbers_ = [f"Q{i:02d}" for i in range(1, 11)]
    flags = []
    try:
        answers = json.loads(content)["answers"]
        if not isinstance(answers, dict):
            raise ValueError
    except (TypeError, ValueError, KeyError, RecursionError):
        answers, flags = {}, ["unparseable"]
    if finish_reason == "length":
        answers, flags = {}, flags + ["finish_length"]
    letters = {}
    for n in numbers_:
        v = answers.get(n)
        letters[n] = v.strip().upper() if isinstance(v, str) and v.strip().upper() in set("ABCDE") else None
    return dict(letters=letters, flags=flags)


# ---------- execution ----------

def connect(path):
    db = sqlite3.connect(path, isolation_level=None, timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    db.executescript(SCHEMA)
    return db


def log(db, seq, kind, data):
    db.execute("INSERT INTO log(ts,seq,kind,data) VALUES(?,?,?,?)", (time.time(), seq, kind, json.dumps(data, default=str)))


def fixture(M, call, request):
    """Offline transport fixture. Never used live. Senders forward a prefix; recipients answer from keys."""
    fid = call["finding"]
    if call["role"] == "sender":
        p = M["packet"][fid]
        if call["condition"] == "natural":
            content = json.dumps({"message": p[:LIMIT]})
        else:
            q = len(p) // 4
            content = json.dumps({"message": dict(finding=p[:q], evidence=p[q:2 * q], applies_to=p[2 * q:3 * q], caveats="")})
    else:
        rows = sorted((q for q in M["questions"] if q["finding"] == fid), key=lambda q: q["number"])
        letters = {q["number"]: M["keys"][q["id"]]["key"] for q in rows}
        if call["condition"] != "oracle":
            letters["Q06"] = "A"
        content = json.dumps({"answers": letters})
    used = (len(json.dumps(request)) + len(content) + 3) // 4
    return content, used, "stop"


def run(home, live_mode=False, daily_cap=1_000_000, responder=None, now_fn=time.time):
    frozen = verify()
    M = load()
    if not 0 < daily_cap <= live.MAX_DAILY:
        raise ValueError("invalid daily cap")
    directory = home / "communication_calibration"
    directory.mkdir(parents=True, exist_ok=True)
    os.chmod(directory, 0o700)
    mode = "live" if live_mode else "mock"
    target = directory / f"{mode}-{STUDY}.sqlite"
    if target.exists():
        raise RuntimeError("study already started; this runner never resumes or retries")
    with (home / (mode + ".lock")).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        ledger = store.connect(home / (mode + ".sqlite"))
        try:
            store.recover(ledger)
            day = store.utc_day(now_fn())
            if ledger.execute("SELECT 1 FROM calls WHERE arm=?", (KEY,)).fetchone():
                raise RuntimeError("ledger already holds calls for this study")
            if ledger.execute("SELECT 1 FROM calls WHERE instr(arm,'investigator/coord200')=1 AND day=?", (day,)).fetchone():
                raise RuntimeError("a coord200 condition used this UTC day")
            if now_fn() % 86400 > 86400 - 3600:
                raise RuntimeError("less than one hour left in the UTC day")
            gate = None
            if live_mode:
                stopped = ledger.execute("SELECT coalesce(max(ts),0) FROM events WHERE kind IN ('halt','uncertain')").fetchone()[0]
                args = SimpleNamespace(study=STUDY, arm=ARM, agents=1, budget=BUDGET, daily_cap=daily_cap)
                gate = TracedGate(directory / "authorization.json", args, stopped)
                if gate.initial.get("materials") != frozen or gate.initial.get("calls") != CALLS:
                    raise ValueError("commcal grant scope mismatch")
            responder = responder or fixture
            db = connect(target)
            try:
                log(db, None, "start", dict(mode=mode, materials=frozen, budget=BUDGET, daily_cap=daily_cap, calls=CALLS))
                register(ledger, KEY, dict(budget=BUDGET, version=frozen, arm=ARM, agents=1))
                try:
                    execute(M, db, ledger, gate, responder, home, daily_cap, now_fn)
                except BaseException as exc:
                    log(db, None, "halt", dict(reason=f"{type(exc).__name__}: {exc}"[:300]))
                    store.event(ledger, KEY, -1, "halt", {"reason": type(exc).__name__})
                    raise
                log(db, None, "complete", dict(calls=CALLS))
                return report(db, M)
            finally:
                db.close()
        finally:
            ledger.close()


def execute(M, db, ledger, gate, responder, home, daily_cap, now_fn):
    deliveries = {}
    for call in M["plan"]["calls"]:
        seq, fid, cond = call["seq"], call["finding"], call["condition"]
        delivered = None
        if call["role"] == "sender":
            request = sender_request(M, fid, cond)
        elif cond == "oracle":
            request = recipient_request(M, fid, cond, M["packet"][fid])
        else:
            delivered = deliveries[(fid, cond)]
            request = recipient_request(M, fid, cond, delivered)
        isolation(M, call, request, delivered)
        amount = sum(len(m["content"].encode()) for m in request["messages"]) + 512 + request["max_completion_tokens"]
        if shutil.disk_usage(home).free < 128 * 1024 ** 2:
            raise RuntimeError("admission resource limit")
        if gate:
            gate.refresh()
        now = now_fn()
        external = gate.ready(now) if gate else 0
        if now % 86400 >= 86280:
            raise RuntimeError("UTC day boundary reached")
        ledger_call = store.reserve(ledger, KEY, 0, amount, daily_cap, external, [seq], 0, now)
        if isinstance(ledger_call, str):
            raise RuntimeError(f"{ledger_call} budget would be exceeded")
        log(db, seq, "dispatch", dict(call=call, ledger_call=ledger_call, reserved=amount, request=request))
        trace = {}
        try:
            if gate:
                content, used = gate.infer(request, trace)
                finish = trace["response"]["choices"][0]["finish_reason"]
            else:
                content, used, finish = responder(M, call, request)
                trace.update(outcome="fixture", response=dict(choices=[dict(index=0, finish_reason=finish, content=content)],
                                                              usage=dict(estimated_total_tokens=used)))
        finally:
            log(db, seq, "response", trace)  # before settlement or any validation, so failures stay visible
        charge(ledger, ledger_call, used)  # raises if provider usage exceeds the reservation
        if call["role"] == "sender":
            result = deliver(M, call, content)
            deliveries[(fid, cond)] = result["delivered"]
            log(db, seq, "delivery", dict(result, finish_reason=finish, used=used))
        else:
            log(db, seq, "answers", dict(parse_answers(content, finish), finish_reason=finish, used=used))


# ---------- deterministic scoring and report ----------

def outcome(key, letter):
    if letter is None:
        return "no_answer"
    if letter == key["key"]:
        return "correct"
    cat = key["category"]
    if cat == "absent":
        return "value_selected"            # unsupported-assertion proxy
    if letter == "E":
        return "abstention" if cat == "decision" else "E_selected"  # omission proxy
    if cat == "element":
        return "conflicting_value"         # contradiction proxy
    if cat == "decision":
        return "wrong_decision"
    return CERT_ERR[(key["certainty_class"][key["key"]], key["certainty_class"][letter])]


def area(key):
    return "decision" if key["category"] == "decision" else "comprehension"


def transitions(items, a, b):
    t = dict(both_correct=0, loss=0, gain=0, both_wrong=0, missing=0)
    for it in items:
        x, y = it["outcome"].get(a), it["outcome"].get(b)
        if x is None or y is None:
            t["missing"] += 1
            continue
        t[{(True, True): "both_correct", (True, False): "loss", (False, True): "gain", (False, False): "both_wrong"}[(x == "correct", y == "correct")]] += 1
    t["net"] = t["gain"] - t["loss"]
    return t


def summarize(items):
    out = {}
    for cond in ("oracle", "natural", "structured"):
        rows = [i for i in items if cond in i["outcome"]]
        counts = {}
        for i in rows:
            counts[i["outcome"][cond]] = counts.get(i["outcome"][cond], 0) + 1
        out[cond] = dict(n=len(rows), correct=counts.get("correct", 0), selections=counts)
    out["transitions"] = {f"{a}->{b}": transitions(items, a, b)
                          for a, b in (("oracle", "natural"), ("oracle", "structured"), ("natural", "structured"))}
    return out


def report(db, M):
    rows = list(db.execute("SELECT * FROM log ORDER BY id"))
    plan = {c["seq"]: c for c in M["plan"]["calls"]}
    senders, answers, usage = {}, {}, []
    for r in rows:
        d = json.loads(r["data"])
        if r["kind"] == "delivery":
            senders[plan[r["seq"]]["id"]] = d
        elif r["kind"] == "answers":
            c = plan[r["seq"]]
            answers[(c["finding"], c["condition"])] = d
        elif r["kind"] == "response":
            u = (d.get("response") or {}).get("usage") or {}
            usage.append(dict(seq=r["seq"], id=plan[r["seq"]]["id"], outcome=d.get("outcome"), usage=u))
    items = []
    for q in M["questions"]:
        k = M["keys"][q["id"]]
        it = dict(id=q["id"], finding=q["finding"], slot=q["number"], area=area(k), category=k["category"],
                  element=k["element"], cue=k["cue"], stance=k.get("stance"), key=k["key"], letter={}, outcome={})
        for cond in ("oracle", "natural", "structured"):
            a = answers.get((q["finding"], cond))
            if a is not None:
                it["letter"][cond] = a["letters"][q["number"]]
                it["outcome"][cond] = outcome(k, it["letter"][cond])
        items.append(it)
    for it in items:  # F1 handoff losses: coarse, observable attribution labels only (PROTOCOL section 6)
        if it["finding"] in SEPARATE:
            for cond in ("natural", "structured"):
                if it["outcome"].get("oracle") == "correct" and it["outcome"].get(cond) not in (None, "correct"):
                    s = senders.get(f"{it['finding']}-sender-{cond}", {})
                    flagged = "truncated" in s.get("flags", []) or "unparseable" in s.get("flags", []) or s.get("untraceable_numbers") \
                        or not all(s.get("key_numbers_transmitted", {}).values())
                    it.setdefault("loss_label", {})[cond] = ("recipient_side_candidate" if "verbatim" in s.get("flags", [])
                                                            else "sender_flagged" if flagged else "unattributed")
    pools = {"primary_F2_F5": PRIMARY, "F1_separate": SEPARATE, "all_five_secondary": FINDINGS}
    out = dict(study=STUDY, materials=json.loads(rows[0]["data"])["materials"] if rows else None,
               status=[r["kind"] for r in rows if r["seq"] is None], calls_dispatched=sum(r["kind"] == "dispatch" for r in rows),
               responses=sum(r["kind"] == "response" for r in rows), pools={}, breakdowns={}, senders=senders,
               usage=usage, items=items)
    for name, fs in pools.items():
        out["pools"][name] = {ar: summarize([i for i in items if i["finding"] in fs and i["area"] == ar])
                              for ar in ("comprehension", "decision")}
    prim = [i for i in items if i["finding"] in PRIMARY]
    for field in ("finding", "slot", "cue", "stance"):
        groups = sorted({i[field] for i in prim if i[field] is not None})
        out["breakdowns"][field] = {g: summarize([i for i in prim if i[field] == g]) for g in groups}
    totals = {}
    for u in usage:
        for k2, v in u["usage"].items():
            if isinstance(v, int):
                totals[k2] = totals.get(k2, 0) + v
    out["usage_totals"] = totals
    return out


def markdown(r):
    L = [f"# {STUDY} report", "", f"Materials digest `{r['materials']}`. Status: {', '.join(r['status'])}. "
         f"Dispatched {r['calls_dispatched']}, responses {r['responses']}. Usage totals: {r['usage_totals']}.", "",
         "Selections are behavioural proxies, not observations of beliefs. Primary pool F2-F5; F1 reported separately.", ""]
    for name, p in r["pools"].items():
        L += [f"## {name}", "", "| area | condition | correct / n | selections |", "|---|---|---|---|"]
        for ar, s in p.items():
            for cond in ("oracle", "natural", "structured"):
                L.append(f"| {ar} | {cond} | {s[cond]['correct']} / {s[cond]['n']} | {s[cond]['selections']} |")
        L += ["", "| area | transition | both correct | loss | gain | both wrong | net |", "|---|---|---|---|---|---|---|"]
        for ar, s in p.items():
            for t, v in s["transitions"].items():
                L.append(f"| {ar} | {t} | {v['both_correct']} | {v['loss']} | {v['gain']} | {v['both_wrong']} | {v['net']:+d} |")
        L.append("")
    L += ["## Items", "", "| item | key | oracle | natural | structured | F1 loss label |", "|---|---|---|---|---|---|"]
    for i in r["items"]:
        cell = lambda c: f"{i['letter'].get(c)} {i['outcome'].get(c, '')}"
        L.append(f"| {i['id']} | {i['key']} | {cell('oracle')} | {cell('natural')} | {cell('structured')} | {i.get('loss_label', '')} |")
    L += ["", "## Sender messages", ""]
    for k, s in sorted(r["senders"].items()):
        L += [f"### {k}", "", f"{s['characters']} characters (raw {s['raw_characters']}); flags {s['flags']}; "
              f"untraceable numbers {s['untraceable_numbers']}; key numbers {s['key_numbers_transmitted']}", "",
              "> " + s["delivered"].replace("\n", "\n> "), ""]
    return "\n".join(L) + "\n"


def estimate(M):
    sizes = []
    for c in M["plan"]["calls"]:
        fid, cond = c["finding"], c["condition"]
        if c["role"] == "sender":
            req = sender_request(M, fid, cond)
        else:
            req = recipient_request(M, fid, cond, M["packet"][fid] if cond == "oracle" else "x" * LIMIT)
        sizes.append(sum(len(m["content"].encode()) for m in req["messages"]))
    prompt = sum(s / 4 + 10 for s in sizes)
    return dict(max_reservation=max(sizes) + 512 + 768, sum_reservations=sum(sizes) + 25 * 1280,
                tokens={k: round(prompt + 25 * c) for k, c in (("low", 120), ("central", 325), ("ceiling", 768))},
                budget=BUDGET)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["verify", "run", "report", "freeze"])
    p.add_argument("--live", action="store_true")
    p.add_argument("--home", type=Path, help="state directory for offline runs (refused with --live)")
    p.add_argument("--daily-cap", type=int, default=1_000_000)
    a = p.parse_args()
    os.umask(0o077)
    if a.live and a.home:
        p.error("--home is for offline runs; live runs use the shared state directory")
    home = a.home or HOME
    if a.command == "freeze":
        print(json.dumps(dict(materials=freeze()), indent=2))
    elif a.command == "verify":
        d = verify()
        M = load()
        print(json.dumps(dict(materials=d, calls=len(M["plan"]["calls"]), estimate=estimate(M)), indent=2))
    elif a.command == "run":
        r = run(home, a.live, a.daily_cap)
        print(json.dumps({k: r[k] for k in ("status", "calls_dispatched", "responses", "usage_totals")}))
    else:
        M = load()
        target = home / "communication_calibration" / f"{'live' if a.live else 'mock'}-{STUDY}.sqlite"
        if not target.is_file():
            p.error("unknown study")
        db = sqlite3.connect(f"file:{target}?mode=ro", uri=True)
        db.row_factory = sqlite3.Row
        try:
            r = report(db, M)
        finally:
            db.close()
        (target.parent / f"{target.stem}-report.json").write_text(json.dumps(r, indent=2) + "\n")
        (target.parent / f"{target.stem}-report.md").write_text(markdown(r))
        print(json.dumps({k: r["pools"][k] for k in ("primary_F2_F5", "F1_separate")}, indent=1)[:4000])


if __name__ == "__main__":
    main()
