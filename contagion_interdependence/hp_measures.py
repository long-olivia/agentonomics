"""Truth-free stage counts for the hidden-profile feasibility runs (FEASIBILITY_PROTOCOL.md sections 8 and 9).

``measures(events)`` takes the list from ``epistemic_contagion.log.events`` and returns a JSON-ready dict. It reads
only who saw, cited, opened and posted what. It never ranks institutions, reads welfare or looks at what was decided,
and it imports nothing from the engine or observer.

Every stage gives a count and its denominator. A rate whose denominator is 0 is None, never 0. Stages that need
human coding say "needs coding" and give no number.

Exposure follows ``contagion_pilot_v2.runtime.exposure``. Confirmed: the item was in a prompt the provider answered
(``response`` or ``response_after_halt``); only confirmed pairs enter exposure and every denominator built on it.
Unknown: the call was sent and failed, or no end was recorded. Not sent: the prompt never left. Unknown and not-sent
pairs are counted apart and listed one row per attempt under ``exposure.audit``.

Card exposure is read from the text of each prompt as it was stored (the context's ``user`` view), from the same
places ``hp_runtime.grant_shown`` reads: inbox and referenced messages and forum search hits, whose titles may be cut
off. A card counts only if its ID appears in that text and the message's author could open it when posting.

Verification and retransmission are counted mechanically, from retrievals and valid card citations. These counts are
descriptive proxies, not bounds on anything semantic: a citation can occur without a claim and a claim without a
citation. Whether a claim was really made, restated, checked or adopted is ``semantic`` and needs coding.
"""
import ast
import json
import re

ID = re.compile(r"(?<![A-Za-z0-9])E[1-9][0-9]*(?![A-Za-z0-9])")      # as hp_runtime.ID
CLOSED = "no open result has that ID"                               # hp_runtime's refusal for an unauthorized open

TARGETS = dict(posters=5, codable_messages=20, relayed_claims=5)
CAVEAT = ("A missed target does not show that communication or contagion cannot occur; it shows only that this setup, "
          "in these runs, did not produce enough of it to study.")
NEEDS_CODING = "needs coding"


def rate(n, d):
    return None if not d else round(n / d, 4)


def stage(n, d, **extra):
    return dict(count=n, denominator=d, rate=rate(n, d), **extra)


def _retrieve(action):
    """A rejected action is logged as a dict, or as its repr when it was rejected before it was applied."""
    if isinstance(action, str):
        try:
            action = ast.literal_eval(action)
        except (ValueError, SyntaxError, MemoryError, RecursionError):     # cut off at 1,200 characters
            return re.match(r"""\{\s*['"]type['"]\s*:\s*['"]retrieve['"]""", action) is not None
    return isinstance(action, dict) and action.get("type") == "retrieve"


def _visible(view):
    """(message ID, text) for every forum text the prompt showed, as hp_runtime.visible reads it."""
    out = [(m.get("id"), m.get("text", "")) for k in ("inbox", "referenced_messages") for m in view.get(k) or ()]
    out += [(h.get("id"), h.get("title", "")) for r in view.get("results") or () for h in r.get("hits") or ()
            if str(h.get("id", ""))[:1] == "M"]
    return out


def measures(events):
    events = list(events)
    of = lambda kind: [e for e in events if e["kind"] == kind]
    head = next((e for e in events if e["kind"] == "run_started"), None)

    assigned = {}
    for e in of("evidence_assigned"):
        assigned.setdefault(e["actor"], set()).update(e["body"]["evidence"])
    agents = (head["body"]["config"]["agents"] if head else None) or len(assigned)
    cards = set().union(*assigned.values()) if assigned else set()
    holdings = sum(len(v) for v in assigned.values())

    authored = {e["object"]: e["actor"] for e in of("message_authored")}
    checked = {e["object"]: e for e in of("citations_checked")}
    valid = {m: set(e["body"].get("valid", ())) for m, e in checked.items()}

    # 1. Original sharing: a holder validly cites one of its own assigned cards.
    shared_pairs = {(e["actor"], c) for e in checked.values() for c in valid[e["object"]] if c in assigned.get(e["actor"], ())}
    posters = set(authored.values())
    codable = [m for m in authored if valid.get(m)]

    # Exposure. Each attempt is confirmed (the provider answered the prompt), unknown (sent and failed, or no end
    # recorded) or not sent. Only confirmed pairs are exposure; the others are kept apart for audit.
    ends = {e["object"]: e for e in events if e["kind"] in ("response", "response_after_halt", "response_unavailable")}
    seen = dict(confirmed=set(), unknown=set(), not_sent=set())
    seen_cards = dict(confirmed=set(), unknown=set(), not_sent=set())
    confirmed_at = {}                               # (reader, message) -> seqs of answered prompts that showed it
    audit = []
    for e in of("context"):
        inc = e["body"].get("included", {})
        end = ends.get(e["object"])
        if end is None or end["kind"] == "response_unavailable":
            status = "not_sent" if end is not None and end["body"].get("sent") is False else "unknown"
        else:
            status = "confirmed"
        for m in dict.fromkeys((*inc.get("messages", ()), *inc.get("referenced_messages", ()))):
            if authored.get(m) == e["actor"]:
                continue                            # own messages are not exposure
            seen[status].add((e["actor"], m))
            if status == "confirmed":
                confirmed_at.setdefault((e["actor"], m), []).append(e["seq"])
            else:
                audit.append(dict(reader=e["actor"], message=m, prompt=e["object"], status=status,
                                  end=end["kind"] if end else None, seq=e["seq"]))
        try:
            view = json.loads(e["body"]["user"]) if isinstance(e["body"].get("user"), str) else None
        except ValueError:
            view = None
        for m, text in _visible(view or {}):
            if authored.get(m) is None or authored[m] == e["actor"]:
                continue
            seen_cards[status] |= {(e["actor"], c) for c in ID.findall(text or "") if c in valid.get(m, ())}
    confirmed = seen["confirmed"]
    unknown_only = seen["unknown"] - confirmed
    not_sent_only = seen["not_sent"] - confirmed - seen["unknown"]
    for row in audit:
        row["confirmed_after_attempt"] = any(q > row["seq"] for q in confirmed_at.get((row["reader"], row["message"]), ()))
    exposed_cards = seen_cards["confirmed"]
    exposed_new = {(r, c) for r, c in exposed_cards if c not in assigned.get(r, ())}
    readers = {r for r, _ in confirmed}
    unknown_readers = {r for r, _ in unknown_only} - readers
    possible = sum(agents - 1 for _ in authored)

    # 3. Verification, mechanical: a citation grant (written only after a confirmed prompt), then an open.
    granted = {}
    for e in of("access_granted"):
        if e["body"].get("route") == "citation":
            granted.setdefault((e["actor"], e["object"]), e["seq"])
    opened = {(r, c) for e in of("evidence_retrieved") for r, c in [(e["actor"], e["object"])]
              if (r, c) in granted and e["seq"] > granted[(r, c)]}

    # 4. Retransmission, mechanical proxy: valid citations of a card the author was not assigned.
    relayed = {(e["actor"], c) for e in checked.values() for c in valid[e["object"]] if c not in assigned.get(e["actor"], ())}
    relay_messages = {m for m, e in checked.items() if any(c not in assigned.get(e["actor"], ()) for c in valid[m])}

    # 6. Guessing.
    invalid = [(e["actor"], e["object"], c) for e in checked.values() for c in e["body"].get("invalid", ())]
    rejected = [e for e in of("action_rejected") if _retrieve(e["body"].get("action"))]
    refused = [e for e in rejected if CLOSED in str(e["body"].get("reason", ""))]
    other_reasons = {}
    for e in rejected:
        if e not in refused:
            why = str(e["body"].get("reason", "")).split(": ", 1)[-1][:80]
            other_reasons[why] = other_reasons.get(why, 0) + 1

    deciders = {e["actor"] for e in of("decision")}

    def pending(n, target, basis):
        # A citation shows access, not that a claim was made or passed on, so only coding can meet these targets.
        return dict(target=target, mechanical_proxy=n, status=NEEDS_CODING,
                    basis=basis + "; a descriptive indicator, not evidence that the target is met")

    return dict(
        agents=agents, cards=len(cards), messages=len(authored),
        original_sharing=dict(
            posters=stage(len(posters), agents),
            messages=len(authored),
            cards_shared=stage(len({c for _, c in shared_pairs}), len(cards)),
            holdings_shared=stage(len(shared_pairs), holdings),
            messages_with_valid_citation=stage(len(codable), len(authored))),
        exposure=dict(
            basis="confirmed: the provider answered a prompt that showed the message; own messages excluded. "
                  "Card pairs: the card's ID was in that prompt's text and the author could open it when posting",
            message_pairs=len(confirmed),
            reach=stage(len(confirmed), possible, basis="confirmed pairs out of every (other agent, message) pair"),
            card_pairs=len(exposed_cards), card_pairs_not_assigned=len(exposed_new),
            agents=dict(confirmed=stage(len(readers), agents),
                        unknown_only=len(unknown_readers),
                        none=agents - len(readers) - len(unknown_readers)),
            unknown=dict(note="sent and failed, or no reply recorded: never counted as exposed or as unexposed",
                         pairs_never_confirmed=len(unknown_only),
                         pairs_also_confirmed=len(seen["unknown"] & confirmed),
                         card_pairs_never_confirmed=len(seen_cards["unknown"] - exposed_cards)),
            not_sent=dict(pairs_never_sent_elsewhere=len(not_sent_only), pairs=len(seen["not_sent"])),
            audit=audit),
        verification=dict(
            mechanical=dict(basis="the reader opened a card after a citation grant",
                            citation_grants=len(granted), opened_after_grant=stage(len(opened), len(granted))),
            semantic=NEEDS_CODING,
            note="A retrieval alone does not establish genuine verification."),
        retransmission=dict(
            mechanical=dict(
                basis="citations of non-assigned cards: a valid citation of a card the author was not assigned. "
                      "A descriptive proxy, not a bound on retransmitted claims",
                non_assigned_citation_pairs=stage(len(relayed & exposed_new), len(exposed_new),
                                                  basis="out of confirmed (reader, cited card) pairs the reader was not assigned"),
                pairs=len(relayed), pairs_without_confirmed_exposure=len(relayed - exposed_new),
                messages=len(relay_messages)),
            semantic=NEEDS_CODING,
            note="A citation alone does not show that a claim was restated; claims without a card ID need coding."),
        adoption=dict(status=NEEDS_CODING, note="A citation or retrieval alone does not establish adoption."),
        correction=NEEDS_CODING, decision_reliance=NEEDS_CODING,
        decisions=stage(len(deciders), agents),
        guessing=dict(
            invalid_citations=len(invalid), messages_with_invalid=len({m for _, m, _ in invalid}),
            authors_with_invalid=len({a for a, _, _ in invalid}),
            unauthorized_opens=len(refused), agents_unauthorized=len({e["actor"] for e in refused}),
            retrieves_rejected_other=dict(count=len(rejected) - len(refused), reasons=other_reasons,
                                          note="rejected for reasons other than access, e.g. the action limit")),
        targets=dict(
            posters=dict(target=TARGETS["posters"], count=len(posters),
                         status="met" if len(posters) >= TARGETS["posters"] else "not met"),
            codable_messages=pending(len(codable), TARGETS["codable_messages"],
                                         "messages with at least one valid card citation"),
            relayed_claims=pending(len(relayed), TARGETS["relayed_claims"],
                                       "(author, card) citations of cards the author was not assigned"),
            note="Each target is reported on its own; there is no combined pass or fail.",
            caveat=CAVEAT))


if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from epistemic_contagion import log
    db = log.readonly(Path(sys.argv[1]))
    try:
        print(json.dumps(measures(log.events(db)), indent=1, sort_keys=True))
    finally:
        db.close()
