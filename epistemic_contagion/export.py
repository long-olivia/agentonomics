"""Stable export for an interactive network replay. See EXPORT_FORMAT.md."""
from hashlib import sha256

from . import log, observer, world

FORMAT, VERSION = "agentonomics.epistemic-contagion.replay", "1.2"
LAYERS = ("observed", "assessed", "inferred", "simulated")


MOCKS = ("mock-policy-v1",)


def build(db, simulated=(), codes=None):
    """``codes`` is an optional retrospective coding of the raw messages (see observer.coding_packet)."""
    head = log.verify(db)
    events = list(log.events(db))
    start = events[0]["body"]
    result = observer.analyze(events)
    observed = []
    for e in events[1:]:
        data = dict(e["body"])
        if e["kind"] == "context":      # the full prompt stays in the database
            data["prompt_sha256"] = sha256(data["user"].encode()).hexdigest()
            data["prompt_bytes"] = len(data.pop("user").encode())
        if e["kind"] == "evidence_registered":
            data = dict(title=data["card"]["title"], site=data["card"]["site"])
        observed.append(dict(id=f"o{e['seq']}", layer="observed", seq=e["seq"], t=e["t"], type=e["kind"],
                             agent=e["actor"], object=e["object"], data=data))
    assessed = [dict(id=f"a-{c['id']}", layer="assessed", type="claim_verdict", t=c["t"], object=c["id"], agent=c["author"],
                     basis=[c["seq"]], data={k: c.get(k) for k in ("verdict", "model_value", "cited_evidence_covers_scope",
                                                                  "independent_roots", "test_fixture")})
                for c in result["claims"]]
    assessed += [dict(id=f"a-{d['id']}", layer="assessed", type="decision_outcome", t=d["t"], object=d["id"], agent=d["agent"],
                      basis=[d["seq"]], data={k: d[k] for k in ("site", "design", "welfare", "regret", "standing")})
                 for d in result["decisions"]]
    paths = observer.traces(result)
    coded_events = observer.transmissions(events, codes) if codes else []
    if codes:
        coded = observer.coded_traces(result, codes)
        if {c["id"] for c in coded} & {c["id"] for c in paths}:
            raise ValueError("coded claims need IDs of their own")
        paths += coded
        assessed += [dict(id=f"a-{c['id']}", layer="assessed", type="claim_verdict", t=c["t"], object=c["id"], agent=c["author"],
                          basis=[c["seq"]], method=c["method"], data=observer.verdict(c["about"])) for c in coded]
    assessed += [dict(id=f"x-{x['id']}", layer="assessed", type="transmission_coding", t=x["t"], object=x["message"],
                      agent=x["agent"], basis=x["basis"], method=x["method"],
                      data={k: x[k] for k in ("quote", "claim", "assessable", "source", "kind", *observer.COMPONENTS, "degraded")})
                 for x in coded_events]
    mock = start["backend"] in MOCKS
    times = {e["seq"]: e["t"] for e in events}
    inferred = [dict(id=f"i{i}", layer="inferred", type=x["kind"], t=times[max(x["basis"])], object=x["claim"],
                     agent=x["agent"], method=x["rule"], basis=x["basis"]) for i, x in enumerate(result["inferred"], 1)]
    doc = dict(
        format=FORMAT, version=VERSION,
        provenance=dict(log_digest=head, code_version=start["version"], backend=start["backend"], fixture=start["fixture"],
                        scientific=False, data_class="scripted_mock" if mock else "unreviewed_trace",
                        notice="Scripted mock agents. Tests infrastructure; not a scientific finding." if mock else
                               "Trace not yet reviewed. Do not treat as a scientific finding."),
        sites=world.SITES, availability=result["availability"], traces=paths,
        config=start["config"], agents=[dict(id=int(a)) for a in start["follows"]],
        topology=[{"from": author, "to": int(reader)} for reader, authors in start["follows"].items() for author in authors],
        evidence=[dict(id=e["object"], **{k: e["body"]["card"].get(k) for k in ("title", "site", "source")},
                       card={k: v for k, v in e["body"]["card"].items() if k not in ("id", "title", "site", "source")})
                  for e in events if e["kind"] == "evidence_registered"],
        outcomes=result["outcomes"], tokens=result["tokens"], completion=observer.completion(events),
        degradation=observer.degradation(coded_events) if coded_events else None,
        layers=dict(observed=observed, assessed=assessed, inferred=inferred, simulated=list(simulated)))
    return validate(doc)


def validate(doc):
    """Raise unless every record sits in its own layer and every non-observed record names its basis."""
    if doc.get("format") != FORMAT or str(doc.get("version")).split(".")[0] != VERSION.split(".")[0]:
        raise ValueError("unsupported replay format")
    if set(doc["layers"]) != set(LAYERS):
        raise ValueError("all four layers are required")
    if any("seq" not in r for r in doc["layers"]["observed"]):
        raise ValueError("observed record without a log position")
    seqs = {r["seq"]: r["t"] for r in doc["layers"]["observed"]}
    ids = set()
    for layer, records in doc["layers"].items():
        for r in records:
            if r["layer"] != layer or r["id"] in ids or not {"type", "t", "agent"} <= set(r):
                raise ValueError(f"misplaced, duplicate or incomplete record in {layer}")
            ids.add(r["id"])
            if layer in ("assessed", "inferred") and not (r["basis"] and set(r["basis"]) <= set(seqs)):
                raise ValueError(f"{layer} record without observed basis")
            if r["type"] == "transmission_coding" and not (layer == "assessed" and r.get("method")):
                raise ValueError("a coded restatement must be assessed and name its coder")
            if layer == "inferred" and not r.get("method"):
                raise ValueError("inferred record without method")
            if layer == "simulated" and not (r.get("model") and r.get("assumptions")):
                raise ValueError("simulated record without model and assumptions")
    for c in doc.get("traces", ()):
        if any(s["layer"] not in ("observed", "assessed") or seqs.get(s["seq"]) != s["t"] for s in c["steps"]):
            raise ValueError("trace step that does not match a logged event")
    return doc
