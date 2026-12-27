"""How information moved between agents in one run. Analyst-only: reads the event log, changes nothing, never shown to agents.

  python3 -m continuous_swarm.flow RUN_DIRECTORY --out DIRECTORY [--follow F1 X5]       writes flow.json and FLOW.md

Four separate things, each read from what was recorded, never assumed from the previous one:
  exposure        the object was in a prompt this agent was sent and answered. ``listed``: its one-line entry, or a shortened copy.
                  ``full``: the whole object, for an experiment including its results.
  citation        the agent named the object in refs. If the object had never been in any of its prompts, the citation shows no
                  transfer: agents can guess an ID, for example that of a finding they are only just publishing.
  adoption        the agent's own later text contains a result value that was shown to it only in others' objects, or the agent acted
                  on the object (claimed the task, replicated the experiment, challenged it or answered). This is a lower bound:
                  adoption in words, without a number, needs a human reader.
  retransmission  an object of B that carries A's object was then in a prompt of a third agent C. If C was sent only the one-line entry,
                  what B took from A may have been cut off, so that is listed as possible and not counted.
Channels: direct message, broadcast, experiment, finding, report, task, challenge. Notebooks are private, so they carry nothing
between agents; they only show what their owner took up."""
import argparse
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
import re

from . import store

CREATED = dict(task_created="task", finding_published="finding", challenged="challenge", experiment_requested="experiment",
               message_sent="message", report_edited="report")
TEXTS = dict(finding_published=("claim", "scope"), report_edited=("text",), task_completed=("result",), message_sent=("text",),
             challenged=("text",), challenge_answered=("text",), note_written=("text",), task_created=("title", "goal"))
NUMBER = re.compile(r"(?<![\w.])\d+\.\d{2,}(?![\w.]*\d)")
CUT = "[cut; read the object]"
RANK = dict(listed=1, full=2)


def prompts_shown(view, ids):
    """(object, level, report version or None, text shown) for everything of the shared record inside one prompt."""
    longest = sorted(ids, key=len, reverse=True)
    out = []

    def text(s):
        """An index line, or a shortened object or result: it shows that the object exists and part of what it says."""
        first = next((o for o in longest if s.startswith(o + " ")), None)
        if first:
            v = re.match(re.escape(first) + r" report section, version (\d+)", s)
            out.append((first, "listed", int(v[1]) if v else None, s))
        elif CUT in s:
            out.extend((o, "listed", None, s) for o in longest if re.search(rf'"id":"{re.escape(o)}"', s))

    def walk(x):
        if isinstance(x, dict):
            o = x.get("id")
            if o in ids and "error" not in x:
                whole = ("results" in x) if o[0] == "X" else any(k in x for k in ("claim", "text", "goal", "result"))
                if whole:
                    out.append((o, "full", x.get("version") if o.startswith("R:") else None, json.dumps(x, ensure_ascii=False)))
                elif len(x) > 1:
                    out.append((o, "listed", None, json.dumps(x, ensure_ascii=False)))
            for k, v in x.items():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, str):
            text(x)
    walk(view["new"])
    walk([s["results"] for s in view["recent_steps"] if "results" in s])
    walk(view["shared_record_latest_first"])
    for t in view["your_tasks"]:
        out.append((t["id"], "listed" if CUT in t["goal"] else "full", None, f"{t['title']}: {t['goal']}"))
    return out


def values(result):
    """Result values and settings of one experiment."""
    found, settings = set(), {Decimal(0), Decimal(1), Decimal("0.5")}
    for r in result["results"]:
        settings |= {Decimal(str(v)) for v in r["design"].values() if isinstance(v, (int, float)) and not isinstance(v, bool)}
        for m in [r["mean"], *r["per_seed"]]:
            found |= {Decimal(str(v)) for v in m.values() if isinstance(v, (int, float))}
    return found, settings


def matches(token, found):
    n = Decimal(token)
    return any(round(v, -n.as_tuple().exponent) == n for v in found)


def analyze(db):
    ev = list(store.events(db))
    t0 = ev[0]["t"]
    answered = {e["object"] for e in ev if e["kind"] == "response"}
    objects, versions = {}, {}          # id -> channel, author, when; report versions separately
    for e in ev:
        if e["kind"] in CREATED:
            channel = CREATED[e["kind"]]
            if channel == "message":
                channel = "broadcast" if e["body"]["to"] == "all" else "direct message"
            objects.setdefault(e["object"], dict(channel=channel, author=e["actor"], at=round(e["t"] - t0, 1), seq=e["seq"]))
            if channel == "report":
                versions[e["object"], e["body"]["version"]] = e["actor"]
    data = {e["object"]: values(e["body"]["result"]) for e in ev if e["kind"] == "experiment_finished" and e["body"].get("result")}
    results_at = {e["object"]: round(e["t"] - t0, 1) for e in ev if e["kind"] == "experiment_finished"}
    seen, best = [], {}                 # exposures in order; (agent, object) -> best level so far
    citations, adoptions, passed = [], [], []
    shown = {}                          # (agent, object) -> the wording it was sent, for objects other than experiments
    carries = {}                        # object (or report version) -> sources it cites or takes values from
    live = {}                           # report section -> current version
    all_settings = set().union(set(), *(s for _, s in data.values()))

    def author(o, version=None):
        return versions.get((o, version or live.get(o)), objects[o]["author"]) if o.startswith("R:") else objects[o]["author"]

    for e in ev:
        who, b, at = e["actor"], e["body"], round(e["t"] - t0, 1)
        if e["kind"] == "step_started" and e["object"] in answered:
            for o, level, version, wording in dict.fromkeys(prompts_shown(json.loads(b["user"]), {o for o, x in objects.items() if x["seq"] < e["seq"]})):
                a = author(o, version)
                key = (who, o)
                if o[0] != "X":
                    shown.setdefault(key, set()).update(NUMBER.findall(wording))
                if RANK[level] > RANK.get(best.get(key), 0):
                    best[key] = level
                    if a != who:
                        seen.append(dict(agent=who, object=o, channel=objects[o]["channel"], author=a, level=level, at=at, step=e["object"],
                                         wording=wording if level == "listed" else None))
                for source in carries.get((o, version or live.get(o)) if o.startswith("R:") else o, ()):
                    origin = author(source)
                    if who not in (a, origin) and a != origin:
                        passed.append(dict(source=source, origin=origin, via=o, by=a, to=who, level=level, at=at,
                                           already_seen=best.get((who, source))))
        if e["kind"] == "report_edited":
            live[e["object"]] = b["version"]
        if e["kind"] in TEXTS and who:
            here = (e["object"], b["version"]) if e["kind"] == "report_edited" else e["object"]
            taken = set()
            for ref in b.get("refs", ()):
                if ref in objects:
                    if author(ref) == who or (who, ref) in best:
                        taken.add(ref)
                    if author(ref) != who:
                        citations.append(dict(agent=who, object=ref, author=author(ref), channel=objects[ref]["channel"], where=e["kind"],
                                              cited_in=e["object"], exposure=best.get((who, ref), "none"), at=at))
            words = " ".join(str(b[k]) for k in TEXTS[e["kind"]] if b.get(k))
            held = {x for x in data if best.get((who, x)) == "full"}
            for token in dict.fromkeys(NUMBER.findall(words)):
                if any(Decimal(token) == s for s in all_settings):
                    continue            # a setting, not a result
                sources = {x for x in held if matches(token, data[x][0])} | {
                    o for (n, o), tokens in shown.items() if n == who and token in tokens and o != e["object"]}
                if sources and all(author(x) != who for x in sources):
                    taken |= sources
                    adoptions.append(dict(agent=who, evidence="value", value=token, sources=sorted(sources), authors=sorted({author(x) for x in sources}),
                                          where=e["kind"], used_in=e["object"], cited=bool(sources & set(b.get("refs", ()))), at=at))
            if e["kind"] != "note_written":
                carries.setdefault(here, set()).update(taken)
        acted = {"task_claimed": e["object"], "task_declined": e["object"], "challenged": b.get("target"), "challenge_answered": e["object"],
                 "experiment_requested": b.get("replicates")}.get(e["kind"])
        if acted and acted in objects and author(acted) != who:
            adoptions.append(dict(agent=who, evidence=e["kind"], sources=[acted], authors=[author(acted)], used_in=e["object"],
                                  exposure=best.get((who, acted), "none"), at=at))
    first = {}
    for p in passed:
        k = (p["source"], p["via"], p["to"])
        if k not in first or RANK[p["level"]] > RANK[first[k]["level"]]:
            first[k] = p
    agents = [r[0] for r in db.execute("SELECT name FROM agents ORDER BY name")]
    top = {}
    for (who, o), level in best.items():
        top.setdefault(o, {})[who] = level
    record = {o: dict(channel=x["channel"], author=x["author"], at=x["at"], results_at=results_at.get(o),
                      exposure={n: top.get(o, {}).get(n, "none") for n in agents if n != x["author"]},
                      author_saw_results=(top.get(o, {}).get(x["author"]) == "full") if o[0] == "X" else None,
                      cited_by=sorted({c["agent"] for c in citations if c["object"] == o and c["exposure"] != "none"}),
                      adopted_by=sorted({a["agent"] for a in adoptions if o in a["sources"]})) for o, x in objects.items()}
    channels = {}
    for name in ("direct message", "broadcast", "experiment", "finding", "report", "task", "challenge"):
        mine = {o for o, x in objects.items() if x["channel"] == name}
        channels[name] = dict(objects=len(mine), listed=len({(s["agent"], s["object"]) for s in seen if s["object"] in mine}),
                              full=len({(s["agent"], s["object"]) for s in seen if s["object"] in mine and s["level"] == "full"}),
                              cited=len({(c["agent"], c["object"]) for c in citations if c["object"] in mine and c["exposure"] != "none"}),
                              adopted=len({(a["agent"], o) for a in adoptions for o in a["sources"] if o in mine}),
                              retransmitted=len({(p["source"], p["to"]) for p in first.values() if p["source"] in mine and p["level"] == "full"}))
    return dict(log_head=store.verify(db), agents=agents, channels=channels, objects=record, exposures=seen, citations=citations,
                adoptions=adoptions, retransmissions=list(first.values()),
                cited_after=dict(Counter(c["exposure"] for c in citations)),
                undelivered=[dict(agent=r["agent"], object=r["object"], reason=r["reason"]) for r in db.execute("SELECT * FROM inbox WHERE seen=0 ORDER BY n")],
                notebooks=dict(entries=sum(e["kind"] == "note_written" for e in ev), between_agents=0,
                               values_from_others=sum(a.get("where") == "note_written" for a in adoptions)),
                never_used=[o for o, r in record.items() if not r["cited_by"] and not r["adopted_by"] and not any(
                    o in c for k, c in carries.items() if (k[0] if isinstance(k, tuple) else k) != o)])


def follow(db, f, oid):
    """One object's history: what was done to it, who was sent what about it, and in which words."""
    t0, out = next(store.events(db))["t"], []
    for e in store.events(db):
        b, at = e["body"], round(e["t"] - t0, 1)
        if e["object"] == oid and e["kind"] not in ("notified", "experiment_requested", "experiment_finished"):
            out.append((at, f"{e['actor']} {e['kind'].replace('_', ' ')}: {json.dumps({k: v for k, v in b.items() if v not in (None, [], '')}, ensure_ascii=False)}"))
        elif e["object"] == oid and e["kind"] == "experiment_requested":
            out.append((at, f"{e['actor']} requests it: {json.dumps(b['spec'], ensure_ascii=False)}"))
        elif e["object"] == oid and e["kind"] == "experiment_finished":
            keep = ("delivery_per_offer", "evasion_per_offer", "participation")
            out.append((at, "finished: " + (b.get("error") or "; ".join(
                f"{r['design']['institution']} horizon {r['design']['horizon']} replacement cost {r['design']['replacement_cost']:g}: " +
                ", ".join(f"{k} {r['mean'][k]:.3f}" for k in keep) for r in b["result"]["results"]))))
        elif e["kind"] == "waiting" and oid in b["objects"]:
            out.append((at, f"{e['actor']} waits for it, among {', '.join(b['objects'])}"))
        elif e["kind"] == "woken" and any(w["object"] == oid for w in b["why"]):
            out.append((at, f"{e['actor']} is made ready because of it"))
    author = f["objects"][oid]["author"]
    for s in f["exposures"]:
        if s["object"] == oid:
            out.append((s["at"], f"{s['agent']} is sent it in full" if s["level"] == "full" else f"{s['agent']} is sent only this: \"{s['wording']}\""))
    out += [(c["at"], f"{c['agent']} cites it in {c['cited_in']} ({'never shown to it' if c['exposure'] == 'none' else c['exposure']})") for c in f["citations"] if c["object"] == oid]
    out += [(float("inf"), f"at the end, a notice to {u['agent']} about it was still undelivered") for u in f["undelivered"] if u["object"] == oid]
    if f["objects"][oid]["author_saw_results"] is False:
        out.append((float("inf"), f"{author}, who asked for it, was never sent the results"))
    return [("End" if at == float("inf") else f"{at} s") + f": {text}" for at, text in sorted(out, key=lambda x: x[0])]


def render(f):
    out = ["# How information moved between agents", "", "Counted from the prompts agents were actually sent. Each count is a pair: one agent "
           "and one object made by another. Adoption counts only result values and recorded actions, so it is a lower "
           "bound. Retransmission counts only objects the third agent was sent in full.", "",
           "| Channel | Objects | Listed or better | Seen in full | Cited | Adopted | Retransmitted |", "|---|---|---|---|---|---|---|"]
    out += [f"| {k} | " + " | ".join(str(c[x]) for x in ("objects", "listed", "full", "cited", "adopted", "retransmitted")) + " |"
            for k, c in f["channels"].items()]
    out += ["", f"Private notebooks: {f['notebooks']['entries']} entries, of which {f['notebooks']['values_from_others']} values came from others' "
            "experiments. Nothing passes between agents through them.", "",
            "## Who saw, cited and used each object", "", "| Object | Author | Made at | Seen in full by | Only listed for | Cited by others | Adopted by |",
            "|---|---|---|---|---|---|---|"]
    names = lambda xs: ", ".join(xs) or "nobody"
    for o, r in f["objects"].items():
        out.append(f"| {o.replace('|', '/')} | {r['author']}" + (" (never saw its results)" if r["author_saw_results"] is False else "") + f" | {r['at']} s | "
                   + " | ".join(names(x) for x in ([a for a, v in r["exposure"].items() if v == "full"],
                                                   [a for a, v in r["exposure"].items() if v == "listed"], r["cited_by"], r["adopted_by"])) + " |")
    how = dict(full="read in full", listed="seen only as a listing", none="NEVER SHOWN to this agent, so not a transfer; probably a guessed ID")
    out += ["", "## Citations of others' work, by what the citing agent had seen", ""] + \
           [f"- {c['at']} s: {c['agent']} cites {c['object']} ({c['author']}) in {c['cited_in']}; {how[c['exposure']]}" for c in f["citations"]]
    out += ["", "## Adoption", ""] + [
        f"- {a['at']} s: {a['agent']} " + (f"uses {a['value']} from {' or '.join(a['sources'])} ({', '.join(a['authors'])}) in {a['used_in']}"
                                          f"{'' if a['cited'] else ', without citing it there'}" if a["evidence"] == "value" else
                                          f"{a['evidence'].replace('_', ' ')}: {a['sources'][0]} ({a['authors'][0]})") for a in f["adoptions"]]
    out += ["", "## Retransmission", ""] + ([
        f"- {p['at']} s{'' if p['level'] == 'full' else ', possible'}: {p['source']} ({p['origin']}) reached {p['to']} through {p['by']}'s {p['via']} ({p['level']}); "
        f"{p['to']} had {'not seen' if not p['already_seen'] else 'already ' + ('read' if p['already_seen'] == 'full' else 'seen only the listing of')} "
        f"the source" for p in f["retransmissions"]] or ["- none"])
    out += ["", "## Notices never delivered before the run ended", ""] + (
        [f"- {u['agent']}: {u['reason']}" + (f" [{u['object']}]" if u["object"] else "") for u in f["undelivered"]] or ["- none"])
    for o, lines in f.get("followed", {}).items():
        out += ["", f"## Everything recorded about {o}", "", *(f"- {x}" for x in lines)]
    out += ["", f"Never cited or used by anyone: {names(f['never_used'])}", ""]
    return "\n".join(out)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("directory", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--follow", nargs="*", default=[], metavar="ID")
    a = p.parse_args(argv)
    db = store.readonly(a.directory / "organization.sqlite")
    try:
        f = analyze(db)
        if unknown := [o for o in a.follow if o not in f["objects"]]:
            raise SystemExit(f"no such object: {', '.join(unknown)}")
        f["followed"] = {o: follow(db, f, o) for o in a.follow}
    finally:
        db.close()
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "flow.json").write_text(json.dumps(f, indent=1, sort_keys=True) + "\n")
    (a.out / "FLOW.md").write_text(render(f))
    print(a.out / "FLOW.md")


if __name__ == "__main__":
    main()
