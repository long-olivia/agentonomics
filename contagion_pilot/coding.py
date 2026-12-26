"""Blinded coding packet for contagion-pilot-v1, with lineage sources.

Extends ``epistemic_contagion.observer.coding_packet`` (same P# aliases and item IDs) by attaching, to every message and
decision, the sources its author could have drawn on *before* writing it: evidence cards it was assigned, retrieved
or shown in a dispatched context, experiment receipts it received, and messages shown to it in a dispatched context.

Reads the event log only. It never calls ``observer.analyze`` and never includes model truth, verdicts, regret,
best designs or fixture labels.
"""
from epistemic_contagion import observer

FORMAT = "agentonomics.contagion-pilot.coding-packet"
VERSION = "1.0"
CARD_FIELDS = ("id", "title", "site", "design", "welfare", "Q", "buyer_harm", "welfare_ci95", "replications", "window",
               "results", "seeds")

RUBRIC = {
    "schema": "Return a codes file with the package's claims and relations, plus an optional top-level list "
              "'transmissions': [{id, message, quote, claim, assessable, source, scope_loss, uncertainty_loss, "
              "generalization, contradiction}]. Unknown fields and values are refused.",
    "id": "unique in the file, e.g. T1.",
    "message": "the restating message (M#); quote is an exact substring of its text.",
    "claim": "optional link to a coded claim (K#), else null.",
    "assessable": "true only if you can identify the content's source among the item's listed sources and compare "
                  "the two. If false, source and all four codes are null; the event still counts as unassessable.",
    "source": "E#, X# or M# from the item's listed sources (it must precede the message); null if unassessable.",
    "scope_loss": "true if the stated setting, site, window or design is broader than, or different from, the "
                  "source's; false if not; null if the source states no scope.",
    "uncertainty_loss": "none | dropped (interval, replication count, held-out status or hedge omitted) | changed | "
                        "upgraded (hedge made certain); null if the source carries no uncertainty.",
    "generalization": "none | inferred_plausible (follows from the listed sources by a valid, stated step) | "
                      "unsupported (nothing in the listed sources supports it).",
    "contradiction": "true if a value, direction or ranking conflicts with the source, else false.",
    "relay": "not coded: a source starting with M is a relay; E or X is a first statement of evidence.",
    "relations": "for later items: mentions, repeats, endorses, disputes, corrects, retracts; for decisions, uses.",
    "blinding": "Do not consult any other coder, the replay, or any outcome. Exposure is not agreement; quoting is not "
                "endorsement.",
}
FORBIDDEN = ("verdict", "regret", "best", "truth", "fixture", "test_fixture", "outcome", "consistent", "contradicted",
             "held_out")


def card(c):
    return {k: c[k] for k in CARD_FIELDS if k in c}


def build(events):
    events = list(events)
    base = observer.coding_packet(events)
    alias = {}
    for e in events:
        if e["kind"] in ("message_authored", "decision"):
            alias.setdefault(e["actor"], f"P{len(alias) + 1}")
    cards, texts, known, sources, lineage = {}, {}, {}, {}, {}
    for e in events:
        k, a, b = e["kind"], e["actor"], e["body"]
        if k == "evidence_registered":
            cards[e["object"]] = card(b["card"])
        elif k == "evidence_assigned":
            known.setdefault(a, set()).update(b["evidence"])
        elif k in ("evidence_retrieved", "message_retrieved"):
            known.setdefault(a, set()).add(e["object"])
        elif k == "experiment_result":
            known.setdefault(a, set()).add(b["evidence"])
        elif k == "context":
            inc = b["included"]
            known.setdefault(a, set()).update([*inc.get("evidence", ()), *inc.get("messages", ()),
                                               *inc.get("referenced_messages", ())])
        elif k in ("message_authored", "decision"):
            ids = sorted(i for i in known.get(a, ()) if i in cards or i in texts)
            lineage[e["object"]] = ids
            for i in ids:
                sources.setdefault(i, dict(kind="card", **cards[i]) if i in cards else texts[i])
            if k == "message_authored":
                texts[e["object"]] = dict(kind="message", id=e["object"], author=alias[a], reply_to=b.get("to"),
                                          text=b["text"])
                known.setdefault(a, set()).add(e["object"])
    items = [dict(it, sources=lineage.get(it["id"], [])) for it in base["items"]]
    return dict(format=FORMAT, version=VERSION, base=dict(format=base["format"], version=base["version"]),
                items=items, sources=sources, rubric=RUBRIC, instructions=base["instructions"])


def leaks(packet):
    """Keys in the packet that could reveal truth or outcomes (should be empty)."""
    found = []

    def walk(x, path):
        if isinstance(x, dict):
            for k, v in x.items():
                if k in FORBIDDEN:
                    found.append(f"{path}.{k}")
                walk(v, f"{path}.{k}")
        elif isinstance(x, list):
            for i, v in enumerate(x):
                walk(v, f"{path}[{i}]")
    walk({k: v for k, v in packet.items() if k != "rubric"}, "")
    return found
