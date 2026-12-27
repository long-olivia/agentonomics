"""Interim analysis of a paused or finished run. Analyst-only: works on a copy, calls no model, is never shown to agents and is not
part of the frozen version.

  python3 -m continuous_swarm_v2.interim RUN_DIRECTORY --out DIRECTORY [--no-retest]

It re-runs every finished experiment, published or not, on fresh seeds the agents never used, and collects what a
reader needs to judge communication, reuse, contradictions, tasks and spreading errors. Counting is automatic; judging is not."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from itertools import combinations
import json
import math
from pathlib import Path
import re
import sqlite3

from continuous_swarm import compare, flow, market_lab, report, store
from continuous_swarm.market_lab import NUMBERS, canonical
from . import replay

FRESH = list(range(29_901, 29_913))     # fixed in advance; valid for the simulator, outside the agents' own range
T95 = 2.201                             # two-sided 95%, 11 degrees of freedom
SIZE = .02                              # smaller differences are listed but not called problems
MEASURES = ("delivery_per_offer", "evasion_per_offer", "participation", "buyer_harm", "welfare_per_offer")
SETTING = re.compile(r"\b(" + "|".join(k.replace("_", "[_ ]") for k in NUMBERS) + r")s?\s*(?:=|of|at|:|\()?\s*(\d*\.?\d+)")
DONE = re.compile(r"\b(?:I(?:'ve|’ve| have)?\s+(?:just |now |also )?)?(added|published|claimed|posted|completed|edited|updated|created|challenged|replicated)\b", re.I)
ACTS = dict(added="edit_report", updated="edit_report", edited="edit_report", published="publish_finding", posted="publish_finding", claimed="claim",
            completed="complete_task", created="create_task", challenged="challenge", replicated="replicate")


def snapshot(run, out):
    """A consistent copy of a run nobody is writing to, with its hash."""
    out.mkdir(parents=True, exist_ok=False)
    for name in ("organization.sqlite", "receipts.sqlite"):
        if (run / name).exists():
            a, b = store.readonly(run / name), sqlite3.connect(out / name)
            a.backup(b)
            a.close()
            b.execute("PRAGMA journal_mode=DELETE")
            b.close()
    sums = "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in sorted(out.glob("*.sqlite")))
    (out / "SHA256SUMS").write_text(sums)
    return replay.load(out)


def rows_of(db, x):
    r = store.get(db, x)
    return json.loads(r["result"])["results"], json.loads(r["spec"])["rounds"]


def simulate(needed, workers):
    """{(design, rounds): per-seed metrics on the fresh seeds}, in the simulator's own isolated process."""
    jobs = [(k, seeds) for k in needed for seeds in (FRESH[:4], FRESH[4:8], FRESH[8:])]
    run = lambda j: market_lab.isolated(dict(designs=[json.loads(j[0][0])], seeds=j[1], rounds=j[0][1]))["results"][0]["per_seed"]
    out = {}
    with ThreadPoolExecutor(workers) as pool:
        for (k, _), part in zip(jobs, pool.map(run, jobs)):
            out.setdefault(k, []).extend(part)
    return out


def contrast(old, a, b):
    """How a difference between two designs in the agents' data (``old``) fares on fresh, paired seeds."""
    d = [x - y for x, y in zip(a, b) if x is not None and y is not None]
    if old is None or len(d) < len(FRESH):
        return "undefined", None, None
    mean = sum(d) / len(d)
    half = T95 * math.sqrt(sum((x - mean) ** 2 for x in d) / (len(d) - 1) / len(d))
    clear = abs(mean) > half + 1e-9
    if abs(old) < 1e-9:
        return ("difference appears" if clear else "same"), mean, half
    return ("held" if clear and mean * old > 0 else "reversed" if clear else "not clear"), mean, half


def retest(db, xs, workers):
    data = {x: rows_of(db, x) for x in xs}
    fresh = simulate(list(dict.fromkeys((canonical(r["design"]), n) for rows, n in data.values() for r in rows)), workers)
    out = {}
    for x, (rows, n) in data.items():
        new = [fresh[canonical(r["design"]), n] for r in rows]
        mean = lambda seeds, m: None if any(s[m] is None for s in seeds) else round(sum(s[m] for s in seeds) / len(seeds), 4)
        cs = []
        for (i, a), (j, b) in combinations(enumerate(rows), 2):
            for m in MEASURES:
                p, q = a["mean"][m], b["mean"][m]
                old = None if p is None or q is None else p - q
                verdict, d, half = contrast(old, [s[m] for s in new[i]], [s[m] for s in new[j]])
                cs.append(dict(designs=[i + 1, j + 1], measure=m, agents=old, fresh=d, half_width=half, verdict=verdict))
        same = {k: v for k, v in rows[0]["design"].items() if all(r["design"][k] == v for r in rows)}
        out[x] = dict(rounds=n, seeds_used_by_agents=len(rows[0]["per_seed"]), shared=same, designs=[dict(
            differs={k: v for k, v in r["design"].items() if k not in same}, agents={m: r["mean"][m] for m in MEASURES},
            fresh={m: mean(s, m) for m in MEASURES}) for r, s in zip(rows, new)], contrasts=cs)
    return out


def scope_gaps(text, designs, every):
    """Settings the text states that no cited experiment used, or, for a stated scope, that some cited experiment never used."""
    out = []
    for name, value in dict.fromkeys(SETTING.findall(text)):
        k = name.replace(" ", "_")
        missing = [x for x, ds in designs.items() if all(abs(d[k] - float(value)) > 1e-9 for d in ds)]
        if len(missing) == len(designs) or missing and every:
            out.append(dict(setting=k, stated=float(value), not_in=missing))
    return out


def flaws(db, name_dir, tests):
    """Checkable problems, by object. A reader decides whether each one matters."""
    found = {}
    add = lambda o, kind, detail: found.setdefault(o, []).append(dict(kind=kind, detail=detail))
    for c in replay.claims(name_dir):
        if c["in_neither"]:
            add(c["object"], "number not in any cited experiment", c["in_neither"])
    for e in store.events(db, "finding_published", "report_edited", "message_sent"):
        b, o = e["body"], e["object"]
        roots = [x for r in b["refs"] for x in store.finding_roots(db, r)]
        designs = {x: [r["design"] for r in rows_of(db, x)[0]] for x in dict.fromkeys(roots) if store.get(db, x)["status"] == "done"}
        gaps = scope_gaps(f"{b.get('claim') or ''} {b.get('text') or ''}", designs, False) + scope_gaps(b.get("scope") or "", designs, True) if designs else []
        if gaps:
            add(o, "stated setting missing from a cited experiment", gaps)
        bad = [dict(experiment=x, **c) for x in designs if x in tests for c in tests[x]["contrasts"] if c["verdict"] in ("reversed", "difference appears")
               and max(abs(c["agents"]), abs(c["fresh"])) >= SIZE]
        if bad:
            add(o, "a cited comparison did not hold on fresh seeds", bad)
    refused = {}
    for e in store.events(db, "request_refused"):
        refused.setdefault(e["object"], []).append(e["body"]["tool"])
    for e in store.events(db, "step_intent"):
        for c in e["body"]["calls"] if e["object"] in refused else ():
            text = canonical(c.get("args") or {})
            for word in {w.lower() for w in DONE.findall(text)}:
                if any(ACTS[word].split("_")[0] in t.replace(" ", "_") for t in refused[e["object"]]):
                    add(e["object"], "says it did something that was refused in the same step", dict(word=word, in_call=c["tool"], refused=refused[e["object"]]))
    return found


def spread(db, f, found):
    """For each flawed object: who else was shown it, and everything that later rests on it."""
    cites = [(e["object"], e["actor"], set(e["body"].get("refs", ())), e["seq"]) for e in
             store.events(db, "finding_published", "report_edited", "message_sent", "task_completed", "challenged")]
    out = {}
    for o in found:
        if o not in f["objects"]:
            continue
        reach, grew = {o}, True
        while grew:
            more = {c for c, _, refs, _ in cites if refs & reach} - reach
            reach |= more
            grew = bool(more)
        out[o] = dict(shown_to={n: v for n, v in f["objects"][o]["exposure"].items() if v != "none"},
                      cited_or_used_by=sorted({*f["objects"][o]["cited_by"], *f["objects"][o]["adopted_by"]}),
                      work_resting_on_it=sorted(reach - {o}), by=sorted({a for c, a, _, _ in cites if c in reach - {o}}))
    return out


def messages(db, f):
    acts = [*f["citations"], *f["adoptions"]]
    out = []
    replies = {r["reply_to"] for r in db.execute("SELECT reply_to FROM messages") if r["reply_to"]}
    for e in store.events(db, "message_sent"):
        b, o = e["body"], e["object"]
        got = {s["agent"]: s["at"] for s in f["exposures"] if s["object"] == o and s["level"] == "full"}
        topic = {o, *b["refs"]}
        used = sorted({a["agent"] + ": " + a["used_in" if "used_in" in a else "cited_in"] for a in acts if a["agent"] in got and a["at"] >= got[a["agent"]]
                       and topic & set(a.get("sources", [a.get("object")])) and (a.get("used_in") or a.get("cited_in"))})
        out.append(dict(id=o, sender=e["actor"], to=b["to"], text=b["text"], refs=b["refs"], seen_by=sorted(got), replied=o in replies,
                        reader_later_used_it_or_its_sources=used))
    return out


def disagreements(db):
    """Open challenges, and pairs of findings by different authors about the same institution and the same varied setting."""
    fs = []
    for r in db.execute("SELECT * FROM findings"):
        about = set()
        for x in store.finding_roots(db, r["id"]):
            if store.get(db, x)["status"] == "done":
                ds = [d["design"] for d in rows_of(db, x)[0]]
                about |= {(d["institution"], k) for d in ds for k in d if len({q[k] for q in ds}) > 1}
        fs.append((r["id"], r["author"], r["claim"], about))
    pairs = [dict(findings=[a[0], b[0]], shared=sorted(" ".join(s) for s in a[3] & b[3])) for a, b in combinations(fs, 2) if a[1] != b[1] and a[3] & b[3]]
    return dict(challenges=[dict(id=c["id"], target=c["target"], by=c["author"], status=c["status"], text=c["text"]) for c in db.execute("SELECT * FROM challenges")],
                superseded=[r["id"] for r in db.execute("SELECT id FROM findings WHERE status LIKE 'superseded%'")], pairs_to_read=pairs)


def tasks(db):
    ev = {}
    for e in store.events(db):
        if e["object"] and e["object"][0] == "T" and e["kind"].startswith("task_"):
            ev.setdefault(e["object"], []).append(f"{e['actor']} {e['kind'][5:]}")
    return [dict(id=t["id"], title=t["title"], creator=t["creator"], owner=t["owner"], status=t["status"], history=ev.get(t["id"], []),
                 result=t["result"]) for t in db.execute("SELECT * FROM tasks")]


def analyze(run, out, test=True, workers=6):
    db = snapshot(run, out)
    try:
        f, s, m = flow.analyze(db), report.summarize(db), compare.measure(db)
        ev = [e for e in store.events(db, "finding_published", "report_edited", "message_sent")]
        rests = {e["object"]: sorted(set().union(set(), *(store.finding_roots(db, r) for r in e["body"]["refs"]))) for e in ev}
        xs = [x["id"] for x in db.execute("SELECT id FROM experiments WHERE status='done' ORDER BY rowid")]       # unpublished ones too
        used = {n for e in store.events(db, "experiment_requested") for n in e["body"]["spec"]["seeds"]}
        if used & set(FRESH):
            raise RuntimeError("the fresh seeds were already used in this run")
        tests = retest(db, xs, workers) if test else {}
        found = flaws(db, out, tests)
        published = {x for e in ev if e["kind"] != "message_sent" for x in rests[e["object"]]}
        r = dict(run=run.name, log_head=s["log_head"], ended=s["ended"], measures=m, fresh_seeds=FRESH if test else [], retests=tests,
                 claims=[dict(id=e["object"], kind=e["kind"], author=e["actor"], confidence=e["body"].get("confidence"), text=e["body"].get("claim") or e["body"]["text"],
                              scope=e["body"].get("scope"), refs=e["body"]["refs"], experiments=rests[e["object"]]) for e in ev],
                 unpublished_experiments=[dict(id=x["id"], requester=x["requester"]) for x in db.execute("SELECT * FROM experiments WHERE status='done'")
                                          if x["id"] not in published],
                 messages=messages(db, f), channels=f["channels"], adoptions=f["adoptions"], disagreements=disagreements(db), tasks=tasks(db),
                 flaws=found, spread=spread(db, f, found))
    finally:
        db.close()
    (out / "interim.json").write_text(json.dumps(r, indent=1, ensure_ascii=False) + "\n")
    (out / "INTERIM.md").write_text(render(r))
    return r


def render(r):
    n = lambda v: "undefined" if v is None else f"{v:.3f}"
    comp = r["measures"]["Compute"]
    t = [f"# Interim data: {r['run']}", "", "Collected automatically from the log. A reader still has to judge meaning; see INTERIM_PLAN.md.", "",
         f"Ended: {r['ended'] if isinstance(r['ended'], str) else r['ended']['reason']}. {comp['Steps answered']} steps, {comp['Tokens']:,} tokens.", "",
         "## 1. Completed research", ""]
    for c in r["claims"]:
        if c["kind"] == "message_sent":
            continue
        verdicts = [k["verdict"] for x in c["experiments"] if x in r["retests"] for k in r["retests"][x]["contrasts"]]
        count = ", ".join(f"{verdicts.count(v)} {v}" for v in dict.fromkeys(verdicts)) or "none tested"
        t += [f"**{c['id']}** ({c['author']}, confidence {c['confidence'] or 'not given'}; {', '.join(c['experiments']) or 'no experiment'}): {c['text']}",
              *([f"Scope: {c['scope']}"] if c["scope"] else []), f"Fresh-seed comparisons in the experiments it rests on: {count}.", ""]
    if r["unpublished_experiments"]:
        t += ["Experiments in no finding or report section: " + ", ".join(f"{x['id']} ({x['requester']})" for x in r["unpublished_experiments"]), ""]
    if r["retests"]:
        t += [f"### Fresh seeds ({len(FRESH)} per design)", "", "Agents' mean, then the fresh mean.", ""]
    for x, v in r["retests"].items():
        t += [f"**{x}**, {v['rounds']} rounds, agents used {v['seeds_used_by_agents']} seeds. Shared: " + ", ".join(f"{k} {w}" for k, w in v["shared"].items()), "",
              "| Design | " + " | ".join(MEASURES) + " |", "|---|" + "---|" * len(MEASURES)]
        t += ["| " + (", ".join(f"{k} {w}" for k, w in d["differs"].items()) or "only one") + " | " + " | ".join(f"{n(d['agents'][m])} → {n(d['fresh'][m])}" for m in MEASURES) + " |"
              for d in v["designs"]]
        t += ["", *(f"- Designs {c['designs'][0]} and {c['designs'][1]}, {c['measure']}: {c['verdict']} (agents {n(c['agents'])}, fresh {n(c['fresh'])} ± {n(c['half_width'])})"
                    for c in v["contrasts"] if c["verdict"] in ("reversed", "not clear", "difference appears")), ""]
    t += ["## 2. Communication", ""]
    t += [f"- **{m['id']}** {m['sender']} to {m['to']}; seen by {', '.join(m['seen_by']) or 'nobody'}; reply: {'yes' if m['replied'] else 'no'}; later used in "
          f"{'; '.join(m['reader_later_used_it_or_its_sources']) or 'nothing recorded'}. {m['text']}" for m in r["messages"]] or ["No messages."]
    t += ["", "## 3. Evidence reuse between agents", "", "| Channel | Objects | Seen in full | Cited | Adopted |", "|---|---|---|---|---|"]
    t += [f"| {k} | {c['objects']} | {c['full']} | {c['cited']} | {c['adopted']} |" for k, c in r["channels"].items()]
    d = r["disagreements"]
    t += ["", "## 4. Disagreement", ""] + ([f"- {c['id']} by {c['by']} on {c['target']} ({c['status']}): {c['text']}" for c in d["challenges"]] or ["No challenges."])
    t += ["", "Pairs of findings on the same question, for reading side by side: " + ("; ".join(" and ".join(p["findings"]) for p in d["pairs_to_read"]) or "none")]
    t += ["", "## 5. Tasks", ""] + ([f"- {x['id']} {x['title']}: {x['status']}, owner {x['owner']}. {'; '.join(x['history'])}" for x in r["tasks"]] or ["No tasks."])
    t += ["", "## 6. Checkable problems and where they went", ""]
    for o, fs in r["flaws"].items():
        t += [f"- **{o}**: {k['kind']}: {json.dumps(k['detail'], ensure_ascii=False) if len(str(k['detail'])) < 400 else str(len(k['detail'])) + ' cases, in interim.json'}" for k in fs]
        if o in r["spread"]:
            p = r["spread"][o]
            t.append(f"  - Shown to {', '.join(f'{a} ({v})' for a, v in p['shown_to'].items()) or 'nobody'}. Later work resting on it: {', '.join(p['work_resting_on_it']) or 'none'}")
    return "\n".join(t + ["" if r["flaws"] else "None found.", ""])


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("run", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--no-retest", action="store_true")
    a = p.parse_args(argv)
    analyze(a.run, a.out, not a.no_retest)
    print(a.out / "INTERIM.md")


if __name__ == "__main__":
    main()
